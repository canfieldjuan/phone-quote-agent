import json

import pytest

from cr_trace.redact import RedactionLeak, main, redact_lines

HOST = "trace-host.example"
TOKEN = "run-token-abcdefghijklmnopqrstuvwxyz"
FROM, TO = "+15005550006", "+15005550001"
CALL_SID, SESSION_ID, ACCOUNT_SID = "CA" + "1" * 32, "VX" + "2" * 32, "AC" + "3" * 32
SIGNATURE = "c2lnbmF0dXJlLXZhbHVlLWhlcmU="
CLIENT_IP = "203.0.113.77"
SENSITIVE = [HOST, TOKEN, FROM, FROM[1:], TO, CALL_SID, SESSION_ID, ACCOUNT_SID, SIGNATURE]
SENSITIVE.append(CLIENT_IP)


def raw_trace() -> list[dict]:
    setup = {
        "type": "setup",
        "sessionId": SESSION_ID,
        "callSid": CALL_SID,
        "accountSid": ACCOUNT_SID,
        "from": FROM,
        "to": TO,
        "direction": "inbound",
        "customParameters": {"note": "private-note-value"},
        "someNewField": "unknown-shape-value",
    }
    headers = [
        ["host", HOST],
        ["x-twilio-signature", SIGNATURE],
        ["x-forwarded-for", f"{CLIENT_IP}, 10.0.0.1"],
        ["content-type", "application/x-www-form-urlencoded"],
        ["user-agent", "TwilioProxy/1.1"],
    ]
    return [
        {
            "seq": 0,
            "t_ms": 0.0,
            "wall": "2026-12-10T00:00:00+00:00",
            "kind": "run_start",
            "public_url": f"https://{HOST}/cr-trace",
            "run_token": TOKEN,
            "twiml": f'<ConversationRelay url="wss://{HOST}/cr-trace/ws/{TOKEN}"/>',
            "twiml_attributes": {"partialPrompts": "true"},
        },
        {
            "seq": 1,
            "t_ms": 10.5,
            "wall": "w",
            "kind": "http_request",
            "route": "/cr-trace/voice",
            "headers": headers,
            "form": {"CallSid": CALL_SID, "From": FROM, "To": TO, "CallStatus": "ringing"},
            "signature_valid": True,
        },
        {
            "seq": 2,
            "t_ms": 20.0,
            "wall": "w",
            "kind": "ws_handshake",
            "headers": headers,
            "query": "",
            "signature_forms": {"wss": False, "wss_trailing_slash": True},
        },
        {"seq": 3, "t_ms": 30.0, "wall": "w", "kind": "ws_in", "text": json.dumps(setup)},
        {
            "seq": 4,
            "t_ms": 40.0,
            "wall": "w",
            "kind": "ws_in",
            "text": json.dumps({"type": "prompt", "voicePrompt": "full detail", "last": True}),
        },
        {
            "seq": 5,
            "t_ms": 41.0,
            "wall": "w",
            "kind": "ws_out",
            "text": json.dumps({"type": "text", "token": "Here is your quote. ", "last": False}),
        },
        {
            "seq": 6,
            "t_ms": 50.0,
            "wall": "w",
            "kind": "ws_in",
            "text": json.dumps(
                {
                    "type": "interrupt",
                    "utteranceUntilInterrupt": "Here is",
                    "durationUntilInterruptMs": 460,
                }
            ),
        },
        {"seq": 7, "t_ms": 55.0, "wall": "w", "kind": "ws_in", "text": "not json " + CALL_SID},
        {"seq": 8, "t_ms": 60.0, "wall": "w", "kind": "ws_close", "code": 1000},
    ]


def redact(records: list[dict]) -> list[dict]:
    return [json.loads(line) for line in redact_lines([json.dumps(r) for r in records])]


def test_nothing_sensitive_survives():
    text = "\n".join(redact_lines([json.dumps(r) for r in raw_trace()]))
    for value in SENSITIVE + ["private-note-value", "unknown-shape-value", "TwilioProxy"]:
        assert value not in text, value
    assert "2026-12-10" not in text  # wall-clock time is dropped; relative time stays


def test_what_the_trace_is_for_survives():
    out = redact(raw_trace())
    assert [r["kind"] for r in out] == [r["kind"] for r in raw_trace()]
    assert [r["t_ms"] for r in out] == [r["t_ms"] for r in raw_trace()]
    assert out[0]["twiml_attributes"] == {"partialPrompts": "true"}
    assert out[1]["route"] == "/voice"
    assert out[1]["signature_valid"] is True
    assert out[1]["form"]["CallStatus"] == "ringing"
    assert out[2]["signature_forms"] == {"wss": False, "wss_trailing_slash": True}
    assert out[4]["message"] == {"type": "prompt", "voicePrompt": "full detail", "last": True}
    assert out[5]["message"]["token"] == "Here is your quote. "
    assert out[6]["message"] == {
        "type": "interrupt",
        "utteranceUntilInterrupt": "Here is",
        "durationUntilInterruptMs": 460,
    }
    assert out[8]["code"] == 1000


def test_shapes_stay_visible_without_their_contents():
    out = redact(raw_trace())
    setup = out[3]["message"]
    assert set(setup) == {
        "type",
        "sessionId",
        "callSid",
        "accountSid",
        "from",
        "to",
        "direction",
        "customParameters",
        "someNewField",
    }
    assert setup["type"] == "setup"
    assert setup["direction"] == "inbound"
    assert setup["from"] == f"<redacted:{len(FROM)}>"
    assert setup["someNewField"] == "<redacted:19>"
    assert setup["customParameters"] == {"note": "<redacted:18>"}
    header_names = [name for name, _ in out[1]["headers"]]
    assert header_names == [
        "host",
        "x-twilio-signature",
        "x-forwarded-for",
        "content-type",
        "user-agent",
    ]
    assert dict(out[1]["headers"])["content-type"] == "application/x-www-form-urlencoded"
    assert out[7]["message"].startswith("<redacted:")


@pytest.mark.parametrize(
    "leak_into",
    ["voicePrompt", "token", "utteranceUntilInterrupt", "handoffData", "description"],
)
@pytest.mark.parametrize("value", [FROM, FROM[1:], CALL_SID, HOST, TOKEN, CLIENT_IP])
def test_a_sensitive_value_in_a_kept_field_stops_the_output(leak_into, value):
    records = raw_trace()
    records.append(
        {
            "seq": 9,
            "t_ms": 70.0,
            "wall": "w",
            "kind": "ws_in",
            "text": json.dumps({"type": "prompt", leak_into: f"my number is {value} ok"}),
        }
    )
    with pytest.raises(RedactionLeak) as caught:
        redact_lines([json.dumps(r) for r in records])
    assert value not in str(caught.value)


def test_leak_in_a_kept_form_field_stops_the_output():
    records = raw_trace()
    records[1]["form"]["ErrorMessage"] = f"could not reach wss://{HOST}/x"
    with pytest.raises(RedactionLeak):
        redact_lines([json.dumps(r) for r in records])


def test_short_values_do_not_cause_false_leaks():
    records = raw_trace()
    records[1]["form"]["CallerCountry"] = "US"
    records[4]["text"] = json.dumps({"type": "prompt", "voicePrompt": "a US truck", "last": True})
    assert redact(records)[4]["message"]["voicePrompt"] == "a US truck"


def test_main_writes_only_on_success(tmp_path):
    raw, out = tmp_path / "raw.jsonl", tmp_path / "out.jsonl"
    raw.write_text("\n".join(json.dumps(r) for r in raw_trace()) + "\n")
    assert main(["redact", str(raw), str(out)]) == 0
    assert len(out.read_text().splitlines()) == len(raw_trace())

    leaky = raw_trace()
    leaky[4]["text"] = json.dumps({"type": "prompt", "voicePrompt": FROM})
    raw.write_text("\n".join(json.dumps(r) for r in leaky) + "\n")
    out.unlink()
    assert main(["redact", str(raw), str(out)]) == 1
    assert not out.exists()
    assert main(["redact"]) == 2


def test_public_host_is_checked_even_when_no_header_carries_it():
    """Behind a tunnel the Host header can be the local address, so the public
    host is known only from the run's own configuration."""
    records = raw_trace()
    for record in records:
        if "headers" in record:
            record["headers"] = [[n, v] for n, v in record["headers"] if n != "host"]
    records[4]["text"] = json.dumps({"type": "prompt", "voicePrompt": f"call {HOST} back"})
    with pytest.raises(RedactionLeak):
        redact_lines([json.dumps(r) for r in records])


@pytest.mark.parametrize(
    "name",
    ['Jane "JJ" Doe', "back\\slash name", "tab\tin name", "line\nbreak name", "ünïcode näme"],
)
def test_sensitive_values_that_json_would_escape_are_still_caught(name):
    """The check runs on decoded strings: a value with quotes, backslashes or
    control characters looks different once serialized."""
    records = raw_trace()
    setup = json.loads(records[3]["text"])
    setup["callerName"] = name
    records[3]["text"] = json.dumps(setup)
    assert name not in "\n".join(redact_lines([json.dumps(r) for r in records]))

    records[4]["text"] = json.dumps({"type": "prompt", "voicePrompt": f"this is {name} calling"})
    with pytest.raises(RedactionLeak):
        redact_lines([json.dumps(r) for r in records])


def test_a_sensitive_value_used_as_a_key_is_caught():
    records = raw_trace()
    records[4]["text"] = json.dumps({"type": "prompt", "voicePrompt": "hi", CALL_SID: True})
    with pytest.raises(RedactionLeak):
        redact_lines([json.dumps(r) for r in records])


# --- requests nobody signed -------------------------------------------------------


def unsigned_request() -> dict:
    return {
        "seq": 9,
        "t_ms": 70.0,
        "wall": "w",
        "kind": "http_request",
        "route": "/cr-trace/voice",
        "headers": [["X-Scanner-Says-Hello", "1"], ["host", HOST], ["user-agent", "scanner"]],
        "form": {"scanner-injected-text": "1", "CallStatus": "injected-status-value"},
        "signature_valid": False,
    }


@pytest.mark.parametrize("flag", [False, None, "true", 1, "absent"])
def test_unsigned_request_publishes_only_counts(flag):
    record = unsigned_request()
    if flag == "absent":
        del record["signature_valid"]
    else:
        record["signature_valid"] = flag
    out = redact([*raw_trace(), record])[-1]
    assert out == {
        "seq": 9,
        "t_ms": 70.0,
        "kind": "http_request",
        "route": "/voice",
        "signature_valid": False,
        "header_count": 3,
        "form_field_count": 2,
    }
    text = "\n".join(redact_lines([json.dumps(r) for r in [*raw_trace(), record]]))
    for planted in ("Scanner", "scanner", "injected"):
        assert planted not in text, planted


def test_signed_request_still_publishes_its_shape():
    record = {**unsigned_request(), "signature_valid": True}
    out = redact([*raw_trace(), record])[-1]
    assert [name for name, _ in out["headers"]] == ["X-Scanner-Says-Hello", "host", "user-agent"]
    assert out["form"] == {
        "scanner-injected-text": "<redacted:1>",
        "CallStatus": "injected-status-value",
    }
    assert "header_count" not in out


def test_oversize_and_dropped_records_publish_nothing_the_sender_chose():
    records = [
        *raw_trace(),
        {
            "seq": 9,
            "t_ms": 1.0,
            "wall": "w",
            "kind": "http_oversize",
            "route": "/voice",
            "declared_length": "hello from a scanner",
        },
        {
            "seq": 10,
            "t_ms": 2.0,
            "wall": "w",
            "kind": "http_request",
            "route": "/x/scanner-path",
            "headers": [],
            "form": {},
            "signature_valid": False,
        },
        {"seq": 11, "t_ms": 3.0, "wall": "w", "kind": "unverified_dropped", "count": 7},
        {"seq": 12, "t_ms": 4.0, "wall": "w", "kind": "unverified_dropped", "count": "seven"},
        {"seq": 13, "t_ms": 5.0, "wall": "w", "kind": "some_future_kind", "note": "free text"},
    ]
    out = redact(records)[-5:]
    assert out[0] == {"seq": 9, "t_ms": 1.0, "kind": "http_oversize", "route": "/voice"}
    assert out[1]["route"] == "<other>"
    assert out[2]["count"] == 7
    assert out[3]["count"] is None
    assert out[4] == {"seq": 13, "t_ms": 5.0, "kind": "some_future_kind"}
    assert redact(raw_trace())[1]["route"] == "/voice"
    connect = {**unsigned_request(), "route": "/cr-trace/connect-action"}
    assert redact([*raw_trace(), connect])[-1]["route"] == "/connect-action"


@pytest.mark.parametrize("kind", ["http_request", "http_oversize"])
def test_a_stranger_cannot_stop_the_redaction(kind):
    """Words sent without a signature are not published, so they are not searched
    for either: otherwise one request naming a word the session uses would block
    every redaction of the trace."""
    stranger = {
        "seq": 9,
        "t_ms": 70.0,
        "wall": "w",
        "kind": kind,
        "route": "/voice",
        "headers": [["host", "run_start"], ["x-forwarded-for", "prompt, interrupt"]],
        "form": {"Foo": "run_start", "Bar": "full detail", "from": "http_request"},
        "signature_valid": False,
    }
    out = redact([*raw_trace(), stranger])
    assert out[4]["message"]["voicePrompt"] == "full detail"
    assert len(out) == len(raw_trace()) + 1


def test_a_signed_request_still_feeds_the_leak_check():
    signed = {
        "seq": 9,
        "t_ms": 70.0,
        "wall": "w",
        "kind": "http_request",
        "route": "/connect-action",
        "headers": [["x-forwarded-for", "198.51.100.23"]],
        "form": {"ForwardedFrom": "+15005550123"},
        "signature_valid": True,
    }
    for said in ("+15005550123", "15005550123", "198.51.100.23"):
        records = [*raw_trace(), signed]
        records[4] = {**records[4], "text": json.dumps({"type": "prompt", "voicePrompt": said})}
        with pytest.raises(RedactionLeak):
            redact_lines([json.dumps(r) for r in records])
