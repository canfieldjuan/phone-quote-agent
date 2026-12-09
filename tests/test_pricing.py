from itertools import chain, combinations

import pytest

from phone_quote_agent.pricing import (
    IncompleteSelectionError,
    UnknownIdError,
    item_price,
    quote,
)
from phone_quote_agent.quote_form import Selection


def subsets(ids):
    return chain.from_iterable(combinations(ids, n) for n in range(len(ids) + 1))


def test_every_selection_matches_an_independent_sum(menu, raw_menu):
    """Every vehicle class x package x add-on subset, against sums taken straight
    from the JSON file without using any code under test."""
    add_on_order = [a["id"] for a in raw_menu["add_ons"]]
    labels = {i["id"]: i["label"] for group in ("packages", "add_ons") for i in raw_menu[group]}
    checked = 0
    for vehicle in raw_menu["base_price_cents"]:
        for package, base in raw_menu["base_price_cents"][vehicle].items():
            for chosen in subsets(add_on_order):
                expected_lines = [(package, labels[package], base)] + [
                    (a, labels[a], raw_menu["add_on_price_cents"][a][vehicle]) for a in chosen
                ]
                expected_total = base + sum(
                    raw_menu["add_on_price_cents"][a][vehicle] for a in chosen
                )
                # Reversed on purpose: line order must come from the menu, not the set.
                result = quote(Selection(vehicle, package, frozenset(reversed(chosen))), menu)
                assert [(x.item_id, x.label, x.cents) for x in result.lines] == expected_lines
                assert result.total_cents == expected_total
                assert type(result.total_cents) is int
                checked += 1
    assert checked == 4 * 3 * 2**5


def test_known_quote(menu):
    result = quote(Selection("suv", "full", frozenset({"pet_hair", "odor_treatment"})), menu)
    assert [(x.item_id, x.cents) for x in result.lines] == [
        ("full", 17000),
        ("pet_hair", 4000),
        ("odor_treatment", 5500),
    ]
    assert result.total_cents == 26500


@pytest.mark.parametrize(
    "selection",
    [
        Selection(),
        Selection(vehicle_class="suv"),
        Selection(package="full"),
        Selection(add_ons=frozenset({"pet_hair"})),
        Selection(vehicle_class="suv", add_ons=frozenset({"pet_hair"})),
        Selection(package="full", add_ons=frozenset({"pet_hair"})),
    ],
)
def test_incomplete_selection_raises(menu, selection):
    with pytest.raises(IncompleteSelectionError):
        quote(selection, menu)


@pytest.mark.parametrize(
    "selection",
    [
        Selection("boat", "full"),
        Selection("full", "full"),
        Selection("suv", "ceramic"),
        Selection("suv", "suv"),
        Selection("suv", "pet_hair"),
        Selection("suv", "full", frozenset({"rust_proofing"})),
        Selection("suv", "full", frozenset({"pet_hair", "full"})),
    ],
)
def test_quote_rejects_ids_outside_the_menu(menu, selection):
    with pytest.raises(UnknownIdError):
        quote(selection, menu)


def test_item_price_equals_the_matching_quote_line(menu):
    all_add_ons = frozenset(menu.add_on_ids())
    checked = 0
    for vehicle in menu.vehicle_class_ids():
        for package in menu.package_ids():
            result = quote(Selection(vehicle, package, all_add_ons), menu)
            assert len(result.lines) == 1 + len(all_add_ons)
            for line in result.lines:
                assert item_price(line.item_id, vehicle, menu) == line.cents
                checked += 1
    assert checked == 4 * 3 * 6


def test_item_price_reads_the_right_cell(menu, raw_menu):
    for vehicle, row in raw_menu["base_price_cents"].items():
        for package, cents in row.items():
            assert item_price(package, vehicle, menu) == cents
    for add_on, row in raw_menu["add_on_price_cents"].items():
        for vehicle, cents in row.items():
            assert item_price(add_on, vehicle, menu) == cents
    # Asymmetric cells, so swapped arguments or swapped tables cannot pass.
    assert item_price("clay_wax", "sedan", menu) != item_price("clay_wax", "van", menu)
    assert item_price("full", "sedan", menu) != item_price("exterior", "sedan", menu)


@pytest.mark.parametrize(
    ("item", "vehicle"),
    [
        ("full", "boat"),
        ("pet_hair", "boat"),
        ("full", "full"),
        ("full", "pet_hair"),
        ("suv", "suv"),  # a vehicle class is not an item with a price
        ("ceramic", "suv"),
        ("", "suv"),
        ("full", ""),
        ("suv", "full"),  # arguments swapped
    ],
)
def test_item_price_rejects_invalid_arguments(menu, item, vehicle):
    with pytest.raises(UnknownIdError):
        item_price(item, vehicle, menu)


def test_price_functions_are_pure(menu):
    selection = Selection("truck", "interior", frozenset({"engine_bay"}))
    version = menu.menu_version
    first = quote(selection, menu)
    assert quote(selection, menu) == first
    assert item_price("engine_bay", "truck", menu) == item_price("engine_bay", "truck", menu)
    assert selection == Selection("truck", "interior", frozenset({"engine_bay"}))
    assert menu.menu_version == version
