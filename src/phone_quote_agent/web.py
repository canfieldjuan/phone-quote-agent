"""The Twilio edge: the signed voice webhook and the signed relay socket.

Contract section 7: a request with a missing or invalid `X-Twilio-Signature` gets
`403` and nothing is processed (I8). A valid one gets the TwiML of 6.2b and 6.7.
A socket handshake with a missing or invalid signature is refused; a valid one
is served by the relay (6.2c). An HTTP request body over 64 KiB gets `413`
before anything reads it as a form or checks its signature.
"""

from __future__ import annotations

import logging
from urllib.parse import parse_qsl

from starlette.applications import Starlette
from starlette.datastructures import FormData, Headers, UploadFile
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import BaseRoute, Route, WebSocketRoute
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocket
from twilio.request_validator import RequestValidator  # type: ignore[import-untyped]

from phone_quote_agent.config import RELAY_PATH, VOICE_PATH, Config
from phone_quote_agent.menu import Menu
from phone_quote_agent.relay import CLOSE_REFUSED, Model, Relay
from phone_quote_agent.twiml import connect_twiml

log = logging.getLogger(__name__)

# Section 7: the largest HTTP request body the server reads. Twilio's voice
# webhook bodies are a few kilobytes.
BODY_CAP_BYTES = 64 * 1024


def create_app(config: Config, menu: Menu, model: Model) -> Starlette:
    validator = RequestValidator(config.auth_token)
    twiml = connect_twiml(config.relay_url, menu.business_name)
    relay = Relay(menu, config.timing, model, debug_speech=config.debug_speech)

    async def signed_form(request: Request, signed_url: str) -> FormData | None:
        """The form fields of a request Twilio signed for `signed_url`, or None.

        `signed_url` comes from configuration, never from the request's own Host
        header or path, so a sender cannot choose the address it is checked
        against. The validator is given the same parsed form that is returned,
        repeated keys included, so what is checked is what is used.
        """
        signature = request.headers.get("x-twilio-signature", "")
        body = await request.body()
        try:
            # Strict both times: raw bytes and percent-escapes that are not UTF-8
            # are refused rather than replaced, so no two bodies read the same.
            pairs: list[tuple[str, str | UploadFile]] = list(
                parse_qsl(body.decode("utf-8"), keep_blank_values=True, errors="strict")
            )
        except UnicodeDecodeError:
            return None
        form = FormData(pairs)
        if not validator.validate(signed_url, form, signature):
            return None
        return form

    async def voice(request: Request) -> Response:
        if await signed_form(request, config.voice_url) is None:
            log.warning("voice webhook refused: missing or invalid signature")
            return PlainTextResponse("forbidden", status_code=403)
        return Response(twiml, media_type="text/xml")

    async def relay_socket(websocket: WebSocket) -> None:
        # Section 7: checked against the `wss://` form of the configured address,
        # no trailing slash and no parameters. A close before accept refuses the
        # handshake.
        signature = websocket.headers.get("x-twilio-signature", "")
        if not validator.validate(config.relay_url, {}, signature):
            log.warning("relay handshake refused: missing or invalid signature")
            await websocket.close(CLOSE_REFUSED)
            return
        await websocket.accept()
        await relay.serve(_StarletteSocket(websocket))

    # The signature is checked against the configured address at every path.
    routes: list[BaseRoute] = [
        Route(path, voice, methods=["POST"]) for path in config.route_paths(VOICE_PATH)
    ]
    routes += [WebSocketRoute(path, relay_socket) for path in config.route_paths(RELAY_PATH)]
    # Outside the routes, so every HTTP route gets the cap.
    return Starlette(routes=routes, middleware=[Middleware(_BodyCap)])


class _BodyCap:
    """Section 7: an HTTP request body over 64 KiB is refused with `413`.

    The body is read here, before any route sees the request, so a refused
    request is never parsed and its signature is never checked. A declared
    length over the cap is refused without reading the body. With no declared
    length, the body is counted as it arrives and refused once it passes the
    cap, so at most the cap plus the chunk that crossed it is held. A body that
    fits is handed to the route whole.
    """

    def __init__(self, app: ASGIApp, cap: int = BODY_CAP_BYTES) -> None:
        self._app = app
        self._cap = cap

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        declared = Headers(scope=scope).get("content-length")
        # The HTTP server has already refused a malformed length; one that is
        # not plain digits is left to the count below, which holds either way.
        if (
            declared is not None
            and declared.isascii()
            and declared.isdigit()
            and int(declared) > self._cap
        ):
            await self._refuse(scope, receive, send)
            return
        chunks: list[bytes] = []
        size = 0
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = bytes(message.get("body", b""))
            size += len(chunk)
            if size > self._cap:
                await self._refuse(scope, receive, send)
                return
            chunks.append(chunk)
            more_body = bool(message.get("more_body", False))
        body = b"".join(chunks)
        handed_on = False

        async def replay() -> Message:
            nonlocal handed_on
            if not handed_on:
                handed_on = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self._app(scope, replay, send)

    @staticmethod
    async def _refuse(scope: Scope, receive: Receive, send: Send) -> None:
        log.warning("request refused: body over the 64 KiB cap")
        await PlainTextResponse("payload too large", status_code=413)(scope, receive, send)


class _StarletteSocket:
    """The relay's view of an accepted Starlette socket."""

    def __init__(self, websocket: WebSocket) -> None:
        self._websocket = websocket

    async def receive(self) -> str | bytes | None:
        message = await self._websocket.receive()
        if message["type"] == "websocket.disconnect":
            return None
        text = message.get("text")
        if text is not None:
            return str(text)
        return bytes(message.get("bytes") or b"")

    async def send(self, text: str) -> None:
        await self._websocket.send_text(text)

    async def close(self, code: int) -> None:
        await self._websocket.close(code)
