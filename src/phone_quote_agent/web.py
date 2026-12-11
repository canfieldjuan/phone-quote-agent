"""The Twilio edge: the signed voice webhook and the signed relay socket.

Contract section 7: a request with a missing or invalid `X-Twilio-Signature` gets
`403` and nothing is processed (I8). A valid one gets the TwiML of 6.2b and 6.7.
A socket handshake with a missing or invalid signature is refused; a valid one
is served by the relay (6.2c).
"""

from __future__ import annotations

import logging
from urllib.parse import parse_qsl

from starlette.applications import Starlette
from starlette.datastructures import FormData, UploadFile
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import BaseRoute, Route, WebSocketRoute
from starlette.websockets import WebSocket
from twilio.request_validator import RequestValidator  # type: ignore[import-untyped]

from phone_quote_agent.config import RELAY_PATH, VOICE_PATH, Config
from phone_quote_agent.menu import Menu
from phone_quote_agent.relay import CLOSE_REFUSED, Model, Relay
from phone_quote_agent.twiml import connect_twiml

log = logging.getLogger(__name__)


def create_app(config: Config, menu: Menu, model: Model) -> Starlette:
    validator = RequestValidator(config.auth_token)
    twiml = connect_twiml(config.relay_url)
    relay = Relay(menu, config.timing, model)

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
    return Starlette(routes=routes)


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
