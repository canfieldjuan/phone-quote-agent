"""Contract 6.4: the model's proposals as strict tools, their id fields enums
generated from the menu, and the decoder back to the call session's proposals.
The call session still validates every proposal (6.4), so the last tests run
decoded tool calls through a real session."""

import json
from pathlib import Path

import pytest

from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import parse_menu
from phone_quote_agent.model_tools import TOOLS, UnknownTool, decode, tool_definitions
from phone_quote_agent.model_view import ProposalName, Reason, menu_view
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.opening import opening_line
from phone_quote_agent.session import (
    MODEL_HANDOFF_REASONS,
    AddAddOn,
    CallSession,
    Confirm,
    DeclineOffMenu,
    ProposalResult,
    RemoveAddOn,
    RequestHandoff,
    RequestModel,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    Timing,
)

MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"


def definitions(menu):
    return {d["name"]: d for d in tool_definitions(menu_view(menu))}


def argument_schema(definition):
    """The schema of the tool's one required argument."""
    [name] = definition["input_schema"]["required"]
    return definition["input_schema"]["properties"][name]


def test_the_tools_are_the_proposals_of_6_4(menu):
    # set_sms_consent joins with slice 9, which owns the SMS.
    assert [d["name"] for d in tool_definitions(menu_view(menu))] == [
        "set_vehicle_class",
        "set_package",
        "add_add_on",
        "remove_add_on",
        "say_price",
        "did_you_mean",
        "confirm",
        "decline_off_menu",
        "request_handoff",
    ]


def test_the_tools_are_named_by_the_names_outcomes_record():
    """The view records a proposal's name (6.3); a tool exists for each."""
    assert [tool.name for tool in TOOLS] == list(ProposalName)


def test_every_tool_is_strict_and_closed(menu):
    for definition in tool_definitions(menu_view(menu)):
        schema = definition["input_schema"]
        assert definition["strict"] is True, definition["name"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        # A model on the strict decoder writes properties in schema order and
        # cannot go back to one it skipped, so an optional one comes last.
        names = list(schema["properties"])
        assert schema["required"] == names[: len(schema["required"])]
        assert definition["description"].strip()


def test_the_one_optional_argument_is_the_callers_name_for_the_vehicle(menu):
    """6.4, revision 34. Every argument not required is counted against the
    strict decoder's limit on optional parameters, so the list is pinned."""
    optional = [
        (definition["name"], name)
        for definition in tool_definitions(menu_view(menu))
        for name in definition["input_schema"]["properties"]
        if name not in definition["input_schema"]["required"]
    ]
    assert optional == [("set_vehicle_class", "spoken_name")]
    tool = definitions(menu)["set_vehicle_class"]["input_schema"]
    assert list(tool["properties"]) == ["id", "spoken_name"]
    assert tool["required"] == ["id"]
    # The schema says only that it is text (6.3, "Admission").
    name = tool["properties"]["spoken_name"]
    assert set(name) == {"type", "description"}
    assert name["type"] == "string"
    assert not is_money_shaped(name["description"])


def test_a_name_sent_with_the_vehicle_class_reaches_the_proposal_as_sent():
    assert decode("set_vehicle_class", {"id": "suv", "spoken_name": "Grand  Cherokee "}) == (
        SetVehicleClass("suv", "Grand  Cherokee ")
    )
    assert decode("set_vehicle_class", {"id": "suv"}) == SetVehicleClass("suv")
    assert decode("set_vehicle_class", {"id": "suv"}).spoken_name is None
    # Never repaired: what is not text is the call session's to refuse.
    assert decode("set_vehicle_class", {"id": "suv", "spoken_name": 2017}) == (
        SetVehicleClass("suv", 2017)
    )
    assert decode("set_vehicle_class", {"spoken_name": "Grand Cherokee"}) == (
        SetVehicleClass(None, "Grand Cherokee")
    )
    # No other tool takes one.
    assert decode("set_package", {"id": "full", "spoken_name": "Grand Cherokee"}) == (
        SetPackage("full")
    )


def test_id_fields_are_the_menu_ids_in_menu_order(menu):
    tools = definitions(menu)
    ids = {
        "vehicle_classes": [i.id for i in menu.vehicle_classes],
        "packages": [i.id for i in menu.packages],
        "add_ons": [i.id for i in menu.add_ons],
    }
    expected = {
        "set_vehicle_class": ids["vehicle_classes"],
        "set_package": ids["packages"],
        "add_add_on": ids["add_ons"],
        "remove_add_on": ids["add_ons"],
        "say_price": ids["packages"] + ids["add_ons"],
        "request_handoff": sorted(MODEL_HANDOFF_REASONS),
    }
    for name, enum in expected.items():
        assert argument_schema(tools[name]) == {"type": "string", "enum": enum}, name
    assert argument_schema(tools["confirm"]) == {"type": "integer"}
    assert tools["decline_off_menu"]["input_schema"]["properties"] == {}


def _menu_text(**changes):
    data = json.loads(MENU_PATH.read_text(encoding="utf-8"))
    data.update(changes)
    return json.dumps(data)


def test_prices_cannot_reach_the_definitions(menu):
    """The definitions are built from the menu view, which has no price field.
    Doubling every price changes nothing in them."""
    data = json.loads(MENU_PATH.read_text(encoding="utf-8"))
    doubled = {
        group: {k: {k2: cents * 2 for k2, cents in row.items()} for k, row in data[group].items()}
        for group in ("base_price_cents", "add_on_price_cents")
    }
    repriced = parse_menu(_menu_text(**doubled))
    assert tool_definitions(menu_view(repriced)) == tool_definitions(menu_view(menu))
    text = json.dumps(tool_definitions(menu_view(menu)))
    assert not any(ch.isdigit() for ch in text)
    assert not is_money_shaped(text)


def test_a_menu_with_no_add_ons_offers_no_add_on_tools():
    no_offers = {"exterior": [], "interior": [], "full": []}
    menu = parse_menu(_menu_text(add_ons=[], add_on_price_cents={}, add_on_offers=no_offers))
    tools = definitions(menu)
    assert "add_add_on" not in tools and "remove_add_on" not in tools
    assert argument_schema(tools["say_price"])["enum"] == [i.id for i in menu.packages]


@pytest.mark.parametrize(
    ("name", "tool_input", "proposal"),
    [
        ("set_vehicle_class", {"id": "suv"}, SetVehicleClass("suv")),
        ("set_package", {"id": "full"}, SetPackage("full")),
        ("add_add_on", {"id": "pet_hair"}, AddAddOn("pet_hair")),
        ("remove_add_on", {"id": "pet_hair"}, RemoveAddOn("pet_hair")),
        ("say_price", {"item": "engine_bay"}, SayPrice("engine_bay")),
        ("confirm", {"version": 3}, Confirm(3)),
        ("decline_off_menu", {}, DeclineOffMenu()),
        ("request_handoff", {"reason": "caller_asked"}, RequestHandoff("caller_asked")),
    ],
)
def test_each_tool_call_decodes_to_its_proposal(name, tool_input, proposal):
    assert decode(name, tool_input) == proposal


@pytest.mark.parametrize(
    ("name", "tool_input", "proposal"),
    [
        # Passed through as sent; the call session rejects them (6.4).
        ("set_vehicle_class", {"id": "boat"}, SetVehicleClass("boat")),
        ("set_package", {"id": "$140"}, SetPackage("$140")),
        ("confirm", {"version": "3"}, Confirm("3")),
        ("say_price", {}, SayPrice(None)),
        ("request_handoff", None, RequestHandoff(None)),
        ("set_package", ["full"], SetPackage(None)),
        ("set_package", {"id": "full", "extra": 1}, SetPackage("full")),
        ("decline_off_menu", {"anything": "else"}, DeclineOffMenu()),
    ],
    ids=[
        "off-menu-id",
        "money-shaped-id",
        "version-as-text",
        "missing-argument",
        "no-input",
        "input-not-an-object",
        "extra-key",
        "no-argument-tool-with-input",
    ],
)
def test_a_tool_call_is_decoded_as_sent_and_never_repaired(name, tool_input, proposal):
    assert decode(name, tool_input) == proposal


@pytest.mark.parametrize("name", ["set_sms_consent", "set_price", "", "SET_PACKAGE"])
def test_an_unknown_tool_name_decodes_to_unknown_tool(name):
    assert decode(name, {"id": "full"}) == UnknownTool(name)


def _results_of(menu, proposals):
    """Run one model response through a real call session and return the
    accepted flag and reason of each proposal, in order."""
    session = CallSession("CA-test", menu, FIXED_LINES, Timing(reply_deadline_seconds=4))
    session.start()
    session.on_tokens_played(opening_line(menu.business_name))
    session.on_agent_speaking_off()
    assert any(isinstance(e, RequestModel) for e in session.on_prompt("Hello.", last=True))
    effects = session.on_model_result(1, 1, proposals)
    return [(e.accepted, e.reason) for e in effects if isinstance(e, ProposalResult)]


def test_every_id_a_tool_can_name_is_accepted_by_the_call_session(menu):
    """The enums and the call session agree: each value the strict schema
    admits, decoded, is a proposal the call session accepts."""
    tools = definitions(menu)
    calls = []
    for name in ("set_vehicle_class", "set_package", "add_add_on", "remove_add_on", "say_price"):
        tool = next(t for t in TOOLS if t.name == name)
        for value in argument_schema(tools[name])["enum"]:
            calls.append(decode(name, {tool.argument: value}))
    calls.append(decode("decline_off_menu", {}))
    results = _results_of(menu, calls)
    assert len(results) == len(calls)
    assert all(accepted for accepted, _ in results), results


@pytest.mark.parametrize("reason", sorted(MODEL_HANDOFF_REASONS))
def test_each_hand_off_reason_the_schema_admits_is_accepted(menu, reason):
    # 6.6: `caller_asked` is answered and the call goes on; the other ends it.
    expected = Reason.NO_ONE_AVAILABLE if reason == "caller_asked" else Reason.HANDOFF_STARTED
    assert _results_of(menu, [decode("request_handoff", {"reason": reason})]) == [(True, expected)]


def test_calls_outside_the_schema_are_rejected_by_the_call_session(menu):
    results = _results_of(
        menu,
        [
            decode("set_vehicle_class", {"id": "boat"}),
            decode("say_price", {"item": "sedan"}),
            decode("set_sms_consent", {"granted": True}),
            decode("request_handoff", {"reason": "agent_unavailable"}),
        ],
    )
    assert results == [
        (False, Reason.NOT_IN_MENU),
        (False, Reason.NOT_PRICED_ITEM),
        (False, Reason.UNKNOWN_PROPOSAL),
        (False, Reason.UNKNOWN_HANDOFF_REASON),
    ]
