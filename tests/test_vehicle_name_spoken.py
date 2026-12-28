"""The caller's name for the vehicle in the call session: contract 6.3
(revision 34), section 12 item 33 (a), (b) and the first part of (c). The real
call session with the production menu and fixed lines, driven message by
message. The quote note and a change of the name alone are tested with the
slices that build them."""

import pytest
from test_another_question import heard
from test_end_of_quote import Call, K, kinds

from phone_quote_agent.model_view import ProposalOutcome, Reason
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.session import (
    AddOnOffer,
    Confirm,
    PriceLine,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    State,
)

JEEP = "I have a 2017 Jeep Cherokee... Grand Cherokee."
FORD = "A Ford, uh, F-150."


def outcome(call):
    return [e for e in call.session.view if isinstance(e, ProposalOutcome)][-1]


def said(call, name, *prompts, vehicle_class="suv"):
    """The caller says each prompt, and the model answers the last one with
    the vehicle class and the name. Returns what that response sent."""
    for prompt in prompts[:-1]:
        call.turn([], caller_text=prompt)
    return call.turn([SetVehicleClass(vehicle_class, name)], caller_text=prompts[-1])


def named(name, prompt):
    call = Call()
    said(call, name, prompt)
    assert call.session.vehicle_name == name
    return call


# --- (a) admission, at the call session ---------------------------------------------


@pytest.mark.parametrize(
    ("name", "prompts", "kept"),
    [
        ("2017 Jeep Grand Cherokee", [JEEP], "2017 Jeep Grand Cherokee"),
        ("2017 Grand Cherokee", [JEEP], "2017 Grand Cherokee"),
        ("Ford F-150", [FORD], "Ford F-150"),
        ("Ford F150", [FORD], "Ford F150"),
        ("Jeep Grand Cherokee", ["It's a Jeep.", "The Grand Cherokee."], "Jeep Grand Cherokee"),
        ("grand cherokee", [JEEP], "grand cherokee"),
        ("Tahoe 60", ["It's a Tahoe 60."], "Tahoe 60"),
        (
            "2017 Jeep Grand Cherokee Trail Hawk",
            [JEEP + " Trail Hawk."],
            "2017 Jeep Grand Cherokee Trail Hawk",
        ),
        (
            "Chrysler Town and Country",
            ["A Chrysler Town and Country."],
            "Chrysler Town and Country",
        ),
        ("Grand  Cherokee ", [JEEP], "Grand Cherokee"),
    ],
)
def test_an_admitted_name_is_held_and_the_outcome_says_it_was_used(name, prompts, kept):
    call = Call()
    said(call, name, *prompts)
    assert call.session.vehicle_name == kept
    assert call.session.selection.vehicle_class == "suv"
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (True, Reason.CHANGED, True)


@pytest.mark.parametrize(
    ("name", "prompts"),
    [
        ("-Tahoe", ["A Tahoe."]),
        ("Tahoe-", ["A Tahoe."]),
        ("F--150", [FORD]),
        ("Honda Civic", [JEEP]),
        ("Cherokee Jeep 2017", ["A 2017 Jeep Cherokee."]),
        ("Jeep Grand Cherokee", ["It's a Jeep.", "Um.", "The Grand Cherokee."]),
        ("2017 Jeep Grand Cherokee Trail Hawk X", [JEEP + " Trail Hawk X."]),
        ("Grand Cherokee!", [JEEP]),
        ("", [JEEP]),
        ("Tahoe for sixty", ["A Tahoe for sixty."]),
        ("Tahoe dollars", ["A Tahoe, how many dollars?"]),
        # Not text at all.
        (2017, ["A 2017."]),
        (["Grand Cherokee"], [JEEP]),
    ],
)
def test_a_refused_name_is_not_held_and_changes_nothing_else(name, prompts):
    call = Call()
    says = said(call, name, *prompts)
    assert call.session.vehicle_name is None
    # The vehicle class is set as if no name had been sent.
    assert call.session.selection == Selection("suv", None, frozenset())
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (True, Reason.CHANGED, False)
    assert heard(says)[0] == (K.CHANGE_ACKNOWLEDGED, "Got it, your SUV.")


def test_a_proposal_without_a_name_says_nothing_about_one():
    call = Call()
    call.turn([SetVehicleClass("suv")], caller_text=JEEP)
    assert call.session.vehicle_name is None
    assert outcome(call).name_used is None


def test_a_name_beside_a_class_that_is_not_in_the_menu_is_not_held():
    call = named("Grand Cherokee", JEEP)
    call.turn([SetVehicleClass("tank", "Jeep")], caller_text="A Jeep tank.")
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (False, Reason.NOT_IN_MENU, None)
    assert call.session.vehicle_name == "Grand Cherokee"


def test_a_name_is_admitted_from_this_calls_prompts_only():
    # The words were said in another call.
    other = Call()
    said(other, "Grand Cherokee", JEEP)
    call = Call()
    said(call, "Grand Cherokee", "An SUV.")
    assert call.session.vehicle_name is None
    assert outcome(call).name_used is False


# --- (b) where it is spoken ----------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "in_read_back"),
    [("Grand Cherokee", "Grand Cherokee"), ("2017 Grand Cherokee", "Grand Cherokee")],
)
def test_the_name_is_spoken_in_the_four_lines(name, in_read_back):
    call = Call()
    says = said(call, name, JEEP)
    assert heard(says) == [
        (K.CHANGE_ACKNOWLEDGED, f"Got it, your {name}."),
        (K.ASK_PACKAGE, call.sent[-1].text),
    ]
    # A price answer.
    assert heard(call.turn([SayPrice("full")]))[0] == (
        K.PRICE,
        f"Full detail for your {name} is one hundred seventy dollars.",
    )
    # The price line.
    assert heard(call.turn([SetPackage("exterior")])) == [
        (
            K.PRICE_LINE,
            f"Got it. The exterior detail for your {name} is seventy five dollars. "
            "How does that sound?",
        )
    ]
    assert kinds(call.turn([])) == [K.ASK_ADD_ONS]
    # The read-back.
    [read_back] = call.turn([])
    assert read_back.kind is K.READ_BACK
    assert f"Exterior detail for your {in_read_back}, seventy five dollars." in read_back.text
    assert "SUV" not in read_back.text
    assert ("2017" in read_back.text) is False
    assert call.session.state is State.READ_BACK


def read_back_of(name, prompt):
    call = named(name, prompt)
    call.turn([SetPackage("exterior")])
    call.turn([])
    [read_back] = call.turn([])
    assert read_back.kind is K.READ_BACK
    return call, read_back.text


@pytest.mark.parametrize(
    ("name", "prompt"),
    [
        ("F-150", "An F-150."),
        ("O'Brien Special", "An O'Brien Special."),
        ("Cherokee 2017", "A Cherokee 2017."),
        ("2017", "A 2017."),
        ("1899 Cherokee", "An 1899 Cherokee."),
        ("2100 Cherokee", "A 2100 Cherokee."),
        ("Citro\u00ebn", "A Citro\u00ebn."),
    ],
)
def test_the_read_back_says_the_menus_label_for_a_name_it_cannot_say(name, prompt):
    call, text = read_back_of(name, prompt)
    assert "Exterior detail for your SUV, seventy five dollars." in text
    assert name not in text
    # The name is still held, and still spoken where nothing depends on it.
    assert call.session.vehicle_name == name


@pytest.mark.parametrize("year", ["1900", "2099"])
def test_the_read_back_leaves_out_a_year_in_front(year):
    _, text = read_back_of(f"{year} Cherokee", f"A {year} Cherokee.")
    assert "Exterior detail for your Cherokee, seventy five dollars." in text
    assert year not in text


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_answer_beside_the_vehicle_class_uses_the_name_that_response_leaves(order):
    proposals = [SetVehicleClass("suv", "Grand Cherokee"), SayPrice("full")]
    if order:
        proposals.reverse()
    call = Call()
    says = call.turn(proposals, caller_text=JEEP + " How much is the full detail?")
    assert (
        K.PRICE,
        "Full detail for your Grand Cherokee is one hundred seventy dollars.",
    ) in heard(says)


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_answer_beside_a_change_of_class_does_not_use_the_old_name(order):
    call = named("Grand Cherokee", JEEP)
    proposals = [SetVehicleClass("truck"), SayPrice("full")]
    if order:
        proposals.reverse()
    says = call.turn(proposals, caller_text="Actually it's a pickup. How much is the full detail?")
    [answer] = [text for kind, text in heard(says) if kind is K.PRICE]
    assert answer.startswith("Full detail for your pickup truck is ")
    assert call.session.vehicle_name is None


@pytest.mark.parametrize("order", [0, 1])
def test_a_price_answer_beside_a_class_not_in_the_menu_keeps_the_name_held(order):
    call = named("Grand Cherokee", JEEP)
    proposals = [SetVehicleClass("tank", "Jeep"), SayPrice("full")]
    if order:
        proposals.reverse()
    says = call.turn(proposals, caller_text="A Jeep tank. How much is the full detail?")
    assert heard(says)[0] == (
        K.PRICE,
        "Full detail for your Grand Cherokee is one hundred seventy dollars.",
    )
    assert call.session.vehicle_name == "Grand Cherokee"


def test_the_snapshot_names_the_vehicle_class_and_holds_no_name():
    call, _ = read_back_of("2017 Grand Cherokee", JEEP)
    call.turn([Confirm(call.session.version)], caller_text="Yes.")
    assert call.session.state is State.CONFIRMED
    snapshot = call.session.snapshots[call.session.version]
    assert snapshot.selection == Selection("suv", "exterior", frozenset())
    assert [line.label for line in snapshot.lines] == ["exterior detail"]
    assert "Cherokee" not in repr(snapshot)


def state_of(call):
    session = call.session
    return (
        session.state,
        session.version,
        session.selection,
        session.vehicle_name,
        session.price_line,
        session.add_on_offer,
        session.priced.copy(),
        session.held,
    )


@pytest.mark.parametrize("line", ["acknowledgement", "price answer", "price line"])
def test_a_line_with_a_name_in_digits_reported_played_otherwise_changes_nothing(line):
    """No trace shows how digits or a hyphen are reported as played. Nothing
    depends on these three lines being reported played in full."""
    call = Call()
    call.ask(FORD)
    proposals = {
        "acknowledgement": [SetVehicleClass("truck", "Ford F-150")],
        "price answer": [SetVehicleClass("truck", "Ford F-150"), SayPrice("full")],
        "price line": [SetVehicleClass("truck", "Ford F-150"), SetPackage("exterior")],
    }[line]
    first = len(call.sent)
    call.answer(proposals)
    before = state_of(call)
    # Each line is heard as it is sent; the name is reported in other words.
    at = first
    while at < len(call.sent):
        call.hear(call.sent[at].text.replace("Ford F-150", "ford F one fifty"))
        at += 1
    named_lines = [s for s in call.sent[first:] if "your Ford F-150" in s.text]
    assert [s.kind for s in named_lines] == {
        "acknowledgement": [K.CHANGE_ACKNOWLEDGED],
        "price answer": [K.CHANGE_ACKNOWLEDGED, K.PRICE],
        "price line": [K.PRICE_LINE],
    }[line]
    assert call.session._speech.mismatches == len(named_lines)
    assert state_of(call) == before
    assert call.ends() == []
    # The call goes on.
    if line == "price line":
        assert call.session.price_line is PriceLine.ASKED
        assert kinds(call.turn([])) == [K.ASK_ADD_ONS]
        assert call.session.add_on_offer is AddOnOffer.ASKED
    else:
        assert kinds(call.turn([SetPackage("exterior")])) == [K.PRICE_LINE]


# --- (c) keeping and replacing ----------------------------------------------------------


def test_the_same_class_again_with_no_name_keeps_the_name():
    call = named("Grand Cherokee", JEEP)
    call.turn([SetVehicleClass("suv")], caller_text="Yes, an SUV.")
    assert call.session.vehicle_name == "Grand Cherokee"
    assert outcome(call).name_used is None


def test_the_same_class_again_with_a_refused_name_keeps_the_name():
    call = named("Grand Cherokee", JEEP)
    call.turn([SetVehicleClass("suv", "Honda Civic")], caller_text="Yes, an SUV.")
    assert call.session.vehicle_name == "Grand Cherokee"
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (True, Reason.NO_OP, False)


def test_the_same_class_again_with_an_admitted_name_replaces_it():
    call = named("Grand Cherokee", JEEP)
    version = call.session.version
    call.turn([SetVehicleClass("suv", "Wagoneer")], caller_text="No, it's a Wagoneer.")
    assert call.session.vehicle_name == "Wagoneer"
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (True, Reason.NO_OP, True)
    assert call.session.version == version


def test_another_class_with_no_name_clears_it():
    call = named("Grand Cherokee", JEEP)
    says = call.turn([SetVehicleClass("truck")], caller_text="Actually it's a pickup.")
    assert call.session.vehicle_name is None
    assert heard(says)[0] == (K.CHANGE_ACKNOWLEDGED, "Got it, your pickup truck.")


def test_another_class_with_a_refused_name_clears_it():
    call = named("Grand Cherokee", JEEP)
    call.turn([SetVehicleClass("truck", "Honda Ridgeline")], caller_text="It's a pickup.")
    assert call.session.vehicle_name is None
    assert outcome(call).name_used is False


def test_another_class_with_an_admitted_name_takes_it():
    call = named("Grand Cherokee", JEEP)
    says = call.turn([SetVehicleClass("truck", "Ford F-150")], caller_text=FORD)
    assert call.session.vehicle_name == "Ford F-150"
    assert heard(says)[0] == (K.CHANGE_ACKNOWLEDGED, "Got it, your Ford F-150.")
