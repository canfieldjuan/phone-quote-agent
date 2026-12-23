"""The model adapter through the real SDK: contract sections 2, 6.3, 6.4 and 7,
decision D1, evidence 6 (primary, fallback, primary).

Every request goes through `anthropic.AsyncAnthropic` built by `create_client`,
over an `httpx2.MockTransport` that records each HTTP request and answers it
with a Messages stream in the API's server-sent-event format. No request
leaves the process, and the key is a fake passed explicitly."""

import asyncio
import json

import anthropic
import httpx2
import pytest
from test_relay import AGENT_OFF, TIMING, FakeSocket, ask, connect, played, prompt, run

from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.model_adapter import (
    DEFAULT_FALLBACK_MODEL,
    DEFAULT_PRIMARY_MODEL,
    MAX_TOKENS,
    MODEL_SETTINGS,
    ClaudeModel,
    ModelSettings,
    UnsupportedModelError,
    UnusableAnswerError,
    create_client,
    read_answer,
)
from phone_quote_agent.model_input import FIXED_LINE_NOTES, render, system_prompt
from phone_quote_agent.model_tools import UnknownTool, tool_definitions
from phone_quote_agent.model_view import CallerSpeech, FixedLineSpoken, ModelReply, menu_view
from phone_quote_agent.relay import ModelAnswer, Relay
from phone_quote_agent.session import (
    AddAddOn,
    Confirm,
    RequestModel,
    SetPackage,
    SetVehicleClass,
)

FAKE_KEY = "sk-ant-test-not-a-key"
VIEW = (FixedLineSpoken("opening"), CallerSpeech(1, "An SUV, full detail."))


# --- the recorded stream format --------------------------------------------------


def sse(events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def message_start(model=DEFAULT_PRIMARY_MODEL):
    return {
        "type": "message_start",
        "message": {
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {"input_tokens": 900, "output_tokens": 1},
        },
    }


def stream_of(blocks, stop_reason, model=DEFAULT_PRIMARY_MODEL):
    """A Messages stream as the API sends it: message_start, each block as a
    start, its deltas and a stop, then message_delta and message_stop."""
    events = [message_start(model)]
    for index, block in enumerate(blocks):
        kind = block["type"]
        if kind == "text":
            start = {"type": "text", "text": ""}
            deltas = [{"type": "text_delta", "text": block["text"]}]
        elif kind == "tool_use":
            start = {"type": "tool_use", "id": f"toolu_{index}", "name": block["name"], "input": {}}
            deltas = [{"type": "input_json_delta", "partial_json": json.dumps(block["input"])}]
        elif kind == "thinking":
            start = {"type": "thinking", "thinking": "", "signature": ""}
            deltas = [
                {"type": "thinking_delta", "thinking": block["thinking"]},
                {"type": "signature_delta", "signature": "c2lnbmF0dXJl"},
            ]
        else:
            raise AssertionError(kind)
        events.append({"type": "content_block_start", "index": index, "content_block": start})
        events += [{"type": "content_block_delta", "index": index, "delta": d} for d in deltas]
        events.append({"type": "content_block_stop", "index": index})
    events += [
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": 30},
        },
        {"type": "message_stop"},
    ]
    return sse(events)


def text(value):
    return {"type": "text", "text": value}


def tool(name, **tool_input):
    return {"type": "tool_use", "name": name, "input": tool_input}


def thinking(value):
    return {"type": "thinking", "thinking": value}


def ok(blocks, stop_reason="tool_use"):
    return httpx2.Response(
        200, headers={"content-type": "text/event-stream"}, content=stream_of(blocks, stop_reason)
    )


def api_error(status, kind):
    body = {"type": "error", "error": {"type": kind, "message": "test"}}
    return httpx2.Response(status, json=body)


class Transport:
    """Records every HTTP request and answers each with the next response."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def bodies(self):
        return [json.loads(r.content) for r in self.requests]


def adapter(menu, transport, **models):
    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(transport))
    return ClaudeModel(create_client(FAKE_KEY, 4, http_client=http), menu_view(menu), **models)


def answer(model, attempt=1, view=VIEW):
    return asyncio.run(model.answer(RequestModel(1, attempt, ""), view))


# --- the request -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("attempt", "model", "thinking", "effort"),
    [
        (1, "claude-haiku-5-5", "adaptive", "low"),
        (2, "claude-sonnet-5-5", "between_tools", "high"),
    ],
)
def test_each_attempt_goes_to_its_model_with_that_models_settings(
    menu, attempt, model, thinking, effort
):
    """Section 7 and D1: attempt 1 to the primary, attempt 2 to the fallback,
    each with its own settings. Since revision 30 the primary is sent adaptive
    thinking at low effort (section 12 item 29 (c)); the fallback is sent its
    thinking off, as before. Every other field is the same for both."""
    transport = Transport(ok([text("Sure.")], "end_turn"))
    answer(adapter(menu, transport), attempt)
    [request] = transport.requests
    assert request.method == "POST" and request.url.path == "/v1/messages"
    # The one credential sent is the key given (SDK 2.x sends it as a bearer token).
    assert request.headers["authorization"] == f"Bearer {FAKE_KEY}"
    assert "x-api-key" not in request.headers
    view = menu_view(menu)
    assert transport.bodies() == [
        {
            "model": model,
            "max_tokens": MAX_TOKENS,
            "system": [
                {
                    "type": "text",
                    "text": system_prompt(view),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            "tools": json.loads(json.dumps(tool_definitions(view))),
            "tool_choice": {"type": "auto"},
            "thinking": {"type": thinking},
            "output_config": {"effort": effort},
            "cache_control": {"type": "ephemeral"},
            "messages": render(VIEW, view),
            "stream": True,
        }
    ]


def test_the_defaults_are_the_d1_models_and_each_has_settings():
    assert (DEFAULT_PRIMARY_MODEL, DEFAULT_FALLBACK_MODEL) == (
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
    )
    assert MODEL_SETTINGS[DEFAULT_PRIMARY_MODEL] == ModelSettings("adaptive", "low")
    assert MODEL_SETTINGS[DEFAULT_FALLBACK_MODEL] == ModelSettings("between_tools", "high")


def test_configured_models_go_where_they_are_configured(menu):
    transport = Transport(ok([text("A.")], "end_turn"), ok([text("B.")], "end_turn"))
    model = adapter(menu, transport, primary="claude-sonnet-5-5", fallback="claude-haiku-5-5")
    answer(model, 1)
    answer(model, 2)
    assert [(b["model"], b["thinking"]["type"]) for b in transport.bodies()] == [
        ("claude-sonnet-5-5", "between_tools"),
        ("claude-haiku-5-5", "adaptive"),
    ]


@pytest.mark.parametrize("models", [{"primary": "claude-opus-5-5"}, {"fallback": "claude-haiku"}])
def test_a_model_with_no_request_settings_is_refused(menu, models):
    with pytest.raises(UnsupportedModelError):
        adapter(menu, Transport(), **models)


def test_the_cached_prefix_is_the_same_bytes_on_every_request(menu):
    """Tools and system prompt are fixed per menu: two calls, both attempts."""
    transport = Transport(*[ok([text("Okay.")], "end_turn") for _ in range(4)])
    first, second = adapter(menu, transport), adapter(menu, transport)
    longer = (*VIEW, ModelReply(1, "Okay."), CallerSpeech(2, "Thanks."))
    for model, attempt, view in [(first, 1, VIEW), (first, 2, VIEW), (second, 1, longer)]:
        answer(model, attempt, view)
    answer(second, 2, longer)
    prefixes = {json.dumps([b["tools"], b["system"]]) for b in transport.bodies()}
    assert len(prefixes) == 1


def test_a_view_the_renderer_refuses_sends_nothing(menu):
    transport = Transport()
    view = (*VIEW, ModelReply(1, "Hello."))
    with pytest.raises(ValueError):
        answer(adapter(menu, transport), 1, view)
    assert transport.requests == []


def test_a_credential_in_the_environment_is_never_sent(menu, monkeypatch):
    """The key given is the only credential: the client never falls back to
    the environment, so the startup check and the requests read the same key."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key-never-sent")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "env-token-never-sent")
    transport = Transport(ok([text("Sure.")], "end_turn"))
    answer(adapter(menu, transport))
    headers = dict(transport.requests[0].headers)
    assert headers["authorization"] == f"Bearer {FAKE_KEY}"
    assert "never-sent" not in json.dumps(headers)


def test_the_client_makes_no_retries_and_holds_the_key_given():
    client = create_client(FAKE_KEY, 4)
    assert client.max_retries == 0
    assert client.api_key == FAKE_KEY
    assert client.timeout == 4


# --- the answer ----------------------------------------------------------------------


def test_reply_text_and_tool_calls_become_the_answer(menu):
    transport = Transport(
        ok([text("Got it."), tool("set_vehicle_class", id="suv"), tool("set_package", id="full")])
    )
    assert answer(adapter(menu, transport)) == ModelAnswer(
        (SetVehicleClass("suv"), SetPackage("full")), "Got it."
    )


def test_a_thinking_block_before_a_tool_call_is_not_part_of_the_answer(menu):
    """Sonnet 5.5 with thinking off returns its notes between tool calls as
    thinking blocks; they are neither speech nor a proposal."""
    transport = Transport(
        ok([thinking("The caller wants pet hair."), tool("add_add_on", id="pet_hair")])
    )
    assert answer(adapter(menu, transport), 2) == ModelAnswer((AddAddOn("pet_hair"),), None)


def test_text_blocks_are_joined_in_order_and_blank_ones_dropped(menu):
    transport = Transport(
        ok([text("Sure. "), tool("confirm", version=2), text("  "), text("Booked.")])
    )
    assert answer(adapter(menu, transport)) == ModelAnswer((Confirm(2),), "Sure. Booked.")


def test_tool_calls_pass_through_for_the_session_to_judge(menu):
    """The decoder repairs nothing (6.4): an unknown name and a bad argument
    both reach the call session, which rejects them."""
    transport = Transport(ok([tool("book_appointment", day="monday"), tool("confirm", version=99)]))
    assert answer(adapter(menu, transport)).proposals == (
        UnknownTool("book_appointment"),
        Confirm(99),
    )


@pytest.mark.parametrize(
    ("blocks", "stop_reason"),
    [
        ([text("I can't help with that.")], "refusal"),
        ([text("Sure, the full detail comes with")], "max_tokens"),
        ([text("Hold on.")], "pause_turn"),
        ([text("Okay.")], "stop_sequence"),
        ([], "end_turn"),
        ([text("   ")], "end_turn"),
        ([thinking("Hmm.")], "end_turn"),
    ],
)
def test_a_response_with_no_usable_output_fails_the_request(menu, blocks, stop_reason):
    """Section 7: a refusal, a reply cut off, or nothing to say or apply."""
    transport = Transport(ok(blocks, stop_reason))
    with pytest.raises(UnusableAnswerError):
        answer(adapter(menu, transport))


def test_read_answer_accepts_only_whole_answers():
    with pytest.raises(UnusableAnswerError):
        read_answer(None, [])


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (api_error(500, "api_error"), anthropic.InternalServerError),
        (api_error(529, "overloaded_error"), anthropic.APIStatusError),
        (api_error(429, "rate_limit_error"), anthropic.RateLimitError),
        (api_error(400, "invalid_request_error"), anthropic.BadRequestError),
        (httpx2.ConnectError("refused"), anthropic.APIConnectionError),
    ],
)
def test_an_error_fails_the_request_after_one_http_request(menu, response, error):
    """No retry inside the client: the retry is attempt 2, to the fallback."""
    transport = Transport(response, ok([text("Never sent.")], "end_turn"))
    with pytest.raises(error):
        answer(adapter(menu, transport))
    assert len(transport.requests) == 1


def test_an_error_event_inside_the_stream_fails_the_request(menu):
    events = [
        message_start(),
        {"type": "error", "error": {"type": "overloaded_error", "message": "test"}},
    ]
    transport = Transport(
        httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=sse(events))
    )
    with pytest.raises(anthropic.APIError):
        answer(adapter(menu, transport))
    assert len(transport.requests) == 1


# --- through the relay: one failure, then the fallback, then the primary again ------


async def until(condition, timeout=2.0):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not condition():
        assert loop.time() < deadline, "timed out"
        await asyncio.sleep(0.005)


def test_an_answer_that_only_thinks_is_a_failed_attempt_and_thinking_is_never_heard(menu):
    """Contract section 12 item 29 (d). With thinking on, the primary can
    return thinking and nothing else. That is a failed attempt 1: the caller
    hears "one moment" once and attempt 2 goes to the fallback. Thinking
    beside a reply is not spoken, and the next request, rendered from the
    view, holds none of it."""
    pondered, noted = "The caller wants to know the hours.", "I should answer briefly."
    reply = "Happy to help with that."
    transport = Transport(
        ok([thinking(pondered)], "end_turn"),
        ok([thinking(noted), text(reply)], "end_turn"),
        ok([thinking(noted), tool("set_vehicle_class", id="suv")]),
    )
    model = adapter(menu, transport)

    async def script():
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket, "Are you open tomorrow?")
        await until(lambda: reply in socket.texts())
        spoken = socket.texts()
        assert spoken[:2] == [FIXED_LINES.one_moment, reply]
        for line in spoken:
            socket.push(played(line), AGENT_OFF)
        socket.push(prompt("It's an SUV."))
        await until(lambda: "Got it, your SUV." in socket.texts())
        heard = socket.texts()
        socket.hang_up()
        await task
        return heard

    heard = run(script())
    assert not any(pondered in line or noted in line for line in heard)
    bodies = transport.bodies()
    assert [b["model"] for b in bodies] == ["claude-haiku-5-5", "claude-sonnet-5-5"] + [
        "claude-haiku-5-5"
    ]
    sent = json.dumps(bodies)
    assert pondered not in sent and noted not in sent
    blocks = [
        block for body in bodies for message in body["messages"] for block in message["content"]
    ]
    assert blocks and all(block["type"] != "thinking" for block in blocks)
    # The spoken reply is in the next request; the thinking beside it is not.
    assert reply in json.dumps(bodies[2]["messages"])


def test_a_client_error_is_one_failure_and_the_retry_goes_to_the_fallback(menu):
    """Evidence 6 with the real adapter: attempt 1 of a turn to the primary,
    attempt 2 to the fallback, attempt 1 of the next turn to the primary
    again. The error on attempt 1 is one HTTP request and one failure: the
    caller hears "one moment" once."""
    transport = Transport(
        api_error(529, "overloaded_error"),
        ok([text("Got it."), tool("set_vehicle_class", id="suv")]),
        ok([tool("set_package", id="full")]),
    )
    model = adapter(menu, transport)

    async def script():
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket, "An SUV.")
        # The answer changes the quote, so the call acknowledges it and the
        # answer's reply text is not spoken (contract 6.3, revision 29).
        acknowledged = "Got it, your SUV."
        await until(lambda: acknowledged in socket.texts())
        assert socket.texts() == [FIXED_LINES.one_moment, acknowledged]
        socket.push(played(FIXED_LINES.one_moment), AGENT_OFF, played(acknowledged), AGENT_OFF)
        socket.push(prompt("Full detail."))
        await until(lambda: len(transport.requests) == 3)
        socket.hang_up()
        await task

    run(script())
    bodies = transport.bodies()
    assert [b["model"] for b in bodies] == [
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ]
    # The retry asks about the same caller words, after the "one moment" line.
    retry = [b["text"] for b in bodies[1]["messages"][-1]["content"] if b["type"] == "text"]
    assert retry[-2:] == ["Caller: An SUV.", f"({FIXED_LINE_NOTES['one_moment']})"]
    # The next turn shows the fallback's answer as the model's own turn, without
    # the reply text that was not spoken.
    assert bodies[2]["messages"][1] == {
        "role": "assistant",
        "content": [
            {"type": "tool_use", "id": "turn1_call0", "name": "set_vehicle_class",
             "input": {"id": "suv"}},
        ],
    }  # fmt: skip
