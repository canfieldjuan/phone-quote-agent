"""The package question from the menu, and the description that opens an
add-on's price line: contract section 3 and 6.3 (revision 34), section 12 item
33 (e) and (f). The menu parser, the lines, and the real call session."""

import json
from pathlib import Path

import pytest
from test_another_question import heard
from test_end_of_quote import MENU, Call, K, kinds

from phone_quote_agent.amounts import amount_words
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import MenuError, parse_menu
from phone_quote_agent.opening import opening_line
from phone_quote_agent.session import (
    AddAddOn,
    CallSession,
    Confirm,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    Timing,
)
from phone_quote_agent.spoken_lines import add_on_price_line, package_question

SAMPLE = Path(__file__).resolve().parent.parent / "config" / "menu.json"
QUESTION = "Are you looking to have the inside cleaned, the outside, or both?"
BY_LABEL = "Which package would you like: exterior detail, interior detail, or full detail?"
DESCRIPTIONS = {
    "pet_hair": "Pet hair removal is extra time spent lifting dog or cat hair out of the seats "
    "and carpet.",
    "engine_bay": "Engine bay cleaning degreases and dresses the engine compartment under the "
    "hood.",
    "headlight_restoration": "Headlight restoration sands and polishes cloudy or yellowed "
    "headlights until they are clear again.",
    "clay_wax": "Our clay bar treatment comes with a hand wax. It lifts embedded grit out of "
    "the paint and leaves it smooth and protected.",
    "odor_treatment": "Odor treatment goes after smoke, mildew and other lingering smells "
    "inside the vehicle.",
}


def raw():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def parse(data):
    return parse_menu(json.dumps(data))


def without_question():
    data = raw()
    del data["package_question"]
    return data


class CallWith(Call):
    """The harness's call on another menu."""

    def __init__(self, menu):
        self.session = CallSession("CA-test", menu, FIXED_LINES, Timing(reply_deadline_seconds=4.0))
        self.session.start()
        self.sent = []
        self.effects = []
        self.hear(opening_line(menu.business_name))


# --- (e) the package question ---------------------------------------------------------


def test_the_sample_menu_holds_the_accepted_words():
    assert MENU.package_question == QUESTION
    assert {item.id: item.description for item in MENU.add_ons} == DESCRIPTIONS


def test_the_line_is_the_menus_words_or_the_labels():
    labels = [item.label for item in MENU.packages]
    assert package_question(QUESTION, labels) == QUESTION
    assert package_question(None, labels) == BY_LABEL


@pytest.mark.parametrize(
    ("menu", "words"),
    [(parse(raw()), QUESTION), (parse(without_question()), BY_LABEL)],
    ids=["with", "without"],
)
def test_it_is_asked_wherever_the_package_question_is(menu, words):
    # As the next question after the vehicle class.
    call = CallWith(menu)
    says = call.turn([SetVehicleClass("suv")], caller_text="An SUV.")
    assert heard(says)[-1] == (K.ASK_PACKAGE, words)
    # After a reply that asks nothing.
    says = call.turn([], "Sure.", caller_text="Okay.")
    assert heard(says)[-1] == (K.ASK_PACKAGE, words)
    # After a price answer with no package chosen.
    says = call.turn([SayPrice("full")], caller_text="How much is the full detail?")
    assert heard(says)[-1] == (K.ASK_PACKAGE, words)
    # After an add-on kept for a quote with no package.
    says = call.turn([AddAddOn("pet_hair")], caller_text="With pet hair removal.")
    assert heard(says)[-1] == (K.ASK_PACKAGE, words)
    assert words in {say.text for say in call.sent}
    other = BY_LABEL if words == QUESTION else QUESTION
    assert other not in {say.text for say in call.sent}


def test_a_menu_without_one_parses_and_holds_none():
    assert parse(without_question()).package_question is None


def test_the_menu_version_changes_with_it():
    data = raw()
    data["package_question"] = "Inside, outside, or both?"
    versions = {parse(raw()).menu_version, parse(without_question()).menu_version}
    assert len(versions | {parse(data).menu_version}) == 3


@pytest.mark.parametrize(
    ("bad", "why"),
    [
        ("", "1 to 160 characters"),
        ("a" * 160 + "?", "1 to 160 characters"),
        ("Inside, outside, or both", "question mark"),
        ("Inside, outside, or both?.", "question mark"),
        ("Inside or outside for twenty dollars?", "money"),
        ("Inside or outside, from $20?", "money"),
        (" Inside, outside, or both?", "start or end with a space"),
        ("Inside, outside, or both? ", "start or end with a space"),
        ("Inside,\noutside, or both?", "one printable line"),
        (None, "must be a string"),
        (7, "must be a string"),
        (["Inside or outside?"], "must be a string"),
    ],
)
def test_startup_refuses_a_bad_package_question(bad, why):
    data = raw()
    data["package_question"] = bad
    with pytest.raises(MenuError, match=why):
        parse(data)


@pytest.mark.parametrize(
    "good",
    ["a" * 159 + "?", "?", "Are you after 1 of our 3 packages?", "Inside? Outside? Both?"],
    ids=["160-characters", "one-character", "a-digit", "three-questions"],
)
def test_startup_accepts_a_good_package_question(good):
    data = raw()
    data["package_question"] = good
    assert parse(data).package_question == good


def test_no_other_new_key_is_accepted():
    data = raw()
    data["add_on_question"] = "Anything else?"
    with pytest.raises(MenuError, match="unexpected keys"):
        parse(data)


# --- (f) the description in the add-on price line -------------------------------------


@pytest.mark.parametrize("add_on", sorted(DESCRIPTIONS))
def test_the_line_for_one_add_on_is_its_description_and_then_the_amounts(add_on):
    # An SUV full detail is one hundred seventy dollars.
    call = Call()
    call.turn([SetVehicleClass("suv"), SetPackage("full")])
    [line] = call.turn([SayPrice(add_on)], caller_text="What about that one?")
    cents = MENU.add_on_price_cents[(add_on, "suv")]
    assert (line.kind, line.text) == (
        K.ADD_ON_PRICE_LINE,
        f"{DESCRIPTIONS[add_on]} That's an additional {amount_words(cents)}, which would "
        f"bring your total to {amount_words(17000 + cents)}. Would you like me to include that?",
    )


def test_the_line_for_two_add_ons_holds_no_description():
    call = Call().at_price_line()
    [line] = call.turn([SayPrice("clay_wax"), SayPrice("engine_bay")])
    assert line.text == (
        "Clay bar and wax is an additional seventy five dollars. Engine bay cleaning is an "
        "additional thirty five dollars. Would you like to add any of those?"
    )
    assert not any(text in line.text for text in DESCRIPTIONS.values())


def test_the_line_repeated_after_a_yes_sent_as_confirm_holds_none():
    call = Call().at_price_line()
    [first] = call.turn([SayPrice("clay_wax")])
    assert first.text.startswith(DESCRIPTIONS["clay_wax"] + " That's an additional ")
    [again] = call.turn([Confirm(call.session.version)], caller_text="Yes.")
    assert (again.kind, again.text) == (
        K.ADD_ON_PRICE_LINE,
        "Clay bar and wax is an additional seventy five dollars, which would bring your "
        "total to one hundred fifty dollars. Would you like me to include that?",
    )


def test_a_line_asked_again_by_a_new_price_question_is_described_again():
    # Only the repeat after a yes sent as `confirm` leaves it out.
    call = Call().at_price_line()
    call.turn([SayPrice("clay_wax")])
    call.turn([Confirm(call.session.version)], caller_text="Yes.")
    [line] = call.turn([SayPrice("engine_bay")], caller_text="And the engine bay?")
    assert line.text.startswith(DESCRIPTIONS["engine_bay"] + " That's an additional ")


def test_the_template_takes_a_description_for_one_add_on_only():
    one = [("clay bar and wax", 7500)]
    assert add_on_price_line(one, 15000, "It shines.") == (
        "It shines. That's an additional seventy five dollars, which would bring your total "
        "to one hundred fifty dollars. Would you like me to include that?"
    )
    assert add_on_price_line(one, 15000).startswith("Clay bar and wax is an additional ")
    with pytest.raises(ValueError, match="several"):
        add_on_price_line([*one, ("odor treatment", 5500)], None, "It shines.")


@pytest.mark.parametrize("bad", ["Sand and polish headlights", "Clear again!", "Clear. Again"])
def test_startup_refuses_an_add_on_description_without_a_full_stop_at_its_end(bad):
    for index in range(len(raw()["add_ons"])):
        data = raw()
        data["add_ons"][index]["description"] = bad
        with pytest.raises(MenuError, match=rf"add_ons\[{index}\]\.description must end"):
            parse(data)


@pytest.mark.parametrize("group", ["packages", "vehicle_classes"])
def test_startup_accepts_a_package_or_a_vehicle_class_description_without_one(group):
    data = raw()
    data[group][0]["description"] = "Inside and outside"
    assert parse(data)


def test_the_read_back_and_the_add_on_question_hold_no_description():
    call = Call()
    call.read_back()
    spoken = [say.text for say in call.sent if say.kind is not K.ADD_ON_PRICE_LINE]
    assert K.ADD_ON_PRICE_LINE in kinds(call.sent)
    assert not any(text in line for line in spoken for text in DESCRIPTIONS.values())
