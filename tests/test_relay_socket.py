"""The relay socket on a running server: section 12 item 8, the socket part
(section 7: the handshake is checked against the signed `wss://` address), a
call carried end to end over the real transport, and section 3 (the menu loaded
and checked at startup is the one every call uses)."""

import contextlib
import json
import logging
import shutil
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from twilio.request_validator import RequestValidator
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from phone_quote_agent import __main__ as entry
from phone_quote_agent.amounts import amount_words
from phone_quote_agent.config import load_config
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import load_menu
from phone_quote_agent.opening import opening_line
from phone_quote_agent.relay import ModelAnswer, UnavailableModel
from phone_quote_agent.session import SetPackage, SetVehicleClass
from phone_quote_agent.web import create_app

TOKEN = "test-auth-token-not-a-real-secret"
PUBLIC_URL = "https://quote.example.test"
REPO_MENU = Path(__file__).resolve().parent.parent / "config" / "menu.json"
# 6.7: the session's own opening line, for the sample menu's business.
OPENING = opening_line(load_menu(REPO_MENU).business_name)
CALL = "CA00000000000000000000000000000002"


def _env(public_url=PUBLIC_URL, menu_path=REPO_MENU):
    return {
        "TWILIO_AUTH_TOKEN": TOKEN,
        "ANTHROPIC_API_KEY": "sk-ant-test-model-key-not-a-real-secret",
        "PHONE_QUOTE_PUBLIC_URL": public_url,
        "PHONE_QUOTE_LISTEN_HOST": "127.0.0.1",
        "PHONE_QUOTE_LISTEN_PORT": "0",
        "PHONE_QUOTE_MENU_PATH": str(menu_path),
        "PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "4",
    }


def _app(public_url=PUBLIC_URL):
    config = load_config(_env(public_url))
    return create_app(config, load_menu(config.menu_path), UnavailableModel())


@contextlib.contextmanager
def serving(app):
    server = uvicorn.Server(
        # log_config=None: the server's own loggers reach caplog.
        uvicorn.Config(app, host="127.0.0.1", port=0, lifespan="off", log_config=None)
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "server did not start"
            time.sleep(0.01)
        yield server.servers[0].sockets[0].getsockname()[1]
    finally:
        server.should_exit = True
        thread.join(10)


def _sign(url, token=TOKEN):
    return RequestValidator(token).compute_signature(url, {})


def _open(port, signature, path="/relay"):
    headers = {} if signature is None else {"X-Twilio-Signature": signature}
    return connect(f"ws://127.0.0.1:{port}{path}", additional_headers=headers, open_timeout=5)


def _say_a_sedan(socket):
    for frame in (
        {"type": "setup", "callSid": CALL, "from": "+15555550100"},
        {"type": "info", "name": "tokensPlayed", "value": OPENING},
        {"type": "info", "name": "agentSpeaking", "value": "off"},
        {"type": "prompt", "voicePrompt": "A sedan, full detail.", "lang": "en-US", "last": True},
    ):
        socket.send(json.dumps(frame))


def test_a_signed_handshake_carries_a_call():
    with serving(_app()) as port, _open(port, _sign("wss://quote.example.test/relay")) as socket:
        _say_a_sedan(socket)
        # No model adapter yet, so the first request fails and the caller hears
        # the "one moment" line, sent over the socket as one text message.
        assert json.loads(socket.recv(timeout=5)) == {
            "type": "text",
            "token": FIXED_LINES.one_moment,
            "last": True,
        }


@pytest.mark.parametrize(
    "signature",
    [
        None,
        "",
        _sign("https://quote.example.test/relay"),
        _sign("wss://quote.example.test/relay/"),
        _sign("wss://quote.example.test/relay?x=1"),
        _sign("ws://quote.example.test/relay"),
        _sign("wss://quote.example.test/relay", token="another-token"),
        "not base64 !",
    ],
    ids=[
        "missing",
        "empty",
        "https-form",
        "trailing-slash",
        "with-parameter",
        "ws-form",
        "another-token",
        "not-base64",
    ],
)
def test_a_handshake_without_a_valid_signature_is_refused(signature):
    with serving(_app()) as port, pytest.raises(InvalidStatus) as refused:
        _open(port, signature)
    assert refused.value.response.status_code == 403


def test_the_socket_answers_with_and_without_the_public_prefix():
    signature = _sign("wss://quote.example.test/edge/relay")
    with serving(_app("https://quote.example.test/edge")) as port:
        for path in ("/edge/relay", "/relay"):
            with _open(port, signature, path) as socket:
                _say_a_sedan(socket)
                assert json.loads(socket.recv(timeout=5))["token"] == FIXED_LINES.one_moment
        with pytest.raises(InvalidStatus):
            _open(port, signature, "/other/relay")


@pytest.mark.parametrize(
    ("first_path", "second_path"),
    [("/edge/relay", "/relay"), ("/relay", "/edge/relay")],
    ids=["prefixed-then-bare", "bare-then-prefixed"],
)
def test_a_second_socket_for_a_live_call_is_closed(caplog, first_path, second_path):
    """6.2c through the app the entry point builds: every path shares one call
    registry. A second socket naming a live call's callSid is closed with 1008,
    and the first call goes on to its hand-off."""
    signature = _sign("wss://quote.example.test/edge/relay")
    with (
        caplog.at_level(logging.WARNING),
        serving(_app("https://quote.example.test/edge")) as port,
        _open(port, signature, first_path) as first,
    ):
        _say_a_sedan(first)
        # The call is registered and live: it has spoken.
        assert json.loads(first.recv(timeout=5))["token"] == FIXED_LINES.one_moment
        with _open(port, signature, second_path) as second:
            second.send(json.dumps({"type": "setup", "callSid": CALL}))
            with pytest.raises(ConnectionClosed) as closed:
                second.recv(timeout=5)
        assert closed.value.rcvd is not None and closed.value.rcvd.code == 1008
        # The session says the trouble line once the line it owes has played,
        # and sends the end once that has played (6.6).
        for line in (FIXED_LINES.one_moment, FIXED_LINES.read_back_failed):
            for frame in (
                {"type": "info", "name": "tokensPlayed", "value": line},
                {"type": "info", "name": "agentSpeaking", "value": "off"},
            ):
                first.send(json.dumps(frame))
            if line == FIXED_LINES.one_moment:
                assert json.loads(first.recv(timeout=5))["token"] == FIXED_LINES.read_back_failed
        assert json.loads(first.recv(timeout=5)) == {
            "type": "end",
            "handoffData": json.dumps({"reason": "agent_unavailable"}),
        }
    refusals = [r.getMessage() for r in caplog.records if r.name == "phone_quote_agent.relay"]
    assert f"callSid {CALL}: socket closed: its callSid already has call state" in refusals
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_after_a_hang_up_the_call_is_removed_cleanly(caplog):
    """The call's own socket closing removes its state (6.2c, section 8): the
    same callSid connects again. Nothing on the server logs an error."""
    signature = _sign("wss://quote.example.test/relay")
    with caplog.at_level(logging.WARNING), serving(_app()) as port:
        with _open(port, signature) as socket:
            _say_a_sedan(socket)
            assert json.loads(socket.recv(timeout=5))["token"] == FIXED_LINES.one_moment
        # The server sees the close a moment later; until then the callSid is
        # still in use and a new socket for it is closed.
        deadline = time.monotonic() + 5
        while True:
            with _open(port, signature) as socket:
                _say_a_sedan(socket)
                try:
                    frame = json.loads(socket.recv(timeout=5))
                    break
                except ConnectionClosed:
                    assert time.monotonic() < deadline, "the call was never removed"
                    time.sleep(0.05)
        assert frame["token"] == FIXED_LINES.one_moment
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.parametrize(
    "frame",
    [b"\x00\x01", json.dumps({"type": "setup", "callSid": CALL}).encode()],
    ids=["bytes", "setup-as-bytes"],
)
def test_a_binary_first_frame_closes_the_socket(frame):
    """6.2c: the socket carries JSON text messages. A binary frame is never
    decoded as one, even when its bytes spell a valid setup."""
    with serving(_app()) as port, _open(port, _sign("wss://quote.example.test/relay")) as socket:
        socket.send(frame)
        with pytest.raises(ConnectionClosed) as closed:
            socket.recv(timeout=5)
    assert closed.value.rcvd is not None and closed.value.rcvd.code == 1008


class QuotingModel:
    """Proposes a sedan and the full package for every request."""

    async def answer(self, request, view):
        return ModelAnswer([SetVehicleClass("sedan"), SetPackage("full")], None)


def _answer(socket, heard, said):
    """The line reported played in full, then the caller's reply."""
    for frame in (
        {"type": "info", "name": "tokensPlayed", "value": heard},
        {"type": "info", "name": "agentSpeaking", "value": "off"},
        {"type": "prompt", "voicePrompt": said, "lang": "en-US", "last": True},
    ):
        socket.send(json.dumps(frame))


def _new_price(path):
    menu = json.loads(path.read_text(encoding="utf-8"))
    menu["base_price_cents"]["sedan"]["full"] = 99900
    path.write_text(json.dumps(menu), encoding="utf-8")


@pytest.mark.parametrize(
    "change",
    [_new_price, lambda path: path.unlink(), lambda path: path.write_text("{", encoding="utf-8")],
    ids=["new-price", "deleted", "not-a-menu"],
)
def test_a_call_uses_the_menu_loaded_at_startup(tmp_path, monkeypatch, change):
    """Section 3: loaded and checked once at startup, immutable while the
    process runs. The entry point is run for real; only the server start is
    captured, and the model port answers with a fixed quote."""
    menu_file = tmp_path / "menu.json"
    shutil.copy(REPO_MENU, menu_file)
    started, loads = {}, []
    monkeypatch.setattr(entry.uvicorn, "run", lambda app, **_: started.update(app=app))
    monkeypatch.setattr(entry, "ClaudeModel", lambda *args, **kwargs: QuotingModel())
    monkeypatch.setattr(entry, "load_menu", lambda path: loads.append(path) or load_menu(path))
    assert entry.main(_env(menu_path=menu_file)) == 0
    assert loads == [menu_file]  # read once, and that Menu is the app's
    change(menu_file)  # after startup, before any call
    with (
        serving(started["app"]) as port,
        _open(port, _sign("wss://quote.example.test/relay")) as socket,
    ):
        _say_a_sedan(socket)
        # The price line first, then the add-on question (6.2 rule 2); the
        # model's answer to each of the caller's replies changes nothing, so
        # the read-back follows.
        price = json.loads(socket.recv(timeout=5))["token"]
        assert price.startswith("Got it. The full detail for your sedan is ")
        assert amount_words(14000) in price  # the sample price loaded at startup
        _answer(socket, price, "Sounds good.")
        question = json.loads(socket.recv(timeout=5))["token"]
        assert question.startswith("We also have a few extras that go with the full detail: ")
        _answer(socket, question, "No, that's all.")
        read_back = json.loads(socket.recv(timeout=5))["token"]
    assert read_back.startswith("Here is your quote.")
    assert amount_words(14000) in read_back  # the sample price loaded at startup
    assert amount_words(99900) not in read_back
