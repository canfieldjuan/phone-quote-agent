"""Contract section 12 item 8, the HTTP part: the voice webhook with a valid,
missing, wrong and tampered signature (I8). Section 7: anything but a valid
signature for the configured address gets 403 and nothing is processed."""

import asyncio
import logging
from pathlib import Path
from urllib.parse import urlencode

import pytest
from starlette.datastructures import MultiDict
from starlette.testclient import TestClient
from twilio.request_validator import RequestValidator

from phone_quote_agent.config import load_config
from phone_quote_agent.menu import load_menu
from phone_quote_agent.relay import UnavailableModel
from phone_quote_agent.twiml import connect_twiml
from phone_quote_agent.web import BODY_CAP_BYTES, create_app

TOKEN = "test-auth-token-not-a-real-secret"
MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"
BUSINESS = load_menu(MENU_PATH).business_name
PUBLIC_URL = "https://quote.example.test"
VOICE_URL = PUBLIC_URL + "/voice"
# Shaped like Twilio's voice webhook. Numbers are fictional 555-01xx numbers.
FORM = {
    "CallSid": "CA00000000000000000000000000000000",
    "AccountSid": "AC00000000000000000000000000000000",
    "From": "+15555550100",
    "To": "+15555550199",
    "CallStatus": "ringing",
    "Direction": "inbound",
}


def _client(public_url=PUBLIC_URL) -> TestClient:
    config = load_config(
        {
            "TWILIO_AUTH_TOKEN": TOKEN,
            "ANTHROPIC_API_KEY": "sk-ant-test-model-key-not-a-real-secret",
            "PHONE_QUOTE_PUBLIC_URL": public_url,
            "PHONE_QUOTE_MENU_PATH": "config/menu.json",
            "PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "4",
        }
    )
    return TestClient(create_app(config, load_menu(MENU_PATH), UnavailableModel()))


def _sign(url, params, token=TOKEN) -> str:
    return RequestValidator(token).compute_signature(url, params)


def _post(client, body, signature=None, path="/voice"):
    headers = {"content-type": "application/x-www-form-urlencoded"}
    if signature is not None:
        headers["x-twilio-signature"] = signature
    content = body if isinstance(body, bytes) else urlencode(body).encode()
    return client.post(path, content=content, headers=headers)


def _refused(response) -> bool:
    return (
        response.status_code == 403
        and response.text == "forbidden"
        and "ConversationRelay" not in response.text
    )


def test_a_valid_signature_gets_the_twiml():
    response = _post(_client(), FORM, _sign(VOICE_URL, FORM))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/xml")
    assert response.text == connect_twiml("wss://quote.example.test/relay", BUSINESS)


def test_an_empty_valid_form_is_accepted():
    """The other side of the body checks: an empty body that Twilio signed passes."""
    assert _post(_client(), {}, _sign(VOICE_URL, {})).status_code == 200


def test_a_signed_form_with_a_blank_value_is_accepted():
    """Twilio signs a field sent with an empty value, so the field is kept."""
    form = {**FORM, "CallerName": ""}
    assert _post(_client(), form, _sign(VOICE_URL, form)).status_code == 200


@pytest.mark.parametrize("signature", [None, ""], ids=["missing", "empty"])
def test_a_missing_signature_is_refused(signature):
    assert _refused(_post(_client(), FORM, signature))


def test_a_signature_made_with_another_token_is_refused():
    assert _refused(_post(_client(), FORM, _sign(VOICE_URL, FORM, token="some-other-token")))


def test_a_signature_that_is_not_base64_is_refused():
    assert _refused(_post(_client(), FORM, "not a signature"))


@pytest.mark.parametrize(
    "tampered",
    [
        {**FORM, "From": "+15555550101"},
        {**FORM, "Extra": "1"},
        {k: v for k, v in FORM.items() if k != "To"},
        {**FORM, "From": ""},
    ],
    ids=["value-changed", "field-added", "field-removed", "value-emptied"],
)
def test_a_body_changed_after_signing_is_refused(tampered):
    assert _refused(_post(_client(), tampered, _sign(VOICE_URL, FORM)))


@pytest.mark.parametrize(
    "signed_url",
    [
        VOICE_URL + "/",
        "http://quote.example.test/voice",
        "https://other.example.test/voice",
        "https://quote.example.test/other",
        "https://quote.example.test/voice?x=1",
        "wss://quote.example.test/voice",
    ],
)
def test_a_signature_for_another_address_is_refused(signed_url):
    assert _refused(_post(_client(), FORM, _sign(signed_url, FORM)))


def test_the_address_checked_comes_from_configuration_not_the_host_header():
    """A request that names another host, signed for that host, is refused; the
    same request signed for the configured address passes."""
    spoofed = TestClient(_client().app, base_url="https://other.example.test")
    assert _refused(_post(spoofed, FORM, _sign("https://other.example.test/voice", FORM)))
    assert _post(spoofed, FORM, _sign(VOICE_URL, FORM)).status_code == 200


def test_repeated_keys_are_checked_as_sent():
    pairs = [*FORM.items(), ("Digits", "1"), ("Digits", "2")]
    body = urlencode(pairs).encode()
    assert _post(_client(), body, _sign(VOICE_URL, MultiDict(pairs))).status_code == 200
    # Signed with only the last value, as a dict would keep it: refused.
    assert _refused(_post(_client(), body, _sign(VOICE_URL, dict(pairs))))


@pytest.mark.parametrize("body", [b"CallSid=\xff", b"CallSid=%FF"], ids=["raw", "escaped"])
def test_a_body_that_is_not_utf8_is_refused(body):
    """Even with the signature of the text a lenient decoder would produce."""
    assert _refused(_post(_client(), body, _sign(VOICE_URL, {"CallSid": "�"})))


def test_get_is_not_answered_with_twiml():
    response = _client().get("/voice", headers={"x-twilio-signature": _sign(VOICE_URL, {})})
    assert response.status_code == 405
    assert "ConversationRelay" not in response.text


def test_behind_a_path_prefix_both_paths_check_the_configured_address():
    client = _client("https://quote.example.test/edge")
    good = _sign("https://quote.example.test/edge/voice", FORM)
    for path in ("/voice", "/edge/voice"):
        response = _post(client, FORM, good, path=path)
        assert response.status_code == 200
        assert response.text == connect_twiml("wss://quote.example.test/edge/relay", BUSINESS)
        assert _refused(_post(client, FORM, _sign(VOICE_URL, FORM), path=path))


@pytest.mark.parametrize(
    "prefix",
    ["/v1/edge~x;y%2F", "/a%20b", "/a%41b", "/a%25b", "/a!b", "/a(b)*c", "/a:b@c", "/plain"],
)
def test_an_escaped_prefix_answers_at_the_path_twilio_requests(prefix):
    """Review R2 at 74264e4: the server matches the decoded request path, so the
    route is registered decoded, and the signature is still checked against the
    encoded address Twilio signs. Both paths, and a wrong signature refused."""
    public_url = "https://quote.example.test" + prefix
    client = _client(public_url)
    good = _sign(public_url + "/voice", FORM)
    for path in (prefix + "/voice", "/voice"):
        response = _post(client, FORM, good, path=path)
        assert response.status_code == 200, (prefix, path)
        assert response.text == connect_twiml(
            "wss://quote.example.test" + prefix + "/relay", BUSINESS
        )
        assert _refused(_post(client, FORM, _sign(VOICE_URL, FORM), path=path))
    # The prefix is matched as text, never as a pattern: other paths are not routes.
    for other in ("/aZZZ/voice", "/other/voice", prefix + "x/voice", prefix + "/voicex"):
        assert _post(client, FORM, good, path=other).status_code == 404, (prefix, other)


def test_a_refusal_is_logged_without_the_request(caplog):
    signature = _sign(VOICE_URL, FORM, token="some-other-token")
    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.web"):
        _post(_client(), FORM, signature)
    assert [r.getMessage() for r in caplog.records if r.name == "phone_quote_agent.web"] == [
        "voice webhook refused: missing or invalid signature"
    ]
    assert signature not in caplog.text
    assert FORM["From"] not in caplog.text


# Section 7 and section 12 item 8: the request body cap. Every request below
# carries a valid signature for its form, so a refusal is the cap's alone.
CHUNK = 16 * 1024


def _form_of_size(size):
    """FORM plus one padding field, url-encoded to exactly `size` bytes."""
    head = len(urlencode(FORM)) + len("&Pad=")
    form = {**FORM, "Pad": "x" * (size - head)}
    assert len(urlencode(form)) == size
    return form


def _too_large(response) -> bool:
    return response.status_code == 413 and response.text == "payload too large"


def _asgi_post(form, *, signature, declared, chunk=CHUNK, path="/voice", gone_after=None):
    """Post the form straight to the app, `chunk` bytes per message.

    Returns the status, the response body, and how many body messages the app
    read. `declared` True sends a content-length header with the body's real
    length, False sends none, and bytes send that header value as it is.
    `gone_after` n: the caller disconnects after n body messages, all marked as
    having more to come.
    """
    body = urlencode(form).encode()
    pieces = [body[i : i + chunk] for i in range(0, len(body), chunk)] or [b""]
    headers = [
        (b"content-type", b"application/x-www-form-urlencoded"),
        (b"x-twilio-signature", signature.encode()),
    ]
    if declared is True:
        headers.append((b"content-length", str(len(body)).encode()))
    elif declared:
        headers.append((b"content-length", declared))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": ("203.0.113.5", 50000),
        "server": ("quote.example.test", 443),
    }
    read = 0
    sent = []

    async def receive():
        nonlocal read
        if gone_after is not None:
            if read < gone_after:
                read += 1
                return {"type": "http.request", "body": pieces[read - 1], "more_body": True}
            return {"type": "http.disconnect"}
        if read < len(pieces):
            read += 1
            return {
                "type": "http.request",
                "body": pieces[read - 1],
                "more_body": read < len(pieces),
            }
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    asyncio.run(_client().app(scope, receive, send))
    if not sent:
        return None, "", read, len(pieces)
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    text = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return status, text.decode(), read, len(pieces)


def test_the_cap_is_64_kib():
    assert BODY_CAP_BYTES == 65536


def test_a_declared_body_at_the_cap_gets_the_twiml():
    form = _form_of_size(BODY_CAP_BYTES)
    response = _post(_client(), form, _sign(VOICE_URL, form))
    assert response.status_code == 200
    assert response.text == connect_twiml("wss://quote.example.test/relay", BUSINESS)


def test_a_declared_body_one_byte_over_the_cap_is_refused():
    form = _form_of_size(BODY_CAP_BYTES + 1)
    assert _too_large(_post(_client(), form, _sign(VOICE_URL, form)))


def test_a_declared_length_over_the_cap_is_refused_without_reading_the_body():
    form = _form_of_size(BODY_CAP_BYTES + 1)
    status, text, read, _ = _asgi_post(form, signature=_sign(VOICE_URL, form), declared=True)
    assert (status, text, read) == (413, "payload too large", 0)


def test_an_undeclared_body_at_the_cap_gets_the_twiml():
    form = _form_of_size(BODY_CAP_BYTES)
    status, text, read, pieces = _asgi_post(form, signature=_sign(VOICE_URL, form), declared=False)
    assert (status, text) == (200, connect_twiml("wss://quote.example.test/relay", BUSINESS))
    assert read == pieces == 4


def test_an_undeclared_body_one_byte_over_the_cap_is_refused():
    form = _form_of_size(BODY_CAP_BYTES + 1)
    status, text, read, pieces = _asgi_post(form, signature=_sign(VOICE_URL, form), declared=False)
    assert (status, text) == (413, "payload too large")
    assert read == pieces == 5


def test_a_much_larger_undeclared_body_is_refused_without_reading_it_in_full():
    form = _form_of_size(100 * CHUNK)
    status, text, read, pieces = _asgi_post(form, signature=_sign(VOICE_URL, form), declared=False)
    assert (status, text) == (413, "payload too large")
    # Four chunks make exactly the cap; the fifth crosses it and is the last read.
    assert (read, pieces) == (5, 100)


# The HTTP server refuses these lengths before the app; if one got through,
# the count decides, not the header. "\xb2" is a digit that is not ASCII.
@pytest.mark.parametrize("length", [b"+70000", b"70000x", b"\xb2"])
def test_a_length_that_is_not_plain_ascii_digits_is_left_to_the_count(length):
    small = dict(FORM)
    status, text, _, _ = _asgi_post(small, signature=_sign(VOICE_URL, small), declared=length)
    assert (status, text) == (200, connect_twiml("wss://quote.example.test/relay", BUSINESS))
    large = _form_of_size(BODY_CAP_BYTES + 1)
    status, text, read, pieces = _asgi_post(
        large, signature=_sign(VOICE_URL, large), declared=length
    )
    assert (status, text) == (413, "payload too large")
    assert read == pieces == 5


def test_a_caller_gone_before_the_body_ends_is_not_answered():
    form = _form_of_size(BODY_CAP_BYTES)
    signature = _sign(VOICE_URL, form)
    assert _asgi_post(form, signature=signature, declared=False, gone_after=2)[:3] == (None, "", 2)


def test_the_cap_is_checked_before_the_signature():
    form = _form_of_size(BODY_CAP_BYTES + 1)
    assert _too_large(_post(_client(), form, _sign(VOICE_URL, form, token="some-other-token")))
    assert _too_large(_post(_client(), form))


def test_the_cap_holds_on_every_http_path_not_only_the_voice_route():
    form = _form_of_size(BODY_CAP_BYTES + 1)
    status, text, read, _ = _asgi_post(
        form, signature=_sign(VOICE_URL, form), declared=True, path="/not-a-route"
    )
    assert (status, text, read) == (413, "payload too large", 0)


def test_a_refusal_for_size_is_logged_without_the_request(caplog):
    form = _form_of_size(BODY_CAP_BYTES + 1)
    signature = _sign(VOICE_URL, form)
    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.web"):
        _post(_client(), form, signature)
    assert [r.getMessage() for r in caplog.records if r.name == "phone_quote_agent.web"] == [
        "request refused: body over the 64 KiB cap"
    ]
    assert signature not in caplog.text
    assert FORM["From"] not in caplog.text
