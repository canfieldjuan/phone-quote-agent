"""Contract 6.2c and section 8 on a socket: the first message, the call
registry, the order of sends, a send that fails, and the close. The socket here
is a fake on one asyncio loop, so each race is set up exactly; the real
handshake and transport are in test_relay_socket.py."""

import asyncio
import contextlib
import gc
import json
import logging
import weakref
from pathlib import Path

import pytest

from phone_quote_agent import relay as relay_module
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_view import CallerSpeech, Reason
from phone_quote_agent.opening import opening_line
from phone_quote_agent.relay import CLOSE_REFUSED, ModelAnswer, Relay, UnavailableModel
from phone_quote_agent.relay_messages import MalformedReason as R
from phone_quote_agent.session import (
    DeclineOffMenu,
    RequestModel,
    SetPackage,
    SetVehicleClass,
    Timing,
)

CALL = "CA00000000000000000000000000000001"
MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"
# 6.7: the session's own opening line, for the sample menu's business.
OPENING = opening_line(load_menu(MENU_PATH).business_name)
# Short timers so a test can wait past them; the watchdog is long enough that it
# never ends a stretch the test is still playing.
TIMING = Timing(
    reply_deadline_seconds=0.2, watchdog_base_seconds=0.2, watchdog_seconds_per_character=0.0
)
SAID = "A sedan."  # caller speech: must never appear in a log line
SEDAN_FULL = ModelAnswer([SetVehicleClass("sedan"), SetPackage("full")], None)


def setup(call_sid=CALL):
    return {"type": "setup", "callSid": call_sid, "from": "+15555550100"}


def prompt(text=SAID, last=True):
    return {"type": "prompt", "voicePrompt": text, "lang": "en-US", "last": last}


def played(text):
    return {"type": "info", "name": "tokensPlayed", "value": text}


AGENT_OFF = {"type": "info", "name": "agentSpeaking", "value": "off"}


class FakeSocket:
    def __init__(self):
        self.inbox = asyncio.Queue()
        self.sent = []
        self.closed_with = None
        self.gate = None  # an asyncio.Event: sends wait for it while it is unset
        self.fail = None  # an exception class: every send raises it

    async def receive(self):
        return await self.inbox.get()

    async def send(self, text):
        if self.fail is not None:
            raise self.fail("the socket is gone")
        if self.gate is not None:
            await self.gate.wait()
        self.sent.append(json.loads(text))

    async def close(self, code):
        self.closed_with = code

    def push(self, *frames):
        for frame in frames:
            self.inbox.put_nowait(frame if isinstance(frame, str | bytes) else json.dumps(frame))

    def hang_up(self):
        self.inbox.put_nowait(None)

    def texts(self):
        return [m["token"] for m in self.sent if m["type"] == "text"]


class ScriptedModel:
    """Each request waits for the test to answer it."""

    def __init__(self):
        self.requests = []
        self.pending = []

    async def answer(self, request, view):
        self.requests.append((request, view))
        future = asyncio.get_running_loop().create_future()
        self.pending.append(future)
        return await future


async def settle():
    for _ in range(50):
        await asyncio.sleep(0)


async def connect(relay, socket, call_sid=CALL):
    task = asyncio.create_task(relay.serve(socket))
    socket.push(setup(call_sid))
    await settle()
    return task


async def ask(socket, text=SAID):
    """The caller hears the opening line and then says something."""
    socket.push(played(OPENING), AGENT_OFF, prompt(text))
    await settle()


def run(coroutine):
    # A close that never finishes must fail the test, not hang the suite.
    return asyncio.run(asyncio.wait_for(coroutine, timeout=5))


def logged(caplog):
    return [r.getMessage() for r in caplog.records]


def about_the_call(caplog, call_sid=CALL):
    """Section 11: every line about a call carries its callSid, in the text and
    as the record attribute `call_sid`. Returns the lines without the prefix."""
    prefix = f"callSid {call_sid}: "
    lines = []
    for record in caplog.records:
        message = record.getMessage()
        assert getattr(record, "call_sid", None) == call_sid, message
        assert message.startswith(prefix), message
        lines.append(message.removeprefix(prefix))
    return lines


def test_a_call_runs_from_setup_to_the_read_back(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        assert relay.has_call(CALL)
        await ask(socket)
        request, view = model.requests[0]
        assert request == RequestModel(1, 1, SAID)
        assert CallerSpeech(1, SAID) in view
        proposals = [SetVehicleClass("boat"), SetVehicleClass("sedan"), SetPackage("full")]
        model.pending[0].set_result(ModelAnswer(proposals, None))
        await settle()
        # The quote is complete for the first time: the price line, then the
        # add-on question, each in the read-back's place (6.2 rule 2). The
        # caller answers each.
        [price] = socket.sent
        assert price["token"] == (
            "Got it. The full detail for your sedan is one hundred forty dollars. "
            "How does that sound?"
        )
        socket.push(played(price["token"]), AGENT_OFF, prompt("Sounds good."))
        await settle()
        model.pending[1].set_result(ModelAnswer([], None))
        await settle()
        question = socket.sent[-1]
        assert question["token"].startswith(
            "We also have a few extras that go with the full detail: "
        )
        socket.push(played(question["token"]), AGENT_OFF, prompt("No, that's all."))
        await settle()
        model.pending[2].set_result(ModelAnswer([], None))
        await settle()
        read_back = socket.sent[-1]
        assert len(socket.sent) == 3
        assert read_back["type"] == "text" and read_back["last"] is True
        assert read_back["token"].startswith("Here is your quote.")
        assert read_back["token"].endswith("Does that sound right?")
        socket.hang_up()
        await task
        assert not relay.has_call(CALL)
        assert socket.closed_with is None  # Twilio's close; the server closed nothing

    with caplog.at_level(logging.INFO, logger="phone_quote_agent.relay"):
        run(script())
    # Each proposal's outcome is logged by turn, index and reason, never content.
    assert about_the_call(caplog) == [
        f"turn 1 proposal 0 rejected: {Reason.NOT_IN_MENU}",
        "turn 1 proposal 1 accepted",
        "turn 1 proposal 2 accepted",
    ]


@pytest.mark.parametrize(
    ("first", "reason"),
    [
        (prompt(), f"malformed prompt message: {R.FIRST_NOT_SETUP}"),
        ({"type": "setup"}, f"malformed setup message: {R.NO_CALL_SID}"),
        ({"type": "setup", "callSid": ""}, f"malformed setup message: {R.NO_CALL_SID}"),
        ({"type": "setup", "callSid": 7}, f"malformed setup message: {R.NO_CALL_SID}"),
        ("{", f"malformed message: {R.NOT_JSON_OBJECT}"),
        (b"\x00\x01", f"malformed message: {R.NOT_JSON_OBJECT}"),
    ],
    ids=["prompt", "no-callsid", "empty-callsid", "number-callsid", "not-json", "binary"],
)
def test_a_first_message_that_is_not_a_valid_setup_closes_the_socket(menu, caplog, first, reason):
    async def script():
        relay, socket = Relay(menu, TIMING, ScriptedModel()), FakeSocket()
        socket.push(first)
        await relay.serve(socket)  # returns: no call was made
        assert socket.closed_with == CLOSE_REFUSED
        assert socket.sent == []
        assert not relay.has_call(CALL)

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert logged(caplog) == [f"socket closed: first message refused: {reason}"]


def test_a_socket_closed_before_any_message_makes_no_call(menu):
    async def script():
        relay, socket = Relay(menu, TIMING, ScriptedModel()), FakeSocket()
        socket.hang_up()
        await relay.serve(socket)
        assert socket.closed_with is None and socket.sent == []

    run(script())


def test_two_sockets_with_one_call_sid_make_one_call(menu, caplog):
    """Both setups arrive before either socket is served. One socket gets the
    call; the other is closed, and closing it reaches no call session."""

    async def script():
        model = ScriptedModel()
        relay = Relay(menu, TIMING, model)
        first, second = FakeSocket(), FakeSocket()
        first.push(setup())
        second.push(setup())
        tasks = [asyncio.create_task(relay.serve(s)) for s in (first, second)]
        await settle()
        served, refused = (first, second) if second.closed_with else (second, first)
        assert refused.closed_with == CLOSE_REFUSED and served.closed_with is None
        assert tasks[[first, second].index(refused)].done()
        # The served call is unchanged by the refusal and goes on normally.
        await ask(served)
        assert [r for r, _ in model.requests] == [RequestModel(1, 1, SAID)]
        model.pending[0].set_result(SEDAN_FULL)
        await settle()
        assert len(served.sent) == 1 and refused.sent == []
        # Once the call's own socket closes its state is removed, and the callSid
        # can be used again.
        served.hang_up()
        await asyncio.gather(*tasks)
        assert not relay.has_call(CALL)
        again = FakeSocket()
        task = await connect(relay, again)
        assert relay.has_call(CALL) and again.closed_with is None
        again.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == ["socket closed: its callSid already has call state"]


def test_a_socket_for_a_call_still_closing_is_refused(menu):
    """State is removed only after the close has finished (6.2c: any state not
    yet removed), so a socket arriving during the close is refused."""

    async def script():
        relay, first = Relay(menu, TIMING, ScriptedModel()), FakeSocket()
        first.gate = asyncio.Event()  # the opening watchdog never sends; a reply will
        task = await connect(relay, first)
        first.hang_up()
        await asyncio.sleep(0)  # the serve loop sees the close and starts closing
        late = FakeSocket()
        late.push(setup())
        late.hang_up()  # so serve returns whether or not it is refused
        await relay.serve(late)
        assert late.closed_with == CLOSE_REFUSED
        await task
        assert not relay.has_call(CALL)

    run(script())


def test_a_later_setup_and_bad_frames_change_nothing(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        socket.push(
            setup(),
            "{",
            b"\x00",
            {"type": "info", "name": "tokensPlayed", "value": 5},
            {"type": "prompt", "voicePrompt": SAID, "last": "true"},
            {"type": "error", "description": "Something went wrong"},
            {"type": "error"},
            {"type": "info", "name": "configUpdated"},
        )
        await settle()
        assert model.requests == [] and socket.sent == []
        await ask(socket)  # the call goes on as if none of that had arrived
        assert [r for r, _ in model.requests] == [RequestModel(1, 1, SAID)]
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == [
        f"malformed setup message: {R.SETUP_NOT_FIRST}",
        f"malformed message: {R.NOT_JSON_OBJECT}",
        f"malformed message: {R.NOT_JSON_OBJECT}",
        f"malformed info message: {R.WRONG_FIELD_TYPE}",
        f"malformed prompt message: {R.WRONG_FIELD_TYPE}",
        "Conversation Relay error: Something went wrong",
        "Conversation Relay error",
    ]
    assert not any(SAID in line for line in logged(caplog))


# An accepted change beside the decline is acknowledged first (contract 6.3,
# revision 29), so the off-menu line goes out behind the acknowledgement, in
# its second form (6.4). The reply text is not spoken.
REPLY_THEN_OFF_MENU = [SetVehicleClass("sedan"), DeclineOffMenu()]
GOT_SEDAN = "Got it, your sedan."
# The next question once a vehicle class is set and no package is (contract 6.3).
PACKAGE_QUESTION = "Which package would you like: exterior detail, interior detail, or full detail?"


def test_messages_go_out_in_the_order_produced_while_a_send_is_slow(menu):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        socket.gate = asyncio.Event()  # the next send waits
        model.pending[0].set_result(ModelAnswer(REPLY_THEN_OFF_MENU, "Sure thing."))
        await settle()
        assert socket.sent == []  # the acknowledgement is waiting in send
        # Its speech ends, so the session sends the off-menu line behind it.
        socket.push(played(GOT_SEDAN), AGENT_OFF)
        await settle()
        assert socket.sent == []
        socket.gate.set()
        await settle()
        assert socket.texts() == [GOT_SEDAN, FIXED_LINES.off_menu_changed]
        socket.hang_up()
        await task

    run(script())


def test_a_close_during_a_send_drops_what_is_queued(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        socket.gate = asyncio.Event()
        model.pending[0].set_result(ModelAnswer(REPLY_THEN_OFF_MENU, "Sure thing."))
        await settle()
        socket.push(played("Sure thing."), AGENT_OFF)  # queues the off-menu line
        await settle()
        socket.hang_up()  # the caller hangs up while the reply is still in send
        await task  # the close completes; nothing raises
        assert not relay.has_call(CALL)
        socket.gate.set()
        await settle()
        assert socket.sent == []  # the cancelled send never completed

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == ["1 messages for a closed socket dropped"]


def test_timers_and_model_requests_after_the_close_reach_nothing(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)  # a reply deadline and the request are now pending
        socket.hang_up()
        await task
        assert model.pending[0].cancelled()
        await asyncio.sleep(TIMING.reply_deadline_seconds * 3)  # past every timer
        assert len(model.requests) == 1  # no retry: the deadline never fired
        assert socket.sent == []  # and no "one moment" line

    with caplog.at_level(logging.DEBUG):
        run(script())
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


class ModelThatIgnoresCancellation:
    """An adapter that finishes its request even when cancelled."""

    def __init__(self):
        self.started = asyncio.Event()

    async def answer(self, request, view):
        self.started.set()
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.sleep(10)
        return ModelAnswer([SetVehicleClass("sedan"), SetPackage("full")], "Late.")


def test_a_model_answer_that_arrives_after_the_close_changes_nothing(menu, caplog):
    async def script():
        model = ModelThatIgnoresCancellation()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        assert model.started.is_set()
        socket.hang_up()
        await task
        await settle()  # the request returns its answer after the close
        assert socket.sent == []

    with caplog.at_level(logging.DEBUG):
        run(script())
    # The late answer was not applied: no proposal outcome, nothing dropped.
    assert not [r for r in caplog.records if r.name == "phone_quote_agent.relay"]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_only_the_calls_own_socket_close_reaches_its_session(menu, monkeypatch):
    """6.2c: the close of a socket refused for a duplicate callSid reaches no
    call session; the close of the call's own socket reaches it once."""
    closed = []

    class TrackedSession(relay_module.CallSession):
        def on_closed(self):
            closed.append(self)
            return super().on_closed()

    monkeypatch.setattr(relay_module, "CallSession", TrackedSession)

    async def script():
        relay, own, duplicate = Relay(menu, TIMING, ScriptedModel()), FakeSocket(), FakeSocket()
        task = await connect(relay, own)
        duplicate.push(setup())
        duplicate.hang_up()
        await relay.serve(duplicate)
        assert duplicate.closed_with == CLOSE_REFUSED and closed == []
        own.hang_up()
        await task
        assert len(closed) == 1

    run(script())


def test_a_closed_call_leaves_nothing_holding_its_state(menu, monkeypatch):
    """Section 8: the call's state is removed at close. Pending timers and the
    model request are cancelled, so nothing keeps the call session alive."""
    sessions = []

    class TrackedSession(relay_module.CallSession):
        def __init__(self, *args):
            super().__init__(*args)
            sessions.append(weakref.ref(self))

    monkeypatch.setattr(relay_module, "CallSession", TrackedSession)

    async def script():
        relay, socket = Relay(menu, TIMING, ScriptedModel()), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)  # a watchdog, a reply deadline and a request are pending
        socket.hang_up()
        await task
        await settle()
        gc.collect()
        assert len(sessions) == 1 and sessions[0]() is None

    run(script())


def test_after_a_send_fails_later_messages_are_dropped_and_the_call_goes_on(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        socket.fail = ConnectionError
        model.pending[0].set_result(ModelAnswer(REPLY_THEN_OFF_MENU, "Sure thing."))
        await settle()
        socket.push(played("Sure thing."), AGENT_OFF)  # the off-menu line follows
        await settle()
        socket.push(played(FIXED_LINES.off_menu_changed), AGENT_OFF)  # then the package question
        await settle()
        socket.push(played(PACKAGE_QUESTION), AGENT_OFF, prompt("A truck."))
        await settle()
        # The session still handles events: the next turn reached the model.
        assert [r for r, _ in model.requests][-1] == RequestModel(2, 1, "A truck.")
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    # One line for each message after the failed send: the off-menu line and
    # the package question.
    assert about_the_call(caplog) == [
        "send failed: ConnectionError",
        "message for a closed socket dropped",
        "message for a closed socket dropped",
    ]


def test_without_a_model_the_call_hands_off_as_agent_unavailable(menu, caplog):
    """The port until slice 7: every request fails, so the caller hears the "one
    moment" line and the call is handed off (section 7)."""

    async def script():
        relay, socket = Relay(menu, TIMING, UnavailableModel()), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        assert socket.texts() == [FIXED_LINES.one_moment]
        socket.push(played(FIXED_LINES.one_moment), AGENT_OFF)
        await settle()
        # 6.6: the trouble line closes the call; the end follows its speech end.
        assert socket.texts() == [FIXED_LINES.one_moment, FIXED_LINES.read_back_failed]
        assert socket.sent[-1]["type"] == "text"
        socket.push(played(FIXED_LINES.read_back_failed), AGENT_OFF)
        await settle()
        assert socket.sent[-1] == {
            "type": "end",
            "handoffData": json.dumps({"reason": "agent_unavailable"}),
        }
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == ["model request failed: ModelUnavailableError"] * 2


# --- Section 8, model request lifetime ----------------------------------------------


def test_a_request_still_out_at_its_reply_deadline_is_cancelled_then(menu, caplog):
    """Evidence 6: cancelled at the deadline, not before; the deadline is the one
    failure of that request, so the caller hears "one moment" once and the
    retry goes out once."""

    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        await asyncio.sleep(TIMING.reply_deadline_seconds / 2)
        assert not model.pending[0].done()  # still out before its deadline
        await asyncio.sleep(TIMING.reply_deadline_seconds)
        assert model.pending[0].cancelled()
        assert socket.texts() == [FIXED_LINES.one_moment]
        assert [r.attempt for r, _ in model.requests] == [1, 2]
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == ["model request cancelled at its reply deadline"]


def test_both_attempts_past_their_deadlines_are_cancelled_and_the_call_hands_off(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        await asyncio.sleep(TIMING.reply_deadline_seconds * 1.5)
        socket.push(played(FIXED_LINES.one_moment), AGENT_OFF)
        await asyncio.sleep(TIMING.reply_deadline_seconds * 1.5)
        assert [f.cancelled() for f in model.pending] == [True, True]
        socket.push(played(FIXED_LINES.read_back_failed), AGENT_OFF)
        await settle()
        assert socket.sent[-1] == {
            "type": "end",
            "handoffData": json.dumps({"reason": "agent_unavailable"}),
        }
        assert len(model.requests) == 2
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == ["model request cancelled at its reply deadline"] * 2


class ModelThatAnswersAfterItsDeadline:
    """An adapter that swallows the cancellation and answers anyway."""

    def __init__(self):
        self.cancelled = 0

    async def answer(self, request, view):
        if request.attempt == 2:
            return ModelAnswer([], "Sorry about that.")
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            self.cancelled += 1
        return SEDAN_FULL


def test_a_result_returned_after_the_deadline_never_reaches_the_call(menu, caplog):
    async def script():
        model = ModelThatAnswersAfterItsDeadline()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        await asyncio.sleep(TIMING.reply_deadline_seconds * 1.5)
        assert model.cancelled == 1
        socket.push(played(FIXED_LINES.one_moment), AGENT_OFF)
        await settle()
        # The late answer was not applied: the caller hears "one moment" and the
        # retry's reply, never a read-back of a sedan full detail.
        assert socket.texts() == [FIXED_LINES.one_moment, "Sorry about that."]
        socket.hang_up()
        await task

    with caplog.at_level(logging.INFO, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == ["model request cancelled at its reply deadline"]


def test_a_request_answered_before_its_deadline_is_applied_and_not_cancelled(menu, caplog):
    async def script():
        model = ScriptedModel()
        relay, socket = Relay(menu, TIMING, model), FakeSocket()
        task = await connect(relay, socket)
        await ask(socket)
        model.pending[0].set_result(ModelAnswer([SetVehicleClass("sedan")], "A sedan."))
        await asyncio.sleep(TIMING.reply_deadline_seconds * 1.5)  # past the deadline
        assert socket.texts() == [GOT_SEDAN, PACKAGE_QUESTION]
        assert len(model.requests) == 1
        socket.hang_up()
        await task

    with caplog.at_level(logging.WARNING, logger="phone_quote_agent.relay"):
        run(script())
    assert about_the_call(caplog) == []
