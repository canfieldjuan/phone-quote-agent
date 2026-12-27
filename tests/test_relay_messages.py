"""Contract section 12 item 14, the parsing and encoding part (6.2c): each row of
the table reaches the call session as it says; a missing or wrongly typed
required field, a frame that is not JSON and an unknown type are ignored; the
first message must be a valid `setup` and a second one is malformed; speech is
one `text` message with `last` true; a hand-off is one `end` whose `handoffData`
parses to the reason. The socket, the registry and the close are slice 6c."""

import dataclasses
import json
from pathlib import Path

import pytest

from phone_quote_agent.call_loop import CallLoop
from phone_quote_agent.opening import opening_line
from phone_quote_agent.relay_messages import (
    KNOWN_TYPES,
    Dtmf,
    Interrupt,
    KnownUnused,
    Malformed,
    MalformedReason,
    Message,
    Refused,
    Setup,
    SocketReader,
    TwilioError,
    outbound,
    parse,
    session_event,
)
from phone_quote_agent.session import (
    CallSession,
    EndCall,
    Lines,
    RequestModel,
    Say,
    SpeechKind,
    Timing,
)

TRACES = sorted((Path(__file__).parents[1] / "docs" / "traces").glob("run*.jsonl"))
SETUP = {"type": "setup", "callSid": "CA00000000000000000000000000000000", "from": "+15555550100"}
R = MalformedReason


def _not_setup(kind):
    return Malformed(R.FIRST_NOT_SETUP, kind)


def _frame(message) -> str:
    return message if isinstance(message, str) else json.dumps(message)


def _reader() -> SocketReader:
    reader = SocketReader()
    assert reader.read(_frame(SETUP)) == Setup(SETUP["callSid"])
    return reader


class Spy:
    """Stands in for the call session and records which handler an event calls."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __getattr__(self, name):
        if not name.startswith("on_"):
            raise AttributeError(name)

        def handler(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return []

        return handler


def _reaches(message) -> list[tuple]:
    """What the call session gets for one frame read after a valid setup."""
    parsed = _reader().read(_frame(message))
    spy = Spy()
    if isinstance(parsed, Message):
        session_event(parsed)(spy)
    return spy.calls


# The table of 6.2c, row by row, in the shapes of the committed traces.
@pytest.mark.parametrize(
    ("message", "calls"),
    [
        (
            {"type": "prompt", "voicePrompt": "A sedan.", "lang": "en-US", "last": True},
            [("on_prompt", ("A sedan.",), {"last": True})],
        ),
        (
            {"type": "prompt", "voicePrompt": "A se", "lang": "en-US", "last": False},
            [("on_prompt", ("A se",), {"last": False})],
        ),
        (
            {"type": "interrupt", "utteranceUntilInterrupt": "Here", "durationUntilInterruptMs": 9},
            [("on_interrupt", (), {})],
        ),
        ({"type": "dtmf", "digit": "1"}, [("on_dtmf", (), {})]),
        (
            {"type": "info", "name": "clientSpeaking", "value": "on"},
            [("on_client_speaking_on", (), {})],
        ),
        (
            {"type": "info", "name": "agentSpeaking", "value": "off"},
            [("on_agent_speaking_off", (), {})],
        ),
        (
            {"type": "info", "name": "tokensPlayed", "value": "Here is your quote."},
            [("on_tokens_played", ("Here is your quote.",), {})],
        ),
        ({"type": "info", "name": "clientSpeaking", "value": "off"}, []),
        ({"type": "info", "name": "agentSpeaking", "value": "on"}, []),
        ({"type": "info", "name": "configUpdated", "value": {"language": "en-US"}}, []),
        ({"type": "error", "description": "Something failed"}, []),
    ],
)
def test_each_row_of_the_table_reaches_the_session_as_it_says(message, calls):
    assert _reaches(message) == calls


@pytest.mark.parametrize(
    ("message", "parsed"),
    [
        ({"type": "info", "name": "clientSpeaking", "value": "off"}, KnownUnused()),
        ({"type": "info", "name": "agentSpeaking", "value": "on"}, KnownUnused()),
        ({"type": "info", "name": "configUpdated", "value": {}}, KnownUnused()),
        ({"type": "info", "name": "configUpdated"}, KnownUnused()),
        ({"type": "error", "description": "Something failed"}, TwilioError("Something failed")),
        ({"type": "error"}, TwilioError(None)),
        ({"type": "error", "description": 5}, TwilioError(None)),
        ({"type": "interrupt"}, Interrupt()),
    ],
)
def test_known_messages_that_reach_no_session(message, parsed):
    assert _reader().read(_frame(message)) == parsed


def test_every_inbound_frame_of_the_committed_traces_is_a_known_message():
    seen: dict[str, int] = {}
    for trace in TRACES:
        for line in trace.read_text().splitlines():
            record = json.loads(line)
            if record["kind"] != "ws_in":
                continue
            parsed = parse(json.dumps(record["message"]))
            assert not isinstance(parsed, Malformed), (trace.name, record["seq"], parsed)
            seen[type(parsed).__name__] = seen.get(type(parsed).__name__, 0) + 1
    assert len(TRACES) == 3
    assert set(seen) == {
        "Setup",
        "Prompt",
        "Interrupt",
        "Dtmf",
        "ClientSpeakingOn",
        "AgentSpeakingOff",
        "TokensPlayed",
        "KnownUnused",
    }


# For each required field: missing, and of another type.
@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ({"type": "prompt", "last": True}, R.MISSING_FIELD),
        ({"type": "prompt", "voicePrompt": None, "last": True}, R.WRONG_FIELD_TYPE),
        ({"type": "prompt", "voicePrompt": 5, "last": True}, R.WRONG_FIELD_TYPE),
        ({"type": "prompt", "voicePrompt": "Yes."}, R.MISSING_FIELD),
        ({"type": "prompt", "voicePrompt": "Yes.", "last": "true"}, R.WRONG_FIELD_TYPE),
        ({"type": "prompt", "voicePrompt": "Yes.", "last": 1}, R.WRONG_FIELD_TYPE),
        ({"type": "prompt", "voicePrompt": "Yes.", "last": None}, R.WRONG_FIELD_TYPE),
        ({"type": "dtmf"}, R.MISSING_FIELD),
        ({"type": "dtmf", "digit": 1}, R.WRONG_FIELD_TYPE),
        ({"type": "info", "value": "on"}, R.MISSING_FIELD),
        ({"type": "info", "name": 5, "value": "on"}, R.WRONG_FIELD_TYPE),
        ({"type": "info", "name": "tokensPlayed"}, R.MISSING_FIELD),
        ({"type": "info", "name": "tokensPlayed", "value": 12}, R.WRONG_FIELD_TYPE),
        ({"type": "info", "name": "tokensPlayed", "value": None}, R.WRONG_FIELD_TYPE),
        ({"type": "info", "name": "clientSpeaking"}, R.MISSING_FIELD),
        ({"type": "info", "name": "clientSpeaking", "value": True}, R.WRONG_FIELD_TYPE),
        ({"type": "info", "name": "clientSpeaking", "value": "maybe"}, R.NOT_ON_OFF),
        ({"type": "info", "name": "agentSpeaking"}, R.MISSING_FIELD),
        ({"type": "info", "name": "agentSpeaking", "value": 0}, R.WRONG_FIELD_TYPE),
        ({"type": "info", "name": "agentSpeaking", "value": "OFF"}, R.NOT_ON_OFF),
        ({"type": "info", "name": "agentSpeaking", "value": ""}, R.NOT_ON_OFF),
        ({"type": "info", "name": "listening", "value": "on"}, R.UNKNOWN_INFO_NAME),
    ],
)
def test_a_required_field_missing_or_of_another_type_is_malformed(message, reason):
    parsed = _reader().read(_frame(message))
    assert parsed == Malformed(reason, message["type"])
    assert _reaches(message) == []


@pytest.mark.parametrize(
    "frame",
    ["not json", "", "{", "[1]", '"text"', "null", "1", "true", "[" * 100_000],
    ids=["text", "empty", "truncated", "array", "string", "null", "number", "bool", "deep"],
)
def test_a_frame_that_is_not_a_json_object_is_malformed(frame):
    assert _reader().read(frame) == Malformed(R.NOT_JSON_OBJECT, None)


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ({"voicePrompt": "Yes.", "last": True}, R.MISSING_TYPE),
        ({"type": "media", "payload": "x"}, R.UNKNOWN_TYPE),
        ({"type": "Prompt", "voicePrompt": "Yes.", "last": True}, R.UNKNOWN_TYPE),
        ({"type": 5}, R.UNKNOWN_TYPE),
        ({"type": None}, R.UNKNOWN_TYPE),
        ({"type": ["prompt"]}, R.UNKNOWN_TYPE),
        ({"type": {"name": "prompt"}}, R.UNKNOWN_TYPE),
    ],
)
def test_a_missing_or_unknown_type_is_malformed_and_logged_without_its_value(message, reason):
    parsed = _reader().read(_frame(message))
    assert parsed == Malformed(reason, None)
    assert parsed.log_line() == f"malformed message: {reason}"


def test_a_malformed_message_carries_only_its_reason_and_known_type():
    """Nothing of the content can reach a log line: the type holds no field for it."""
    assert [f.name for f in dataclasses.fields(Malformed)] == ["reason", "known_type"]
    parsed = _reader().read(_frame({"type": "prompt", "voicePrompt": "My card is 4111", "last": 1}))
    assert parsed.log_line() == "malformed prompt message: required field of another type"
    assert {"setup", "prompt", "interrupt", "dtmf", "info", "error"} == KNOWN_TYPES


# The first message.
def test_a_valid_setup_first_starts_the_call():
    assert SocketReader().read(_frame({**SETUP, "customParameters": {}})) == Setup(SETUP["callSid"])


@pytest.mark.parametrize(
    ("first", "refusal"),
    [
        ({"type": "setup"}, Malformed(R.NO_CALL_SID, "setup")),
        ({"type": "setup", "callSid": ""}, Malformed(R.NO_CALL_SID, "setup")),
        ({"type": "setup", "callSid": None}, Malformed(R.NO_CALL_SID, "setup")),
        ({"type": "setup", "callSid": 5}, Malformed(R.NO_CALL_SID, "setup")),
        ({"type": "setup", "callSid": ["CA1"]}, Malformed(R.NO_CALL_SID, "setup")),
        ({"type": "prompt", "voicePrompt": "Hi", "last": True}, _not_setup("prompt")),
        ({"type": "interrupt"}, Malformed(R.FIRST_NOT_SETUP, "interrupt")),
        ({"type": "dtmf", "digit": "1"}, Malformed(R.FIRST_NOT_SETUP, "dtmf")),
        ({"type": "error", "description": "x"}, Malformed(R.FIRST_NOT_SETUP, "error")),
        ({"type": "info", "name": "configUpdated"}, Malformed(R.FIRST_NOT_SETUP, "info")),
        ({"type": "info", "name": "agentSpeaking", "value": "off"}, _not_setup("info")),
        ({"type": "media"}, Malformed(R.UNKNOWN_TYPE, None)),
        ("not json", Malformed(R.NOT_JSON_OBJECT, None)),
    ],
)
def test_a_first_message_that_is_not_a_valid_setup_is_refused(first, refusal):
    assert SocketReader().read(_frame(first)) == Refused(refusal)


@pytest.mark.parametrize(
    "second",
    [SETUP, {**SETUP, "callSid": "CA11111111111111111111111111111111"}, {"type": "setup"}],
    ids=["same-call", "other-call", "no-call-sid"],
)
def test_a_second_setup_is_malformed(second):
    reader = _reader()
    assert reader.read(_frame(second)) == Malformed(R.SETUP_NOT_FIRST, "setup")
    # The socket goes on: the next message is read normally.
    assert reader.read(_frame({"type": "dtmf", "digit": "2"})) == Dtmf("2")


# Messages to Twilio.
@pytest.mark.parametrize(
    "text",
    ["Here is your quote. Does that sound right?", 'He said "yes".', "Café\nnext line", ""],
)
def test_speech_is_one_text_message_with_the_whole_text_and_last_true(text):
    frame = outbound(Say(stretch_id=3, kind=SpeechKind.MODEL_REPLY, text=text))
    assert json.loads(frame) == {"type": "text", "token": text, "last": True}


@pytest.mark.parametrize("reason", ["agent_unavailable", "read_back_failed", "caller_asked"])
def test_a_hand_off_is_one_end_whose_handoff_data_parses_to_the_reason(reason):
    message = json.loads(outbound(EndCall(reason)))
    assert set(message) == {"type", "handoffData"}
    assert message["type"] == "end"
    assert type(message["handoffData"]) is str
    assert json.loads(message["handoffData"]) == {"reason": reason}


# End to end with a real session, no socket: frames in Twilio's order reach it.
def test_frames_read_in_order_drive_a_real_call_session(menu):
    lines = Lines(
        off_menu="Off menu.",
        off_menu_changed="I can't quote that. A person can help.",
        read_back_failed="Trouble.",
        cannot_help="Sorry, I cannot help further on this call.",
        no_one_available="No one is available right now.",
        confirm_question="Is that quote right?",
        one_moment="One moment.",
        ask_vehicle="Which vehicle?",
        neutral="Neutral.",
    )
    session = CallSession("CA-test", menu, lines, Timing(reply_deadline_seconds=4.0))
    effects: list = []

    class Clock:
        def call_later(self, seconds, callback):
            pass

    loop = CallLoop(session, Clock(), effects.append)
    loop.start()
    reader = SocketReader()
    assert isinstance(reader.read(_frame(SETUP)), Setup)

    frames = [
        {"type": "info", "name": "tokensPlayed", "value": opening_line(menu.business_name)},
        {"type": "info", "name": "agentSpeaking", "value": "off"},
        {"type": "info", "name": "clientSpeaking", "value": "on"},
        {"type": "prompt", "voicePrompt": "A sedan", "lang": "en-US", "last": False},
        {"type": "info", "name": "clientSpeaking", "value": "off"},
        {"type": "prompt", "voicePrompt": "A sedan.", "lang": "en-US", "last": True},
    ]
    for frame in frames:
        parsed = reader.read(_frame(frame))
        if not isinstance(parsed, KnownUnused):
            loop.post(session_event(parsed))
    assert [e for e in effects if isinstance(e, RequestModel)] == [
        RequestModel(turn=1, attempt=1, caller_text="A sedan.")
    ]
