import pytest

from phone_quote_agent.quote_form import Outcome, QuoteForm, Selection


class StrSubclass(str):
    pass


@pytest.fixture
def form(menu) -> QuoteForm:
    return QuoteForm(menu)


def test_starts_empty_at_version_zero(form):
    assert form.selection == Selection()
    assert form.version == 0
    assert not form.selection.is_complete


def test_each_effective_change_adds_exactly_one(form):
    steps = [
        (form.set_vehicle_class, "suv"),
        (form.set_package, "full"),
        (form.add_add_on, "pet_hair"),
        (form.add_add_on, "clay_wax"),
        (form.remove_add_on, "pet_hair"),
        (form.set_vehicle_class, "van"),
        (form.set_package, "interior"),
    ]
    for expected_version, (operation, item_id) in enumerate(steps, start=1):
        assert operation(item_id) is Outcome.CHANGED
        assert form.version == expected_version
    assert form.selection == Selection("van", "interior", frozenset({"clay_wax"}))


def test_no_ops_do_not_change_version(form):
    form.set_vehicle_class("suv")
    form.set_package("full")
    form.add_add_on("pet_hair")
    before = (form.selection, form.version)
    assert form.set_vehicle_class("suv") is Outcome.NO_OP
    assert form.set_package("full") is Outcome.NO_OP
    assert form.add_add_on("pet_hair") is Outcome.NO_OP
    assert form.remove_add_on("clay_wax") is Outcome.NO_OP
    assert (form.selection, form.version) == before


@pytest.mark.parametrize(
    ("operation", "bad_id"),
    [
        ("set_vehicle_class", "boat"),
        ("set_vehicle_class", "full"),  # a real id, wrong list
        ("set_vehicle_class", "pet_hair"),
        ("set_vehicle_class", ""),
        ("set_vehicle_class", "SUV"),
        ("set_package", "ceramic"),
        ("set_package", "suv"),
        ("set_package", "pet_hair"),
        ("add_add_on", "rust_proofing"),
        ("add_add_on", "full"),
        ("add_add_on", "suv"),
        ("remove_add_on", "rust_proofing"),
        ("remove_add_on", "full"),
    ],
)
def test_ids_outside_the_right_menu_list_are_rejected(form, operation, bad_id):
    form.set_vehicle_class("suv")
    form.set_package("full")
    form.add_add_on("pet_hair")
    before = (form.selection, form.version)
    assert getattr(form, operation)(bad_id) is Outcome.REJECTED
    assert (form.selection, form.version) == before


@pytest.mark.parametrize(
    "not_a_string",
    [
        None,
        7,
        1.5,
        True,
        b"suv",
        ("suv",),
        frozenset({"suv"}),
        ["suv"],
        {"suv"},
        {"id": "suv"},
        StrSubclass("suv"),  # equal to a menu id, but not exactly a str
    ],
)
@pytest.mark.parametrize(
    "operation", ["set_vehicle_class", "set_package", "add_add_on", "remove_add_on"]
)
def test_non_string_ids_are_rejected_not_raised(form, operation, not_a_string):
    form.set_vehicle_class("suv")
    form.set_package("full")
    form.add_add_on("pet_hair")
    before = (form.selection, form.version)
    assert getattr(form, operation)(not_a_string) is Outcome.REJECTED
    assert (form.selection, form.version) == before


def test_completeness(form):
    form.add_add_on("pet_hair")
    assert not form.selection.is_complete
    form.set_package("full")
    assert not form.selection.is_complete
    form.set_vehicle_class("sedan")
    assert form.selection.is_complete


def test_state_only_ever_holds_menu_ids(form, menu):
    attempts = ["suv", "boat", "full", "pet_hair", "", "clay_wax", "van", "interior", "x" * 40]
    for item_id in attempts:
        for operation in (form.set_vehicle_class, form.set_package, form.add_add_on):
            operation(item_id)
            sel = form.selection
            assert sel.vehicle_class is None or sel.vehicle_class in menu.vehicle_class_ids()
            assert sel.package is None or sel.package in menu.package_ids()
            assert sel.add_ons <= menu.add_on_ids()


def test_forms_do_not_share_state(menu):
    first, second = QuoteForm(menu), QuoteForm(menu)
    first.set_vehicle_class("suv")
    first.add_add_on("pet_hair")
    assert second.selection == Selection()
    assert second.version == 0
