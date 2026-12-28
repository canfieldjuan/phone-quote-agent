"""Contract section 12 item 33 (h) (6.3, "A line that waits" and "An older
turn's result", revision 34): two add-on price lines never wait together, an
add-on settled while its line waits is not asked about, and the result of a
turn that began before a question was sent puts nothing on top of it. The
real call session with the production fixed lines and menu."""

import pytest
from test_add_on_price_line import CLAY_LINE, line
from test_another_question import ASKS, hear, heard
from test_end_of_quote import Call, K, kinds

from phone_quote_agent.model_view import Reason
from phone_quote_agent.session import (
    AddAddOn,
    Confirm,
    DidYouMean,
    RemoveAddOn,
    SayPrice,
    SetVehicleClass,
    State,
)

STATES = [State.COLLECTING, State.READ_BACK, State.CONFIRMED]
# What the call session adds of its own for a response: a question about the
# quote, a closing line, or a line 6.2 rule 2 makes due.
OWN_LINES = {
    K.CONFIRM_QUESTION,
    K.CONFIRMATION,
    K.ALL_SET,
    K.READ_BACK,
    K.PRICE_LINE,
    K.ASK_ADD_ONS,
}


def begin(state):
    """An SUV exterior detail with no add-on, in the state named."""
    call, version = Call(), None
    if state is State.COLLECTING:
        call.at_add_on_question()
    else:
        version = call.read_back(None)
        if state is State.CONFIRMED:
            call.turn([Confirm(version)])
    assert call.session.state is state
    return call, version


def waiting(state, proposals, reply=None):
    """A price answer playing, the speech of the next response queued behind
    it, and a third utterance begun before any of that speech is sent."""
    call, version = begin(state)
    call.ask("How much is the exterior?")
    [price] = call.answer([SayPrice("exterior")])
    call.ask("And another thing.")
    assert call.answer(proposals, reply) == []
    call.ask("Hmm.")
    return call, version, price


def play_out(call, since):
    """Everything sent from `since` on reported played, with what follows."""
    at = since
    while at < len(call.sent):
        call.hear(call.sent[at].text)
        at += 1
    return call.sent[since:]


# --- two lines never wait together ------------------------------------------------------


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("second", [SayPrice("engine_bay"), AddAddOn("engine_bay")])
def test_a_second_line_while_one_waits_is_one_line_naming_each_add_on_once(state, second):
    call, _, price = waiting(state, [SayPrice("clay_wax")])
    before = len(call.sent)
    assert call.answer([second]) == []
    sent = play_out(call, before - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "clay_wax", "engine_bay")]
    assert sent[0].text.count("Clay bar and wax") == 1
    assert sent[0].text.count("Engine bay cleaning") == 1
    assert sent[0].text.index("Clay bar and wax") < sent[0].text.index("Engine bay cleaning")
    assert call.session.add_on_price_question == ("clay_wax", "engine_bay")
    assert call.session.selection.add_ons == frozenset()
    assert price.kind is K.PRICE


def test_the_same_add_on_asked_about_twice_is_asked_about_once():
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax")])
    assert call.answer([SayPrice("clay_wax")]) == []
    assert heard(play_out(call, len(call.sent) - 1)[1:]) == [CLAY_LINE]
    assert call.session.add_on_price_question == ("clay_wax",)


def test_the_one_line_is_the_last_speech_of_the_newer_response():
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax")])
    assert call.answer([SayPrice("engine_bay"), SayPrice("full")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert kinds(sent) == [K.PRICE, K.ADD_ON_PRICE_LINE]
    assert sent[0].text.startswith("Full detail for your SUV is ")
    assert heard(sent[1:]) == [line(call.session.selection, "clay_wax", "engine_bay")]


def test_three_responses_in_a_row_still_leave_one_line():
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax")])
    assert call.answer([SayPrice("engine_bay")]) == []
    call.ask("And the pet hair?")
    assert call.answer([SayPrice("pet_hair"), SayPrice("clay_wax")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "clay_wax", "engine_bay", "pet_hair")]


def standing_and_waiting(second):
    """The clay bar's line heard and unanswered, then a price answer playing
    with a line for `second` queued behind it, and the next utterance begun."""
    call, version = begin(State.READ_BACK)
    assert heard(call.turn([SayPrice("clay_wax")])) == [CLAY_LINE]
    call.ask("And the full detail, and that other one?")
    [price] = call.answer([SayPrice("full"), SayPrice(second)])
    assert call.session.add_on_price_question == ("clay_wax",)
    call.ask("Yes.")
    return call, version, price


def test_a_yes_sent_as_confirm_while_a_newer_line_waits_still_leaves_one_line():
    call, version, price = standing_and_waiting("engine_bay")
    assert call.answer([Confirm(version)]) == []
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "engine_bay", "clay_wax")]
    assert call.session.add_on_price_question == ("engine_bay", "clay_wax")


def test_the_same_line_waiting_and_repeated_is_said_once_without_its_description():
    call, version, price = standing_and_waiting("clay_wax")
    assert call.answer([Confirm(version)]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "clay_wax", again=True)]


def test_a_yes_to_the_one_line_adds_what_the_model_then_proposes():
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax")])
    call.answer([SayPrice("engine_bay")])
    play_out(call, len(call.sent) - 1)
    says = call.turn([AddAddOn("clay_wax"), AddAddOn("engine_bay")], caller_text="Both.")
    assert call.results(2) == [(True, Reason.CHANGED), (True, Reason.CHANGED)]
    assert kinds(says) == [K.READ_BACK]
    assert call.session.add_on_price_question == ()


# --- an add-on settled while its line waits ---------------------------------------------


@pytest.mark.parametrize(
    ("state", "then"),
    [
        (State.COLLECTING, [K.READ_BACK]),
        (State.READ_BACK, [K.CONFIRM_QUESTION]),
        (State.CONFIRMED, [K.ALL_SET]),
    ],
)
def test_an_add_on_removed_while_its_line_waits_is_not_asked_about(state, then):
    call, _, price = waiting(state, [SayPrice("clay_wax")])
    assert call.answer([RemoveAddOn("clay_wax")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    # No add-on price line: what 6.2 rule 2 and the rule against silence
    # make due is spoken, as if no line had waited.
    assert kinds(sent) == then
    assert K.ADD_ON_PRICE_LINE not in kinds(call.sent)
    assert call.session.add_on_price_question == ()
    assert call.session.priced == set()
    assert call.session.selection.add_ons == frozenset()


@pytest.mark.parametrize("state", [State.COLLECTING, State.CONFIRMED])
def test_an_add_on_added_while_its_line_waits_is_not_asked_about(state):
    """Its price was heard from an earlier line, so the add is applied at
    once; the line that waited for the same add-on is dropped."""
    call, _ = begin(state)
    assert heard(call.turn([SayPrice("clay_wax")])) == [line(call.session.selection, "clay_wax")]
    call.turn([])  # declined
    lines_before = kinds(call.sent).count(K.ADD_ON_PRICE_LINE)
    call.ask("How much is the exterior?")
    [price] = call.answer([SayPrice("exterior")])
    call.ask("And the clay bar again?")
    assert call.answer([SayPrice("clay_wax")]) == []
    call.ask("Just add it.")
    assert call.answer([AddAddOn("clay_wax")]) == []
    assert call.results(1) == [(True, Reason.CHANGED)]
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert kinds(sent) == [K.READ_BACK]
    assert kinds(call.sent).count(K.ADD_ON_PRICE_LINE) == lines_before
    assert call.session.selection.add_ons == frozenset({"clay_wax"})
    assert call.session.add_on_price_question == ()


@pytest.mark.parametrize("settle", [RemoveAddOn("clay_wax"), RemoveAddOn("engine_bay")])
def test_a_line_for_two_add_ons_with_one_settled_names_the_other_alone(settle):
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax"), SayPrice("engine_bay")])
    assert call.answer([settle]) == []
    left = "engine_bay" if settle.id == "clay_wax" else "clay_wax"
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, left)]
    assert call.session.add_on_price_question == (left,)
    assert call.session.priced == {left}


def test_a_repeat_left_with_one_add_on_not_yet_described_describes_it():
    """The line for two add-ons described neither, and so did its repeat.
    When the repeat waits and one of the two is settled, the line that is
    left is the first the caller hears for the other alone."""
    call, version = begin(State.READ_BACK)
    two = line(call.session.selection, "clay_wax", "engine_bay")
    assert heard(call.turn([SayPrice("clay_wax"), SayPrice("engine_bay")])) == [two]
    call.ask("Yes. And how much is the full detail?")
    [price] = call.answer([Confirm(version), SayPrice("full")])
    assert price.kind is K.PRICE
    call.ask("Never mind the clay bar.")
    assert call.answer([RemoveAddOn("clay_wax")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    described = line(call.session.selection, "engine_bay")
    assert heard(sent) == [described]
    assert described != line(call.session.selection, "engine_bay", again=True)


def test_a_repeat_that_loses_nothing_keeps_its_mark():
    call, version = begin(State.READ_BACK)
    assert heard(call.turn([SayPrice("clay_wax")])) == [CLAY_LINE]
    call.ask("Yes. And how much is the full detail?")
    [price] = call.answer([Confirm(version), SayPrice("full")])
    call.ask("And nothing with the engine bay.")
    assert call.answer([RemoveAddOn("engine_bay")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "clay_wax", again=True)]


def test_a_settled_add_on_is_left_out_of_the_one_line_too():
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax"), SayPrice("engine_bay")])
    assert call.answer([RemoveAddOn("clay_wax"), SayPrice("pet_hair")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "engine_bay", "pet_hair")]


def test_a_line_that_is_dropped_leaves_a_confirm_to_the_usual_rules():
    """A response that drops the line is treated as if no line had waited."""
    call, version, price = waiting(State.READ_BACK, [SayPrice("clay_wax")])
    call.answer([RemoveAddOn("clay_wax"), Confirm(version)])
    # The older rules still reject it: the utterance began before the
    # read-back's question was the last one heard.
    assert call.results(1)[0][1] is not Reason.ANOTHER_QUESTION


def test_a_change_of_vehicle_class_keeps_the_waiting_line_and_its_add_ons():
    call, _, price = waiting(State.READ_BACK, [SayPrice("clay_wax"), SayPrice("engine_bay")])
    assert call.answer([SetVehicleClass("van")]) == []
    sent = play_out(call, len(call.sent) - 1)[1:]
    assert heard(sent) == [line(call.session.selection, "clay_wax", "engine_bay")]
    assert call.session.selection.vehicle_class == "van"


# --- an older turn's result -------------------------------------------------------------

QUESTIONS = {
    "line": ([SayPrice("engine_bay")], None, K.ADD_ON_PRICE_LINE),
    "reply": ([], ASKS, K.MODEL_REPLY),
    "did_you_mean": ([DidYouMean("full")], None, K.DID_YOU_MEAN),
}


def result(name, version):
    return {"empty": [], "confirm": [Confirm(version)], "price": [SayPrice("full")]}[name]


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("question", list(QUESTIONS))
@pytest.mark.parametrize("when", ["waits", "stands"])
@pytest.mark.parametrize("older", ["empty", "confirm", "price"])
def test_an_older_turns_result_adds_nothing_to_a_question(state, question, when, older):
    proposals, reply, kind = QUESTIONS[question]
    call, version, price = waiting(state, proposals, reply)
    if when == "stands":
        # The question is sent and heard; the turn began before it was.
        [asked] = hear(call, price.text)
        assert asked.kind is kind
        assert hear(call, asked.text) == []
    state_before, snapshots = call.session.state, dict(call.session.snapshots)
    before = len(call.sent)
    call.answer(result(older, version))
    sent = play_out(call, before - 1 if when == "waits" else before)
    if when == "waits":
        sent = sent[1:]  # the price answer that was playing
    expected = [] if when == "stands" else [kind]
    if older == "price":
        expected.append(K.PRICE)
        assert sent[-1].text.startswith("Full detail for your SUV is ")
    assert kinds(sent) == expected
    assert not OWN_LINES & set(kinds(sent))
    assert call.session.snapshots == snapshots
    if older == "confirm":
        assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    if question != "line":
        assert call.session.state is state_before
        assert call.session.held
    else:
        assert call.session.add_on_price_question == ("engine_bay",)


@pytest.mark.parametrize("state", STATES)
def test_the_answer_to_the_question_is_then_followed_as_before(state):
    call, version, price = waiting(state, [SayPrice("engine_bay")])
    call.answer([])
    play_out(call, len(call.sent) - 1)
    says = call.turn([], caller_text="No thanks.")
    assert call.session.add_on_price_question == ()
    assert kinds(says) == [K.CONFIRMATION if state is State.CONFIRMED else K.READ_BACK]
