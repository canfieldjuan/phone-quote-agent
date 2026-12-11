"""The HTTP side of the Twilio edge: the signed voice webhook.

Contract section 7: a request with a missing or invalid `X-Twilio-Signature` gets
`403` and nothing is processed (I8). A valid one gets the TwiML of 6.2b and 6.7.
"""

from __future__ import annotations

import logging
from urllib.parse import parse_qsl, urlsplit

from starlette.applications import Starlette
from starlette.datastructures import FormData, UploadFile
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route
from twilio.request_validator import RequestValidator  # type: ignore[import-untyped]

from phone_quote_agent.config import VOICE_PATH, Config
from phone_quote_agent.twiml import connect_twiml

log = logging.getLogger(__name__)


def create_app(config: Config) -> Starlette:
    validator = RequestValidator(config.auth_token)
    twiml = connect_twiml(config.relay_url)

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

    # A proxy that publishes the server under a path prefix may or may not strip
    # the prefix before forwarding, so the route answers at both places. The
    # signature is checked against the configured address either way.
    prefix = urlsplit(config.public_url).path
    paths = sorted({VOICE_PATH, prefix + VOICE_PATH})
    return Starlette(routes=[Route(path, voice, methods=["POST"]) for path in paths])
