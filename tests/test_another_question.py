"""Contract section 12 item 32 (e2) to (e6), the part that needs no price
line (6.3, "A yes to another question", revision 33): a reply of the model's
that asks the caller something holds what is due, a yes to it confirms
nothing, and after a read-back the quote's own question is put last again.
The real call session with the production fixed lines, driven message by
message. The add-on price line's cases come with that line."""

import pytest
from test_end_of_quote import MENU, Call, K, kinds

from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.model_view import ModelReply, QuoteConfirmed, Reason
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.session import (
    AddAddOn,
    Confirm,
    DeclineOffMenu,
    RequestHandoff,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    State,
)
from phone_quote_agent.spoken_lines import all_set_line, confirmation_line

# The replies the oversight review drove (6.3).
ASKS = "It removes bonded dirt. Would you like that added?"
EXPLAINS = "It removes bonded dirt."
ADDED = "Great, I've added it."
CONFIRM_QUESTION = (K.CONFIRM_QUESTION, FIXED_LINES.confirm_question)


def heard(says):
    return [(s.kind, s.text) for s in says]


def said_or_shown(call, text):
    """Whether the text was sent to be spoken or is in the model's view."""
    return any(text in s.text for s in call.sent) or any(
        isinstance(e, ModelReply) and text in e.text for e in call.session.view
    )


def hear(call, text):
    """The text reported played; returns the speech sent because of it."""
    return [e for e in call.hear(text) if isinstance(e, Say)]


def held_in(state):
    """A call in which the model's own question was the last thing heard."""
    call = Call()
    if state is State.COLLECTING:
        call.at_add_on_question()
    elif state is State.READ_BACK:
        call.read_back()
    else:
        call.confirmed()
    assert heard(call.turn([], ASKS)) == [(K.MODEL_REPLY, ASKS)]
    assert call.session.state is state
    assert call.session.held
    assert not call.session.quote_asked
    return call


# --- (e2) held ------------------------------------------------------------------------


def test_no_read_back_follows_a_reply_that_asks():
    call = held_in(State.COLLECTING)
    version = call.session.version
    assert K.READ_BACK not in kinds(call.sent)
    assert call.session.pending_read_back is None
    # The yes to the model's question, sent as `confirm`.
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert kinds(says) == [K.READ_BACK]
    assert not said_or_shown(call, ADDED)
    assert not call.session.held
    assert call.session.snapshots == {}
    # Only a yes after that read-back's speech end confirms.
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]
    assert call.session.state is State.CONFIRMED


def test_a_yes_to_the_models_question_after_a_read_back_confirms_nothing():
    call = held_in(State.READ_BACK)
    version = call.session.version
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [CONFIRM_QUESTION]
    assert not said_or_shown(call, ADDED)
    assert call.session.state is State.READ_BACK
    assert call.session.snapshots == {}
    assert call.session.quote_asked  # the confirm question was heard in full
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]
    assert version in call.session.snapshots


def test_a_reply_that_asks_nothing_holds_nothing():
    call = Call().at_add_on_question()
    says = call.turn([], EXPLAINS)
    assert kinds(says) == [K.MODEL_REPLY, K.READ_BACK]
    assert not call.session.held


def test_a_question_asked_while_the_quote_is_incomplete_holds_nothing():
    call = Call().vehicle_only()
    says = call.turn([], "Sure. Which one would you like?")
    assert kinds(says) == [K.MODEL_REPLY]
    assert not call.session.held
    # The package completes the quote and the price line follows at once.
    assert kinds(call.turn([SetPackage("exterior")])) == [K.PRICE_LINE]


def test_a_reply_that_asks_after_the_price_line_holds_the_add_on_question():
    call = Call().at_price_line()
    assert heard(call.turn([], ASKS)) == [(K.MODEL_REPLY, ASKS)]
    assert call.session.held
    assert K.ASK_ADD_ONS not in kinds(call.sent)
    says = call.turn([Confirm(call.session.version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert kinds(says) == [K.ASK_ADD_ONS]
    assert not said_or_shown(call, ADDED)


def test_the_hold_ends_only_for_a_turn_that_began_after_the_reply_was_sent():
    call = Call().at_add_on_question()
    # A price answer is sent and still playing when the next turn is answered.
    call.ask("How much is the full detail?")
    [price] = call.answer([SayPrice("full"), SayPrice("exterior")])[:1]
    call.ask("And what does the clay bar do?")
    assert call.answer([], ASKS) == []  # queued behind the price answers
    call.ask("Hello?")  # a final prompt before the model's question is sent
    waiting = len(call.sent)
    call.hear(price.text)
    while len(call.sent) > waiting:  # the second price answer, then the reply
        waiting += 1
        call.hear(call.sent[waiting - 1].text)
    assert call.sent[-1].text == ASKS
    assert call.session.held
    version = call.session.version
    # That turn's result is not their answer to the question: it holds, and
    # a `confirm` in it is still a yes to nothing the quote asked.
    says = call.answer([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert says == []
    assert call.session.held
    assert kinds(call.turn([])) == [K.READ_BACK]
    assert not call.session.held


def test_an_interrupt_that_abandons_the_answers_request_ends_the_hold():
    call = held_in(State.COLLECTING)
    call.session.on_interrupt()  # they talk over nothing: no request was due
    assert call.session.held
    call._take(call.session.on_prompt("Yes please.", last=True))
    call.session.on_interrupt()  # abandons the request for "Yes please."
    assert not call.session.held
    call._take(call.session.on_prompt("Yes please, add it.", last=True))
    assert kinds(call.answer([])) == [K.READ_BACK]


# --- (e3) the quote is asked about again ------------------------------------------------


@pytest.mark.parametrize(
    ("proposals", "reply", "before"),
    [
        ([], EXPLAINS, [K.MODEL_REPLY]),
        ([RequestHandoff("caller_asked")], None, [K.NO_ONE_AVAILABLE]),
        ([DeclineOffMenu()], None, [K.OFF_MENU]),
        ([SayPrice("full")], None, [K.PRICE]),
        ([], None, []),
    ],
    ids=["reply-that-explains", "caller-asked", "off-menu", "price-answer", "nothing"],
)
def test_every_way_a_hold_ends_after_a_read_back_puts_the_quotes_question_last(
    proposals, reply, before
):
    call = held_in(State.READ_BACK)
    version = call.session.version
    says = call.turn(proposals, reply)
    assert kinds(says) == [*before, K.CONFIRM_QUESTION]
    assert heard(says)[-1] == CONFIRM_QUESTION
    assert call.session.state is State.READ_BACK
    assert not call.session.held and call.session.quote_asked
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_a_confirm_beside_the_explanation_is_rejected():
    call = held_in(State.READ_BACK)
    explanation = "It lifts grit the wash leaves behind."
    says = call.turn([Confirm(call.session.version)], explanation)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [CONFIRM_QUESTION]
    assert not said_or_shown(call, explanation)
    assert call.session.snapshots == {}


def test_a_second_question_from_the_model_holds_again_with_no_confirm_question():
    call = held_in(State.READ_BACK)
    says = call.turn([], "It also adds a coat of wax. Shall I add it?")
    assert kinds(says) == [K.MODEL_REPLY]
    assert call.session.held and not call.session.quote_asked


def test_with_no_hold_a_reply_that_asks_nothing_leaves_the_quotes_question_last():
    call = Call()
    version = call.read_back()
    assert kinds(call.turn([], EXPLAINS)) == [K.MODEL_REPLY]
    assert call.session.quote_asked
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


# --- (e4) held in CONFIRMED -------------------------------------------------------------


def test_a_yes_to_the_models_question_after_a_confirmation_hears_what_is_confirmed():
    call = held_in(State.CONFIRMED)
    version = call.session.state_version
    snapshot = call.session.snapshots[version]
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [(K.CONFIRMATION, confirmation_line(snapshot.total_cents))]
    assert call.session.view[-1] == QuoteConfirmed(version)
    assert not said_or_shown(call, ADDED)
    assert all_set_line(MENU.business_name) not in [s.text for s in call.sent]
    assert call.session.state is State.CONFIRMED
    assert call.session.snapshots == {version: snapshot}


def test_a_price_answer_beside_that_yes_comes_before_what_is_confirmed():
    call = held_in(State.CONFIRMED)
    version = call.session.state_version
    says = call.turn([SayPrice("exterior"), Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert kinds(says) == [K.PRICE, K.CONFIRMATION]
    assert not said_or_shown(call, ADDED)


def test_a_response_with_nothing_that_ends_the_hold_hears_what_is_confirmed():
    call = held_in(State.CONFIRMED)
    version = call.session.state_version
    says = call.turn([])
    total = call.session.snapshots[version].total_cents
    assert heard(says) == [(K.CONFIRMATION, confirmation_line(total))]
    # The hold has ended: the next such response gets the all-set line.
    assert kinds(call.turn([])) == [K.ALL_SET]


def test_a_reply_that_ends_the_hold_after_a_confirmation_is_spoken_as_written():
    call = held_in(State.CONFIRMED)
    assert heard(call.turn([], EXPLAINS)) == [(K.MODEL_REPLY, EXPLAINS)]
    assert not call.session.held


def test_with_no_hold_a_second_yes_after_a_confirmation_is_rejected_as_before():
    call = Call()
    version = call.confirmed()
    assert kinds(call.turn([Confirm(version)])) == [K.ALL_SET]
    assert call.results(1) == [(False, Reason.NOTHING_HEARD)]


# --- more than one reply waiting ----------------------------------------------------------

ASKS_AGAIN = "It also adds a coat of wax. Do you want it?"


def _two_questions_waiting(state):
    """Two replies that ask, both waiting behind a price answer that is
    still playing. The first is then sent."""
    call = Call()
    version = call.read_back(None) if state is State.READ_BACK else call.confirmed()
    call.ask("How much is the clay bar?")
    [price] = call.answer([SayPrice("full")])
    call.ask("What does it do?")
    assert call.answer([], ASKS) == []
    call.ask("And the wax?")
    assert call.answer([], ASKS_AGAIN) == []
    assert not call.session.held
    [first] = hear(call, price.text)
    assert (first.kind, first.text) == (K.MODEL_REPLY, ASKS)
    return call, version


@pytest.mark.parametrize("state", [State.READ_BACK, State.CONFIRMED], ids=lambda s: s.value)
@pytest.mark.parametrize("interrupts", [True, False], ids=["interrupt", "no-interrupt"])
def test_each_of_two_waiting_replies_that_ask_holds_when_it_is_sent(state, interrupts):
    call, version = _two_questions_waiting(state)
    # The first holds, though a later reply that asks was queued after it.
    assert call.session.held
    assert not call.session.quote_asked
    snapshots = dict(call.session.snapshots)
    if interrupts:
        call._take(call.session.on_interrupt())
    call.ask("Yes.")
    says = call.answer([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert not said_or_shown(call, ADDED)
    assert call.session.state is state
    assert call.session.snapshots == snapshots
    if state is State.READ_BACK and interrupts:
        # The interrupt dropped the second reply: the quote's question is next.
        assert heard(says) == [CONFIRM_QUESTION]
    if state is State.READ_BACK and not interrupts:
        # The second reply still waits: no confirm question on top of it.
        assert says == []
        [second] = hear(call, ASKS)
        assert (second.kind, second.text) == (K.MODEL_REPLY, ASKS_AGAIN)
        assert call.session.held
        call.hear(ASKS_AGAIN)
        assert K.CONFIRM_QUESTION not in kinds(call.sent)
        # Their yes to the second is a yes to another question too.
        assert heard(call.turn([Confirm(version)], ADDED)) == [CONFIRM_QUESTION]
        assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
        assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_a_reply_that_asks_dropped_from_the_queue_holds_nothing():
    call = Call()
    version = call.read_back()
    call.ask("How much is pet hair?")
    call.answer([SayPrice("full")])
    call.ask("What is it?")
    assert call.answer([], ASKS) == []
    call._take(call.session.on_interrupt())  # the price answer and the reply are dropped
    assert not call.session.held
    assert call.session.quote_asked
    call._take(call.session.on_prompt("Yes, that's right.", last=True))
    assert kinds(call.answer([Confirm(version)])) == [K.CONFIRMATION]


@pytest.mark.parametrize("reply", [None, EXPLAINS], ids=["silent", "reply"])
@pytest.mark.parametrize("applied", ["after", "before"])
def test_an_older_turns_result_puts_no_confirm_question_on_the_models_question(reply, applied):
    """A result for a turn that began before the model's question was sent
    is not the answer to it: the hold stands, and 6.3 speaks the confirm
    question only with `held` false."""
    call = Call()
    version = call.read_back()
    call.ask("How much is pet hair?")
    [price] = call.answer([SayPrice("full")])
    call.ask("What is it?")
    assert call.answer([], ASKS) == []
    call.ask("Hmm.")  # begun before the model's question is sent
    if applied == "before":
        # The question still waits in the queue.
        assert call.answer([], reply) == []
        [question] = hear(call, price.text)
    else:
        [question] = hear(call, price.text)
        assert call.session.held
        assert call.answer([], reply) == []
    assert (question.kind, question.text) == (K.MODEL_REPLY, ASKS)
    after_question = hear(call, ASKS)
    if reply is None:
        assert after_question == []
    else:
        assert heard(after_question) == [(K.MODEL_REPLY, reply)]
        assert hear(call, reply) == []
    assert call.session.held
    assert K.CONFIRM_QUESTION not in kinds(call.sent)
    # The answer to the model's question ends the hold as before.
    assert heard(call.turn([Confirm(version)], ADDED)) == [CONFIRM_QUESTION]
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_a_waiting_add_on_price_line_states_the_vehicle_it_is_sent_for():
    """6.3, `priced`: an add-on counts as priced when its price for the
    vehicle class the quote now holds was sent. A line still waiting when a
    later response changes the class states the new class's amounts, and the
    read-back waits for its answer."""
    call = Call()
    call.read_back(None)
    call.ask("How much is the exterior?")
    [price] = call.answer([SayPrice("exterior")])
    call.ask("And add the clay bar.")
    assert call.answer([AddAddOn("clay_wax")]) == []  # the line waits behind the price answer
    call.ask("Sorry, it's a van.")
    assert call.answer([SetVehicleClass("van")]) == []
    assert call.session.priced == set() and call.session.add_on_price_question == ()
    [line] = hear(call, price.text)
    assert (line.kind, line.text) == (
        K.ADD_ON_PRICE_LINE,
        "Our clay bar treatment comes with a hand wax. It lifts embedded grit out of "
        "the paint and leaves it smooth and protected. "
        "That's an additional ninety dollars, which would bring your total to "
        "one hundred eighty dollars. Would you like me to include that?",
    )
    assert call.session.priced == {"clay_wax"}
    assert call.session.add_on_price_question == ("clay_wax",)
    assert hear(call, line.text) == []  # no read-back on top of its question
    # A yes adds it at the price they heard.
    [read] = call.turn([AddAddOn("clay_wax")])
    assert read.kind is K.READ_BACK and "one hundred eighty dollars" in read.text
    assert call.session.selection == Selection("van", "exterior", frozenset({"clay_wax"}))


# --- which question was last ------------------------------------------------------------


def test_the_quotes_question_is_last_only_while_the_read_back_stands():
    """`quote_asked` goes true at the speech end of a read-back played in
    full, and false whenever the state leaves `READ_BACK`."""
    call = Call().at_add_on_question()
    assert not call.session.quote_asked
    call.ask()
    [read] = call.answer([])
    assert not call.session.quote_asked  # sent is not heard
    call.hear(read.text)
    assert call.session.state is State.READ_BACK and call.session.quote_asked
    # A change.
    call.ask("Make it the interior.")
    [read] = call.answer([SetPackage("interior")])
    assert call.session.state is State.COLLECTING and not call.session.quote_asked
    call.hear(read.text)
    version = call.session.version
    assert call.session.quote_asked
    # A confirmation.
    call.turn([Confirm(version)])
    assert call.session.state is State.CONFIRMED and not call.session.quote_asked


@pytest.mark.parametrize("leaves", ["hand-off", "closed"])
def test_the_quotes_question_is_not_last_once_the_call_is_over(leaves):
    call = Call()
    call.read_back()
    assert call.session.quote_asked
    if leaves == "hand-off":
        call.ask("I give up.")
        call.answer([RequestHandoff("cannot_understand")])
        assert call.session.state is State.HANDOFF
    else:
        call.session.on_closed()
        assert call.session.state is State.ENDED
    assert not call.session.quote_asked


def test_a_confirm_question_that_ends_after_a_change_asks_about_no_quote():
    call = Call()
    call.read_back()
    call.ask("Hmm.")
    [question] = call.answer([])
    assert (question.kind, question.text) == CONFIRM_QUESTION
    # They speak on without interrupting it, and the change is applied first.
    call.ask("Make it the interior.")
    assert call.answer([SetPackage("interior")]) == []
    call.hear(question.text)
    assert call.session.state is State.COLLECTING
    assert not call.session.quote_asked


# --- (e5) sent is not heard -------------------------------------------------------------


def _confirm_question_sent_not_heard(call):
    """After a hold: the explaining reply heard, the confirm question sent."""
    call.ask()
    [reply] = call.answer([], EXPLAINS)
    call.hear(reply.text)
    question = call.sent[-1]
    assert (question.kind, question.text) == CONFIRM_QUESTION
    assert not call.session.quote_asked
    return question


def _stretch_id(call, text):
    return [e.stretch_id for e in call.effects if isinstance(e, Say) and e.text == text][-1]


@pytest.mark.parametrize("how", ["talked-over", "interrupted", "watchdog"])
def test_a_yes_over_a_confirm_question_that_was_not_heard_confirms_nothing(how):
    call = held_in(State.READ_BACK)
    version = call.session.version
    question = _confirm_question_sent_not_heard(call)
    if how == "talked-over":
        # The answer arrives before the question's speech end.
        call._take(call.session.on_client_speaking_on())
        call._take(call.session.on_prompt("Yes.", last=True))
        says = call.answer([Confirm(version)], ADDED)
        assert says == []  # the question is still playing
        call.hear(question.text)
        says = call.sent[-1:]
    else:
        if how == "interrupted":
            call._take(call.session.on_interrupt())
        else:
            call._take(call.session.on_watchdog(_stretch_id(call, question.text)))
            call._take(call.session.on_client_speaking_on())
        assert not call.session.quote_asked
        call._take(call.session.on_prompt("Yes.", last=True))
        says = call.answer([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [CONFIRM_QUESTION]
    assert not said_or_shown(call, ADDED)
    assert call.session.snapshots == {}
    # A yes after the question's speech end confirms.
    call.hear(says[-1].text)
    assert call.session.quote_asked
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_a_yes_begun_before_the_confirm_questions_speech_end_is_begun_early():
    """(e6): the question is played in full with no interrupt, so the quote's
    question is last by the time the `confirm` is applied; the utterance
    began before that speech end."""
    call = held_in(State.READ_BACK)
    version = call.session.version
    question = _confirm_question_sent_not_heard(call)
    call._take(call.session.on_client_speaking_on())
    call.hear(question.text)
    assert call.session.quote_asked
    call._take(call.session.on_prompt("Ok yes.", last=True))
    says = call.answer([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.CALLER_BEGAN_EARLY)]
    assert heard(says) == [CONFIRM_QUESTION]
    assert not said_or_shown(call, ADDED)
    call.hear(says[-1].text)
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_with_no_hold_a_yes_over_a_repeated_confirm_question_confirms():
    """They heard the whole quote: a confirm question spoken while the
    quote's question is already last does not move the point a yes must
    come after."""
    for interrupts in (True, False):
        call = Call()
        version = call.read_back()
        call.ask("Hmm.")
        [question] = call.answer([])
        assert (question.kind, question.text) == CONFIRM_QUESTION
        if interrupts:
            call._take(call.session.on_interrupt())
        else:
            call._take(call.session.on_client_speaking_on())
            call.hear(question.text)
        call._take(call.session.on_prompt("Yes.", last=True))
        assert kinds(call.answer([Confirm(version)])) == [K.CONFIRMATION]
        assert call.session.state is State.CONFIRMED


# --- (e6) any rejected confirm after a read-back ------------------------------------------


@pytest.mark.parametrize("offset", [-1, 1], ids=["stale", "never-read"])
def test_the_reply_beside_a_confirm_of_another_version_is_not_spoken(offset):
    call = Call()
    version = call.read_back()
    says = call.turn([Confirm(version + offset)], ADDED)
    assert not call.results(1)[0][0]
    assert heard(says) == [CONFIRM_QUESTION]
    assert not said_or_shown(call, ADDED)
    assert call.session.state is State.READ_BACK
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_the_reply_beside_a_plain_early_yes_is_not_spoken():
    call = Call().at_add_on_question()
    call.ask()
    [read] = call.answer([])
    call._take(call.session.on_client_speaking_on())  # begins while the read-back plays
    call.hear(read.text)
    call._take(call.session.on_prompt("Yes.", last=True))
    says = call.answer([Confirm(call.session.version)], ADDED)
    assert call.results(1) == [(False, Reason.CALLER_BEGAN_EARLY)]
    assert heard(says) == [CONFIRM_QUESTION]
    assert not said_or_shown(call, ADDED)


@pytest.mark.parametrize("confirm_first", [True, False])
def test_a_price_answer_beside_a_rejected_confirm_comes_before_the_confirm_question(
    confirm_first,
):
    call = Call()
    version = call.read_back()
    stale, price = Confirm(version - 1), SayPrice("exterior")
    says = call.turn([stale, price] if confirm_first else [price, stale], ADDED)
    assert kinds(says) == [K.PRICE, K.CONFIRM_QUESTION]
    assert not said_or_shown(call, ADDED)


def test_a_rejected_confirm_before_any_read_back_keeps_its_reply():
    """The rule is for `READ_BACK`: with no hold and no quote read, the
    response is answered as before."""
    call = Call().vehicle_only()
    says = call.turn([Confirm(0)], "Which package would you like?")
    assert call.results(1) == [(False, Reason.NOTHING_HEARD)]
    assert kinds(says) == [K.MODEL_REPLY]
