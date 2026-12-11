"""The measurement's only way out: one HTTP transport.

It sends nothing but `POST https://api.anthropic.com/v1/messages` for a model
it has prices for. Before each request it refuses once the request cap is
reached, or once the estimated spend could pass the spend cap. It reads each
response whole and keeps the body for the recording. It keeps no request or
response headers: the key is in the request headers, and the response's
request id is in its headers and is never written.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

import httpx2

MESSAGES_URL = "https://api.anthropic.com/v1/messages"

# Dollars per million tokens, input and output, on the Claude API for prompts
# of 100K tokens or fewer (claude-api skill, shared/models.md).
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}
# Spend is over-estimated on purpose: 5-minute cache writes at 1.25 times the
# input price (shared/prompt-caching.md), and cache reads at the full input
# price although they cost a tenth of it or less.
CACHE_WRITE = 1.25
# The input assumed for a request before a larger one has been seen, in tokens.
ASSUMED_INPUT = 10_000
MAX_OUTPUT = 1024  # the adapter's MAX_TOKENS

# Response headers that describe the bytes on the wire, not the body kept.
_WIRE_HEADERS = frozenset({"content-encoding", "content-length", "transfer-encoding"})


class Refused(Exception):
    """A request the guard will not send."""


@dataclass
class Exchange:
    """One request that was sent, and its whole response."""

    model: str
    request_body: bytes
    status: int
    request_id: str  # used only to prove it is not in the recording
    body: bytes
    headers_seconds: float  # from sending to the response headers
    whole_seconds: float  # from sending to the last byte of the body
    usage: dict[str, int] = field(default_factory=dict)
    dollars: float = 0.0


class GuardedTransport(httpx2.AsyncBaseTransport):
    def __init__(
        self, inner: httpx2.AsyncBaseTransport, max_requests: int, max_dollars: float
    ) -> None:
        self._inner = inner
        self.max_requests = max_requests
        self.max_dollars = max_dollars
        self.sent = 0
        self.dollars = 0.0
        self.exchanges: list[Exchange] = []
        self._largest_input = ASSUMED_INPUT

    def refusal(self, model: str) -> str | None:
        """Why a request to `model` would be refused now, or None."""
        if model not in PRICES:
            return "no prices for that model"
        if self.sent >= self.max_requests:
            return f"the request cap of {self.max_requests} is reached"
        if self.dollars + self._bound(model) > self.max_dollars:
            return f"the next request could pass the spend cap of ${self.max_dollars:.2f}"
        return None

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        if request.method != "POST" or str(request.url) != MESSAGES_URL:
            raise Refused("only POST to the Messages API is sent")
        content = await request.aread()
        try:
            payload = json.loads(content)
        except ValueError:
            raise Refused("the request body is not JSON") from None
        model = payload.get("model") if isinstance(payload, dict) else None
        reason = self.refusal(model) if isinstance(model, str) else "no model named"
        if reason is not None:
            raise Refused(reason)
        assert isinstance(model, str)
        self.sent += 1
        started = time.perf_counter()
        try:
            response = await self._inner.handle_async_request(request)
            headers_seconds = time.perf_counter() - started
            try:
                body = await response.aread()
            finally:
                await response.aclose()
        except BaseException:
            # A request lost before or while its response was read is still
            # counted and recorded, as status 0 with no body, so every request
            # sent has one exchange. Its spend is the worst case, as nothing
            # says otherwise.
            lost = Exchange(
                model=model,
                request_body=content,
                status=0,
                request_id="",
                body=b"",
                headers_seconds=0.0,
                whole_seconds=time.perf_counter() - started,
                dollars=self._bound(model),
            )
            self.exchanges.append(lost)
            self.dollars += lost.dollars
            raise
        whole_seconds = time.perf_counter() - started
        counts, complete = usage(body)
        exchange = Exchange(
            model=model,
            request_body=content,
            status=response.status_code,
            request_id=response.headers.get("request-id", ""),
            body=body,
            headers_seconds=headers_seconds,
            whole_seconds=whole_seconds,
            usage=counts,
            dollars=cost(model, counts, complete),
        )
        self.exchanges.append(exchange)
        self.dollars += exchange.dollars
        self._largest_input = max(self._largest_input, _input_tokens(counts))
        headers = [(k, v) for k, v in response.headers.items() if k.lower() not in _WIRE_HEADERS]
        return httpx2.Response(response.status_code, headers=headers, content=body)

    async def aclose(self) -> None:
        await self._inner.aclose()

    def _bound(self, model: str) -> float:
        """The most one more request to `model` is estimated to cost."""
        prices = PRICES[model]
        return (prices[0] * CACHE_WRITE * self._largest_input + prices[1] * MAX_OUTPUT) / 1e6


def usage(body: bytes) -> tuple[dict[str, int], bool]:
    """Token counts from a Messages stream (message_start, then the cumulative
    message_delta), and whether the stream reached message_stop. An error body
    that is not a stream has no counts."""
    counts: dict[str, int] = {}
    complete = False
    for event in events(body):
        kind = event.get("type")
        complete = complete or kind == "message_stop"
        source = event.get("message") if kind == "message_start" else event
        found = source.get("usage") if isinstance(source, dict) else None
        if isinstance(found, dict):
            counts.update({k: v for k, v in found.items() if type(v) is int})
    return counts, complete


def cost(model: str, counts: dict[str, int], complete: bool) -> float:
    """The estimated dollars of one response. A stream that started and did not
    finish is charged the most output a request can produce."""
    prices = PRICES[model]
    written = counts.get("cache_creation_input_tokens", 0) * CACHE_WRITE
    read = counts.get("input_tokens", 0) + counts.get("cache_read_input_tokens", 0)
    output = counts.get("output_tokens", 0)
    if counts and not complete:
        output = MAX_OUTPUT
    return (prices[0] * (written + read) + prices[1] * output) / 1e6


def _input_tokens(counts: dict[str, int]) -> int:
    keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    return sum(counts.get(k, 0) for k in keys)


def events(body: bytes) -> list[dict]:
    """The JSON events of a server-sent-event body; anything else is skipped."""
    found = []
    for chunk in body.decode("utf-8", errors="replace").split("\n\n"):
        data = "".join(line[6:] for line in chunk.splitlines() if line.startswith("data: "))
        if not data:
            continue
        try:
            event = json.loads(data)
        except ValueError:
            continue
        if isinstance(event, dict):
            found.append(event)
    return found
