"""The words of the lines: contract 6.3 (revision 34), section 12 item 33 (g).
Each line word for word, from the templates and from the real call session
with the production menu."""

import pytest
from test_another_question import heard
from test_end_of_quote import MENU, Call, K, kinds

from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.pricing import quote
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.session import AddAddOn, SetPackage, SetVehicleClass, State
from phone_quote_agent.spoken_lines import (
    add_on_question,
    change_acknowledgement,
    package_question,
    price_line,
    read_back_text,
)

GOT_IT_EXTERIOR = (
    "Got it. The exterior detail for your SUV is seventy five dollars. How does that sound?"
)


def price_lines(says):
    return [say.text for say in says if say.kind is K.PRICE_LINE]


# --- the vehicle question -------------------------------------------------------------


def test_the_vehicle_question():
    assert FIXED_LINES.ask_vehicle == "What kind of vehicle are we working with?"
    call = Call()
    says = call.turn([], caller_text="Hi, I need a quote.")
    assert heard(says)[-1] == (K.ASK_VEHICLE, "What kind of vehicle are we working with?")


# --- the price line -------------------------------------------------------------------


def test_the_first_price_line_keeps_its_words():
    call = Call()
    says = call.turn([SetVehicleClass("suv"), SetPackage("exterior")])
    assert price_lines(says) == [GOT_IT_EXTERIOR]


def test_a_package_changed_twice_before_any_price_line_keeps_them_too():
    call = Call()
    call.turn([SetPackage("full")])
    call.turn([SetPackage("interior")])
    call.turn([SetPackage("exterior")])
    says = call.turn([SetVehicleClass("suv")])
    assert price_lines(says) == [GOT_IT_EXTERIOR]


def test_after_a_change_of_package_the_price_line_says_sure_we_can_do():
    call = Call().at_price_line()
    says = call.turn([SetPackage("full")], caller_text="Actually, the full detail.")
    assert price_lines(says) == [
        "Sure, we can do the full detail. For your SUV, that's one hundred seventy dollars. "
        "How does that sound?"
    ]


def test_after_a_change_of_package_an_add_on_held_follows_as_before():
    call = Call().vehicle_only()
    says = call.turn([SetPackage("full"), AddAddOn("pet_hair")])
    assert price_lines(says) == [
        "Got it. The full detail for your SUV is one hundred seventy dollars. "
        "Pet hair removal is forty dollars. That's two hundred ten dollars so far. "
        "How does that sound?"
    ]
    says = call.turn([SetPackage("interior")], caller_text="Just the interior, then.")
    [line] = price_lines(says)
    priced = quote(Selection("suv", "interior", frozenset({"pet_hair"})), MENU)
    assert line == price_line(priced, "SUV", package_changed=True)
    assert line.startswith("Sure, we can do the interior detail. For your SUV, that's ")
    assert " Pet hair removal is forty dollars. That's " in line
    assert line.endswith(" so far. How does that sound?")
    assert line.count("That's ") == 1 and line.count("that's ") == 1


def test_a_change_of_package_and_vehicle_class_in_one_response_says_it_too():
    for order in ([SetVehicleClass("sedan"), SetPackage("full")],):
        for proposals in (order, order[::-1]):
            call = Call().at_price_line()
            says = call.turn(proposals, caller_text="A sedan, and the full detail.")
            assert price_lines(says) == [
                "Sure, we can do the full detail. For your sedan, that's one hundred forty "
                "dollars. How does that sound?"
            ]


def test_a_change_of_vehicle_class_alone_keeps_the_words():
    call = Call().at_price_line()
    says = call.turn([SetVehicleClass("sedan")], caller_text="Sorry, it's a sedan.")
    [line] = price_lines(says)
    assert line.startswith("Got it. The exterior detail for your sedan is ")
    assert line == price_line(quote(Selection("sedan", "exterior", frozenset()), MENU), "sedan")


def test_it_compares_with_the_package_the_last_price_line_named():
    call = Call().at_price_line()  # named the exterior detail
    assert price_lines(call.turn([SetPackage("full")]))[0].startswith("Sure, we can do the full")
    # Back to the first package: the last line named the full detail.
    assert price_lines(call.turn([SetPackage("exterior")]))[0].startswith(
        "Sure, we can do the exterior detail. For your SUV, that's seventy five dollars."
    )
    # The vehicle class alone, with the package the last line named.
    assert price_lines(call.turn([SetVehicleClass("van")]))[0].startswith(
        "Got it. The exterior detail for your van is "
    )


def test_the_callers_name_for_the_vehicle_stands_in_the_new_words():
    call = Call()
    call.turn(
        [SetVehicleClass("suv", "Grand Cherokee"), SetPackage("exterior")],
        caller_text="A Grand Cherokee, the exterior detail.",
    )
    says = call.turn([SetPackage("full")], caller_text="Make it the full detail.")
    assert price_lines(says) == [
        "Sure, we can do the full detail. For your Grand Cherokee, that's one hundred "
        "seventy dollars. How does that sound?"
    ]


# --- the read-back --------------------------------------------------------------------


def read_back(vehicle, package, *add_ons, name=None):
    selection = Selection(vehicle, package, frozenset(add_ons))
    return read_back_text(quote(selection, MENU), name or MENU.label(vehicle))


def test_the_read_back_with_no_add_on():
    assert read_back("suv", "exterior") == (
        "You have an exterior detail for your SUV. Your total is seventy five dollars. "
        "Does everything sound right?"
    )
    assert read_back("suv", "full").startswith("You have a full detail for your SUV. ")
    assert read_back("suv", "interior").startswith("You have an interior detail for your SUV. ")


def test_the_read_back_with_one_add_on():
    assert read_back("suv", "exterior", "clay_wax", name="Grand Cherokee") == (
        "You have an exterior detail for your Grand Cherokee for seventy five dollars, and "
        "clay bar and wax for another seventy five dollars. That brings your total to one "
        "hundred fifty dollars. Does everything sound right?"
    )


def test_the_read_back_with_two_add_ons():
    assert read_back("suv", "full", "odor_treatment", "pet_hair") == (
        "You have a full detail for your SUV for one hundred seventy dollars, pet hair "
        "removal for another forty dollars, and odor treatment for another fifty five "
        "dollars. That brings your total to two hundred sixty five dollars. Does everything "
        "sound right?"
    )


def test_the_read_back_with_three_add_ons_names_each_in_menu_order():
    text = read_back("suv", "full", "odor_treatment", "clay_wax", "pet_hair")
    assert text == (
        "You have a full detail for your SUV for one hundred seventy dollars, pet hair "
        "removal for another forty dollars, clay bar and wax for another seventy five "
        "dollars, and odor treatment for another fifty five dollars. That brings your total "
        "to three hundred forty dollars. Does everything sound right?"
    )


def test_no_read_back_holds_an_apostrophe_or_a_digit():
    for package in ("exterior", "interior", "full"):
        for add_ons in ((), ("clay_wax",), ("pet_hair", "odor_treatment")):
            text = read_back("truck", package, *add_ons)
            assert "'" not in text and not any(ch.isdigit() for ch in text)
            assert text.startswith("You have a")


@pytest.mark.parametrize("add_on", [None, "clay_wax"])
def test_the_read_back_is_played_back_and_promoted(add_on):
    # `Call.turn` reports each line played, token for token, as the traces do.
    call = Call()
    version = call.read_back(add_on)
    [text] = [say.text for say in call.sent if say.kind is K.READ_BACK]
    assert text == read_back("suv", "exterior", *([add_on] if add_on else []))
    assert call.session.state is State.READ_BACK and call.session.state_version == version


# --- lists ----------------------------------------------------------------------------

CLAY, ODOR, PET = "clay bar and wax", "odor treatment", "pet hair removal"


def test_two_things_joined_by_and_take_a_comma_when_one_holds_the_word():
    assert change_acknowledgement("SUV", None, [CLAY, ODOR]) == (
        "Got it, your SUV, with clay bar and wax, and odor treatment."
    )
    assert change_acknowledgement("SUV", None, [PET, CLAY]) == (
        "Got it, your SUV, with pet hair removal, and clay bar and wax."
    )
    assert change_acknowledgement(None, None, [CLAY, ODOR]) == (
        "Got it, clay bar and wax, and odor treatment."
    )
    assert "full detail: clay bar and wax, and odor treatment. " in add_on_question(
        "full detail", [CLAY, ODOR], 21000
    )


def test_two_things_take_none_when_neither_holds_it():
    assert change_acknowledgement("SUV", None, [PET, ODOR]) == (
        "Got it, your SUV, with pet hair removal and odor treatment."
    )
    assert "full detail: pet hair removal and odor treatment. " in add_on_question(
        "full detail", [PET, ODOR], 21000
    )
    # The word in another letter case is the word.
    assert change_acknowledgement(None, None, ["Wash And Dry", "odor treatment"]) == (
        "Got it, Wash And Dry, and odor treatment."
    )
    # "Sand" and "brand" are not the word.
    assert change_acknowledgement(None, None, ["sand removal", "brand polish"]) == (
        "Got it, sand removal and brand polish."
    )


def test_one_thing_and_three_are_as_before():
    assert change_acknowledgement(None, None, [CLAY]) == "Got it, clay bar and wax."
    assert change_acknowledgement(None, None, [PET, CLAY, ODOR]) == (
        "Got it, pet hair removal, clay bar and wax, and odor treatment."
    )


def test_a_list_joined_by_or_takes_no_comma_for_it():
    assert package_question(None, ["wash and wax", "full detail"]) == (
        "Which package would you like: wash and wax or full detail?"
    )


def test_the_comma_is_heard_in_the_call():
    call = Call().vehicle_only()
    says = call.turn([AddAddOn("clay_wax"), AddAddOn("odor_treatment")])
    assert kinds(says)[0] is K.CHANGE_ACKNOWLEDGED
    assert says[0].text == "Got it, your SUV, with clay bar and wax, and odor treatment."
