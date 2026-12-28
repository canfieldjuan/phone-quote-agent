"""Contract section 6.3, templates: every spoken price is built from `quote`
or `item_price` output and every amount in it comes from `amount_words`."""

import re
from itertools import combinations

import pytest

from phone_quote_agent.amounts import amount_words
from phone_quote_agent.pricing import item_price, quote
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.spoken_lines import price_text, read_back_text

FULL_SUV = Selection("suv", "full", frozenset({"pet_hair", "clay_wax", "odor_treatment"}))


def _read_back(selection, menu) -> str:
    return read_back_text(quote(selection, menu), menu.label(selection.vehicle_class))


def test_read_back_wording(menu):
    priced = quote(FULL_SUV, menu)
    by_id = {line.item_id: amount_words(line.cents) for line in priced.lines}
    assert _read_back(FULL_SUV, menu) == (
        f"You have a full detail for your SUV for {by_id['full']}, "
        f"pet hair removal for another {by_id['pet_hair']}, "
        f"clay bar and wax for another {by_id['clay_wax']}, "
        f"and odor treatment for another {by_id['odor_treatment']}. "
        f"That brings your total to {amount_words(priced.total_cents)}. "
        "Does everything sound right?"
    )


def test_read_back_with_no_add_ons(menu):
    selection = Selection("sedan", "exterior", frozenset())
    cents = item_price("exterior", "sedan", menu)
    assert _read_back(selection, menu) == (
        "You have an exterior detail for your sedan. "
        f"Your total is {amount_words(cents)}. Does everything sound right?"
    )


def test_add_ons_are_read_in_menu_order_whatever_order_they_were_chosen_in(menu):
    text = _read_back(FULL_SUV, menu)
    positions = [text.index(menu.label(a.id)[1:]) for a in menu.add_ons if a.id in FULL_SUV.add_ons]
    assert positions == sorted(positions)
    assert len(positions) == 3


def test_every_read_back_speaks_each_line_and_the_total_and_nothing_in_digits(menu):
    add_ons = [a.id for a in menu.add_ons]
    seen = 0
    for vehicle in sorted(menu.vehicle_class_ids()):
        for package in sorted(menu.package_ids()):
            for size in range(len(add_ons) + 1):
                for subset in combinations(add_ons, size):
                    selection = Selection(vehicle, package, frozenset(subset))
                    priced = quote(selection, menu)
                    text = _read_back(selection, menu)
                    seen += 1
                    assert not re.search(r"[0-9$]", text)
                    assert text == " ".join(text.split())
                    base, *rest = priced.lines
                    article = "an" if base.label[0] in "aeiou" else "a"
                    assert text.startswith(
                        f"You have {article} {base.label} for your {menu.label(vehicle)}"
                    )
                    total = amount_words(priced.total_cents)
                    if not rest:
                        # One amount: the package's is the total.
                        assert f". Your total is {total}. " in text
                        assert text.count(" dollar") == 1
                    else:
                        assert f" for {amount_words(base.cents)}, " in text
                        for line in rest:
                            assert f"{line.label} for another {amount_words(line.cents)}" in text
                        assert f". That brings your total to {total}. " in text
                        assert text.count(" dollar") == len(priced.lines) + 1
                        assert text.count(", and ") == 1
                    assert text.endswith(" Does everything sound right?")
    assert seen == len(menu.vehicle_classes) * len(menu.packages) * 2 ** len(add_ons)


def test_only_the_first_letter_of_a_label_is_capitalized(menu):
    for item in (*menu.packages, *menu.add_ons):
        text = price_text(item.label, "SUV", 100)
        assert text.startswith(item.label[0].upper() + item.label[1:])
    assert price_text("SUV shampoo", "SUV", 100) == "SUV shampoo for your SUV is one dollar."
    assert price_text("pH wash", "van", 100).startswith("PH wash for your van")


def test_price_text_for_every_item_and_vehicle(menu):
    for vehicle in menu.vehicle_classes:
        for item in (*menu.packages, *menu.add_ons):
            cents = item_price(item.id, vehicle.id, menu)
            text = price_text(item.label, vehicle.label, cents)
            assert text.endswith(f" for your {vehicle.label} is {amount_words(cents)}.")
            assert not re.search(r"[0-9$]", text)


@pytest.mark.parametrize("bad", [0, -5, 1.5, "100", None])
def test_templates_refuse_what_amount_words_refuses(bad):
    with pytest.raises((TypeError, ValueError)):
        price_text("Odor treatment", "van", bad)
