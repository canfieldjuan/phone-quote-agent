"""Contract section 11, "The speech debug setting", and section 12 item 30.

One call is driven through the relay with the real model adapter over a mock
transport, so what the log holds of a model answer is what the adapter kept of
the response, thinking left out. Every word that must or must not be logged
is a marker no other text holds. The last two tests run the process entry
point in a child, with only the logging the entry point sets up."""

import asyncio
import contextlib
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_entrypoint import GOOD
from test_model_adapter import Transport, adapter, ok, text, thinking, tool, until
from test_relay import (
    AGENT_OFF,
    CALL,
    OPENING,
    TIMING,
    FakeSocket,
    ScriptedModel,
    connect,
    played,
    prompt,
    run,
    settle,
)

import phone_quote_agent
from phone_quote_agent import __main__ as entry
from phone_quote_agent import call_log, web
from phone_quote_agent.config import load_config
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.relay import ModelAnswer, Relay

SAID = [
    "CALLER-MARK-1 are you open tomorrow?",
    "CALLER-MARK-2 an SUV, the full detail.",
    "CALLER-MARK-3 add pet hair.",
]
PONDERED = "THINK-MARK-1 they want the hours."
NOTED = "THINK-MARK-2 answer briefly."
SPOKEN_REPLY = "Happy to help REPLY-MARK-1."
UNSPOKEN_REPLY = "REPLY-MARK-2 I have set that."
ASK_VEHICLE = "What kind of vehicle do you have?"
ASK_ADD_ONS = (
    "Got it, the full detail for your SUV. We also offer pet hair removal, engine bay "
    "cleaning, headlight restoration, clay bar and wax, and odor treatment. Would you like "
    "to add any of those?"
)
READ_BACK = (
    "Here is your quote. Full detail for your SUV, one hundred seventy dollars. Pet hair "
    "removal, forty dollars. Your total is two hundred ten dollars. Does that sound right?"
)
HEARD = [FIXED_LINES.one_moment, SPOKEN_REPLY, ASK_VEHICLE, ASK_ADD_ONS, READ_BACK]
MARKERS = ["CALLER-MARK", "THINK-MARK", "REPLY-MARK"]


def the_call(menu, *, debug_speech):
    """Three turns. Turn 1: the primary only thinks, a failed attempt, and the
    fallback answers with thinking beside a reply that is spoken. Turn 2: a
    reply beside two accepted changes, which is not spoken. Turn 3: a tool
    call and no reply text. Returns what was sent to the socket, the model
    requests and the call's final state."""
    transport = Transport(
        ok([thinking(PONDERED)], "end_turn"),
        ok([thinking(NOTED), text(SPOKEN_REPLY)], "end_turn"),
        ok(
            [
                thinking(NOTED),
                text(UNSPOKEN_REPLY),
                tool("set_vehicle_class", id="suv"),
                tool("set_package", id="full"),
            ]
        ),
        ok([tool("add_add_on", id="pet_hair")]),
    )
    model = adapter(menu, transport)
    lines_after_turn = [3, 4, 5]

    async def script():
        relay = Relay(menu, TIMING, model, debug_speech=debug_speech)
        socket = FakeSocket()
        task = await connect(relay, socket)
        socket.push(played(OPENING), AGENT_OFF)
        for words, lines in zip(SAID, lines_after_turn, strict=True):
            before = len(socket.texts())
            socket.push(prompt(words))
            await until(lambda lines=lines: len(socket.texts()) >= lines)
            await settle()
            for line in socket.texts()[before:]:
                socket.push(played(line), AGENT_OFF)
            await settle()
        session = relay._calls[CALL]._session
        final = (session.state, session.selection, session.version, session.turn)
        view = list(session.view)
        socket.hang_up()
        await task
        return socket.sent, (final, view)

    sent, final = run(script())
    assert [m["token"] for m in sent] == HEARD
    return sent, transport.bodies(), final


def messages(caplog):
    return [r.getMessage() for r in caplog.records]


# --- (a) off -----------------------------------------------------------------------


@pytest.mark.parametrize("value", [None, "", "0"], ids=["unset", "empty", "zero"])
def test_off_no_record_holds_a_word_of_the_call(menu, caplog, value):
    env = dict(GOOD) if value is None else {**GOOD, "PHONE_QUOTE_DEBUG_SPEECH": value}
    config = load_config(env)
    assert config.debug_speech is False
    with caplog.at_level(logging.DEBUG):
        the_call(menu, debug_speech=config.debug_speech)
    held = "\n".join(messages(caplog))
    assert "UnusableAnswerError" in held  # the control: the call's records are captured
    for marker in MARKERS:
        assert marker not in held
    for line in [*HEARD, OPENING]:
        assert line not in held
    for record in caplog.records:
        assert all(marker not in repr(record.__dict__) for marker in MARKERS)


# --- (b) on ------------------------------------------------------------------------


def test_on_the_log_holds_each_utterance_each_line_sent_and_each_answer(menu, caplog):
    config = load_config({**GOOD, "PHONE_QUOTE_DEBUG_SPEECH": "1"})
    assert config.debug_speech is True
    with caplog.at_level(logging.WARNING, logger="phone_quote_agent"):
        the_call(menu, debug_speech=config.debug_speech)
    prefix = f"callSid {CALL}: "
    assert all(m.startswith(prefix) for m in messages(caplog))
    assert all(r.call_sid == CALL and r.levelno == logging.WARNING for r in caplog.records)
    assert [m.removeprefix(prefix) for m in messages(caplog)] == [
        f"turn 1 caller said: {SAID[0]}",
        # Attempt 1 only thought: no answer reached the call, so no answer record.
        "model request failed: UnusableAnswerError",
        f"agent line (one_moment): {FIXED_LINES.one_moment}",
        f"turn 1 attempt 2 model reply text: {SPOKEN_REPLY}",
        f"agent line (model_reply): {SPOKEN_REPLY}",
        f"agent line (ask_vehicle): {ASK_VEHICLE}",
        f"turn 2 caller said: {SAID[1]}",
        # Beside an accepted change the reply is not spoken (revision 29): it
        # has its record, and no agent line of the model-reply kind follows.
        f"turn 2 attempt 1 model reply text: {UNSPOKEN_REPLY}",
        f"agent line (ask_add_ons): {ASK_ADD_ONS}",
        f"turn 3 caller said: {SAID[2]}",
        "turn 3 attempt 1 model answer: no reply text",
        f"agent line (read_back): {READ_BACK}",
    ]
    held = "\n".join(messages(caplog))
    assert "THINK-MARK" not in held
    # Revision 31a: the opening line travels in the TwiML, not on the socket.
    assert "(opening)" not in held and OPENING not in held


class AnswersAfterItsDeadline:
    """An adapter that swallows its cancellation and answers anyway."""

    async def answer(self, request, view):
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.sleep(10)
        return ModelAnswer([], "REPLY-MARK-LATE too late.")


def test_on_an_answer_past_its_reply_deadline_has_no_record(menu, caplog):
    """The record is for an answer that reaches the server within its reply
    deadline. One that arrives after it never reaches the call, or the log."""

    async def script():
        relay = Relay(menu, TIMING, AnswersAfterItsDeadline(), debug_speech=True)
        socket = FakeSocket()
        task = await connect(relay, socket)
        socket.push(played(OPENING), AGENT_OFF, prompt(SAID[0]))
        await asyncio.sleep(TIMING.reply_deadline_seconds * 2.5)
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent"):
        run(script())
    lines = messages(caplog)
    assert sum("model request cancelled at its reply deadline" in m for m in lines) == 2
    assert any("caller said: " in m for m in lines)  # the control: the setting is on
    assert not any("REPLY-MARK-LATE" in m for m in lines)


# --- (c) nothing else moves --------------------------------------------------------


def test_the_setting_changes_nothing_sent_asked_or_held(menu):
    on = the_call(menu, debug_speech=True)
    off = the_call(menu, debug_speech=False)
    for part, with_it, without in zip(("sent", "requests", "final state"), on, off, strict=True):
        assert with_it == without, part
    assert len(on[1]) == 4  # the control: the four model requests are compared


def test_a_relay_made_without_the_setting_has_it_off(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        socket.push(played(OPENING), AGENT_OFF, prompt(SAID[0]))
        await settle()
        model.pending[0].set_result(ModelAnswer([], SPOKEN_REPLY))
        await settle()
        assert socket.texts()[0] == SPOKEN_REPLY
        socket.hang_up()
        await task

    with caplog.at_level(logging.DEBUG):
        run(script())
    assert not any(m in line for line in messages(caplog) for m in MARKERS)


def test_the_app_gives_the_relay_the_configured_setting(menu, monkeypatch):
    seen = []

    class Recording(Relay):
        def __init__(self, *args, **kwargs):
            seen.append(kwargs)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(web, "Relay", Recording)
    for value in ("1", "0"):
        web.create_app(load_config({**GOOD, "PHONE_QUOTE_DEBUG_SPEECH": value}), menu, None)
    assert seen == [{"debug_speech": True}, {"debug_speech": False}]


# --- (d) other values --------------------------------------------------------------

REFUSED = ["true", "on", "yes", "2", "11", " 1", "1 "]


def start(monkeypatch, env):
    """`main` with the server's listen replaced: the status it returns."""
    monkeypatch.setattr(entry.uvicorn, "run", lambda app, **kwargs: None)
    return entry.main(env)


def test_any_other_value_stops_the_start_with_one_error_text(monkeypatch, capsys, caplog):
    errors = set()
    for value in REFUSED:
        assert start(monkeypatch, {**GOOD, "PHONE_QUOTE_DEBUG_SPEECH": value}) == 2
        errors.add(capsys.readouterr().err)
    # One text for all seven, so it repeats none of them.
    [error] = errors
    assert error == (
        "phone-quote-agent: not starting: PHONE_QUOTE_DEBUG_SPEECH must be 1, 0 or empty\n"
    )
    assert caplog.records == []


@pytest.mark.parametrize(
    ("value", "lines"), [("1", 1), ("0", 0), ("", 0), (None, 0)], ids=["1", "0", "empty", "unset"]
)
def test_on_off_empty_and_unset_start_and_only_on_says_so(
    monkeypatch, capsys, caplog, value, lines
):
    env = dict(GOOD) if value is None else {**GOOD, "PHONE_QUOTE_DEBUG_SPEECH": value}
    with caplog.at_level(logging.DEBUG, logger="phone_quote_agent"):
        assert start(monkeypatch, env) == 0
    assert capsys.readouterr().err == ""
    about_speech = [r for r in caplog.records if "speech debug" in r.getMessage()]
    assert len(about_speech) == lines
    assert all(r.levelno == logging.WARNING for r in about_speech)
    assert all("callers' words" in r.getMessage() for r in about_speech)


# --- (e) the escape, on the four texts from outside --------------------------------

FORGED = "callSid CA99999999999999999999999999999999: turn 1 proposal 0 accepted"
BREAKS = ["\n", "\r", "\x1b", "\x85", "\u2028", "\u2029"]


def outside_text_call(menu, character):
    """A call whose callSid, caller words, model reply and Relay error
    description each hold `character` followed by a forged log line."""
    hostile = f"x{character}{FORGED}"

    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model, debug_speech=True), FakeSocket()
        task = await connect(relay, socket, call_sid=hostile)
        socket.push({"type": "error", "description": hostile})
        socket.push(played(OPENING), AGENT_OFF, prompt(hostile))
        await settle()
        model.pending[0].set_result(ModelAnswer([], hostile))
        await settle()
        socket.hang_up()
        await task

    run(script())


@pytest.mark.parametrize("character", BREAKS, ids=["lf", "cr", "esc", "nel", "ls", "ps"])
def test_a_break_in_any_outside_text_writes_one_line_a_record(menu, caplog, character):
    with caplog.at_level(logging.WARNING, logger="phone_quote_agent"):
        outside_text_call(menu, character)
    lines = messages(caplog)
    kinds = ["Conversation Relay error: ", "caller said: ", "model reply text: "]
    for kind in kinds:
        [line] = [m for m in lines if kind in m]
        assert line.count("\\") == 2, line  # one escape in the callSid, one in the text
    for line in lines:
        assert len(line.splitlines()) == 1, line
        assert character not in line
        assert f"\\{FORGED}" not in line and FORGED in line
    assert all(character not in r.call_sid for r in caplog.records)


def test_without_the_function_each_outside_text_writes_more_than_one_line(
    menu, caplog, monkeypatch
):
    """The control for the test above, in the same harness."""
    monkeypatch.setattr(call_log, "log_text", lambda value: value)
    with caplog.at_level(logging.WARNING, logger="phone_quote_agent"):
        outside_text_call(menu, "\n")
    lines = messages(caplog)
    for kind in ["Conversation Relay error: ", "caller said: ", "model reply text: "]:
        [line] = [m for m in lines if kind in m]
        assert len(line.splitlines()) == 3, line


def test_a_lone_surrogate_from_a_json_message_is_logged_as_an_escape(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model, debug_speech=True), FakeSocket()
        socket.push('{"type": "setup", "callSid": "CA\\ud800"}')
        task = asyncio.create_task(relay.serve(socket))
        await settle()
        socket.push(played(OPENING), AGENT_OFF)
        socket.push(
            '{"type": "prompt", "voicePrompt": "hi \\udc00", "lang": "en-US", "last": true}'
        )
        socket.push('{"type": "error", "description": "bad \\udfff"}')
        await settle()
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent"):
        run(script())
    lines = messages(caplog)
    assert "callSid CA\\ud800: turn 1 caller said: hi \\udc00" in lines
    assert "callSid CA\\ud800: Conversation Relay error: bad \\udfff" in lines
    for line in lines:
        line.encode("utf-8")  # a strict stream accepts every line


def test_a_percent_sign_in_an_outside_text_is_logged_as_written(menu, caplog):
    tricky = "100%s %d %(x)s %"

    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model, debug_speech=True), FakeSocket()
        task = await connect(relay, socket, call_sid=tricky)
        socket.push({"type": "error", "description": tricky})
        socket.push(played(OPENING), AGENT_OFF, prompt(tricky))
        await settle()
        model.pending[0].set_result(ModelAnswer([], tricky))
        await settle()
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent"):
        run(script())
    lines = messages(caplog)
    assert f"callSid {tricky}: Conversation Relay error: {tricky}" in lines
    assert f"callSid {tricky}: turn 1 caller said: {tricky}" in lines
    assert f"callSid {tricky}: turn 1 attempt 1 model reply text: {tricky}" in lines


# --- (b) and (f): the process's own output, and the library's loggers ----------------

CHILD = r"""
import asyncio, json, sys

import anthropic, httpx2, uvicorn

from phone_quote_agent import __main__ as entry
from phone_quote_agent import model_adapter
from phone_quote_agent.relay import Relay
from test_model_adapter import Transport, ok, text, thinking, tool, until
from test_relay import AGENT_OFF, OPENING, FakeSocket, connect, played, prompt

env, caller, reply, pondered = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
if sys.argv[5] == "removed":
    model_adapter.LIBRARY_LOGGERS = ()
transport = Transport(
    ok([thinking(pondered), text(reply), tool("set_vehicle_class", id="suv")])
)
built = {}
real_client, real_app = entry.create_client, entry.create_app


def create_client(api_key, timeout):
    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(transport))
    return real_client(api_key, timeout, http_client=http)


def create_app(config, menu, model):
    built.update(config=config, menu=menu, model=model)
    return real_app(config, menu, model)


def serve(app, host, port):
    # The logging uvicorn.run sets up, and nothing more; then one call.
    uvicorn.Config(app, host=host, port=port)
    config = built["config"]

    async def call():
        relay = Relay(
            built["menu"], config.timing, built["model"], debug_speech=config.debug_speech
        )
        socket = FakeSocket()
        task = await connect(relay, socket)
        socket.push(played(OPENING), AGENT_OFF, prompt(caller))
        await until(lambda: len(socket.texts()) >= 1)
        socket.hang_up()
        await task

    asyncio.run(asyncio.wait_for(call(), timeout=20))


entry.create_client, entry.create_app, entry.uvicorn.run = create_client, create_app, serve
sys.exit(entry.main(env))
"""
TESTS = Path(__file__).resolve().parent
# The child imports the code this process imported, not another checkout's.
SOURCE = Path(phone_quote_agent.__file__).resolve().parent.parent


def child(*, debug_speech, removed=False, **variables):
    env = {**GOOD, "PHONE_QUOTE_DEBUG_SPEECH": debug_speech}
    argv = [json.dumps(env), SAID[0], SPOKEN_REPLY, PONDERED, "removed" if removed else "kept"]
    done = subprocess.run(
        [sys.executable, "-c", CHILD, *argv],
        env={
            "PATH": os.environ.get("PATH", ""),
            "PYTHONPATH": os.pathsep.join([str(SOURCE), str(TESTS)]),
            **variables,
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return done.stderr.splitlines()


def test_every_speech_record_reaches_the_processs_output():
    """Item 30 (b), last sentence: the entry point's own logging and nothing
    else. The records are written at warning level because a line below it
    does not reach the output; the proposal outcome, an info line, is the
    control for that."""
    output = child(debug_speech="1")
    # Item 30 (g): the start line is written at start, before any call's line.
    assert "speech debug logging is on" in output[0]
    prefix = f"callSid {CALL}: "
    assert [line for line in output if "speech debug logging is on" in line] == [
        "speech debug logging is on: callers' words, the agent's lines and "
        "the model's reply text are written to the log"
    ]
    assert f"{prefix}turn 1 caller said: {SAID[0]}" in output
    assert f"{prefix}turn 1 attempt 1 model reply text: {SPOKEN_REPLY}" in output
    assert f"{prefix}agent line (change_acknowledged): Got it, your SUV." in output
    held = "\n".join(output)
    assert "THINK-MARK" not in held
    assert "proposal 0 accepted" not in held
    # Off, the same process writes nothing of the call.
    assert child(debug_speech="0") == []


def test_the_librarys_loggers_stay_quiet_with_the_setting_on():
    """Item 30 (f): ANTHROPIC_LOG at debug, set before the library is loaded."""
    output = child(debug_speech="1", ANTHROPIC_LOG="debug")
    ours = [line for line in output if "phone_quote_agent" in line or "callSid" in line]
    library = [line for line in output if line not in ours]
    assert len(ours) >= 4  # the start line and the call's three kinds of line
    assert not any("CALLER-MARK" in line for line in library), library
    # The control: without the server's logger setting, the library's debug
    # log holds the caller's words.
    dropped = child(debug_speech="1", removed=True, ANTHROPIC_LOG="debug")
    assert any(
        "CALLER-MARK" in line for line in dropped if "callSid" not in line and "anthropic" in line
    )
