"""Contract section 12 item 33 (h) (6.3, "The reply beside any rejected
`confirm`" and "After a wait that was abandoned, in `CONFIRMED`", revision
34): a reply that may say something was confirmed or added is not spoken
beside a `confirm` that confirmed nothing, in any state, and the response
after an abandoned answer to another question hears what is confirmed. The
real call session with the production fixed lines and menu."""

import pytest
from test_another_question import ADDED, ASKS, heard, said_or_shown
from test_end_of_quote import Call, K, kinds
from test_waiting_line import begin

from phone_quote_agent.model_view import Reason
from phone_quote_agent.session import (
    MODEL_ATTEMPTS,
    Confirm,
    DidYouMean,
    SayPrice,
    SetVehicleClass,
    State,
)
from phone_quote_agent.spoken_lines import confirmation_line

# --- the reply beside any rejected `confirm` --------------------------------------------


def nothing_heard(state):
    call, version = begin(state)
    return call, [Confirm(version if version is not None else call.session.version)]


def not_the_version_read(state):
    call, version = begin(state)
    return call, [Confirm(version + 7)]


def another_question_held(state):
    call, version = begin(state)
    assert heard(call.turn([], ASKS)) == [(K.MODEL_REPLY, ASKS)]
    return call, [Confirm(version or 0)]


def another_question_line(state):
    call, version = begin(state)
    assert kinds(call.turn([SayPrice("clay_wax")])) == [K.ADD_ON_PRICE_LINE]
    call.turn([Confirm(version or 0)])  # the line again, once
    return call, [Confirm(version or 0)]


def asked_another_question(state):
    call, version = begin(state)
    return call, [Confirm(version or call.session.version), DidYouMean("full")]


CASES = [
    (State.COLLECTING, nothing_heard, Reason.NOTHING_HEARD),
    (State.COLLECTING, another_question_held, Reason.ANOTHER_QUESTION),
    (State.COLLECTING, another_question_line, Reason.ANOTHER_QUESTION),
    (State.COLLECTING, asked_another_question, Reason.ASKED_ANOTHER_QUESTION),
    (State.READ_BACK, not_the_version_read, Reason.NOT_THE_VERSION_READ),
    (State.READ_BACK, another_question_held, Reason.ANOTHER_QUESTION),
    (State.READ_BACK, another_question_line, Reason.ANOTHER_QUESTION),
    (State.READ_BACK, asked_another_question, Reason.ASKED_ANOTHER_QUESTION),
    (State.CONFIRMED, nothing_heard, Reason.NOTHING_HEARD),
    (State.CONFIRMED, another_question_held, Reason.ANOTHER_QUESTION),
    (State.CONFIRMED, another_question_line, Reason.ANOTHER_QUESTION),
    (State.CONFIRMED, asked_another_question, Reason.ASKED_ANOTHER_QUESTION),
]


@pytest.mark.parametrize(("state", "make", "reason"), CASES)
def test_the_reply_beside_a_rejected_confirm_is_neither_spoken_nor_shown(state, make, reason):
    call, proposals = make(state)
    snapshots = dict(call.session.snapshots)
    says = call.turn(proposals, ADDED, caller_text="Yes.")
    assert (False, reason) in call.results(len(proposals))
    assert not said_or_shown(call, ADDED)
    assert K.MODEL_REPLY not in kinds(says)
    assert says, "something is spoken in its place"
    assert call.session.snapshots == snapshots


def test_the_early_yes_after_a_read_back_is_covered_too():
    call, version = begin(State.READ_BACK)
    call.turn([SayPrice("clay_wax")])
    call.ask("No thanks.")
    [read] = call.answer([])
    call.session.on_client_speaking_on()  # begins while the read-back plays
    call.hear(read.text)
    call._take(call.session.on_prompt("Yes.", last=True))
    sent = call.answer([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.CALLER_BEGAN_EARLY)]
    assert not said_or_shown(call, ADDED)
    assert kinds(sent) == [K.CONFIRM_QUESTION]


def test_a_price_answer_beside_the_rejected_confirm_is_still_spoken():
    call, version = begin(State.CONFIRMED)
    says = call.turn([Confirm(version), SayPrice("full")], ADDED)
    assert kinds(says) == [K.PRICE]
    assert not said_or_shown(call, ADDED)


def test_with_the_quote_incomplete_the_reply_is_spoken():
    """The boundary: nothing can have been confirmed or added to a quote
    that is not complete, and the reply may be the model's next question."""
    call = Call().vehicle_only()
    reply = "Sure thing."
    says = call.turn([Confirm(call.session.version)], reply)
    assert call.results(1) == [(False, Reason.NOTHING_HEARD)]
    assert heard(says)[0] == (K.MODEL_REPLY, reply)


@pytest.mark.parametrize("state", [State.COLLECTING, State.CONFIRMED])
def test_a_reply_with_no_confirm_beside_it_is_spoken_as_before(state):
    call, _ = begin(state)
    reply = "Happy to help."
    assert heard(call.turn([], reply))[0] == (K.MODEL_REPLY, reply)


def test_a_rejected_confirm_beside_an_accepted_change_was_never_spoken():
    call, version = begin(State.CONFIRMED)
    says = call.turn([Confirm(version), SetVehicleClass("van")], ADDED)
    assert not said_or_shown(call, ADDED)
    assert K.READ_BACK in kinds(says) or K.PRICE_LINE in kinds(says)


# --- after a wait that was abandoned, in CONFIRMED --------------------------------------


def asked_in_confirmed(question):
    call, version = begin(State.CONFIRMED)
    if question == "hold":
        assert heard(call.turn([], ASKS)) == [(K.MODEL_REPLY, ASKS)]
        assert call.session.held
    else:
        assert kinds(call.turn([SayPrice("clay_wax")])) == [K.ADD_ON_PRICE_LINE]
        assert call.session.add_on_price_question == ("clay_wax",)
    return call, version


def abandon(call, how):
    """The caller answers, and the wait for that turn ends with no result."""
    session = call.session
    call.ask("Yes.")
    if how == "interrupt":
        call._take(session.on_client_speaking_on())
        call._take(session.on_interrupt())
        call._take(session.on_prompt("Never mind.", last=True))
    else:
        for attempt in range(1, MODEL_ATTEMPTS + 1):
            call._take(session.on_model_failure(session.turn, attempt))


@pytest.mark.parametrize("question", ["hold", "line"])
def test_an_abandoning_interrupt_then_an_empty_response_hears_what_is_confirmed(question):
    call, version = asked_in_confirmed(question)
    abandon(call, "interrupt")
    assert not call.session.held
    assert call.session.add_on_price_question == ()
    assert call.session.state is State.CONFIRMED
    before = len(call.sent)
    call.answer([])
    sent = call.sent[before:]
    total = call.session.snapshots[version].total_cents
    assert heard(sent) == [(K.CONFIRMATION, confirmation_line(total))]
    assert K.ALL_SET not in kinds(sent)
    call.hear(sent[0].text)
    # The response after that gets the all-set line as before.
    assert kinds(call.turn([])) == [K.ALL_SET]
    assert list(call.session.snapshots) == [version]


@pytest.mark.parametrize("question", ["hold", "line"])
def test_a_model_failure_ends_the_hold_and_empties_the_question(question):
    """The model-failure row hands the call off, so no response follows it:
    what can be seen is that the wait it ended was the answer's."""
    call, version = asked_in_confirmed(question)
    abandon(call, "failure")
    assert not call.session.held
    assert call.session.add_on_price_question == ()
    assert call.session.state is State.HANDOFF
    assert list(call.session.snapshots) == [version]


@pytest.mark.parametrize("question", ["hold", "line"])
def test_an_interrupt_that_abandons_an_older_turns_request_changes_nothing(question):
    """The boundary: the turn began before the question was sent, so its
    abandoned request was not the answer."""
    call, version = begin(State.CONFIRMED)
    call.ask("How much is the exterior?")
    [price] = call.answer([SayPrice("exterior")])
    call.ask("And another thing.")
    proposals, reply = ([], ASKS) if question == "hold" else ([SayPrice("clay_wax")], None)
    call.answer(proposals, reply)
    call.ask("Hmm.")
    [asked] = [e for e in call.hear(price.text) if hasattr(e, "kind")]
    call.hear(asked.text)
    call._take(call.session.on_client_speaking_on())
    call._take(call.session.on_interrupt())
    assert call.session.held is (question == "hold")
    assert call.session.add_on_price_question == (() if question == "hold" else ("clay_wax",))


def test_with_no_question_abandoned_the_all_set_line_stands():
    call, version = begin(State.CONFIRMED)
    call.ask("Thanks.")
    call._take(call.session.on_client_speaking_on())
    call._take(call.session.on_interrupt())
    call._take(call.session.on_prompt("Thanks a lot.", last=True))
    before = len(call.sent)
    call.answer([])
    assert kinds(call.sent[before:]) == [K.ALL_SET]


def test_a_second_abandoned_answer_still_counts():
    call, version = asked_in_confirmed("line")
    abandon(call, "interrupt")
    call._take(call.session.on_client_speaking_on())
    call._take(call.session.on_interrupt())
    call._take(call.session.on_prompt("Sorry, go on.", last=True))
    before = len(call.sent)
    call.answer([])
    assert kinds(call.sent[before:]) == [K.CONFIRMATION]
