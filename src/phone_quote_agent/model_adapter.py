"""The model adapter: one request to Claude per model request of the call
session. Contract sections 2, 6.3, 6.4 and 7, decision D1.

Attempt 1 of a turn goes to the primary model and attempt 2 to the fallback
(section 7). Each request is built from the model view alone (section 2): the
system prompt and the tools from the menu view, the messages rendered from the
call's view. The answer is read back into proposals and reply text, which the
call session validates and screens whatever the model sent (6.3, 6.4).

Anything that is not a usable answer raises, and the relay reports that as the
failure of this one request (section 7): an API error, a refusal, a reply cut
off at the token limit, or a response with no text and no tool call. The
client makes no retries of its own, because a turn gets two requests at most
and the second goes to the other model.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import anthropic

from phone_quote_agent.model_input import render, system_prompt
from phone_quote_agent.model_tools import decode, tool_definitions
from phone_quote_agent.model_view import MenuView, ViewEvent
from phone_quote_agent.relay import ModelAnswer
from phone_quote_agent.session import MODEL_ATTEMPTS, RequestModel

# D1: the primary and the fallback when the deployment does not set them.
DEFAULT_PRIMARY_MODEL = "claude-haiku-5-5"
DEFAULT_FALLBACK_MODEL = "claude-sonnet-5-5"

# A reply is one or two short sentences and a few tool calls.
MAX_TOKENS = 1024

Effort = Literal["low", "medium", "high"]


@dataclass(frozen=True, slots=True)
class ModelSettings:
    """The thinking setting and the effort every request to one model carries.

    `disabled` is Haiku 5.5's thinking off and `between_tools` is Sonnet 5.5's;
    each model refuses the other's with a 400. Thinking off at an effort above
    `high` is a 400 on both, so the effort is stated, not left to a default
    that could change. The rendered history holds no thinking blocks, which a
    request may leave out entirely, with adaptive thinking too.
    """

    thinking: Literal["adaptive", "disabled", "between_tools"]
    effort: Effort


# The models the adapter can send to (section 7). Adding a model is a row here.
MODEL_SETTINGS: Mapping[str, ModelSettings] = {
    # Haiku 5.5: adaptive thinking at low effort, the two together (contract
    # revision 30). With thinking off at medium effort it declined an off-menu
    # request in its own words, without the tool call, in 15 of 20 answers; with
    # these it made the call in 20 of 20 (section 12 item 29).
    "claude-haiku-5-5": ModelSettings(thinking="adaptive", effort="low"),
    # Sonnet 5.5 refuses "disabled": "between_tools" is its thinking off, at effort
    # high or below, with no other field. Its default effort is high.
    "claude-sonnet-5-5": ModelSettings(thinking="between_tools", effort="high"),
}

# Stop reasons that end a whole answer. Any other (a refusal, the token limit,
# a pause) leaves nothing the call can use.
USABLE_STOP_REASONS = frozenset({"end_turn", "tool_use"})


class UnusableAnswerError(Exception):
    """The response holds no usable output (section 7)."""


class UnsupportedModelError(ValueError):
    """A model the adapter has no request settings for (section 7)."""


class ClientEnvironmentError(ValueError):
    """The environment holds a library setting the server cannot override (section 7)."""


# Section 11: the one host model requests go to. Given to the client, so the
# library's own ANTHROPIC_BASE_URL has no effect.
MODEL_HOST = "https://api.anthropic.com"

# Section 7: the library adds the headers this variable lists to every request
# and takes no setting that turns that off. Its presence, with any value, is
# refused, so the check never parses it the way the library does.
CUSTOM_HEADERS_VARIABLE = "ANTHROPIC_CUSTOM_HEADERS"

# Section 11: the two loggers ANTHROPIC_LOG sets when the library is imported.
# At its debug level they log each request's content, the caller's words among
# it, so they are held at warnings whatever it says.
LIBRARY_LOGGERS: tuple[str, ...] = ("anthropic", "httpx2")

# Section 11: the library's tracing off. Its ANTHROPIC_OPEN_TELEMETRY variables
# are read only when the client is given no tracing option.
NO_TRACING: anthropic.OpenTelemetryOptions = {
    "traces": {"enabled": False},
    "propagation": False,
}


def create_client(
    api_key: str,
    timeout_seconds: float,
    *,
    http_client: anthropic.DefaultAsyncHttpxClient | None = None,
) -> anthropic.AsyncAnthropic:
    """The API client, with the key given and no retries of its own.

    The key is passed explicitly so the client never reads another credential
    from the environment or a profile. The timeout bounds a request that the
    relay's own cancellation at the reply deadline somehow missed.

    The library reads environment variables of its own (sections 7 and 11).
    The refusal reads `os.environ`, the mapping the library reads, here where
    the library reads it; a mapping handed to the configuration check could
    differ from it.
    """
    if CUSTOM_HEADERS_VARIABLE in os.environ:
        # The value is never repeated: a header can carry a credential.
        raise ClientEnvironmentError(
            f"{CUSTOM_HEADERS_VARIABLE} is set: the model client would add its "
            "headers to every model request"
        )
    for name in LIBRARY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    return anthropic.AsyncAnthropic(
        api_key=api_key,
        base_url=MODEL_HOST,
        max_retries=0,
        timeout=timeout_seconds,
        http_client=http_client,
        open_telemetry=NO_TRACING,
    )


class ClaudeModel:
    """The `Model` port of the relay, answered by Claude."""

    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        menu: MenuView,
        primary: str = DEFAULT_PRIMARY_MODEL,
        fallback: str = DEFAULT_FALLBACK_MODEL,
    ) -> None:
        for model in (primary, fallback):
            if model not in MODEL_SETTINGS:
                raise UnsupportedModelError("the model adapter has no request settings for it")
        self._client = client
        self._models = {1: primary, 2: fallback}
        assert set(self._models) == set(range(1, MODEL_ATTEMPTS + 1))
        # The same bytes on every request of every call for this menu, so the
        # tools and the system prompt are one cached prefix.
        self._system = [
            {"type": "text", "text": system_prompt(menu), "cache_control": {"type": "ephemeral"}}
        ]
        self._tools = tool_definitions(menu)
        self._menu = menu

    def request_body(self, request: RequestModel, view: Sequence[ViewEvent]) -> dict[str, Any]:
        """The parameters of one request: attempt 1 to the primary, attempt 2 to
        the fallback, each with its own model's settings."""
        model = self._models[request.attempt]
        settings = MODEL_SETTINGS[model]
        return {
            "model": model,
            "max_tokens": MAX_TOKENS,
            "system": self._system,
            "tools": self._tools,
            # Forced tool choice is a 400 on Sonnet 5.5; a reply may be text alone.
            "tool_choice": {"type": "auto"},
            "thinking": {"type": settings.thinking},
            "output_config": {"effort": settings.effort},
            # Automatic caching of the conversation, which only grows.
            "cache_control": {"type": "ephemeral"},
            "messages": render(view, self._menu),
        }

    async def answer(self, request: RequestModel, view: tuple[ViewEvent, ...]) -> ModelAnswer:
        body = self.request_body(request, view)
        async with self._client.messages.stream(**body) as stream:
            message = await stream.get_final_message()
        return read_answer(message.stop_reason, message.content)


def read_answer(stop_reason: str | None, content: Sequence[Any]) -> ModelAnswer:
    """The proposals and reply text of one whole response.

    Text blocks are the reply, joined in order. Each tool call becomes a
    proposal through the tool table's decoder, which passes its arguments
    through for the call session to validate. Every other block is not part of
    the answer: Haiku 5.5 thinks before it answers, and Sonnet 5.5 with thinking
    off still returns its short notes between tool calls as thinking blocks. A
    response that holds thinking and nothing else is not an answer.
    """
    if stop_reason not in USABLE_STOP_REASONS:
        raise UnusableAnswerError(f"stop reason {stop_reason}")
    texts: list[str] = []
    proposals: list[object] = []
    for block in content:
        if block.type == "text":
            if block.text.strip():
                texts.append(block.text.strip())
        elif block.type == "tool_use":
            proposals.append(decode(block.name, block.input))
    if not texts and not proposals:
        raise UnusableAnswerError("no text and no tool call")
    return ModelAnswer(tuple(proposals), " ".join(texts) or None)
