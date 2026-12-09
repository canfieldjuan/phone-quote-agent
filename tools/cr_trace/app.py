"""The trace server: a signed voice webhook, a signed <Connect> action, and one
WebSocket address that exists only for this run."""

import asyncio
import json
import secrets
from urllib.parse import parse_qsl, urlsplit
from xml.sax.saxutils import quoteattr

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket, WebSocketDisconnect
from twilio.request_validator import RequestValidator

from cr_trace.config import TraceConfig
from cr_trace.recorder import Recorder

# Long enough to talk over, and shaped like a real read-back. Prices are made up.
LONG_REPLY = (
    "Here is your quote. ",
    "Full detail for an SUV, one hundred seventy dollars. ",
    "Pet hair removal, forty dollars. ",
    "Clay bar and wax, seventy five dollars. ",
    "Odor treatment, fifty five dollars. ",
    "Your total is three hundred forty dollars. ",
    "Does that sound right?",
)
SHORT_REPLY = ("Okay.",)

# Twilio's voice webhooks are a few kilobytes of form fields. Anything larger
# than this did not come from Twilio.
MAX_BODY_BYTES = 64 * 1024


def render_twiml(config: TraceConfig) -> str:
    attributes = {"url": config.websocket_url, **config.twiml_attributes}
    rendered = " ".join(f"{name}={quoteattr(value)}" for name, value in attributes.items())
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Connect action={quoteattr(config.action_url)}>"
        f"<ConversationRelay {rendered}/></Connect></Response>"
    )


def handshake_url_forms(config: TraceConfig) -> dict[str, str]:
    """Every URL form Twilio might have signed for the WebSocket handshake, built
    only from configuration. Twilio's docs do not say which one it is."""
    wss = config.websocket_url
    https = "https://" + wss.removeprefix("wss://")
    return {
        "wss": wss,
        "wss_trailing_slash": wss + "/",
        "https": https,
        "https_trailing_slash": https + "/",
    }


def create_app(config: TraceConfig, recorder: Recorder) -> Starlette:
    validator = RequestValidator(config.auth_token)
    recorder.record(
        "run_start",
        public_url=config.public_url,
        run_token=config.run_token,
        twiml=render_twiml(config),
        twiml_attributes=dict(config.twiml_attributes),
    )

    async def read_capped(request: Request) -> bytes | None:
        """The request body, or None when it is larger than any real Twilio
        webhook. Refused on the declared length when there is one, and a body
        with no honest length is never read past the cap."""
        declared = request.headers.get("content-length")
        if declared is not None and (not declared.isascii() or not declared.isdigit()):
            return None
        if declared is not None and int(declared) > MAX_BODY_BYTES:
            return None
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY_BYTES:
                return None
        return bytes(body)

    async def signed_form(request: Request, signed_url: str) -> dict[str, str] | Response:
        """The form fields of a request Twilio signed for `signed_url`, or the
        refusal to send. The URL comes from configuration, never from the
        request's own headers."""
        raw = await read_capped(request)
        if raw is None:
            recorder.record_unverified(
                "http_oversize",
                route=request.url.path,
                declared_length=request.headers.get("content-length", "")[:20],
            )
            return PlainTextResponse("payload too large", status_code=413)
        form = dict(parse_qsl(raw.decode("utf-8", errors="replace"), keep_blank_values=True))
        signature = request.headers.get("x-twilio-signature", "")
        valid = bool(signature) and validator.validate(signed_url, form, signature)
        # Only a valid signature proves the sender, so only then is the record
        # exempt from the run's budget for unverified input.
        write = recorder.record if valid else recorder.record_unverified
        write(
            "http_request",
            route=request.url.path,
            headers=[[k, v] for k, v in request.headers.items()],
            form=form,
            signature_valid=valid,
        )
        return form if valid else PlainTextResponse("forbidden", status_code=403)

    async def voice(request: Request) -> Response:
        outcome = await signed_form(request, config.voice_url)
        if isinstance(outcome, Response):
            return outcome
        return Response(render_twiml(config), media_type="text/xml")

    async def connect_action(request: Request) -> Response:
        outcome = await signed_form(request, config.action_url)
        if isinstance(outcome, Response):
            return outcome
        return Response(
            '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
            media_type="text/xml",
        )

    async def relay(websocket: WebSocket) -> None:
        offered = websocket.path_params["token"]
        if not secrets.compare_digest(offered.encode(), config.run_token.encode()):
            await websocket.close(code=1008)  # refused before accept: not this run's address
            return
        signature = websocket.headers.get("x-twilio-signature", "")
        recorder.record(
            "ws_handshake",
            headers=[[k, v] for k, v in websocket.headers.items()],
            query=websocket.url.query,
            # Recorded, not enforced: which form validates is what this run finds out.
            signature_forms={
                label: bool(signature) and validator.validate(url, {}, signature)
                for label, url in handshake_url_forms(config).items()
            },
        )
        await websocket.accept()

        async def send(message: dict) -> None:
            text = json.dumps(message)
            recorder.record("ws_out", text=text)
            await websocket.send_text(text)

        try:
            while True:
                text = await websocket.receive_text()
                recorder.record("ws_in", text=text)
                try:
                    message = json.loads(text)
                except json.JSONDecodeError:
                    continue
                if type(message) is not dict or message.get("type") != "prompt":
                    continue
                if message.get("last") is not True:
                    continue
                said = str(message.get("voicePrompt", "")).lower()
                if "goodbye" in said:
                    await send({"type": "end", "handoffData": '{"reason":"trace_end"}'})
                    continue
                reply = SHORT_REPLY if "short" in said else LONG_REPLY
                for index, token in enumerate(reply):
                    await send({"type": "text", "token": token, "last": index == len(reply) - 1})
                    await asyncio.sleep(0)
        except WebSocketDisconnect as exc:
            recorder.record("ws_close", code=exc.code)

    # A tunnel that mounts this server under a path may or may not strip that
    # path before forwarding, so the same three routes answer at both places.
    prefixes = {"", urlsplit(config.public_url).path}
    return Starlette(
        routes=[
            route
            for prefix in sorted(prefixes)
            for route in (
                Route(f"{prefix}/voice", voice, methods=["POST"]),
                Route(f"{prefix}/connect-action", connect_action, methods=["POST"]),
                WebSocketRoute(f"{prefix}/ws/{{token}}", relay),
            )
        ]
    )
