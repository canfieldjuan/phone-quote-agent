import json
from urllib.parse import urlencode

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from twilio.request_validator import RequestValidator

from cr_trace.app import handshake_url_forms, render_twiml

FORM = {"CallSid": "CA" + "0" * 32, "From": "+15005550006", "To": "+15005550001"}


@pytest.fixture
def sign(config):
    def _sign(url: str, params: dict, token: str = config.auth_token) -> str:
        return RequestValidator(token).compute_signature(url, params)

    return _sign


def post(client, path, form=FORM, signature=None):
    headers = {"content-type": "application/x-www-form-urlencoded"}
    if signature is not None:
        headers["x-twilio-signature"] = signature
    return client.post(path, content=urlencode(form), headers=headers)


def records(recorder) -> list[dict]:
    return [json.loads(line) for line in recorder.path.read_text().splitlines()]


@pytest.fixture
def client(app):
    return TestClient(app)


# --- signed HTTP routes -----------------------------------------------------------


@pytest.mark.parametrize("route", ["voice", "connect-action"])
@pytest.mark.parametrize("prefix", ["", "/cr-trace"])
def test_valid_signature_is_accepted(client, config, route, prefix, sign):
    signed_url = f"{config.public_url}/{route}"
    response = post(client, f"{prefix}/{route}", signature=sign(signed_url, FORM))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/xml")


@pytest.mark.parametrize("route", ["voice", "connect-action"])
def test_bad_signatures_are_refused(client, config, recorder, route, sign):
    signed_url = f"{config.public_url}/{route}"
    good = sign(signed_url, FORM)
    other_route = "connect-action" if route == "voice" else "voice"
    attempts = {
        "missing": None,
        "empty": "",
        "garbage": "AAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "wrong token": sign(signed_url, FORM, token="another-token"),
        "signed for the other route": sign(f"{config.public_url}/{other_route}", FORM),
        "signed for another host": sign(f"https://attacker.example/cr-trace/{route}", FORM),
        "signed for other fields": sign(signed_url, {**FORM, "From": "+15005550009"}),
    }
    for label, signature in attempts.items():
        response = post(client, f"/{route}", signature=signature)
        assert response.status_code == 403, label
        assert "ConversationRelay" not in response.text, label
    tampered = post(client, f"/{route}", form={**FORM, "To": "+1"}, signature=good)
    assert tampered.status_code == 403
    assert [r["signature_valid"] for r in records(recorder) if r["kind"] == "http_request"] == [
        False
    ] * (len(attempts) + 1)


def test_signed_url_comes_from_config_not_from_the_request(client, config, sign):
    """A request signed for the host it claims in its own headers must fail."""
    claimed = "https://attacker.example/voice"
    plain = post(client, "/voice", signature=sign(claimed, FORM))
    assert plain.status_code == 403
    spoofed = client.post(
        "/voice",
        content=urlencode(FORM),
        headers={
            "content-type": "application/x-www-form-urlencoded",
            "host": "attacker.example",
            "x-forwarded-host": "attacker.example",
            "x-forwarded-proto": "https",
            "x-twilio-signature": sign(claimed, FORM),
        },
    )
    assert spoofed.status_code == 403


def test_get_is_not_a_route(client):
    assert client.get("/voice").status_code == 405
    assert client.get("/").status_code == 404


def test_twiml_points_only_at_this_run(client, config, sign):
    twiml = render_twiml(config)
    assert f'url="{config.websocket_url}"' in twiml
    assert f'action="{config.action_url}"' in twiml
    assert 'partialPrompts="true"' in twiml
    assert 'events="speaker-events tokens-played config-updated"' in twiml
    signed_url = config.voice_url
    assert post(client, "/voice", signature=sign(signed_url, FORM)).text == twiml


def test_twiml_attribute_values_are_escaped(config):
    from dataclasses import replace

    odd = replace(config, twiml_attributes={"welcomeGreeting": 'a "quoted" <b> & c'})
    twiml = render_twiml(odd)
    assert "&quot;quoted&quot;" in twiml or "'a \"quoted\" &lt;b&gt; &amp; c'" in twiml
    assert "<b>" not in twiml


# --- the WebSocket ----------------------------------------------------------------


def test_wrong_token_is_refused_before_accept(client, config, recorder):
    for token in ("wrong", config.run_token[:-1], config.run_token + "x", "", "é"):
        with pytest.raises(WebSocketDisconnect), client.websocket_connect(f"/ws/{token}"):
            pass
    assert [r["kind"] for r in records(recorder)] == ["run_start"]


@pytest.mark.parametrize("prefix", ["", "/cr-trace"])
def test_session_is_recorded_and_answered(client, config, recorder, prefix, sign):
    forms = handshake_url_forms(config)
    signature = sign(forms["wss_trailing_slash"], {})
    with client.websocket_connect(
        f"{prefix}/ws/{config.run_token}", headers={"x-twilio-signature": signature}
    ) as ws:
        ws.send_text(json.dumps({"type": "setup", "callSid": "CA1", "from": "+15005550006"}))
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "full de", "last": False}))
        ws.send_text("not json at all")
        ws.send_text(json.dumps(["a", "list"]))
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "full detail", "last": True}))
        long_reply = [ws.receive_json() for _ in range(7)]
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "short one", "last": True}))
        short_reply = ws.receive_json()
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "Goodbye now", "last": True}))
        end = ws.receive_json()

    assert [m["type"] for m in long_reply] == ["text"] * 7
    assert [m["last"] for m in long_reply] == [False] * 6 + [True]
    assert short_reply == {"type": "text", "token": "Okay.", "last": True}
    assert end == {"type": "end", "handoffData": '{"reason":"trace_end"}'}

    recs = records(recorder)
    kinds = [r["kind"] for r in recs]
    assert kinds == ["run_start", "ws_handshake"] + ["ws_in"] * 5 + ["ws_out"] * 7 + [
        "ws_in",
        "ws_out",
        "ws_in",
        "ws_out",
        "ws_close",
    ]
    assert [r["seq"] for r in recs] == list(range(len(recs)))
    assert all(a["t_ms"] <= b["t_ms"] for a, b in zip(recs, recs[1:], strict=False))
    handshake = recs[1]
    assert handshake["signature_forms"] == {
        "wss": False,
        "wss_trailing_slash": True,
        "https": False,
        "https_trailing_slash": False,
    }
    assert recs[4]["text"] == "not json at all"


def test_handshake_without_signature_is_recorded_as_no_form_valid(client, config, recorder):
    with client.websocket_connect(f"/ws/{config.run_token}"):
        pass
    handshake = records(recorder)[1]
    assert set(handshake["signature_forms"].values()) == {False}


def test_auth_token_never_reaches_the_trace(client, config, recorder, sign):
    signed_url = config.voice_url
    post(client, "/voice", signature=sign(signed_url, FORM))
    with client.websocket_connect(f"/ws/{config.run_token}") as ws:
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "goodbye", "last": True}))
        ws.receive_json()
    assert config.auth_token not in recorder.path.read_text()


def test_trace_file_is_private_and_never_overwritten(config, recorder):
    assert recorder.path.stat().st_mode & 0o777 == 0o600
    assert recorder.path.parent == config.trace_dir
    assert recorder.path.name.startswith("raw-trace-")
    with pytest.raises(FileExistsError):
        import os

        os.close(os.open(recorder.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
