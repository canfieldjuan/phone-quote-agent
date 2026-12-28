import json

import pytest

from phone_quote_agent.menu import MenuError, load_menu, parse_menu


def parse(raw: dict):
    return parse_menu(json.dumps(raw))


def test_sample_menu_loads(menu):
    assert [i.id for i in menu.vehicle_classes] == ["sedan", "suv", "truck", "van"]
    assert [i.id for i in menu.packages] == ["exterior", "interior", "full"]
    assert len(menu.add_ons) == 5
    assert menu.label("suv") == "SUV"
    assert len(menu.menu_version) == 64


def test_menu_is_immutable(menu):
    with pytest.raises(TypeError):
        menu.base_price_cents[("sedan", "full")] = 1
    with pytest.raises(TypeError):
        menu.add_on_price_cents[("pet_hair", "sedan")] = 1
    with pytest.raises(AttributeError):
        menu.packages = ()


def test_unreadable_file_is_a_menu_error(tmp_path):
    with pytest.raises(MenuError):
        load_menu(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_bytes(b"\xff\xfe")
    with pytest.raises(MenuError):
        load_menu(bad)


@pytest.mark.parametrize("text", ["", "{", "[]", '"menu"', "null", "3"])
def test_not_a_json_object(text):
    with pytest.raises(MenuError):
        parse_menu(text)


def test_duplicate_json_key_rejected(raw_menu):
    text = json.dumps(raw_menu)
    assert parse_menu(text)
    duplicated = text[:-1] + ', "packages": []}'
    with pytest.raises(MenuError, match=r"^duplicate key .packages.$"):
        parse_menu(duplicated)


def test_inputs_the_parser_gives_up_on_are_menu_errors(raw_menu):
    """Which exception the JSON parser raises for these depends on the
    interpreter and its limits, so only the outcome is asserted here."""
    huge_integer = json.dumps(raw_menu).replace("6000", "9" * 5000, 1)
    with pytest.raises(MenuError):
        parse_menu(huge_integer)
    with pytest.raises(MenuError):
        parse_menu("[" * 100_000)


@pytest.mark.parametrize("raised", [ValueError("too long"), RecursionError("too deep")])
def test_parser_exceptions_are_wrapped(monkeypatch, raw_menu, raised):
    """Pins each wrapped exception type without relying on what a given
    interpreter happens to raise for a given input."""

    def failing_loads(*args, **kwargs):
        raise raised

    monkeypatch.setattr("phone_quote_agent.menu.json.loads", failing_loads)
    with pytest.raises(MenuError, match=type(raised).__name__) as caught:
        parse_menu(json.dumps(raw_menu))
    assert caught.value.__cause__ is raised


def test_nan_rejected(raw_menu):
    text = json.dumps(raw_menu).replace("6000", "NaN", 1)
    with pytest.raises(MenuError):
        parse_menu(text)


# --- the business name (contract 3; item 18 (a)) -------------------------------------


def test_the_sample_business_name_loads(menu):
    assert menu.business_name == "Curbside Shine Mobile Detailing"


@pytest.mark.parametrize("good", ["C", "x" * 60, "A" + " " * 58 + "Z"])
def test_a_business_name_of_1_to_60_characters_is_accepted(raw_menu, good):
    raw_menu["business_name"] = good
    assert parse(raw_menu).business_name == good


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "x" * 61,
        " Curbside Shine",
        "Curbside Shine ",
        "Curbside\nShine",
        "Curbside\tShine",
        "Curbside\u200bShine",
        "Curbside\x00Shine",
        "$5 Detailing",
        "Five Dollar Detailing",
        "Bucks Mobile Detailing",
        None,
        42,
        ["Curbside Shine"],
        {"name": "Curbside Shine"},
        True,
    ],
    ids=repr,
)
def test_a_business_name_outside_the_rule_is_refused_at_startup(raw_menu, bad):
    raw_menu["business_name"] = bad
    with pytest.raises(MenuError, match="business_name"):
        parse(raw_menu)


def test_the_business_name_changes_the_menu_version(raw_menu):
    """The name is part of the parsed menu, so the snapshot's menu_version (6.2
    rule 6) tells two businesses apart."""
    before = parse(raw_menu).menu_version
    raw_menu["business_name"] = "Northside Auto Spa"
    assert parse(raw_menu).menu_version != before


# --- no extra keys, no missing keys -------------------------------------------------


@pytest.mark.parametrize(
    "key",
    [
        "business_name",
        "vehicle_classes",
        "packages",
        "add_ons",
        "base_price_cents",
        "add_on_price_cents",
    ],
)
def test_missing_top_level_key(raw_menu, key):
    del raw_menu[key]
    with pytest.raises(MenuError):
        parse(raw_menu)


def test_extra_top_level_key(raw_menu):
    raw_menu["menu_version"] = "abc"
    with pytest.raises(MenuError):
        parse(raw_menu)


@pytest.mark.parametrize("group", ["vehicle_classes", "packages", "add_ons"])
def test_item_shape(raw_menu, group):
    assert parse(raw_menu)

    extra = json.loads(json.dumps(raw_menu))
    extra[group][0]["price"] = 100
    with pytest.raises(MenuError):
        parse(extra)

    for key in ("id", "label", "description"):
        missing = json.loads(json.dumps(raw_menu))
        del missing[group][0][key]
        with pytest.raises(MenuError):
            parse(missing)

    not_object = json.loads(json.dumps(raw_menu))
    not_object[group][0] = "sedan"
    with pytest.raises(MenuError, match=r"\[0\] must be an object"):
        parse(not_object)

    not_list = json.loads(json.dumps(raw_menu))
    not_list[group] = {}
    with pytest.raises(MenuError, match=f"{group} must be a list"):
        parse(not_list)


# --- ids ------------------------------------------------------------------------------


def rename_add_on(raw: dict, old: str, new) -> dict:
    for item in raw["add_ons"]:
        if item["id"] == old:
            item["id"] = new
    raw["add_on_price_cents"][new if isinstance(new, str) else "x"] = raw["add_on_price_cents"].pop(
        old
    )
    raw["add_on_offers"] = {
        package: [new if item_id == old else item_id for item_id in listed]
        for package, listed in raw["add_on_offers"].items()
    }
    return raw


@pytest.mark.parametrize("good", ["a", "a_1", "pet_hair2", "a" * 32])
def test_valid_ids(raw_menu, good):
    assert parse(rename_add_on(raw_menu, "pet_hair", good))


@pytest.mark.parametrize(
    "bad", ["", "Sedan", "1abc", "_a", "a-b", "a b", "a" * 33, "pet_hair\n", "é", 7, None]
)
def test_invalid_ids(raw_menu, bad):
    with pytest.raises(MenuError):
        parse(rename_add_on(raw_menu, "pet_hair", bad))


def test_duplicate_id_in_one_list(raw_menu):
    raw_menu["add_ons"].append(dict(raw_menu["add_ons"][0]))
    with pytest.raises(MenuError, match="more than once"):
        parse(raw_menu)


def test_duplicate_id_across_lists(raw_menu):
    # An add-on named like a package, with both price maps kept total.
    with pytest.raises(MenuError, match="more than once"):
        parse(rename_add_on(raw_menu, "pet_hair", "full"))


# --- labels and descriptions ----------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "limit"),
    [("label", 40), ("description", 200)],
)
def test_text_length_bounds(raw_menu, field, limit):
    for good in ("x", "x" * limit):
        raw_menu["packages"][0][field] = good
        assert parse(raw_menu)
    for bad in ("", "x" * (limit + 1)):
        raw_menu["packages"][0][field] = bad
        with pytest.raises(MenuError):
            parse(raw_menu)


@pytest.mark.parametrize("field", ["label", "description"])
@pytest.mark.parametrize("bad", ["two\nlines", "tab\there", "bell\x07", 5, None, ["x"]])
def test_text_must_be_one_printable_line(raw_menu, field, bad):
    raw_menu["add_ons"][0][field] = bad
    with pytest.raises(MenuError):
        parse(raw_menu)


@pytest.mark.parametrize("group", ["vehicle_classes", "packages", "add_ons"])
@pytest.mark.parametrize("field", ["label", "description"])
@pytest.mark.parametrize("bad", [" Pet hair", "Pet hair ", " ", "  Pet hair  "])
def test_text_must_not_start_or_end_with_a_space(raw_menu, group, field, bad):
    raw_menu[group][0][field] = bad
    with pytest.raises(MenuError, match="start or end with a space"):
        parse(raw_menu)


@pytest.mark.parametrize("field", ["label", "description"])
@pytest.mark.parametrize("good", ["Pet hair", "a b", "Pet  hair removal", "x"])
def test_text_with_inner_spaces_passes(raw_menu, field, good):
    # An add-on's description also ends with a full stop (revision 34).
    raw_menu["add_ons"][0][field] = good + "." if field == "description" else good
    assert parse(raw_menu)


def _without_items(raw_menu, group):
    """Empty one item list, with the price maps kept total over what is left."""
    raw_menu[group] = []
    if group == "vehicle_classes":
        raw_menu["base_price_cents"] = {}
        raw_menu["add_on_price_cents"] = {k: {} for k in raw_menu["add_on_price_cents"]}
    elif group == "packages":
        raw_menu["base_price_cents"] = {k: {} for k in raw_menu["base_price_cents"]}
        raw_menu["add_on_offers"] = {}
    else:
        raw_menu["add_on_price_cents"] = {}
        raw_menu["add_on_offers"] = {k: [] for k in raw_menu["add_on_offers"]}
    return raw_menu


@pytest.mark.parametrize("group", ["vehicle_classes", "packages"])
def test_vehicle_classes_and_packages_must_not_be_empty(raw_menu, group):
    with pytest.raises(MenuError, match=f"{group} must hold at least one item"):
        parse(_without_items(raw_menu, group))


def test_add_ons_may_be_empty(raw_menu):
    menu = parse(_without_items(raw_menu, "add_ons"))
    assert menu.add_ons == ()
    assert menu.add_on_ids() == frozenset()


@pytest.mark.parametrize("group", ["vehicle_classes", "packages"])
def test_one_vehicle_class_or_package_is_enough(raw_menu, group):
    keep = raw_menu[group][0]["id"]
    raw_menu[group] = raw_menu[group][:1]
    if group == "vehicle_classes":
        raw_menu["base_price_cents"] = {keep: raw_menu["base_price_cents"][keep]}
        raw_menu["add_on_price_cents"] = {
            k: {keep: v[keep]} for k, v in raw_menu["add_on_price_cents"].items()
        }
    else:
        raw_menu["base_price_cents"] = {
            k: {keep: v[keep]} for k, v in raw_menu["base_price_cents"].items()
        }
        raw_menu["add_on_offers"] = {keep: raw_menu["add_on_offers"][keep]}
    assert parse(raw_menu)


@pytest.mark.parametrize("field", ["label", "description"])
@pytest.mark.parametrize("bad", ["our $199 special", "only 20 bucks", "Ninety dollars off"])
def test_text_must_not_state_money(raw_menu, field, bad):
    raw_menu["add_ons"][0][field] = bad
    with pytest.raises(MenuError, match="money"):
        parse(raw_menu)


@pytest.mark.parametrize("field", ["label", "description"])
def test_text_with_plain_numbers_and_lookalikes_passes(raw_menu, field):
    text = "2 coats, 100 percent hand done"
    raw_menu["add_ons"][0][field] = text + "." if field == "description" else text
    assert parse(raw_menu)


# --- prices ---------------------------------------------------------------------------


@pytest.mark.parametrize("good", [1, 2, 9_999_999, 10_000_000])
def test_price_bounds_pass(raw_menu, good):
    raw_menu["base_price_cents"]["sedan"]["full"] = good
    raw_menu["add_on_price_cents"]["pet_hair"]["van"] = good
    assert parse(raw_menu)


@pytest.mark.parametrize("bad", [0, -1, 10_000_001, 1.5, 100.0, "100", True, False, None, [100]])
@pytest.mark.parametrize("table", ["base", "add_on"])
def test_price_bounds_fail(raw_menu, bad, table):
    if table == "base":
        raw_menu["base_price_cents"]["sedan"]["full"] = bad
    else:
        raw_menu["add_on_price_cents"]["pet_hair"]["van"] = bad
    with pytest.raises(MenuError):
        parse(raw_menu)


def test_base_price_map_must_be_total_and_exact(raw_menu):
    missing_pair = json.loads(json.dumps(raw_menu))
    del missing_pair["base_price_cents"]["van"]["full"]
    with pytest.raises(MenuError):
        parse(missing_pair)

    missing_row = json.loads(json.dumps(raw_menu))
    del missing_row["base_price_cents"]["van"]
    with pytest.raises(MenuError):
        parse(missing_row)

    extra_row = json.loads(json.dumps(raw_menu))
    extra_row["base_price_cents"]["boat"] = dict(extra_row["base_price_cents"]["van"])
    with pytest.raises(MenuError):
        parse(extra_row)

    extra_pair = json.loads(json.dumps(raw_menu))
    extra_pair["base_price_cents"]["van"]["ceramic"] = 100
    with pytest.raises(MenuError):
        parse(extra_pair)

    row_not_object = json.loads(json.dumps(raw_menu))
    row_not_object["base_price_cents"]["van"] = 100
    with pytest.raises(MenuError, match=r"base_price_cents\.van must be an object"):
        parse(row_not_object)

    map_not_object = json.loads(json.dumps(raw_menu))
    map_not_object["base_price_cents"] = []
    with pytest.raises(MenuError, match="base_price_cents must be an object"):
        parse(map_not_object)


def test_add_on_price_map_must_be_total_and_exact(raw_menu):
    missing_pair = json.loads(json.dumps(raw_menu))
    del missing_pair["add_on_price_cents"]["clay_wax"]["truck"]
    with pytest.raises(MenuError):
        parse(missing_pair)

    missing_row = json.loads(json.dumps(raw_menu))
    del missing_row["add_on_price_cents"]["clay_wax"]
    with pytest.raises(MenuError):
        parse(missing_row)

    extra_row = json.loads(json.dumps(raw_menu))
    extra_row["add_on_price_cents"]["ceramic"] = dict(extra_row["add_on_price_cents"]["clay_wax"])
    with pytest.raises(MenuError):
        parse(extra_row)

    extra_pair = json.loads(json.dumps(raw_menu))
    extra_pair["add_on_price_cents"]["clay_wax"]["boat"] = 100
    with pytest.raises(MenuError):
        parse(extra_pair)

    map_not_object = json.loads(json.dumps(raw_menu))
    map_not_object["add_on_price_cents"] = []
    with pytest.raises(MenuError, match="add_on_price_cents must be an object"):
        parse(map_not_object)

    row_not_object = json.loads(json.dumps(raw_menu))
    row_not_object["add_on_price_cents"]["clay_wax"] = [100]
    with pytest.raises(MenuError, match=r"add_on_price_cents\.clay_wax must be an object"):
        parse(row_not_object)


# --- menu_version ---------------------------------------------------------------------


def test_menu_version_ignores_formatting_and_key_order(raw_menu):
    compact = json.dumps(raw_menu, separators=(",", ":"))
    spaced = json.dumps(dict(reversed(list(raw_menu.items()))), indent=4)
    assert parse_menu(compact).menu_version == parse_menu(spaced).menu_version


def test_menu_version_changes_with_content(raw_menu):
    before = parse(raw_menu).menu_version
    raw_menu["base_price_cents"]["sedan"]["full"] += 1
    price_changed = parse(raw_menu).menu_version
    raw_menu["packages"][0]["label"] = "outside detail"
    label_changed = parse(raw_menu).menu_version
    assert len({before, price_changed, label_changed}) == 3


# --- Section 3, revision 33: add_on_offers (evidence 32 (c)) ---------------------


def test_the_sample_menu_offers_the_add_ons_listed_for_each_package(menu):
    """Hand-copied from section 3: the lists, in the order they are named."""
    assert dict(menu.add_on_offers) == {
        "exterior": ("clay_wax", "headlight_restoration", "engine_bay"),
        "interior": ("pet_hair", "odor_treatment"),
        "full": ("pet_hair", "clay_wax", "odor_treatment"),
    }


def test_an_offer_list_keeps_its_own_order_not_the_menus(raw_menu):
    raw_menu["add_on_offers"]["full"] = ["odor_treatment", "pet_hair"]
    assert parse(raw_menu).add_on_offers["full"] == ("odor_treatment", "pet_hair")


def test_an_offer_list_may_be_empty(raw_menu):
    raw_menu["add_on_offers"]["interior"] = []
    assert parse(raw_menu).add_on_offers["interior"] == ()


def test_an_add_on_may_be_on_no_list(raw_menu):
    """The lists decide what is offered and nothing else."""
    raw_menu["add_on_offers"] = {package: [] for package in raw_menu["add_on_offers"]}
    menu = parse(raw_menu)
    assert menu.add_on_ids() == {i["id"] for i in raw_menu["add_ons"]}


def test_the_offers_change_the_menu_version(raw_menu):
    before = parse(raw_menu).menu_version
    raw_menu["add_on_offers"]["full"].reverse()
    assert parse(raw_menu).menu_version != before


def _offers(raw_menu, change):
    change(raw_menu["add_on_offers"])
    return raw_menu


@pytest.mark.parametrize(
    "change",
    [
        lambda offers: offers.pop("interior"),
        lambda offers: offers.update(deluxe=[]),
        lambda offers: offers.update(pet_hair=[]),
        lambda offers: offers.update(full=["pet_hair", "wheels"]),
        lambda offers: offers.update(full=["pet_hair", "exterior"]),
        lambda offers: offers.update(full=["pet_hair", "suv"]),
        lambda offers: offers.update(full=["pet_hair", "clay_wax", "pet_hair"]),
        lambda offers: offers.update(full="pet_hair"),
        lambda offers: offers.update(full={"pet_hair": True}),
        lambda offers: offers.update(full=None),
        lambda offers: offers.update(full=["pet_hair", 7]),
        lambda offers: offers.update(full=["pet_hair", None]),
        lambda offers: offers.update(full=[["pet_hair"]]),
        lambda offers: offers.update(full=[{"id": "pet_hair"}]),
        lambda offers: offers.update(full=["Pet hair removal"]),
    ],
    ids=[
        "package-missing",
        "key-not-a-package",
        "key-an-add-on",
        "id-not-in-the-menu",
        "id-a-package",
        "id-a-vehicle-class",
        "id-twice",
        "a-string",
        "an-object",
        "null",
        "a-number-in-the-list",
        "null-in-the-list",
        "a-list-in-the-list",
        "an-object-in-the-list",
        "a-label-not-an-id",
    ],
)
def test_a_bad_offer_list_is_a_startup_failure(raw_menu, change):
    with pytest.raises(MenuError):
        parse(_offers(raw_menu, change))


@pytest.mark.parametrize("value", [None, [], "full", 7])
def test_add_on_offers_must_be_an_object(raw_menu, value):
    raw_menu["add_on_offers"] = value
    with pytest.raises(MenuError):
        parse(raw_menu)


def test_a_menu_without_add_on_offers_is_a_startup_failure(raw_menu):
    del raw_menu["add_on_offers"]
    with pytest.raises(MenuError):
        parse(raw_menu)
