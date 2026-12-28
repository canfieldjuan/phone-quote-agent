"""Contract section 12 item 4: the call session replayed against scripted
Conversation Relay messages (shapes and orders from docs/traces) and scripted
model output. No network."""

import json
from pathlib import Path

import pytest

from phone_quote_agent.menu import load_menu, parse_menu
from phone_quote_agent.model_view import (
    AddOnsOffered,
    ModelReply,
    PriceLineSpoken,
    Reason,
    SelectionView,
)
from phone_quote_agent.opening import opening_line
from phone_quote_agent.pricing import quote
from phone_quote_agent.session import (
    AddAddOn,
    AddOnOffer,
    CallSession,
    Confirm,
    DeclineOffMenu,
    EndCall,
    Lines,
    PriceLine,
    ProposalResult,
    RequestHandoff,
    RequestModel,
    Say,
    SayPrice,
    SetPackage,
    SetReplyDeadline,
    SetVehicleClass,
    SetWatchdog,
    SpeechKind,
    State,
    Timing,
)
from phone_quote_agent.spoken_lines import read_back_text

MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"
# 6.7: the session's own opening line, for the sample menu's business.
OPENING = opening_line(load_menu(MENU_PATH).business_name)
OFF_MENU = "I can't quote that. Your quote is unchanged."
FAILED = "This line is having trouble. Please call again."
CANNOT_HELP = "Sorry, I cannot help further on this call."
NO_ONE = "No one is available right now."
CONFIRM_QUESTION = "Is that quote right?"
ONE_MOMENT = "One moment."
ASK_VEHICLE = "What kind of vehicle are we working with?"
NEUTRAL = "I can't speak to that here."
DEADLINE = 8.0


class Call:
    """Replay harness: feeds messages in Conversation Relay's shape."""

    def __init__(self, menu):
        lines = Lines(
            off_menu=OFF_MENU,
            off_menu_changed="I can't quote that.",
            read_back_failed=FAILED,
            cannot_help=CANNOT_HELP,
            no_one_available=NO_ONE,
            confirm_question=CONFIRM_QUESTION,
            one_moment=ONE_MOMENT,
            ask_vehicle=ASK_VEHICLE,
            neutral=NEUTRAL,
        )
        self.session = CallSession("CA-test", menu, lines, Timing(reply_deadline_seconds=DEADLINE))
        self.effects = list(self.session.start())

    def feed(self, message: dict) -> list:
        s = self.session
        kind = message["type"]
        if kind == "prompt":
            out = s.on_prompt(message["voicePrompt"], last=message["last"])
        elif kind == "interrupt":
            out = s.on_interrupt()
        elif kind == "dtmf":
            out = s.on_dtmf()
        elif kind == "info" and message["name"] == "tokensPlayed":
            out = s.on_tokens_played(message["value"])
        elif kind == "info" and message["name"] == "agentSpeaking":
            out = s.on_agent_speaking_off() if message["value"] == "off" else []
        elif kind == "info" and message["name"] == "clientSpeaking":
            out = s.on_client_speaking_on() if message["value"] == "on" else []
        else:
            raise AssertionError(message)
        self.effects += out
        return out

    def model(self, proposals, reply=None, turn=None, attempt=None) -> list:
        out = self.session.on_model_result(
            self.session.turn if turn is None else turn,
            self.requests()[-1].attempt if attempt is None else attempt,
            proposals,
            reply,
        )
        self.effects += out
        return out

    # Message shapes.
    def played(self, text):
        return self.feed({"type": "info", "name": "tokensPlayed", "value": text})

    def agent_off(self):
        return self.feed({"type": "info", "name": "agentSpeaking", "value": "off"})

    def client(self, value):
        return self.feed({"type": "info", "name": "clientSpeaking", "value": value})

    def partial(self, text):
        return self.feed({"type": "prompt", "voicePrompt": text, "last": False})

    def final(self, text):
        return self.feed({"type": "prompt", "voicePrompt": text, "last": True})

    def interrupt(self):
        return self.feed(
            {"type": "interrupt", "utteranceUntilInterrupt": "", "durationUntilInterruptMs": 1}
        )

    # Orders seen in the traces.
    def hear(self, text):
        """An uninterrupted stretch: played text in two parts, then agentSpeaking off."""
        half = len(text) // 2
        self.played(text[:half])
        self.played(text[half:])
        return self.agent_off()

    def say(self, text):
        """A caller utterance after agent speech has ended (run 2, 32 to 35)."""
        self.client("on")
        self.partial(text)
        self.client("off")
        return self.final(text)

    def talk_over(self, text, heard=""):
        """The caller talks over agent speech (run 2, 63 to 69)."""
        self.client("on")
        self.agent_off()
        self.played(heard)
        self.interrupt()
        self.partial(text)
        self.client("off")
        return self.final(text)

    def requests(self) -> list[RequestModel]:
        return [e for e in self.effects if isinstance(e, RequestModel)]

    def last_say(self) -> Say:
        return [e for e in self.effects if isinstance(e, Say)][-1]

    def says(self, kind) -> list[Say]:
        return [e for e in self.effects if isinstance(e, Say) and e.kind is kind]


@pytest.fixture
def call(menu):
    return Call(menu)


def _to_price_line(call) -> Say:
    """Opening heard, caller picks a vehicle and a package: the quote is complete
    for the first time, so the price line is sent in the read-back's place."""
    call.hear(OPENING)
    call.say("A sedan, full detail.")
    out = call.model([SetVehicleClass("sedan"), SetPackage("full")])
    say = call.last_say()
    assert say.kind is SpeechKind.PRICE_LINE and say in out
    return say


def _to_add_on_question(call) -> Say:
    """The price line heard and answered with no change: the add-on question
    is sent in the read-back's place."""
    call.hear(_to_price_line(call).text)
    call.say("Sounds good.")
    out = call.model([])
    say = call.last_say()
    assert say.kind is SpeechKind.ASK_ADD_ONS and say in out
    return say


def _to_read_back(call) -> Say:
    """The add-on question heard and answered with no change: read-back is sent."""
    call.hear(_to_add_on_question(call).text)
    call.say("No, that's all.")
    out = call.model([])
    say = call.last_say()
    assert say.kind is SpeechKind.READ_BACK and say in out
    return say


def _to_heard(call) -> Say:
    say = _to_read_back(call)
    call.hear(say.text)
    assert call.session.state is State.READ_BACK
    return say


def _results(effects) -> list[tuple[bool, str]]:
    results = [e for e in effects if isinstance(e, ProposalResult)]
    assert all(type(e.reason) is Reason for e in results), results
    return [(e.accepted, e.reason) for e in results]


def test_start_sets_the_opening_watchdog(call):
    assert call.effects == [SetWatchdog(0, pytest.approx(5 + 0.1 * len(OPENING)))]
    assert call.session.state is State.COLLECTING


def test_opening_line_reported_played_promotes_nothing(call):
    assert call.hear(OPENING) == []
    assert call.session.state is State.COLLECTING
    assert call.session.pending_read_back is None


def test_happy_path(call, menu):
    say = _to_read_back(call)
    assert call.session.pending_read_back == 2
    assert call.session.state is State.COLLECTING
    assert SetWatchdog(say.stretch_id, pytest.approx(5 + 0.1 * len(say.text))) in call.effects
    call.hear(say.text)
    assert call.session.state is State.READ_BACK
    assert call.session.state_version == 2
    assert call.session.pending_read_back is None
    call.say("Yes.")
    out = call.model([Confirm(2)])
    assert _results(out) == [(True, "confirmed")]
    assert call.session.state is State.CONFIRMED
    snap = call.session.snapshots[2]
    assert (snap.call_sid, snap.version, snap.menu_version) == ("CA-test", 2, menu.menu_version)
    assert snap.selection == call.session.selection
    assert snap.total_cents == sum(line.cents for line in snap.lines)


def test_final_prompt_requests_the_model_for_the_new_turn(call):
    call.hear(OPENING)
    out = call.say("A sedan.")
    assert out == [RequestModel(1, 1, "A sedan."), SetReplyDeadline(1, 1, DEADLINE)]


def test_read_back_is_the_price_template_for_the_current_selection(call, menu):
    say = _to_read_back(call)
    selection = call.session.selection
    assert say.text == read_back_text(quote(selection, menu), menu.label(selection.vehicle_class))
    assert "dollars" in say.text and not any(ch.isdigit() for ch in say.text)


def test_read_back_names_the_vehicle_by_its_label_not_its_id(call):
    call.hear(OPENING)
    call.say("An SUV, full detail.")
    call.model([SetVehicleClass("suv"), SetPackage("full")])
    call.hear(call.last_say().text)  # the price line
    call.say("Sounds good.")
    call.model([])
    call.hear(call.last_say().text)  # the add-on question
    call.say("No, that's all.")
    call.model([])
    assert call.last_say().kind is SpeechKind.READ_BACK
    assert "You have a full detail for your SUV. " in call.last_say().text


def test_change_after_read_back_needs_a_new_read_back(call):
    _to_heard(call)
    call.say("Make it the interior.")
    out = call.model([SetPackage("interior")])
    assert call.session.version == 3
    assert call.session.state is State.COLLECTING
    assert call.session.pending_read_back == 3
    new = call.last_say()
    assert new in out and new.kind is SpeechKind.READ_BACK and "an interior detail" in new.text


def test_confirm_in_the_same_response_as_a_change_is_rejected(call):
    _to_heard(call)
    call.say("Make it the interior, yes.")
    out = call.model([SetPackage("interior"), Confirm(3)])
    assert _results(out) == [(True, "changed"), (False, "no quote has been heard in full")]
    assert call.session.snapshots == {}


def test_change_after_confirmation_cancels_it(call):
    _to_heard(call)
    call.say("Yes.")
    call.model([Confirm(2)])
    call.say("Actually make it the interior.")
    call.model([SetPackage("interior")])
    assert call.session.state is State.COLLECTING
    assert call.session.state_version is None
    call.say("Yes.")  # said over nothing: the new read-back is still playing
    assert _results(call.model([Confirm(3)])) == [(False, "no quote has been heard in full")]
    assert 3 not in call.session.snapshots


def test_no_op_change_keeps_the_state(call):
    _to_heard(call)
    call.say("Full detail.")
    out = call.model([SetPackage("full")])
    assert _results(out) == [(True, "no_op")]
    assert call.session.state is State.READ_BACK
    assert len(call.says(SpeechKind.READ_BACK)) == 1


def test_interrupted_read_back_then_yes_is_rejected_and_repeated(call):
    say = _to_read_back(call)
    call.talk_over("Yes.", heard=say.text[:10])
    assert call.session.pending_read_back is None
    assert call.session.state is State.COLLECTING
    assert len(call.says(SpeechKind.READ_BACK)) == 1  # not repeated before the caller is handled
    out = call.model([Confirm(2)])
    assert _results(out) == [(False, "no quote has been heard in full")]
    assert len(call.says(SpeechKind.READ_BACK)) == 2
    assert call.session.pending_read_back == 2


@pytest.mark.parametrize("off_first", [True, False])
def test_off_before_or_after_the_last_played_text_both_promote(call, off_first):
    say = _to_read_back(call)
    call.played(say.text[:15])
    if off_first:
        call.agent_off()
        assert call.session.state is State.COLLECTING
        call.played(say.text[15:])
    else:
        call.played(say.text[15:])
        assert call.session.state is State.COLLECTING
        call.agent_off()
    assert call.session.state is State.READ_BACK


def test_played_text_that_differs_only_in_whitespace_promotes(call):
    say = _to_read_back(call)
    call.played(say.text.replace(" ", "  ", 3).replace(". ", ".", 1))
    call.agent_off()
    assert call.session.state is State.READ_BACK


def test_yes_begun_before_the_speech_end_is_not_eligible(call):
    say = _to_read_back(call)
    call.played(say.text)
    call.client("on")  # before agentSpeaking off: before the speech end
    call.agent_off()
    assert call.session.state is State.READ_BACK
    call.client("off")
    call.final("Yes.")
    out = call.model([Confirm(2)])
    assert _results(out) == [(False, "they began speaking before the quote had been heard")]
    assert call.session.state is State.READ_BACK
    call.say("Yes.")
    assert _results(call.model([Confirm(2)])) == [(True, "confirmed")]


def test_yes_with_a_partial_prompt_before_the_speech_end_is_not_eligible(call):
    say = _to_read_back(call)
    call.played(say.text)
    call.partial("Ye")
    call.agent_off()
    call.client("on")
    call.client("off")
    call.final("Yes.")
    assert _results(call.model([Confirm(2)])) == [
        (False, "they began speaking before the quote had been heard")
    ]
    assert call.session.snapshots == {}


def test_dtmf_before_the_speech_end_makes_the_utterance_not_eligible(call):
    say = _to_read_back(call)
    call.played(say.text)
    call.feed({"type": "dtmf", "digit": "1"})
    call.agent_off()
    call.final("Yes.")
    assert _results(call.model([Confirm(2)]))[0][0] is False


def test_final_prompt_alone_after_the_speech_end_is_eligible(call):
    _to_heard(call)
    call.final("Yes.")
    assert _results(call.model([Confirm(2)])) == [(True, "confirmed")]


def test_activity_from_an_earlier_read_back_of_the_same_version_is_not_eligible(call):
    say = _to_heard(call)
    call.client("on")  # after the first speech end, no prompt follows
    call.client("off")
    call.interrupt()  # late interrupt: back to COLLECTING
    call.final("What?")
    call.model([])
    again = call.last_say()
    assert again.text == say.text and again.stretch_id != say.stretch_id
    call.hear(again.text)
    assert call.session.state is State.READ_BACK
    call.say("Yes.")
    assert _results(call.model([Confirm(2)])) == [(True, "confirmed")]


def test_interrupt_after_the_speech_end_goes_back_and_repeats(call):
    _to_heard(call)
    call.interrupt()
    assert call.session.state is State.COLLECTING
    assert call.session.state_version is None
    assert len(call.says(SpeechKind.READ_BACK)) == 1
    call.final("Sorry?")
    assert _results(call.model([Confirm(2)])) == [(False, "no quote has been heard in full")]
    assert len(call.says(SpeechKind.READ_BACK)) == 2


def test_interrupt_after_further_speech_does_not_demote(call):
    _to_heard(call)
    call.say("How long does it take?")
    call.model([], reply="About three hours.")
    call.hear("About three hours.")
    call.interrupt()
    assert call.session.state is State.READ_BACK


def test_mismatch_sends_nothing_until_off_then_repeats(call):
    say = _to_read_back(call)
    assert call.played("something that was never sent") == []
    assert call.played(say.text) == []
    assert call.session.pending_read_back == 2
    assert len(call.says(SpeechKind.READ_BACK)) == 1
    out = call.agent_off()
    assert call.session.state is State.COLLECTING
    again = [e for e in out if isinstance(e, Say)]
    assert [e.kind for e in again] == [SpeechKind.READ_BACK]
    assert call.session.pending_read_back == 2
    call.hear(again[0].text)
    assert call.session.state is State.READ_BACK


def test_watchdog_clears_and_repeats(call):
    say = _to_read_back(call)
    call.played(say.text)  # played in full, but no agentSpeaking off ever arrives
    out = call.session.on_watchdog(say.stretch_id)
    assert call.session.state is State.COLLECTING
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.READ_BACK]
    assert call.session.pending_read_back == 2


def test_watchdog_for_an_ended_stretch_does_nothing(call):
    say = _to_heard(call)
    assert call.session.on_watchdog(say.stretch_id) == []
    assert call.session.state is State.READ_BACK


def test_two_failures_in_a_row_hand_off(call):
    say = _to_read_back(call)
    out = call.session.on_watchdog(say.stretch_id)
    again = next(e for e in out if isinstance(e, Say))
    out = call.session.on_watchdog(again.stretch_id)
    assert call.session.state is State.HANDOFF
    assert call.session.handoff_reason == "read_back_failed"
    line = next(e for e in out if isinstance(e, Say))
    assert (line.kind, line.text) == (SpeechKind.READ_BACK_FAILED, FAILED)
    assert not any(isinstance(e, EndCall) for e in out)
    call.effects += out
    assert call.hear(FAILED) == [EndCall("read_back_failed")]
    assert call.session.on_watchdog(line.stretch_id) == []  # the end is sent once


def test_two_failures_with_a_change_between_do_not_hand_off(call):
    say = _to_read_back(call)
    out = call.session.on_watchdog(say.stretch_id)
    again = next(e for e in out if isinstance(e, Say))
    call.talk_over("Make it the interior.", heard=again.text[:5])
    out = call.model([SetPackage("interior")])
    third = next(e for e in out if isinstance(e, Say))
    out = call.session.on_watchdog(third.stretch_id)
    assert call.session.state is State.COLLECTING
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.READ_BACK]


def test_interrupted_read_backs_do_not_count_as_failures(call):
    say = _to_read_back(call)
    for _ in range(3):
        call.talk_over("Hello?", heard=say.text[:5])
        call.model([])
        say = call.last_say()
    assert call.session.state is State.COLLECTING
    assert call.session.pending_read_back == 2


def test_a_promotion_resets_the_failure_count(call):
    say = _to_read_back(call)
    out = call.session.on_watchdog(say.stretch_id)
    again = next(e for e in out if isinstance(e, Say))
    call.effects += out
    call.hear(again.text)
    call.interrupt()  # late interrupt: read back again
    call.final("Sorry?")
    out = call.model([])
    third = next(e for e in out if isinstance(e, Say))
    call.session.on_watchdog(third.stretch_id)
    assert call.session.state is State.COLLECTING


def test_read_back_due_while_other_speech_plays_waits_for_its_off(call):
    # The price line and the add-on question each take the first read-back's
    # place, under the same conditions of rule 2: each waits for the off of
    # the speech before it.
    call.hear(OPENING)
    call.say("A sedan, full detail.")
    # The response completes the quote, so its reply text is not spoken (6.3);
    # the price answer is the speech the price line waits behind.
    out = call.model(
        [SetVehicleClass("sedan"), SetPackage("full"), SayPrice("pet_hair")], reply="Got it."
    )
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.PRICE]
    assert call.played(call.last_say().text) == []  # the stretch has not ended
    assert call.says(SpeechKind.PRICE_LINE) == []
    out = call.agent_off()
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.PRICE_LINE]
    assert call.session.price_line is PriceLine.ASKED
    assert call.session.add_on_offer is AddOnOffer.OPEN
    call.hear(call.last_say().text)
    # The answer's reply plays before the add-on question, which waits for its off.
    call.say("Sounds good.")
    out = call.model([], reply="Great.")
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.MODEL_REPLY]
    assert call.played("Great.") == []
    assert call.says(SpeechKind.ASK_ADD_ONS) == []
    out = call.agent_off()
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.ASK_ADD_ONS]
    assert call.session.price_line is PriceLine.SETTLED
    assert call.session.add_on_offer is AddOnOffer.ASKED
    call.hear(call.last_say().text)
    # The answer's reply plays before the read-back, which waits for its off.
    call.say("No, that's all.")
    out = call.model([], reply="Okay.")
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.MODEL_REPLY]
    assert call.session.pending_read_back is None
    assert call.played("Okay.") == []
    assert call.says(SpeechKind.READ_BACK) == []
    out = call.agent_off()
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.READ_BACK]
    assert call.session.state is State.COLLECTING  # that off did not promote it
    assert call.session.pending_read_back == 2


def test_a_read_back_overtaken_by_a_change_does_not_promote(call):
    say = _to_read_back(call)
    call.session.on_client_speaking_on()
    call.partial("Make it the interior")  # reported with no interrupt
    call.final("Make it the interior.")
    call.model([SetPackage("interior")])
    assert call.session.pending_read_back is None
    out = call.hear(say.text)  # the old read-back ends, played in full
    assert call.session.state is State.COLLECTING
    new = [e for e in out if isinstance(e, Say)]
    assert [e.kind for e in new] == [SpeechKind.READ_BACK] and "an interior detail" in new[0].text
    assert call.session.pending_read_back == 3


def test_confirm_with_a_stale_version_is_rejected(call):
    _to_heard(call)
    call.say("Yes.")
    assert _results(call.model([Confirm(1)])) == [
        (False, "that is not the version that was read back")
    ]
    assert call.session.state is State.READ_BACK


@pytest.mark.parametrize("version", [True, 2.0, "2", None])
def test_confirm_with_a_version_that_is_not_an_integer_is_rejected(call, version):
    _to_heard(call)
    call.say("Yes.")
    assert _results(call.model([Confirm(version)]))[0][0] is False
    assert call.session.snapshots == {}


def test_confirm_before_any_read_back_is_rejected(call):
    call.hear(OPENING)
    call.say("Yes.")
    assert _results(call.model([Confirm(0)])) == [(False, "no quote has been heard in full")]
    assert call.session.state is State.COLLECTING


def test_off_menu_request_speaks_the_fixed_line_and_changes_nothing(call):
    _to_heard(call)
    call.say("Can you do my boat?")
    before = (call.session.version, call.session.selection, call.session.state_version)
    out = call.model([DeclineOffMenu()])
    assert [(e.kind, e.text) for e in out if isinstance(e, Say)] == [
        (SpeechKind.OFF_MENU, OFF_MENU)
    ]
    assert (call.session.version, call.session.selection, call.session.state_version) == before
    assert call.session.state is State.READ_BACK


def test_proposal_outside_the_menu_is_rejected_and_later_ones_still_apply(call):
    call.hear(OPENING)
    call.say("A boat, full detail.")
    out = call.model([SetVehicleClass("boat"), SetPackage("full"), object()])
    assert _results(out) == [
        (False, "id is not in the menu"),
        (True, "changed"),
        (False, "unknown proposal"),
    ]
    assert call.session.version == 1


def test_model_result_for_an_older_turn_is_discarded_whole(call):
    call.hear(OPENING)
    call.say("A sedan.")
    call.say("No, an SUV.")
    out = call.model([SetVehicleClass("sedan")], reply="A sedan, got it.", turn=1)
    assert out == []
    assert call.session.version == 0


def test_a_second_result_for_the_same_turn_is_discarded(call):
    call.hear(OPENING)
    call.say("A sedan.")
    call.model([SetVehicleClass("sedan")])
    assert call.model([SetPackage("full")]) == []
    assert call.session.version == 1


def test_talking_over_the_acknowledgement_of_a_change_drops_what_was_queued_behind_it(call):
    """6.3, revision 29: the acknowledgement is a stretch of its own, so a
    caller who talks over it is never asked the package question that waited
    behind it. The next response that changes nothing asks it, and nothing is
    acknowledged twice."""
    call.hear(OPENING)
    call.say("An SUV.")
    call.model([SetVehicleClass("suv")], reply="Got it, an SUV. Which package would you like?")
    assert call.last_say().kind is SpeechKind.CHANGE_ACKNOWLEDGED
    assert call.says(SpeechKind.ASK_PACKAGE) == []  # it waits behind the acknowledgement
    call.talk_over("What do you have?", heard="Got it,")
    assert call.says(SpeechKind.ASK_PACKAGE) == []  # dropped with the interrupt
    assert call.session.selection.vehicle_class == "suv"  # the change stands
    call.model([])
    assert [s.kind for s in call.says(SpeechKind.ASK_PACKAGE)] == [SpeechKind.ASK_PACKAGE]
    assert len(call.says(SpeechKind.CHANGE_ACKNOWLEDGED)) == 1
    assert call.says(SpeechKind.MODEL_REPLY) == []


def test_interrupt_abandons_the_model_request_and_queued_speech(call):
    call.hear(OPENING)
    call.say("A sedan.")
    # An accepted change is acknowledged first (6.3, revision 29), so the
    # off-menu line waits behind the acknowledgement.
    call.model([SetVehicleClass("sedan"), DeclineOffMenu()], reply="One moment.")
    assert call.last_say().kind is SpeechKind.CHANGE_ACKNOWLEDGED
    turn = call.session.turn
    call.talk_over("Full detail.")
    assert call.session.turn == turn + 2  # the interrupt and the final prompt
    out = call.model([SetVehicleClass("sedan")], turn=turn + 1)
    assert out == []
    assert call.says(SpeechKind.OFF_MENU) == []  # the queued line was dropped


def test_model_hand_off(call):
    # 6.6: `cannot_understand` ends the call with the cannot-help line, and
    # the end message follows that line's speech end.
    call.hear(OPENING)
    call.say("Let me talk to someone.")
    out = call.model([RequestHandoff("cannot_understand"), SetVehicleClass("sedan")], reply="Sure.")
    assert _results(out) == [(True, "hand-off started"), (False, "the call is being handed off")]
    assert [(e.kind, e.text) for e in out if isinstance(e, Say)] == [
        (SpeechKind.CANNOT_HELP, CANNOT_HELP)
    ]
    assert not any(isinstance(e, EndCall) for e in out)
    assert call.session.state is State.HANDOFF
    assert call.session.version == 0
    assert call.says(SpeechKind.MODEL_REPLY) == []
    assert call.hear(CANNOT_HELP) == [EndCall("cannot_understand")]


@pytest.mark.parametrize("reason", ["agent_unavailable", "read_back_failed", "", None, 3])
def test_model_cannot_use_a_reason_reserved_for_the_session(call, reason):
    call.hear(OPENING)
    call.say("Help.")
    out = call.model([RequestHandoff(reason)])
    assert _results(out) == [(False, "unknown hand-off reason")]
    assert call.session.state is State.COLLECTING


def test_nothing_happens_after_hand_off(call):
    call.hear(OPENING)
    call.say("I give up.")
    call.model([RequestHandoff("cannot_understand")])
    assert call.say("Hello?") == []
    # 6.6: the end message follows the closing line, also when the caller
    # talks over it. Nothing else happens.
    assert call.interrupt() == [EndCall("cannot_understand")]
    assert call.interrupt() == []
    assert call.model([SetVehicleClass("sedan")]) == []
    assert call.session.state is State.HANDOFF


def test_closed_connection_ends_the_call(call):
    say = _to_read_back(call)
    assert call.session.on_closed() == []
    assert call.session.state is State.ENDED
    assert call.hear(say.text) == []
    assert call.say("Yes.") == []
    assert call.model([Confirm(2)]) == []
    assert call.session.state is State.ENDED
    assert call.session.snapshots == {}


def test_a_second_confirm_after_confirmation_is_rejected(call):
    _to_heard(call)
    call.say("Yes.")
    call.model([Confirm(2)])
    call.say("Yes, I said yes.")
    assert _results(call.model([Confirm(2)])) == [(False, "no quote has been heard in full")]
    assert list(call.session.snapshots) == [2]


def test_read_back_waits_for_the_model_result_of_a_prompt_heard_during_speech(call):
    say = _to_read_back(call)
    call.talk_over("What does full include?", heard=say.text[:5])
    call.model([], reply="Inside and out.")
    assert call.last_say().kind is SpeechKind.MODEL_REPLY
    call.client("on")  # the caller speaks over the reply and Twilio does not interrupt
    call.final("Just the interior.")
    assert call.hear("Inside and out.") == []  # a model result is due: nothing is sent yet
    out = call.model([SetPackage("interior")])
    new = [e for e in out if isinstance(e, Say)]
    assert [e.kind for e in new] == [SpeechKind.READ_BACK] and "an interior detail" in new[0].text


def test_hand_off_drops_speech_still_waiting_to_be_sent(call):
    say = _to_read_back(call)
    out = call.session.on_watchdog(say.stretch_id)
    again = next(e for e in out if isinstance(e, Say))
    call.final("How long does it take?")  # heard during the repeat, no interrupt
    call.model([], reply="About three hours.")
    out = call.session.on_watchdog(again.stretch_id)
    assert [(e.kind, e.text) for e in out if isinstance(e, Say)] == [
        (SpeechKind.READ_BACK_FAILED, FAILED)
    ]
    call.effects += out
    call.hear(FAILED)
    assert call.says(SpeechKind.MODEL_REPLY) == []


def test_caller_talking_over_the_hand_off_line_ends_the_call(call):
    say = _to_read_back(call)
    out = call.session.on_watchdog(say.stretch_id)
    again = next(e for e in out if isinstance(e, Say))
    out = call.session.on_watchdog(again.stretch_id)
    line = next(e for e in out if isinstance(e, Say))
    assert line.kind is SpeechKind.READ_BACK_FAILED
    turn = call.session.turn
    call.client("on")
    call.agent_off()
    call.played(FAILED[:6])
    assert call.interrupt() == [EndCall("read_back_failed")]
    assert call.session.turn == turn
    assert call.session.state is State.HANDOFF
    assert call.session.on_watchdog(line.stretch_id) == []


def test_a_partial_prompt_keeps_the_read_back_waiting_for_the_final(call):
    say = _to_read_back(call)
    call.talk_over("Wait.", heard=say.text[:5])
    call.model([], reply="Sure.")
    call.client("on")
    call.partial("Add")  # the caller is still speaking; Twilio does not interrupt
    assert call.hear("Sure.") == []
    call.client("off")
    call.final("Just the interior.")
    out = call.model([SetPackage("interior")])
    assert [e.kind for e in out if isinstance(e, Say)] == [SpeechKind.READ_BACK]


def test_model_result_after_the_connection_closed_is_ignored(call):
    call.hear(OPENING)
    call.say("A sedan, full detail.")
    call.session.on_closed()
    assert call.model([SetVehicleClass("sedan"), SetPackage("full")], reply="Got it.") == []
    assert call.session.version == 0


@pytest.mark.parametrize("reply", ["", "   ", "\n"])
def test_a_blank_model_reply_is_not_spoken(call, reply):
    call.hear(OPENING)
    call.say("Hmm.")
    out = call.model([], reply=reply)
    # Only the next question (6.3): no vehicle class yet.
    assert [s.kind for s in out if isinstance(s, Say)] == [SpeechKind.ASK_VEHICLE]


@pytest.mark.parametrize("reason", [["caller_asked"], {"caller_asked": 1}])
def test_an_unhashable_hand_off_reason_is_rejected(call, reason):
    call.hear(OPENING)
    call.say("Help.")
    assert _results(call.model([RequestHandoff(reason)])) == [(False, "unknown hand-off reason")]


# --- the add-on question (section 12 item 19) -----------------------------------------

# Hand-copied from 6.2 rule 2, "The price line" and "The add-on question"
# (revision 33), with the sample menu's amounts for a sedan.
PRICE_SEDAN_FULL = (
    "Got it. The full detail for your sedan is one hundred forty dollars. How does that sound?"
)
EXTRAS_SEDAN_FULL = (
    "We also have a few extras that go with the full detail: pet hair removal, "
    "clay bar and wax, and odor treatment. Would you like to hear about any of those, "
    "or keep it at one hundred forty dollars?"
)


def _kinds(effects) -> list[SpeechKind]:
    return [e.kind for e in effects if isinstance(e, Say)]


def _sent(call) -> list[Say]:
    return [e for e in call.effects if isinstance(e, Say)]


def _answer(call, proposals, reply=None) -> list[SpeechKind]:
    """The model's answer applied, and each line it sends heard in turn, as in
    a call: the kinds of every line the answer caused, in the order sent."""
    start = len(_sent(call))
    call.model(proposals, reply)
    heard = start
    while heard < len(_sent(call)):
        call.hear(_sent(call)[heard].text)
        heard += 1
    return [say.kind for say in _sent(call)[start:]]


def _heard_question(call) -> Say:
    """The add-on question sent and heard in full: the offer is asked."""
    question = _to_add_on_question(call)
    call.hear(question.text)
    assert call.session.add_on_offer is AddOnOffer.ASKED
    return question


def test_a_complete_quote_hears_the_add_on_question_in_the_read_backs_place(call, menu):
    # 19 (a)
    price = _to_price_line(call)
    assert price.text == PRICE_SEDAN_FULL
    assert call.session.price_line is PriceLine.ASKED
    assert call.session.add_on_offer is AddOnOffer.OPEN
    assert call.session.view[-1] == PriceLineSpoken(SelectionView("sedan", "full", ()))
    assert call.says(SpeechKind.ASK_ADD_ONS) == []
    call.hear(price.text)
    assert call.says(SpeechKind.ASK_ADD_ONS) == []  # it waits for the caller's answer
    call.say("Sounds good.")
    assert call.session.price_line is PriceLine.ASKED  # its result is still due
    out = call.model([])
    assert _kinds(out) == [SpeechKind.ASK_ADD_ONS]
    assert call.last_say().text == EXTRAS_SEDAN_FULL
    assert call.says(SpeechKind.READ_BACK) == []
    assert call.session.pending_read_back is None
    assert call.session.price_line is PriceLine.SETTLED
    assert call.session.add_on_offer is AddOnOffer.ASKED
    # The offer list of the package, in its own order, not the menu's.
    assert call.session.view[-1] == AddOnsOffered(menu.add_on_offers["full"])


def _spoken_through(call, out):
    """The kinds one response speaks, each line heard in full before the next."""
    kinds = []
    while says := [e for e in out if isinstance(e, Say)]:
        kinds += [s.kind for s in says]
        out = call.hear(says[-1].text)
    return kinds


@pytest.mark.parametrize(
    ("proposals", "reply", "before"),
    [
        ([], "Glad to hear it.", [SpeechKind.MODEL_REPLY]),
        ([], None, []),
        ([Confirm(1)], None, []),
        ([RequestHandoff("caller_asked")], None, [SpeechKind.NO_ONE_AVAILABLE]),
        ([DeclineOffMenu()], None, [SpeechKind.OFF_MENU]),
    ],
    ids=["reply-that-asks-nothing", "nothing", "rejected-confirm", "caller-asked", "off-menu"],
)
def test_the_price_line_is_not_a_gate(call, proposals, reply, before):
    """32 (b): whatever the answer to the price line, the add-on question is
    next, and nothing is confirmed."""
    price = _to_price_line(call)
    call.hear(price.text)
    call.say("Yes.")
    sent = _spoken_through(call, call.model(proposals, reply))
    assert sent == [*before, SpeechKind.ASK_ADD_ONS]
    assert call.session.state is State.COLLECTING
    assert call.session.price_line is PriceLine.SETTLED
    assert call.session.add_on_offer is AddOnOffer.ASKED
    assert call.session.snapshots == {}
    assert call.says(SpeechKind.READ_BACK) == []


def test_a_yes_to_the_add_on_question_confirms_nothing(call):
    """Between the price line and the first read-back no quote has been read,
    so a `confirm` there is rejected and the read-back is spoken. Since
    revision 34 the reply beside it is not: it says something was confirmed."""
    _heard_question(call)
    call.say("Yes.")
    reply = "Great, you're all set."
    sent = _spoken_through(call, call.model([Confirm(call.session.version)], reply))
    assert sent == [SpeechKind.READ_BACK]
    assert not any(isinstance(e, ModelReply) and e.text == reply for e in call.session.view)
    assert call.session.snapshots == {}
    # The read-back has now been heard in full: only a yes after it confirms.
    assert call.session.state is State.READ_BACK
    call.say("Yes.")
    call.model([Confirm(call.session.version)])
    assert call.session.state is State.CONFIRMED


def test_no_read_back_until_the_callers_next_turn_is_applied(call):
    # 19 (a), and (b): while that turn's result is due, nothing settles.
    _heard_question(call)
    assert call.says(SpeechKind.READ_BACK) == []
    call.say("No, that's all.")
    assert call.session.add_on_offer is AddOnOffer.ASKED
    assert call.says(SpeechKind.READ_BACK) == []
    out = call.model([])
    assert _kinds(out) == [SpeechKind.READ_BACK]
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.session.pending_read_back == 2


@pytest.mark.parametrize(
    ("held", "price", "offered", "question"),
    [
        (
            ["clay_wax"],
            "Got it. The full detail for your sedan is one hundred forty dollars. "
            "Clay bar and wax is sixty dollars. That's two hundred dollars so far. "
            "How does that sound?",
            ("pet_hair", "odor_treatment"),
            "We also have a few extras that go with the full detail: pet hair removal "
            "and odor treatment. Would you like to hear about any of those, or keep it "
            "at two hundred dollars?",
        ),
        (
            # Engine bay cleaning is on no list for the full detail: it is
            # priced and held all the same, and never offered.
            ["pet_hair", "engine_bay", "clay_wax"],
            "Got it. The full detail for your sedan is one hundred forty dollars. "
            "Pet hair removal is thirty dollars. Engine bay cleaning is thirty five "
            "dollars. Clay bar and wax is sixty dollars. That's two hundred sixty five "
            "dollars so far. How does that sound?",
            ("odor_treatment",),
            "We also have one extra that goes with the full detail: odor treatment. "
            "Would you like to hear about that, or keep it at two hundred sixty five "
            "dollars?",
        ),
    ],
    ids=["one-held", "one-left"],
)
def test_the_question_names_only_the_listed_add_ons_the_selection_does_not_hold(
    call, held, price, offered, question
):
    # 19 (a), 32 (a) and (c)
    call.hear(OPENING)
    call.say("A sedan, full detail, with some add-ons.")
    out = call.model([SetVehicleClass("sedan"), SetPackage("full"), *map(AddAddOn, held)])
    assert _kinds(out) == [SpeechKind.PRICE_LINE]
    assert call.last_say().text == price
    in_menu_order = tuple(i.id for i in call.session._menu.add_ons if i.id in held)
    assert call.session.view[-1] == PriceLineSpoken(SelectionView("sedan", "full", in_menu_order))
    call.hear(price)
    call.say("Okay.")
    out = call.model([])
    assert _kinds(out) == [SpeechKind.ASK_ADD_ONS]
    assert call.last_say().text == question
    assert call.session.view[-1] == AddOnsOffered(offered)


def test_a_selection_holding_every_listed_add_on_gets_the_read_back_alone(call, menu):
    # 19 (a), 32 (c): nothing is left to offer, so no price line comes before
    # the read-back, which says every amount and asks.
    call.hear(OPENING)
    call.say("A sedan, full detail, with the three extras.")
    listed = menu.add_on_offers["full"]
    out = call.model([SetVehicleClass("sedan"), SetPackage("full"), *map(AddAddOn, listed)])
    assert _kinds(out) == [SpeechKind.READ_BACK]
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.session.price_line is PriceLine.SETTLED


def test_a_package_with_an_empty_offer_list_gets_the_read_back_alone(raw_menu):
    # 32 (c): the menu has add-ons, and none goes with this package.
    raw_menu["add_on_offers"]["full"] = []
    call = Call(parse_menu(json.dumps(raw_menu)))
    call.hear(OPENING)
    call.say("A sedan, full detail.")
    out = call.model([SetVehicleClass("sedan"), SetPackage("full")])
    assert _kinds(out) == [SpeechKind.READ_BACK]
    assert call.says(SpeechKind.PRICE_LINE) == [] and call.says(SpeechKind.ASK_ADD_ONS) == []
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.session.price_line is PriceLine.SETTLED


def test_a_menu_with_no_add_ons_gets_no_question(raw_menu):
    # 19 (a)
    raw_menu["add_ons"] = []
    raw_menu["add_on_price_cents"] = {}
    raw_menu["add_on_offers"] = {package: [] for package in raw_menu["add_on_offers"]}
    call = Call(parse_menu(json.dumps(raw_menu)))
    call.hear(OPENING)
    call.say("A sedan, full detail.")
    out = call.model([SetVehicleClass("sedan"), SetPackage("full")])
    assert _kinds(out) == [SpeechKind.READ_BACK]
    assert call.says(SpeechKind.PRICE_LINE) == [] and call.says(SpeechKind.ASK_ADD_ONS) == []


def test_a_turn_begun_by_an_interrupt_during_the_question_settles_it(call):
    # 19 (b): the caller talks over the question; that turn's result settles it.
    question = _to_add_on_question(call)
    call.talk_over("No thanks.", heard=question.text[:10])
    assert call.session.add_on_offer is AddOnOffer.ASKED  # its result is still due
    out = call.model([])
    assert _kinds(out) == [SpeechKind.READ_BACK]
    assert call.session.add_on_offer is AddOnOffer.SETTLED


def test_the_model_failure_wait_ending_for_an_answer_settles_it(call):
    # 19 (b): the first failure retries and the wait goes on; the second ends it.
    _heard_question(call)
    call.say("No, that's all.")
    turn = call.session.turn
    call.effects += call.session.on_model_failure(turn, 1)
    assert call.session.add_on_offer is AddOnOffer.ASKED
    call.effects += call.session.on_model_failure(turn, 2)
    assert call.session.state is State.HANDOFF
    assert call.session.add_on_offer is AddOnOffer.SETTLED


def test_an_interrupt_that_abandons_the_answers_request_settles_it(call):
    # 19 (b): the request for the answer is abandoned; the read-back then
    # waits for the utterance the interrupt opened.
    _heard_question(call)
    call.say("No, that's all.")
    out = call.session.on_model_failure(call.session.turn, 1)
    call.effects += out
    (wait,) = [e for e in out if isinstance(e, Say)]
    assert wait.kind is SpeechKind.ONE_MOMENT
    call.talk_over("Hello?", heard="One")
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.says(SpeechKind.READ_BACK) == []  # the new turn's result is due
    out = call.model([])
    assert _kinds(out) == [SpeechKind.READ_BACK]


def test_an_interrupt_before_the_question_leaves_the_offer_open(call):
    # 19 (b): an interrupt that abandons a request settles only a line that
    # was asked. Before the price line, both stay open and are asked later.
    call.hear(OPENING)
    call.say("A sedan.")
    out = call.session.on_model_failure(call.session.turn, 1)
    call.effects += out
    (wait,) = [e for e in out if isinstance(e, Say)]
    call.talk_over("A sedan, full detail.", heard=wait.text[:3])
    assert call.session.add_on_offer is AddOnOffer.OPEN
    assert call.session.price_line is PriceLine.OPEN
    out = call.model([SetVehicleClass("sedan"), SetPackage("full")])
    assert _kinds(out) == [SpeechKind.PRICE_LINE]
    assert call.session.price_line is PriceLine.ASKED
    assert call.session.add_on_offer is AddOnOffer.OPEN


def test_nothing_else_settles_the_offer(call):
    # 19 (b): speech events for the question, a partial prompt, the caller's
    # activity and a model result still due leave it asked.
    question = _to_add_on_question(call)
    call.played(question.text)
    call.agent_off()
    call.client("on")
    call.partial("No")
    call.client("off")
    assert call.session.add_on_offer is AddOnOffer.ASKED
    call.final("No, that's all.")
    assert call.session.add_on_offer is AddOnOffer.ASKED
    assert call.says(SpeechKind.READ_BACK) == []


def test_the_question_is_asked_once_per_call(call):
    # 19 (c)
    say = _to_read_back(call)
    call.hear(say.text)
    call.say("Actually, make it the exterior detail.")
    out = call.model([SetPackage("exterior")])
    assert _kinds(out) == [SpeechKind.READ_BACK]
    assert len(call.says(SpeechKind.ASK_ADD_ONS)) == 1


def test_speech_recorded_by_kind_alone_must_be_a_fixed_line(call):
    # The add-on question and the price line are each recorded as their own
    # event, so the note can name what was said; a fixed line is recorded by
    # its kind.
    with pytest.raises(ValueError):
        call.session._say(SpeechKind.ASK_ADD_ONS, "We also have things.")
    with pytest.raises(ValueError):
        call.session._say(SpeechKind.PRICE_LINE, "Got it.")
    with pytest.raises(ValueError):
        call.session._say(SpeechKind.ONE_MOMENT, "One moment.", AddOnsOffered(()))
    with pytest.raises(ValueError):
        spoken = PriceLineSpoken(SelectionView("sedan", "full", ()))
        call.session._say(SpeechKind.ONE_MOMENT, "One moment.", spoken)


# --- a price question at the add-on question (6.3, the add-on price line) -------------
# Revision 21's price-only answer and its follow-up are retired (6.2 rule 2):
# every model result settles the offer, and the add-on price line asks.


def test_a_price_question_for_two_add_ons_gets_one_line_and_no_separate_answers(call):
    _heard_question(call)
    call.say("How much are pet hair and the clay bar?")
    kinds = _answer(call, [SayPrice("pet_hair"), SayPrice("clay_wax")])
    assert kinds == [SpeechKind.ADD_ON_PRICE_LINE]
    assert call.last_say().text.endswith("Would you like to add any of those?")
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.session.add_on_price_question == ("pet_hair", "clay_wax")
    assert call.says(SpeechKind.READ_BACK) == []
    call.say("No, that's all.")
    assert _answer(call, []) == [SpeechKind.READ_BACK]
    assert call.session.add_on_price_question == ()


def test_a_price_question_for_one_add_on_asks_whether_to_include_it(call):
    _heard_question(call)
    call.say("How much is pet hair?")
    assert _answer(call, [SayPrice("pet_hair")]) == [SpeechKind.ADD_ON_PRICE_LINE]
    assert call.last_say().text.endswith("Would you like me to include that?")
    assert call.session.add_on_offer is AddOnOffer.SETTLED


def test_the_reply_beside_the_add_on_price_line_is_not_spoken(call):
    _heard_question(call)
    call.say("How much is pet hair?")
    kinds = _answer(call, [SayPrice("pet_hair")], reply="Sure. Anything else?")
    assert kinds == [SpeechKind.ADD_ON_PRICE_LINE]


def test_a_second_price_question_gets_a_line_of_its_own(call):
    _heard_question(call)
    call.say("How much is pet hair?")
    assert _answer(call, [SayPrice("pet_hair")]) == [SpeechKind.ADD_ON_PRICE_LINE]
    call.say("And the odor treatment?")
    assert _answer(call, [SayPrice("odor_treatment")]) == [SpeechKind.ADD_ON_PRICE_LINE]
    assert call.session.add_on_price_question == ("odor_treatment",)
    assert call.says(SpeechKind.READ_BACK) == []


def _sedan_full_engine_bay_at_the_question(call):
    call.hear(OPENING)
    call.say("A sedan, full detail, engine bay cleaning.")
    call.model([SetVehicleClass("sedan"), SetPackage("full"), AddAddOn("engine_bay")])
    call.hear(call.last_say().text)  # the price line
    call.say("Okay.")
    call.model([])
    call.hear(call.last_say().text)  # the add-on question
    assert call.session.add_on_offer is AddOnOffer.ASKED
    call.say("Hmm.")


@pytest.mark.parametrize(
    "proposals",
    [
        [SayPrice("full")],
        [SayPrice("engine_bay")],
        [SetVehicleClass("boat"), Confirm(2)],
    ],
    ids=["package-price", "held-add-on-price", "only-rejected"],
)
def test_an_answer_about_no_new_add_on_settles_the_offer_and_gets_the_read_back(call, proposals):
    _sedan_full_engine_bay_at_the_question(call)
    kinds = _answer(call, proposals)
    assert SpeechKind.ADD_ON_PRICE_LINE not in kinds
    assert kinds[-1] is SpeechKind.READ_BACK
    assert call.session.add_on_offer is AddOnOffer.SETTLED


def test_a_held_add_on_gets_its_plain_price_and_a_new_one_the_add_on_price_line(call):
    _sedan_full_engine_bay_at_the_question(call)
    kinds = _answer(call, [SayPrice("engine_bay"), SayPrice("pet_hair")])
    assert kinds == [SpeechKind.PRICE, SpeechKind.ADD_ON_PRICE_LINE]
    assert call.session.add_on_price_question == ("pet_hair",)
    assert call.session.add_on_offer is AddOnOffer.SETTLED
