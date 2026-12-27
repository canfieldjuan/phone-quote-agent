"""Contract section 12 item 31, part A (revision 32): what the caller hears at
the end of a quote, a caller who asks for a person, and how a call ends. The
real call session with the production fixed lines, driven message by message."""

from pathlib import Path

import pytest

from phone_quote_agent.amounts import amount_words
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_view import (
    FixedLineSpoken,
    ModelReply,
    ProposalOutcome,
    QuoteConfirmed,
    Reason,
)
from phone_quote_agent.opening import opening_line
from phone_quote_agent.session import (
    AddAddOn,
    AddOnOffer,
    CallSession,
    Confirm,
    DeclineOffMenu,
    EndCall,
    PriceLine,
    RemoveAddOn,
    RequestHandoff,
    RequestModel,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    SpeechKind,
    State,
    Timing,
)
from phone_quote_agent.spoken_lines import all_set_line, confirmation_line

MENU = load_menu(Path(__file__).resolve().parent.parent / "config" / "menu.json")
ALL_SET = all_set_line(MENU.business_name)
K = SpeechKind


class Call:
    def __init__(self):
        self.session = CallSession("CA-test", MENU, FIXED_LINES, Timing(reply_deadline_seconds=4.0))
        self.session.start()
        self.sent: list[Say] = []
        self.effects: list = []
        self.hear(opening_line(MENU.business_name))

    def _take(self, effects):
        self.effects += effects
        self.sent += [e for e in effects if isinstance(e, Say)]
        return effects

    def hear(self, text):
        self._take(self.session.on_tokens_played(text))
        return self._take(self.session.on_agent_speaking_off())

    def ask(self, caller_text="Okay."):
        self._take(self.session.on_client_speaking_on())
        self._take(self.session.on_prompt(caller_text, last=True))

    def answer(self, proposals, reply=None):
        """The model's answer applied; returns what it sent, nothing heard yet."""
        before = len(self.sent)
        self._take(self.session.on_model_result(self.session.turn, 1, proposals, reply))
        return self.sent[before:]

    def turn(self, proposals, reply=None, caller_text="Okay."):
        """One caller turn answered by the model; every line it causes is heard."""
        self.ask(caller_text)
        before = len(self.sent)
        self.answer(proposals, reply)
        heard = before
        while heard < len(self.sent):
            self.hear(self.sent[heard].text)
            heard += 1
        return self.sent[before:]

    def ends(self):
        return [e for e in self.effects if isinstance(e, EndCall)]

    def results(self, n):
        outcomes = [e for e in self.session.view if isinstance(e, ProposalOutcome)]
        return [(o.accepted, o.reason) for o in outcomes[-n:]]

    # States of the table.
    def vehicle_only(self):
        self.turn([SetVehicleClass("suv")])
        return self

    def at_price_line(self):
        self.turn([SetVehicleClass("suv"), SetPackage("exterior")])
        assert self.session.price_line is PriceLine.ASKED
        return self

    def at_add_on_question(self):
        self.at_price_line()
        self.turn([])
        assert self.session.add_on_offer is AddOnOffer.ASKED
        return self

    def read_back(self, add_on="clay_wax"):
        """The test call's quote, read back in full: an SUV exterior detail
        with clay bar and wax."""
        self.at_add_on_question()
        if add_on:
            # 6.3: its price is told first, and their yes adds it.
            assert kinds(self.turn([AddAddOn(add_on)])) == [K.ADD_ON_PRICE_LINE]
        self.turn([AddAddOn(add_on)] if add_on else [])
        assert self.session.state is State.READ_BACK
        return self.session.version

    def confirmed(self):
        version = self.read_back()
        self.turn([Confirm(version)])
        assert self.session.state is State.CONFIRMED
        return version


def kinds(says):
    return [s.kind for s in says]


# --- (a) the confirmation line -----------------------------------------------------


def test_a_confirmation_is_answered_at_once_with_the_test_calls_line():
    call = Call()
    version = call.read_back()
    requests = len([e for e in call.effects if isinstance(e, RequestModel)])
    call.ask("That sounds about right.")
    says = call.answer([Confirm(version)])
    # Sent with no further caller turn and no further model request.
    assert [(s.kind, s.text) for s in says] == [
        (
            K.CONFIRMATION,
            "Your quote is confirmed at one hundred fifty dollars. "
            "Would you like to change anything, or are you all set?",
        )
    ]
    assert len([e for e in call.effects if isinstance(e, RequestModel)]) == requests + 1
    assert call.session.state is State.CONFIRMED


@pytest.mark.parametrize(("add_on", "cents"), [("clay_wax", 15000), (None, 7500)])
def test_its_amount_is_the_snapshots_total(add_on, cents):
    call = Call()
    version = call.read_back(add_on)
    [line] = call.turn([Confirm(version)])
    assert call.session.snapshots[version].total_cents == cents
    assert line.text == confirmation_line(cents)
    assert amount_words(cents) in line.text


def test_the_amount_is_read_from_the_snapshot_and_not_the_quote_form():
    # The line is built when the response has been applied. The snapshot is the
    # one thing that holds the confirmed total, so a snapshot with another total
    # must change the line.
    call = Call()
    version = call.read_back()
    call.ask()
    original = call.session._confirm

    def confirm_then_reprice(v, plan):
        result = original(v, plan)
        snapshot = call.session.snapshots[version]
        call.session.snapshots[version] = type(snapshot)(
            snapshot.call_sid,
            snapshot.version,
            snapshot.selection,
            snapshot.lines,
            12300,
            snapshot.menu_version,
        )
        return result

    call.session._confirm = confirm_then_reprice
    [line] = call.answer([Confirm(version)])
    assert line.text == confirmation_line(12300)


def test_a_price_answer_of_the_same_response_comes_first_and_the_line_last():
    call = Call()
    version = call.read_back()
    # A plain price answer: the package's, or an add-on's the quote holds.
    says = call.turn([Confirm(version), SayPrice("exterior")])
    assert kinds(says) == [K.PRICE, K.CONFIRMATION]
    says = Call()
    version = says.read_back()
    assert kinds(says.turn([SayPrice("clay_wax"), Confirm(version)])) == [K.PRICE, K.CONFIRMATION]


# --- (b) its reply text ---------------------------------------------------------------


def test_the_confirming_responses_reply_is_not_spoken_or_recorded():
    call = Call()
    version = call.read_back()
    says = call.turn([Confirm(version)], "Great, that is 150 dollars, all confirmed!")
    # No word of the reply, and no neutral line for the amount in it.
    assert kinds(says) == [K.CONFIRMATION]
    view = call.session.view
    assert QuoteConfirmed(version) in view
    assert not [e for e in view if isinstance(e, ModelReply) and e.turn == call.session.turn]
    assert FixedLineSpoken("neutral") not in view


def test_a_later_reply_in_confirmed_is_spoken_and_recorded():
    call = Call()
    call.confirmed()
    says = call.turn([], "You're welcome.")
    assert [(s.kind, s.text) for s in says] == [(K.MODEL_REPLY, "You're welcome.")]
    assert ModelReply(call.session.turn, "You're welcome.") in call.session.view
    assert call.session.state is State.CONFIRMED


# --- (c) when it is not spoken --------------------------------------------------------


def test_a_rejected_confirm_speaks_no_confirmation_line():
    call = Call()
    version = call.read_back()
    for bad in (version + 1, version - 1):  # never read; stale
        assert K.CONFIRMATION not in kinds(call.turn([Confirm(bad)]))
    # A caller who began before the read-back's speech end.
    early = Call()
    early.at_add_on_question()
    early.ask()
    [read] = early.answer([])
    early.session.on_client_speaking_on()  # begins while the read-back plays
    early.hear(read.text)
    early._take(early.session.on_prompt("Yes.", last=True))
    says = early.answer([Confirm(early.session.version)])
    assert early.results(1) == [(False, Reason.CALLER_BEGAN_EARLY)]
    assert kinds(says) == [K.CONFIRM_QUESTION]
    assert early.session.snapshots == {}


def test_a_change_after_the_confirm_cancels_it_and_speaks_no_line():
    call = Call()
    version = call.read_back()
    says = call.turn([Confirm(version), RemoveAddOn("clay_wax")])
    assert K.CONFIRMATION not in kinds(says)
    assert kinds(says) == [K.READ_BACK]
    assert call.session.state is State.READ_BACK
    assert call.session.version == version + 1


def test_confirm_beside_cannot_understand_speaks_only_the_closing_line():
    call = Call()
    version = call.read_back()
    says = call.turn([Confirm(version), RequestHandoff("cannot_understand")])
    assert [(s.kind, s.text) for s in says] == [(K.CANNOT_HELP, FIXED_LINES.cannot_help)]
    assert call.session.state is State.HANDOFF


def test_confirm_beside_caller_asked_speaks_the_answer_and_then_the_line():
    for proposals in (
        lambda v: [Confirm(v), RequestHandoff("caller_asked")],
        lambda v: [RequestHandoff("caller_asked"), Confirm(v)],
    ):
        call = Call()
        version = call.read_back()
        says = call.turn(proposals(version), "Sure, let me get someone.")
        assert kinds(says) == [K.NO_ONE_AVAILABLE, K.CONFIRMATION]
        assert call.session.state is State.CONFIRMED


# --- (d) again after a change ---------------------------------------------------------


def test_a_second_confirmation_speaks_the_line_with_the_second_total():
    call = Call()
    first = call.confirmed()
    first_snapshot = call.session.snapshots[first]
    assert kinds(call.turn([AddAddOn("pet_hair")])) == [K.ADD_ON_PRICE_LINE]
    assert call.session.state is State.CONFIRMED  # the confirmed quote stands
    assert kinds(call.turn([AddAddOn("pet_hair")])) == [K.READ_BACK]
    second = call.session.version
    [line] = call.turn([Confirm(second)])
    assert line.text == confirmation_line(19000)
    assert call.session.snapshots[first] is first_snapshot
    assert call.session.snapshots[second].total_cents == 19000
    confirmations = [e for e in call.session.view if isinstance(e, QuoteConfirmed)]
    assert confirmations == [QuoteConfirmed(first), QuoteConfirmed(second)]


@pytest.mark.parametrize("how", ["interrupt", "not played in full"])
def test_the_line_cut_short_leaves_the_confirmation_and_is_not_sent_again(how):
    call = Call()
    version = call.read_back()
    call.ask()
    [line] = call.answer([Confirm(version)])
    if how == "interrupt":
        after = call._take(call.session.on_interrupt())
    else:
        call._take(call.session.on_tokens_played(line.text[:20]))
        after = call._take(call.session.on_agent_speaking_off())
    assert not [e for e in after if isinstance(e, Say)]
    assert call.session.state is State.CONFIRMED
    assert call.session.state_version == version
    assert len([s for s in call.sent if s.kind is K.CONFIRMATION]) == 1


# --- (d2) no silence --------------------------------------------------------------------


def test_a_second_yes_after_a_confirmation_hears_the_all_set_line():
    call = Call()
    version = call.confirmed()
    snapshot = call.session.snapshots[version]
    says = call.turn([Confirm(version)])
    assert call.results(1) == [(False, Reason.NOTHING_HEARD)]
    assert [(s.kind, s.text) for s in says] == [(K.ALL_SET, ALL_SET)]
    assert MENU.business_name in ALL_SET and not any(ch.isdigit() for ch in ALL_SET)
    assert kinds(call.turn([])) == [K.ALL_SET]  # spoken for every such response
    assert call.session.state is State.CONFIRMED
    assert call.session.snapshots == {version: snapshot}
    assert call.ends() == []


def test_the_all_set_line_is_not_spoken_beside_other_speech_or_elsewhere():
    call = Call()
    call.confirmed()
    for proposals, reply in (
        ([], "You're welcome."),
        ([SayPrice("pet_hair")], None),
        ([RequestHandoff("caller_asked")], None),
        ([DeclineOffMenu()], None),
    ):
        assert K.ALL_SET not in kinds(call.turn(proposals, reply))
    # Not by the confirming response, and not in COLLECTING or READ_BACK.
    assert K.ALL_SET not in kinds(call.sent)
    other = Call()
    other.turn([])
    other.read_back()
    other.turn([])
    assert K.ALL_SET not in kinds(other.sent)


def test_the_confirm_question_then_an_eligible_yes_confirms():
    call = Call()
    version = call.read_back()
    says = call.turn([])
    assert [(s.kind, s.text) for s in says] == [(K.CONFIRM_QUESTION, FIXED_LINES.confirm_question)]
    assert (call.session.state, call.session.state_version) == (State.READ_BACK, version)
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]
    assert call.session.state is State.CONFIRMED


def test_the_confirm_question_is_not_spoken_beside_other_speech_or_elsewhere():
    call = Call()
    call.read_back()
    for proposals, reply in (
        ([], "It includes a hand wax."),
        ([SayPrice("exterior")], None),
        ([RequestHandoff("caller_asked")], None),
        ([DeclineOffMenu()], None),
    ):
        assert K.CONFIRM_QUESTION not in kinds(call.turn(proposals, reply))
        assert call.session.state is State.READ_BACK
    other = Call()
    other.turn([])
    other.confirmed()
    other.turn([])
    assert K.CONFIRM_QUESTION not in kinds(other.sent)


STATES = {
    "nothing selected": lambda call: None,
    "a vehicle class only": Call.vehicle_only,
    "the add-on question asked": Call.at_add_on_question,
    "READ_BACK": Call.read_back,
    "CONFIRMED": Call.confirmed,
}
RESPONSES = {
    "a reply alone": lambda v: ([], "Okay."),
    "nothing at all": lambda v: ([], None),
    "a confirm": lambda v: ([Confirm(v)], None),
    "caller_asked": lambda v: ([RequestHandoff("caller_asked")], None),
    "a lone decline_off_menu": lambda v: ([DeclineOffMenu()], None),
}


@pytest.mark.parametrize("response", sorted(RESPONSES))
@pytest.mark.parametrize("state", sorted(STATES))
def test_no_response_is_answered_with_silence(state, response):
    # The table of 6.3, walked through the real session: what is sent to be
    # spoken is counted from the session's own Say effects.
    call = Call()
    STATES[state](call)
    proposals, reply = RESPONSES[response](call.session.version)
    call.ask()
    says = call.answer(proposals, reply)
    assert len(says) >= 1, (state, response)
    assert call.session.state is not State.HANDOFF
    assert call.ends() == []


# --- (e) a caller who asks for a person -------------------------------------------------


@pytest.mark.parametrize(
    "state", ["nothing selected", "a vehicle class only", "READ_BACK", "CONFIRMED"]
)
def test_asking_for_a_person_is_answered_and_changes_nothing(state):
    call = Call()
    STATES[state](call)
    s = call.session
    before = (s.state, s.state_version, s.version, s.selection, s.pending_read_back, s.add_on_offer)
    says = call.turn([RequestHandoff("caller_asked")], "Sure, I'll connect you to a person.")
    assert call.results(1) == [(True, Reason.NO_ONE_AVAILABLE)]
    assert says[0].kind is K.NO_ONE_AVAILABLE
    assert says[0].text == FIXED_LINES.no_one_available
    assert K.MODEL_REPLY not in kinds(says)  # its reply text is not spoken
    assert call.ends() == []
    after = (s.state, s.state_version, s.version, s.selection, s.pending_read_back, s.add_on_offer)
    assert after == before
    next_question = {"nothing selected": [K.ASK_VEHICLE], "a vehicle class only": [K.ASK_PACKAGE]}
    assert kinds(says[1:]) == next_question.get(state, [])
    # A second request speaks the line again.
    assert kinds(call.turn([RequestHandoff("caller_asked")]))[0] is K.NO_ONE_AVAILABLE


def test_at_the_add_on_question_the_offer_settles_and_the_read_back_follows():
    call = Call().at_add_on_question()
    says = call.turn([RequestHandoff("caller_asked")])
    assert kinds(says) == [K.NO_ONE_AVAILABLE, K.READ_BACK]
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.session.state is State.READ_BACK


def test_a_change_beside_the_request_is_acknowledged_first():
    call = Call()
    says = call.turn([SetVehicleClass("suv"), RequestHandoff("caller_asked")])
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.NO_ONE_AVAILABLE, K.ASK_PACKAGE]
    # The call then goes on to a read-back and a confirmation as any call does:
    # the price line, the add-on question, the read-back.
    assert kinds(call.turn([SetPackage("exterior")])) == [K.PRICE_LINE]
    assert kinds(call.turn([])) == [K.ASK_ADD_ONS]
    assert kinds(call.turn([])) == [K.READ_BACK]
    version = call.session.version
    assert call.session.state is State.READ_BACK
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_the_line_is_spoken_once_for_a_response():
    call = Call()
    says = call.turn([RequestHandoff("caller_asked"), RequestHandoff("caller_asked")])
    assert kinds(says).count(K.NO_ONE_AVAILABLE) == 1


# --- (f) the closing lines ----------------------------------------------------------------


def _cannot_understand(call):
    call.ask()
    return call.answer([SayPrice("pet_hair"), RequestHandoff("cannot_understand")], "Sorry.")


def _agent_unavailable(call):
    call.ask()
    before = len(call.sent)
    call._take(call.session.on_model_failure(call.session.turn, 1))
    call.hear(FIXED_LINES.one_moment)
    call._take(call.session.on_model_failure(call.session.turn, 2))
    return call.sent[before + 1 :]


def _read_back_failed(call):
    call.at_add_on_question()
    call.ask()
    before = len(call.sent)
    [read] = call.answer([])
    # Not shown to have been played, twice for one version (6.2a): the speech
    # watchdog closes the read-back, it is read again, and closed again.
    call._take(call.session.on_watchdog(read.stretch_id))
    again = call.sent[-1]
    assert again.kind is K.READ_BACK and again is not read
    call._take(call.session.on_watchdog(again.stretch_id))
    return call.sent[before + 2 :]


CLOSINGS = {
    "cannot_understand": (_cannot_understand, K.CANNOT_HELP, FIXED_LINES.cannot_help),
    "agent_unavailable": (_agent_unavailable, K.READ_BACK_FAILED, FIXED_LINES.read_back_failed),
    "read_back_failed": (_read_back_failed, K.READ_BACK_FAILED, FIXED_LINES.read_back_failed),
}


@pytest.mark.parametrize("how", ["played", "interrupted", "watchdog"])
@pytest.mark.parametrize("reason", sorted(CLOSINGS))
def test_each_closing_reason_speaks_one_line_and_then_ends(reason, how):
    drive, kind, text = CLOSINGS[reason]
    call = Call()
    says = drive(call)
    assert [(s.kind, s.text) for s in says] == [(kind, text)]
    assert call.session.state is State.HANDOFF
    assert call.ends() == []  # not before the line's speech end
    if how == "played":
        call.hear(text)
    elif how == "interrupted":
        call._take(call.session.on_interrupt())
    else:
        call._take(call.session.on_watchdog(says[0].stretch_id))
    assert call.ends() == [EndCall(reason)]
    assert len(call.sent) == len(call.sent[: call.sent.index(says[0]) + 1])  # nothing after it


def test_the_one_moment_line_still_owed_is_heard_before_the_trouble_line():
    call = Call()
    call.ask()
    before = len(call.sent)
    # Attempt 1 fails and the line is sent; attempt 2 fails before it has
    # been heard.
    call._take(call.session.on_model_failure(call.session.turn, 1))
    call._take(call.session.on_model_failure(call.session.turn, 2))
    assert kinds(call.sent[before:]) == [K.ONE_MOMENT]
    call.hear(FIXED_LINES.one_moment)
    assert kinds(call.sent[before:]) == [K.ONE_MOMENT, K.READ_BACK_FAILED]
    assert call.ends() == []
    call.hear(FIXED_LINES.read_back_failed)
    assert call.ends() == [EndCall("agent_unavailable")]


def test_the_one_moment_line_owed_and_not_yet_sent_is_said_first():
    call = Call()
    call._take(call.session.on_client_speaking_on())  # while nothing plays
    call.turn([SetVehicleClass("suv")])
    call.ask()
    [question] = call.answer([], "Which one would you like?")  # a reply is playing
    assert question.kind is K.MODEL_REPLY
    call._take(call.session.on_client_speaking_on())
    call._take(call.session.on_prompt("Hello?", last=True))
    before = len(call.sent)
    call._take(call.session.on_model_failure(call.session.turn, 1))  # queued behind the reply
    call._take(call.session.on_model_failure(call.session.turn, 2))
    assert call.sent[before:] == []
    call.hear(question.text)
    call.hear(FIXED_LINES.one_moment)
    assert kinds(call.sent[before:]) == [K.ONE_MOMENT, K.READ_BACK_FAILED]


def test_no_model_request_is_made_after_a_closing_line():
    call = Call()
    _cannot_understand(call)
    requests = len([e for e in call.effects if isinstance(e, RequestModel)])
    call.ask("Hello?")
    assert len([e for e in call.effects if isinstance(e, RequestModel)]) == requests
