"""Contract section 12 item 6, the scripts named in the slice 4 row: the reply
deadline, the speech watchdog and the stale model result, with timers delivered
as events through the call loop. No clock: the scheduler here is advanced by hand."""

from pathlib import Path

import pytest

from phone_quote_agent.call_loop import CallLoop
from phone_quote_agent.menu import load_menu
from phone_quote_agent.opening import opening_line
from phone_quote_agent.session import (
    CallSession,
    EndCall,
    Lines,
    RequestModel,
    Say,
    SetPackage,
    SetReplyDeadline,
    SetVehicleClass,
    SetWatchdog,
    SpeechKind,
    State,
    Timing,
)

MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"
# 6.7: the session's own opening line, for the sample menu's business.
OPENING = opening_line(load_menu(MENU_PATH).business_name)
TROUBLE = "This line is having trouble. Please call again."
ONE_MOMENT = "One moment."
ASK_VEHICLE = "What kind of vehicle do you have?"
NEUTRAL = "I can't speak to that here."
DEADLINE = 8.0


class FakeScheduler:
    def __init__(self):
        self.now = 0.0
        self.timers = []

    def call_later(self, seconds, callback):
        self.timers.append((self.now + seconds, callback))

    def advance(self, seconds):
        self.now += seconds
        due = [t for t in self.timers if t[0] <= self.now]
        self.timers = [t for t in self.timers if t[0] > self.now]
        for _, callback in sorted(due, key=lambda t: t[0]):
            callback()


class Rig:
    def __init__(self, menu, timing=None):
        lines = Lines(
            off_menu="I can't quote that.",
            off_menu_changed="I can't quote that. A person can help.",
            read_back_failed=TROUBLE,
            cannot_help="Sorry, I cannot help further on this call.",
            no_one_available="No one is available right now.",
            confirm_question="Is that quote right?",
            one_moment=ONE_MOMENT,
            ask_vehicle=ASK_VEHICLE,
            neutral=NEUTRAL,
        )
        self.session = CallSession(
            "CA-test", menu, lines, timing or Timing(reply_deadline_seconds=DEADLINE)
        )
        self.clock = FakeScheduler()
        self.out = []
        self.loop = CallLoop(self.session, self.clock, self.out.append)
        self.loop.start()

    def hear(self, text):
        self.loop.post(lambda s: s.on_tokens_played(text))
        self.loop.post(lambda s: s.on_agent_speaking_off())

    def final(self, text):
        self.loop.post(lambda s: s.on_prompt(text, last=True))

    def partial(self, text):
        self.loop.post(lambda s: s.on_prompt(text, last=False))

    def result(self, turn, attempt, proposals, reply=None):
        self.loop.post(lambda s: s.on_model_result(turn, attempt, proposals, reply))

    def says(self, kind=None):
        return [e for e in self.out if isinstance(e, Say) and kind in (None, e.kind)]

    def requests(self):
        return [e for e in self.out if isinstance(e, RequestModel)]


@pytest.fixture
def rig(menu):
    return Rig(menu)


def test_timers_are_scheduled_and_never_reach_the_sink(rig):
    assert rig.out == []
    assert [when for when, _ in rig.clock.timers] == [pytest.approx(5 + 0.1 * len(OPENING))]
    rig.hear(OPENING)
    rig.final("A sedan.")
    assert rig.out == [RequestModel(1, 1, "A sedan.")]
    assert not any(isinstance(e, SetWatchdog | SetReplyDeadline) for e in rig.out)


def test_reply_deadline_says_one_moment_and_retries_once(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE - 0.01)
    assert rig.requests() == [RequestModel(1, 1, "A sedan.")]
    rig.clock.advance(0.01)
    assert rig.requests() == [RequestModel(1, 1, "A sedan."), RequestModel(1, 2, "A sedan.")]
    assert [(e.kind, e.text) for e in rig.says()] == [(SpeechKind.ONE_MOMENT, ONE_MOMENT)]
    assert rig.session.state is State.COLLECTING


def test_partial_prompt_during_a_slow_model_call_does_not_cancel_the_deadline(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE / 2)
    rig.partial("and")  # caller activity, same turn
    rig.clock.advance(DEADLINE / 2)
    assert len(rig.requests()) == 2
    assert len(rig.says(SpeechKind.ONE_MOMENT)) == 1


def test_second_failure_hands_off_as_agent_unavailable(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE)
    rig.hear(ONE_MOMENT)
    rig.clock.advance(DEADLINE)
    assert rig.session.state is State.HANDOFF
    # 6.6: the trouble line closes the call, and the end message follows its
    # speech end, not before.
    assert [(e.kind, e.text) for e in rig.says()[-1:]] == [(SpeechKind.READ_BACK_FAILED, TROUBLE)]
    assert not any(isinstance(e, EndCall) for e in rig.out)
    rig.hear(TROUBLE)
    assert rig.out[-1] == EndCall("agent_unavailable")
    assert len(rig.requests()) == 2
    assert len(rig.says(SpeechKind.ONE_MOMENT)) == 1
    assert len(rig.says(SpeechKind.READ_BACK_FAILED)) == 1


def test_hand_off_waits_for_the_one_moment_line_to_end(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE)
    rig.loop.post(lambda s: s.on_model_failure(1, 2))  # the retry fails while the line plays
    assert rig.session.state is State.HANDOFF
    assert not any(isinstance(e, EndCall) for e in rig.out)
    rig.hear(ONE_MOMENT)
    assert rig.says()[-1].text == TROUBLE
    assert not any(isinstance(e, EndCall) for e in rig.out)
    rig.hear(TROUBLE)
    assert rig.out[-1] == EndCall("agent_unavailable")


def test_one_moment_line_still_waiting_is_said_before_the_hand_off(rig):
    rig.final("A sedan.")  # the opening line is still playing
    rig.loop.post(lambda s: s.on_model_failure(1, 1))
    rig.loop.post(lambda s: s.on_model_failure(1, 2))
    assert rig.session.state is State.HANDOFF
    assert rig.says() == []
    assert not any(isinstance(e, EndCall) for e in rig.out)
    rig.hear(OPENING)
    assert [(e.kind, e.text) for e in rig.says()] == [(SpeechKind.ONE_MOMENT, ONE_MOMENT)]
    assert not any(isinstance(e, EndCall) for e in rig.out)
    rig.hear(ONE_MOMENT)
    # The line owed is heard first, then the trouble line, then the end.
    assert [e.kind for e in rig.says()] == [SpeechKind.ONE_MOMENT, SpeechKind.READ_BACK_FAILED]
    assert not any(isinstance(e, EndCall) for e in rig.out)
    rig.hear(TROUBLE)
    assert rig.out[-1] == EndCall("agent_unavailable")
    assert len(rig.says()) == 2


def test_hand_off_drops_other_queued_speech_and_says_one_moment_once(rig):
    rig.final("A sedan.")  # turn 1, during the opening line
    rig.loop.post(lambda s: s.on_model_failure(1, 1))  # one-moment line queued
    rig.final("An SUV.")  # turn 2, still during the opening line
    rig.loop.post(lambda s: s.on_model_failure(2, 1))  # a second one queued
    rig.loop.post(lambda s: s.on_model_failure(2, 2))
    rig.hear(OPENING)
    rig.hear(ONE_MOMENT)
    rig.hear(TROUBLE)
    assert [e.kind for e in rig.says()] == [SpeechKind.ONE_MOMENT, SpeechKind.READ_BACK_FAILED]
    assert rig.out[-1] == EndCall("agent_unavailable")


def test_hand_off_after_the_line_was_already_said_does_not_repeat_it(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.loop.post(lambda s: s.on_model_failure(1, 1))
    rig.hear(ONE_MOMENT)
    rig.loop.post(lambda s: s.on_model_failure(1, 2))
    assert [e.kind for e in rig.says()] == [SpeechKind.ONE_MOMENT, SpeechKind.READ_BACK_FAILED]
    rig.hear(TROUBLE)
    assert rig.out[-1] == EndCall("agent_unavailable")


def test_model_failure_is_handled_like_a_passed_deadline(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(1.0)
    rig.loop.post(lambda s: s.on_model_failure(1, 1))
    assert rig.requests()[-1] == RequestModel(1, 2, "A sedan.")
    assert len(rig.says(SpeechKind.ONE_MOMENT)) == 1
    rig.clock.advance(DEADLINE - 1.0)  # the first request's deadline: already failed, discarded
    assert len(rig.requests()) == 2
    assert rig.session.state is State.COLLECTING
    rig.clock.advance(1.0)  # the retry's own deadline
    assert rig.session.state is State.HANDOFF


def test_deadline_after_the_result_arrived_is_discarded(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.result(1, 1, [SetVehicleClass("sedan")])
    rig.clock.advance(DEADLINE)
    assert len(rig.requests()) == 1
    assert rig.says(SpeechKind.ONE_MOMENT) == []


def test_deadline_for_an_older_turn_is_discarded(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE / 2)
    rig.final("No, an SUV.")  # turn 2, with its own deadline
    rig.clock.advance(DEADLINE / 2)  # turn 1's deadline
    assert rig.requests() == [RequestModel(1, 1, "A sedan."), RequestModel(2, 1, "No, an SUV.")]
    rig.clock.advance(DEADLINE / 2)  # turn 2's deadline
    assert rig.requests()[-1] == RequestModel(2, 2, "No, an SUV.")


def test_late_result_for_an_older_turn_is_discarded(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.final("No, an SUV.")
    rig.result(1, 1, [SetVehicleClass("sedan")], "A sedan, got it.")
    assert rig.session.version == 0
    assert rig.says() == []
    rig.result(2, 1, [SetVehicleClass("suv")])
    assert rig.session.selection.vehicle_class == "suv"


def test_result_of_the_failed_first_request_is_discarded_after_the_retry_started(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE)
    rig.result(1, 1, [SetVehicleClass("sedan")])
    assert rig.session.version == 0
    rig.result(1, 2, [SetVehicleClass("sedan")])
    assert rig.session.version == 1


def test_a_failure_does_not_count_against_the_next_turn(rig):
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(DEADLINE)
    rig.hear(ONE_MOMENT)
    rig.result(1, 2, [SetVehicleClass("sedan")])
    rig.hear(rig.says(SpeechKind.CHANGE_ACKNOWLEDGED)[-1].text)  # 6.3, revision 29
    rig.hear(rig.says(SpeechKind.ASK_PACKAGE)[-1].text)  # the next question (6.3)
    rig.final("Full detail.")
    rig.clock.advance(DEADLINE)
    assert rig.session.state is State.COLLECTING
    assert rig.requests()[-1] == RequestModel(2, 2, "Full detail.")
    assert len(rig.says(SpeechKind.ONE_MOMENT)) == 2


def test_read_back_waits_for_the_retry(rig):
    rig.hear(OPENING)
    rig.final("A sedan, full detail.")
    rig.result(1, 1, [SetVehicleClass("sedan")])
    rig.hear(rig.says(SpeechKind.CHANGE_ACKNOWLEDGED)[-1].text)  # 6.3, revision 29
    rig.hear(rig.says(SpeechKind.ASK_PACKAGE)[-1].text)  # the next question (6.3)
    rig.final("Full detail.")
    rig.clock.advance(DEADLINE)
    rig.hear(ONE_MOMENT)
    # The price line takes the read-back's place (6.2 rule 2), so it is the
    # one that waits for this retry. The add-on question and the read-back
    # each wait for theirs.
    assert rig.says(SpeechKind.PRICE_LINE) == []
    rig.result(2, 2, [SetPackage("full")])
    (price,) = rig.says(SpeechKind.PRICE_LINE)
    rig.hear(price.text)
    rig.final("Sounds good.")
    rig.clock.advance(DEADLINE)
    rig.hear(ONE_MOMENT)
    assert rig.says(SpeechKind.ASK_ADD_ONS) == []
    rig.result(3, 2, [])
    (question,) = rig.says(SpeechKind.ASK_ADD_ONS)
    rig.hear(question.text)
    rig.final("No, that's all.")
    rig.clock.advance(DEADLINE)
    rig.hear(ONE_MOMENT)
    assert rig.says(SpeechKind.READ_BACK) == []
    rig.result(4, 2, [])
    assert len(rig.says(SpeechKind.READ_BACK)) == 1


def _to_read_back(rig):
    """A sedan and the full package, the price line and the add-on question
    each heard and answered."""
    rig.hear(OPENING)
    rig.final("A sedan, full detail.")
    rig.result(1, 1, [SetVehicleClass("sedan"), SetPackage("full")])
    rig.hear(rig.says(SpeechKind.PRICE_LINE)[-1].text)
    rig.final("Sounds good.")
    rig.result(2, 1, [])
    rig.hear(rig.says(SpeechKind.ASK_ADD_ONS)[-1].text)
    rig.final("No, that's all.")
    rig.result(3, 1, [])


def test_speech_watchdog_fires_through_the_loop_and_the_read_back_repeats(rig):
    _to_read_back(rig)
    (first,) = rig.says(SpeechKind.READ_BACK)
    rig.clock.advance(5 + 0.1 * len(first.text) - 0.01)
    assert len(rig.says(SpeechKind.READ_BACK)) == 1
    rig.clock.advance(0.01)
    assert len(rig.says(SpeechKind.READ_BACK)) == 2
    assert rig.session.pending_read_back == 2


def test_speech_watchdog_for_a_stretch_that_already_ended_is_discarded(rig):
    _to_read_back(rig)
    (first,) = rig.says(SpeechKind.READ_BACK)
    rig.hear(first.text)
    assert rig.session.state is State.READ_BACK
    rig.clock.advance(60)
    assert rig.session.state is State.READ_BACK
    assert len(rig.says(SpeechKind.READ_BACK)) == 1


def test_watchdog_numbers_are_configuration(menu):
    rig = Rig(
        menu,
        Timing(
            reply_deadline_seconds=3.0,
            watchdog_base_seconds=1.0,
            watchdog_seconds_per_character=0.5,
        ),
    )
    assert [when for when, _ in rig.clock.timers] == [pytest.approx(1 + 0.5 * len(OPENING))]
    rig.hear(OPENING)
    rig.final("A sedan.")
    rig.clock.advance(3.0)
    assert len(rig.requests()) == 2


def test_events_posted_while_one_is_handled_wait_their_turn(menu):
    rig = Rig(menu)
    seen = []

    def sink(effect):
        seen.append(effect)
        if isinstance(effect, RequestModel) and effect.turn == 1:
            # A model result arriving while the prompt's effects are still being carried out.
            rig.loop.post(lambda s: s.on_model_result(1, 1, [SetVehicleClass("sedan")], "Got it."))
            assert rig.session.version == 0  # not applied inside the current event

    rig.loop = CallLoop(rig.session, rig.clock, sink)
    rig.hear(OPENING)
    rig.final("A sedan.")
    assert rig.session.version == 1
    assert [type(e).__name__ for e in seen] == ["RequestModel", "ProposalResult", "Say"]


@pytest.mark.parametrize("error", [RuntimeError, OSError, ValueError])
def test_a_failing_send_does_not_stop_the_effects_after_it(menu, caplog, error):
    """6.2c: the effects of one event are carried out in order, and a send that
    fails does not stop the ones after it: a timer set by the same event is
    still set, and later effects still reach the sink."""
    rig = Rig(menu)
    reached = []

    def sink(effect):
        reached.append(effect)
        raise error("the caller said A sedan.")  # content that must not be logged

    rig.loop = CallLoop(rig.session, rig.clock, sink)
    rig.hear(OPENING)
    before = len(rig.clock.timers)
    with caplog.at_level("WARNING", logger="phone_quote_agent.call_loop"):
        rig.final("A sedan.")
        # The request failed to send; its reply deadline is still set.
        assert reached == [RequestModel(1, 1, "A sedan.")]
        assert len(rig.clock.timers) == before + 1
        rig.result(1, 1, [SetVehicleClass("sedan"), SetPackage("full")])
    # Every effect of the result was attempted, the read-back's watchdog included.
    assert [type(e) for e in reached[1:]] == [type(e) for e in rig_effects_after_result(menu)]
    assert len(rig.clock.timers) == before + 2
    messages = [r.getMessage() for r in caplog.records]
    # Section 11: the line carries the call's callSid.
    assert messages[0] == f"callSid CA-test: RequestModel not carried out: {error.__name__}"
    assert caplog.records[0].call_sid == "CA-test"
    assert all("sedan" not in m for m in messages)


def rig_effects_after_result(menu):
    """The effects the same script sends when every send succeeds."""
    rig = Rig(menu)
    rig.hear(OPENING)
    rig.final("A sedan.")
    start = len(rig.out)
    rig.result(1, 1, [SetVehicleClass("sedan"), SetPackage("full")])
    return rig.out[start:]
