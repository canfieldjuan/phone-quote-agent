"""Contract section 12 item 32 (d), (e), (e5) and (e7) (6.3, "The add-on price
line", revision 33): with the quote complete, an add-on is not added until the
caller has heard what it would cost, a yes to that question confirms nothing,
and two proposals in one response read the same in either order. The real call
session with the production fixed lines and menu, driven message by message."""

import pytest
from test_another_question import ADDED, hear, heard, said_or_shown
from test_end_of_quote import MENU, Call, K, kinds

from phone_quote_agent.model_view import Reason
from phone_quote_agent.pricing import item_price, quote
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.session import (
    AddAddOn,
    AddOnOffer,
    Confirm,
    PriceLine,
    RemoveAddOn,
    RequestHandoff,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    State,
)
from phone_quote_agent.spoken_lines import add_on_price_line, confirmation_line

# Item 32 (d), word for word: the SUV exterior detail is seventy five dollars.
CLAY_LINE = (
    K.ADD_ON_PRICE_LINE,
    "Our clay bar treatment comes with a hand wax. It lifts embedded grit out of "
    "the paint and leaves it smooth and protected. "
    "That's an additional seventy five dollars, which would bring your "
    "total to one hundred fifty dollars. Would you like me to include that?",
)
# The line said again after a yes sent as `confirm`: without the description.
CLAY_AGAIN = (
    K.ADD_ON_PRICE_LINE,
    "Clay bar and wax is an additional seventy five dollars, which would bring your "
    "total to one hundred fifty dollars. Would you like me to include that?",
)
SUV_EXTERIOR = Selection("suv", "exterior", frozenset())


def line(selection, *add_ons, again=False):
    """The add-on price line for a selection, from the menu and nothing else.
    For one add-on its description opens the line, unless it is said again."""
    assert selection.vehicle_class is not None
    prices = [(MENU.label(a), item_price(a, selection.vehicle_class, MENU)) for a in add_ons]
    total = None
    if len(add_ons) == 1:
        with_it = Selection(
            selection.vehicle_class, selection.package, selection.add_ons | set(add_ons)
        )
        total = quote(with_it, MENU).total_cents
    described = len(add_ons) == 1 and not again
    description = MENU.description(add_ons[0]) if described else None
    return (K.ADD_ON_PRICE_LINE, add_on_price_line(prices, total, description))


def both_orders(*proposals):
    return [list(proposals), list(reversed(proposals))]


def read_back(add_on=None):
    """An SUV exterior detail read back in full, with or without the clay bar."""
    call = Call()
    return call, call.read_back(add_on)


def clay_priced():
    """The read-back of the SUV exterior heard, the clay bar's price told and
    declined: the add-on is priced and not in the quote."""
    call, version = read_back()
    assert heard(call.turn([SayPrice("clay_wax")])) == [CLAY_LINE]
    assert kinds(call.turn([])) == [K.READ_BACK]
    assert call.session.priced == {"clay_wax"}
    assert call.session.add_on_price_question == ()
    return call, version


# --- (d) the add-on price line --------------------------------------------------------


def test_an_add_on_not_priced_is_held_back_and_its_price_told():
    call = Call().at_add_on_question()
    version = call.session.version
    says = call.turn([AddAddOn("clay_wax")], ADDED)
    assert heard(says) == [CLAY_LINE]
    assert call.results(1) == [(False, Reason.PRICE_TOLD_FIRST)]
    assert (call.session.selection, call.session.version) == (SUV_EXTERIOR, version)
    assert call.session.add_on_price_question == ("clay_wax",)
    assert not said_or_shown(call, ADDED)
    # Their yes: the same proposal is now applied, and the read-back follows.
    says = call.turn([AddAddOn("clay_wax")])
    assert call.results(1) == [(True, Reason.CHANGED)]
    assert kinds(says) == [K.READ_BACK] and "and clay bar and wax for another" in says[0].text
    assert call.session.version == version + 1
    assert call.session.selection.add_ons == {"clay_wax"}
    assert call.session.add_on_price_question == ()


def test_a_price_question_speaks_the_same_line_and_no_separate_answer():
    call = Call().at_add_on_question()
    says = call.turn([SayPrice("clay_wax")], "Sure.")
    assert heard(says) == [CLAY_LINE]
    assert call.results(1) == [(True, Reason.PRICE_ANSWER)]
    assert call.session.selection == SUV_EXTERIOR
    assert not said_or_shown(call, "Sure.")


def test_two_add_ons_in_one_response_get_one_line_with_both_amounts_and_no_total():
    call = Call().at_add_on_question()
    [said] = call.turn([AddAddOn("clay_wax"), AddAddOn("engine_bay")])
    assert (said.kind, said.text) == line(SUV_EXTERIOR, "clay_wax", "engine_bay")
    assert said.text == (
        "Clay bar and wax is an additional seventy five dollars. Engine bay cleaning is "
        "an additional thirty five dollars. Would you like to add any of those?"
    )
    assert "total" not in said.text
    assert call.results(2) == [(False, Reason.PRICE_TOLD_FIRST)] * 2
    assert call.session.selection == SUV_EXTERIOR
    # Either one is then added, or both.
    assert kinds(call.turn([AddAddOn("engine_bay")])) == [K.READ_BACK]
    assert call.session.selection.add_ons == {"engine_bay"}


@pytest.mark.parametrize(
    "proposals",
    [
        [SetVehicleClass("suv"), SetPackage("exterior"), AddAddOn("clay_wax")],
        [AddAddOn("clay_wax"), SetPackage("exterior"), SetVehicleClass("suv")],
    ],
    ids=["add-last", "add-first"],
)
def test_an_add_on_in_the_response_that_completes_the_quote_is_added_at_once(proposals):
    call = Call()
    [said] = call.turn(proposals)
    assert said.kind is K.PRICE_LINE
    assert "seventy five dollars" in said.text
    assert "That's one hundred fifty dollars so far" in said.text
    assert call.session.selection == Selection("suv", "exterior", frozenset({"clay_wax"}))
    assert call.session.add_on_offer is AddOnOffer.OPEN
    assert all(accepted for accepted, _ in call.results(3))
    [question] = call.turn([])
    assert question.kind is K.ASK_ADD_ONS
    assert "headlight restoration" in question.text and "engine bay cleaning" in question.text
    assert "clay bar" not in question.text.lower()


def test_an_add_on_priced_before_a_vehicle_change_is_held_back_again():
    call, _ = clay_priced()
    # The control: priced, so the add is applied.
    control, _ = clay_priced()
    assert kinds(control.turn([AddAddOn("clay_wax")])) == [K.READ_BACK]
    assert control.session.selection.add_ons == {"clay_wax"}
    # The same add after the vehicle changed: its price is another one.
    assert kinds(call.turn([SetVehicleClass("truck")])) == [K.READ_BACK]
    assert call.session.priced == set()
    truck = Selection("truck", "exterior", frozenset())
    assert heard(call.turn([AddAddOn("clay_wax")])) == [line(truck, "clay_wax")]
    assert call.session.selection == truck


# --- (e) a yes to another question ----------------------------------------------------


def test_a_yes_to_the_add_on_price_line_confirms_nothing_in_read_back():
    call, version = read_back()
    assert heard(call.turn([SayPrice("clay_wax")])) == [CLAY_LINE]
    assert call.session.state is State.COLLECTING
    # "Yes", sent as `confirm`: rejected, and the line once more, without
    # the description they have just heard.
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [CLAY_AGAIN]
    assert call.session.snapshots == {} and not said_or_shown(call, ADDED)
    # A second such response empties the question; the quote is read again.
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert kinds(says) == [K.READ_BACK]
    assert call.session.add_on_price_question == ()
    assert call.session.snapshots == {} and not said_or_shown(call, ADDED)
    assert len([s for s in call.sent if s.kind is K.ADD_ON_PRICE_LINE]) == 2
    # Only a yes after that read-back's speech end confirms.
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]
    assert call.session.snapshots[version].selection == SUV_EXTERIOR


def test_a_yes_to_the_add_on_price_line_confirms_nothing_in_confirmed():
    call = Call()
    version = call.confirmed()
    snapshot = call.session.snapshots[version]
    asked = line(call.session.selection, "engine_bay")
    assert heard(call.turn([SayPrice("engine_bay")])) == [asked]
    assert call.session.state is State.CONFIRMED
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [line(call.session.selection, "engine_bay", again=True)]
    assert not said_or_shown(call, ADDED)
    # The second: the confirmation line with the first snapshot's total.
    says = call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert heard(says) == [(K.CONFIRMATION, confirmation_line(snapshot.total_cents))]
    assert K.ALL_SET not in kinds(call.sent)
    assert call.session.snapshots == {version: snapshot}
    assert not said_or_shown(call, ADDED)
    assert call.session.state is State.CONFIRMED


def test_a_reply_that_asks_after_the_line_leaves_its_question_unanswered():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    reply = "It removes bonded dirt. Would you like it?"
    assert heard(call.turn([], reply)) == [(K.MODEL_REPLY, reply)]
    assert call.session.add_on_price_question == ("clay_wax",)
    call.turn([Confirm(version)], ADDED)
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert call.session.snapshots == {}


def test_a_no_to_the_line_from_read_back_reads_the_same_quote_again():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    assert (call.session.state, call.session.state_version) == (State.COLLECTING, None)
    says = call.turn([], caller_text="No thanks.")
    assert kinds(says) == [K.READ_BACK]
    assert (call.session.state, call.session.state_version) == (State.READ_BACK, version)
    assert call.session.version == version
    assert kinds(call.turn([Confirm(version)])) == [K.CONFIRMATION]


def test_a_yes_before_the_second_read_back_is_heard_confirms_nothing():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    call.ask("No thanks.")
    [read] = call.answer([])
    call.session.on_client_speaking_on()  # begins while the read-back plays
    call.hear(read.text)
    call._take(call.session.on_prompt("Yes.", last=True))
    call.answer([Confirm(version)])
    assert call.results(1) == [(False, Reason.CALLER_BEGAN_EARLY)]
    assert call.session.snapshots == {}


def test_a_yes_that_adds_the_add_on_is_read_back_and_confirmed_with_it():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    says = call.turn([AddAddOn("clay_wax")], caller_text="Yes, add it.")
    assert kinds(says) == [K.READ_BACK]
    new = call.session.version
    assert new == version + 1
    assert kinds(call.turn([Confirm(new)])) == [K.CONFIRMATION]
    snapshot = call.session.snapshots[new]
    assert snapshot.selection.add_ons == {"clay_wax"}
    assert snapshot.total_cents == 15000


# --- (e5) a `confirm` beside an add-on ------------------------------------------------


@pytest.mark.parametrize("beside", [SayPrice("clay_wax"), AddAddOn("clay_wax")], ids=repr)
@pytest.mark.parametrize("confirm_first", [True, False])
def test_a_confirm_beside_the_add_on_price_line_is_rejected(beside, confirm_first):
    call, version = read_back()
    proposals = [Confirm(version), beside]
    says = call.turn(proposals if confirm_first else proposals[::-1], ADDED)
    confirm = call.results(2)[0 if confirm_first else 1]
    assert confirm == (False, Reason.ANOTHER_QUESTION)
    assert heard(says) == [CLAY_LINE]
    assert call.session.snapshots == {} and call.session.state is State.COLLECTING
    assert call.session.selection == SUV_EXTERIOR
    assert not said_or_shown(call, ADDED)
    # After a "no" the read-back of the same version is spoken again.
    assert kinds(call.turn([], caller_text="No.")) == [K.READ_BACK]
    assert (call.session.state, call.session.state_version) == (State.READ_BACK, version)


# --- (e7) two proposals in one response, each pair in both orders ---------------------


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_question_beside_an_applied_add_gets_the_plain_answer(order):
    call, version = clay_priced()
    says = call.turn(both_orders(SayPrice("clay_wax"), AddAddOn("clay_wax"))[order])
    assert kinds(says) == [K.PRICE, K.READ_BACK]
    assert says[0].text == "Clay bar and wax for your SUV is seventy five dollars."
    assert call.session.selection.add_ons == {"clay_wax"}
    # No question is left open, so a "no" cannot be about an add-on.
    assert call.session.add_on_price_question == ()
    assert call.session.version == version + 1


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_question_beside_its_removal_gets_the_plain_answer(order):
    call, version = read_back("clay_wax")
    says = call.turn(both_orders(SayPrice("clay_wax"), RemoveAddOn("clay_wax"))[order])
    assert kinds(says) == [K.PRICE, K.READ_BACK]
    assert call.session.selection == SUV_EXTERIOR
    assert call.session.add_on_price_question == ()


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_question_beside_a_held_back_add_names_the_add_on_once(order):
    call, _ = read_back()
    says = call.turn(both_orders(SayPrice("clay_wax"), AddAddOn("clay_wax"))[order])
    assert heard(says) == [CLAY_LINE]
    assert call.session.add_on_price_question == ("clay_wax",)
    assert call.session.selection == SUV_EXTERIOR


@pytest.mark.parametrize("order", [0, 1])
def test_a_vehicle_change_beside_an_add_priced_at_the_old_class_holds_it_back(order):
    call, _ = clay_priced()
    says = call.turn(both_orders(SetVehicleClass("truck"), AddAddOn("clay_wax"))[order])
    truck = Selection("truck", "exterior", frozenset())
    assert heard(says)[-1] == line(truck, "clay_wax")
    assert K.READ_BACK not in kinds(says) and K.PRICE not in kinds(says)
    assert call.session.selection == truck
    assert call.session.priced == {"clay_wax"}  # at the truck's price now


@pytest.mark.parametrize("order", [0, 1])
def test_a_package_change_beside_a_held_back_add_does_not_reopen_the_price_line(order):
    call = Call().at_price_line()
    says = call.turn(both_orders(SetPackage("full"), AddAddOn("pet_hair"))[order])
    full = Selection("suv", "full", frozenset())
    assert heard(says)[-1] == line(full, "pet_hair")
    assert "two hundred ten dollars" in says[-1].text
    assert K.PRICE_LINE not in kinds(says) and K.ASK_ADD_ONS not in kinds(says)
    assert call.session.price_line is not PriceLine.OPEN
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert call.session.selection == full


@pytest.mark.parametrize("order", [0, 1])
def test_an_applied_add_beside_a_held_back_add_states_the_total_with_both(order):
    call, version = clay_priced()
    says = call.turn(both_orders(AddAddOn("clay_wax"), AddAddOn("engine_bay"))[order])
    with_clay = Selection("suv", "exterior", frozenset({"clay_wax"}))
    assert heard(says) == [line(with_clay, "engine_bay")]
    assert "one hundred eighty five dollars" in says[0].text
    assert call.session.selection == with_clay
    assert (call.session.state, call.session.version) == (State.COLLECTING, version + 1)
    # The read-back follows the caller's answer.
    assert kinds(call.turn([], caller_text="No.")) == [K.READ_BACK]


@pytest.mark.parametrize("order", [0, 1])
def test_an_applied_removal_beside_a_price_question_states_the_changed_total(order):
    call, _ = read_back("clay_wax")
    says = call.turn(both_orders(RemoveAddOn("clay_wax"), SayPrice("engine_bay"))[order])
    assert heard(says) == [line(SUV_EXTERIOR, "engine_bay")]
    assert "one hundred ten dollars" in says[0].text
    assert call.session.selection == SUV_EXTERIOR
    assert call.session.state is State.COLLECTING


@pytest.mark.parametrize("order", [0, 1])
def test_two_held_back_adds_get_one_line_in_the_order_of_the_proposals(order):
    call, _ = read_back()
    proposals = both_orders(AddAddOn("clay_wax"), AddAddOn("engine_bay"))[order]
    says = call.turn(proposals)
    assert heard(says) == [line(SUV_EXTERIOR, *(p.id for p in proposals))]
    assert "total" not in says[0].text
    assert call.session.add_on_price_question == tuple(p.id for p in proposals)


@pytest.mark.parametrize("order", [0, 1])
@pytest.mark.parametrize(
    "change",
    [AddAddOn("clay_wax"), RemoveAddOn("engine_bay"), SetVehicleClass("truck"), SetPackage("full")],
    ids=repr,
)
def test_a_confirm_beside_an_applied_change_confirms_nothing(change, order):
    # The quote holds the engine bay cleaning, and the clay bar is priced.
    call = Call()
    call.read_back("engine_bay")
    call.turn([SayPrice("clay_wax")])
    call.turn([])
    version = call.session.version
    says = call.turn(both_orders(Confirm(version), change)[order])
    # 6.2 rules 1 and 5: the change cancels the `confirm` before it, and makes
    # the version of the one after it stale.
    # The changed quote is read back, heard in full, and still unconfirmed.
    assert (call.session.state, call.session.state_version) == (State.READ_BACK, version + 1)
    assert call.session.version == version + 1
    assert version + 1 not in call.session.snapshots
    assert K.CONFIRMATION not in kinds(says) and kinds(says)[-1] is K.READ_BACK


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_answer_beside_a_vehicle_change_reads_the_class_the_response_leaves(order):
    call = Call()
    call.turn([SetVehicleClass("sedan"), SetPackage("exterior")])
    call.turn([])
    call.turn([])
    assert call.session.state is State.READ_BACK
    says = call.turn(both_orders(SayPrice("exterior"), SetVehicleClass("suv"))[order])
    assert kinds(says) == [K.PRICE, K.READ_BACK]
    assert says[0].text == "Exterior detail for your SUV is seventy five dollars."
    assert "SUV" in says[1].text


@pytest.mark.parametrize("change_at", [0, 1, 2])
def test_price_answers_beside_a_vehicle_change_keep_the_order_of_their_proposals(change_at):
    call = Call()
    call.turn([SetVehicleClass("sedan"), SetPackage("exterior")])
    call.turn([])
    call.turn([])
    proposals = [SayPrice("full"), SayPrice("exterior")]
    proposals.insert(change_at, SetVehicleClass("suv"))
    says = call.turn(proposals)
    assert kinds(says) == [K.PRICE, K.PRICE, K.READ_BACK]
    assert [s.text for s in says[:2]] == [
        "Full detail for your SUV is one hundred seventy dollars.",
        "Exterior detail for your SUV is seventy five dollars.",
    ]


# --- what counts as priced ------------------------------------------------------------


def test_an_add_on_the_quote_holds_is_never_held_back():
    # A vehicle change empties `priced`; the add-on is in the quote all the same.
    call, _ = read_back("clay_wax")
    says = call.turn([SetVehicleClass("truck"), AddAddOn("clay_wax")])
    assert call.results(1) == [(True, Reason.NO_OP)]
    assert kinds(says) == [K.READ_BACK]
    assert call.session.add_on_price_question == ()


def test_a_call_that_sets_the_class_the_quote_holds_keeps_what_is_priced():
    call, _ = clay_priced()
    call.turn([SetVehicleClass("suv")])
    assert call.session.priced == {"clay_wax"}
    says = call.turn([SetVehicleClass("suv"), AddAddOn("clay_wax")])
    assert kinds(says) == [K.READ_BACK]
    assert call.session.selection.add_ons == {"clay_wax"}


def test_a_plain_price_answer_prices_the_add_on():
    call = Call().vehicle_only()
    says = call.turn([SayPrice("clay_wax")])
    assert kinds(says)[0] is K.PRICE and call.session.priced == {"clay_wax"}
    call.turn([SetPackage("exterior")])
    call.turn([])
    assert kinds(call.turn([AddAddOn("clay_wax")])) == [K.READ_BACK]
    assert call.session.selection.add_ons == {"clay_wax"}


def test_a_price_answer_for_a_class_the_quote_left_prices_nothing():
    call = Call().vehicle_only()
    call.ask("How much is the exterior?")
    [first] = call.answer([SayPrice("exterior")])
    call.ask("And the clay bar?")
    assert call.answer([SayPrice("clay_wax")]) == []  # waits behind the first answer
    call.ask("Sorry, it's a truck.")
    call.answer([SetVehicleClass("truck")])
    sent = len(call.sent)
    call.hear(first.text)
    while sent < len(call.sent):
        call.hear(call.sent[sent].text)
        sent += 1
    # The answer that waited was sent, with the SUV's amount.
    assert "Clay bar and wax for your SUV is seventy five dollars." in [s.text for s in call.sent]
    assert call.session.selection.vehicle_class == "truck"
    assert call.session.priced == set()


@pytest.mark.parametrize("change_vehicle", [False, True])
def test_an_add_on_the_price_line_or_the_read_back_stated_is_added_back_at_once(change_vehicle):
    call = Call()
    call.turn([SetVehicleClass("suv"), SetPackage("exterior"), AddAddOn("clay_wax")])
    assert call.session.priced == {"clay_wax"}  # the price line stated it
    call.turn([])
    call.turn([])
    assert call.session.state is State.READ_BACK
    if change_vehicle:
        # Its price at the new class is stated by the read-back alone.
        assert kinds(call.turn([SetVehicleClass("truck")])) == [K.READ_BACK]
        assert call.session.priced == {"clay_wax"}
    assert kinds(call.turn([RemoveAddOn("clay_wax")])) == [K.READ_BACK]
    assert kinds(call.turn([AddAddOn("clay_wax")])) == [K.READ_BACK]
    assert call.results(1) == [(True, Reason.CHANGED)]


# --- how the question is answered, clause by clause -----------------------------------


def _line_waiting_behind_a_price_answer():
    """The read-back heard; a price answer playing, the add-on price line
    queued behind it, and a third utterance begun before the line is sent."""
    call, version = read_back()
    call.ask("How much is the exterior?")
    [price] = call.answer([SayPrice("exterior")])
    call.ask("And the clay bar?")
    assert call.answer([SayPrice("clay_wax")]) == []
    call.ask("Hmm.")
    return call, version, price


@pytest.mark.parametrize("applied", ["after", "before"])
def test_an_older_turns_result_is_not_the_answer_to_the_line(applied):
    """A result for a turn that began before the line was sent leaves its
    question unanswered, and no read-back is put on top of it."""
    call, version, price = _line_waiting_behind_a_price_answer()
    if applied == "before":
        assert call.answer([]) == []
    call.hear(price.text)
    assert (call.sent[-1].kind, call.sent[-1].text) == CLAY_LINE
    assert call.session.add_on_price_question == ("clay_wax",)
    if applied == "after":
        assert call.answer([]) == []
    call.hear(CLAY_LINE[1])
    assert call.session.add_on_price_question == ("clay_wax",)
    assert len([s for s in call.sent if s.kind is K.READ_BACK]) == 1
    assert K.CONFIRM_QUESTION not in kinds(call.sent)
    # Their answer to the line is applied as before.
    assert kinds(call.turn([AddAddOn("clay_wax")])) == [K.READ_BACK]
    assert call.session.version == version + 1


def test_an_older_turns_vehicle_change_empties_the_question_all_the_same():
    """Its amounts were the old class's (6.3, "How it is answered")."""
    call, _, price = _line_waiting_behind_a_price_answer()
    call.hear(price.text)
    assert call.session.add_on_price_question == ("clay_wax",)
    call.answer([SetVehicleClass("truck")])
    assert call.session.add_on_price_question == ()
    assert call.session.priced == set()
    call.hear(CLAY_LINE[1])
    assert call.sent[-1].kind is K.READ_BACK and "pickup truck" in call.sent[-1].text


def test_an_interrupt_that_abandons_an_older_turns_request_leaves_the_question():
    call, version, price = _line_waiting_behind_a_price_answer()
    call.hear(price.text)
    assert (call.sent[-1].kind, call.sent[-1].text) == CLAY_LINE
    call._take(call.session.on_interrupt())  # abandons the request for "Hmm."
    assert call.session.add_on_price_question == ("clay_wax",)
    call._take(call.session.on_prompt("Yes, add it.", last=True))
    assert kinds(call.answer([AddAddOn("clay_wax")])) == [K.READ_BACK]
    assert call.session.version == version + 1


def test_an_interrupt_that_abandons_the_answers_request_empties_the_question():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    call.session.on_interrupt()  # no request was due: nothing is answered
    assert call.session.add_on_price_question == ("clay_wax",)
    call._take(call.session.on_prompt("No.", last=True))
    call.session.on_interrupt()  # abandons the request for "No."
    assert call.session.add_on_price_question == ()
    call._take(call.session.on_prompt("No, leave it.", last=True))
    assert kinds(call.answer([])) == [K.READ_BACK]
    assert call.session.version == version


def test_a_yes_beside_a_change_does_not_repeat_the_line():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    says = call.turn([Confirm(version), SetPackage("interior")])
    assert K.ADD_ON_PRICE_LINE not in kinds(says) and kinds(says)[-1] is K.READ_BACK
    assert call.session.add_on_price_question == ()
    assert call.session.snapshots == {}


def test_a_new_add_on_price_line_is_repeated_once_of_its_own():
    call, version = read_back()
    call.turn([SayPrice("clay_wax")])
    assert heard(call.turn([Confirm(version)])) == [CLAY_AGAIN]
    engine = line(SUV_EXTERIOR, "engine_bay")
    assert heard(call.turn([SayPrice("engine_bay")])) == [engine]
    assert heard(call.turn([Confirm(version)])) == [line(SUV_EXTERIOR, "engine_bay", again=True)]
    assert kinds(call.turn([Confirm(version)])) == [K.READ_BACK]


def test_a_no_to_the_line_in_confirmed_hears_what_is_confirmed():
    call = Call()
    version = call.confirmed()
    call.turn([SayPrice("engine_bay")])
    says = call.turn([], caller_text="No thanks.")
    total = call.session.snapshots[version].total_cents
    assert heard(says) == [(K.CONFIRMATION, confirmation_line(total))]
    assert K.ALL_SET not in kinds(call.sent)
    assert call.session.state is State.CONFIRMED and call.session.add_on_price_question == ()


# --- the add-on offer (6.2 rule 2) ----------------------------------------------------


def test_a_price_question_for_an_add_on_at_the_price_line_settles_the_offer():
    call = Call().at_price_line()
    assert heard(call.turn([SayPrice("clay_wax")])) == [CLAY_LINE]
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert kinds(call.turn([], caller_text="No.")) == [K.READ_BACK]
    assert K.ASK_ADD_ONS not in kinds(call.sent)


def test_a_price_question_for_a_package_at_the_price_line_settles_no_offer():
    call = Call().at_price_line()
    says = call.turn([SayPrice("full")])
    assert kinds(says) == [K.PRICE, K.ASK_ADD_ONS]
    assert call.session.add_on_offer is AddOnOffer.ASKED


def test_a_priced_add_at_the_price_line_is_applied_and_settles_the_offer():
    call = Call().vehicle_only()
    call.turn([SayPrice("clay_wax")])  # a plain price answer: the quote is not complete
    call.turn([SetPackage("exterior")])
    assert call.session.price_line is PriceLine.ASKED
    assert call.session.add_on_offer is AddOnOffer.OPEN
    says = call.turn([AddAddOn("clay_wax")])
    assert call.results(1) == [(True, Reason.CHANGED)]
    assert kinds(says) == [K.READ_BACK]
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert K.ASK_ADD_ONS not in kinds(call.sent)


# --- a line that waits while the quote changes ------------------------------------------


@pytest.mark.parametrize(
    ("change", "amounts"),
    [
        (
            SetVehicleClass("van"),
            "an additional ninety dollars, which would bring your total to "
            "one hundred eighty dollars",
        ),
        (
            SetPackage("full"),
            "an additional seventy five dollars, which would bring your total to "
            "two hundred forty five dollars",
        ),
    ],
    ids=["class", "package"],
)
def test_a_waiting_line_states_the_quote_as_it_is_when_sent(change, amounts):
    """The line is built in the step that sends it. A response that changes
    the vehicle class or the package while it waits behind other speech
    changes its amounts and its total, and it is still spoken: the caller
    asked, and the model was told they heard the price."""
    call, _, price = _line_waiting_behind_a_price_answer()
    assert call.answer([change]) == []
    [sent] = hear(call, price.text)
    assert sent.kind is K.ADD_ON_PRICE_LINE
    assert sent.text == (
        "Our clay bar treatment comes with a hand wax. It lifts embedded grit out of "
        "the paint and leaves it smooth and protected. "
        f"That's {amounts}. Would you like me to include that?"
    )
    assert (sent.kind, sent.text) == line(call.session.selection, "clay_wax")
    assert call.session.priced >= {"clay_wax"}
    assert call.session.add_on_price_question == ("clay_wax",)
    # The read-back of the changed quote waits for their answer.
    assert hear(call, sent.text) == []
    [read] = call.turn([AddAddOn("clay_wax")])
    assert read.kind is K.READ_BACK
    assert call.session.selection.add_ons == frozenset({"clay_wax"})


def test_nothing_after_a_hand_off_keeps_a_confirm_from_confirming():
    """The response is read only as far as it is applied: a `say_price` of an
    add-on after a hand-off asks nothing, so the `confirm` before it is the
    yes to the read-back and takes its snapshot."""
    call, version = read_back()
    call.turn([Confirm(version), RequestHandoff("cannot_understand"), SayPrice("clay_wax")])
    assert version in call.session.snapshots
    assert K.ADD_ON_PRICE_LINE not in kinds(call.sent)
    assert call.session.add_on_price_question == ()
