"""What the model can propose, as tools: contract 6.4.

One table, `TOOLS`, maps each tool to the call session's proposal type. The
tool definitions sent to the model and the decoder that turns the model's tool
calls back into proposals both read it, so they cannot drift apart. Each tool
is named by its `ProposalName`, the name its outcome records (6.3).

The definitions are built from the menu view (6.3): ids, labels and
descriptions, with no price field to leak. Every id argument is an enum of the
menu's ids, in menu order, and every tool is strict, so a model on the strict
decoder can only name ids that exist. The call session validates each
proposal again whatever the schema guaranteed (6.4), so the decoder passes
arguments through as the model sent them and never repairs one.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from phone_quote_agent.model_view import ItemView, MenuView, ProposalName
from phone_quote_agent.session import (
    MODEL_HANDOFF_REASONS,
    AddAddOn,
    Confirm,
    DeclineOffMenu,
    RemoveAddOn,
    RequestHandoff,
    SayPrice,
    SetPackage,
    SetVehicleClass,
)

Schema = dict[str, Any]


@dataclass(frozen=True, slots=True)
class UnknownTool:
    """A tool call whose name is not in `TOOLS`. The call session rejects it as
    an unknown proposal, and nothing else changes (6.4)."""

    name: str


@dataclass(frozen=True, slots=True)
class Tool:
    """One proposal of 6.4 as a tool.

    `argument` is both the tool's one input property and the proposal's field
    name; `schema` builds that property's schema from the menu view. A tool
    with no argument takes no input. `offered` says whether the menu gives the
    tool anything to name.
    """

    name: ProposalName
    description: str
    proposal: Callable[..., object]
    argument: str | None = None
    schema: Callable[[MenuView], Schema] | None = None
    offered: Callable[[MenuView], bool] = lambda view: True


def _ids(items: tuple[ItemView, ...]) -> Schema:
    return {"type": "string", "enum": [item.id for item in items]}


def _has_add_ons(view: MenuView) -> bool:
    # A menu may have no add-ons (3). An empty enum admits nothing, so the
    # add-on tools are not offered at all.
    return bool(view.add_ons)


# `set_sms_consent` (6.4) joins this table with slice 9, which owns the SMS.
# Until then the call session has no proposal for it, and a call to it decodes
# to `UnknownTool`.
TOOLS: tuple[Tool, ...] = (
    Tool(
        ProposalName.SET_VEHICLE_CLASS,
        "Set the caller's vehicle class to the one they described.",
        SetVehicleClass,
        "id",
        lambda view: _ids(view.vehicle_classes),
    ),
    Tool(
        ProposalName.SET_PACKAGE,
        "Set the detailing package the caller chose.",
        SetPackage,
        "id",
        lambda view: _ids(view.packages),
    ),
    Tool(
        ProposalName.ADD_ADD_ON,
        "Add an add-on the caller asked for.",
        AddAddOn,
        "id",
        lambda view: _ids(view.add_ons),
        _has_add_ons,
    ),
    Tool(
        ProposalName.REMOVE_ADD_ON,
        "Remove an add-on the caller no longer wants.",
        RemoveAddOn,
        "id",
        lambda view: _ids(view.add_ons),
        _has_add_ons,
    ),
    Tool(
        ProposalName.SAY_PRICE,
        "The caller asked what a package or an add-on costs. The price is told "
        "to the caller for you. Never state, estimate or repeat a price yourself.",
        SayPrice,
        "item",
        lambda view: _ids(view.packages + view.add_ons),
    ),
    Tool(
        ProposalName.CONFIRM,
        "The caller said yes to the quote that was read back to them. Give the "
        "version number of that read-back.",
        Confirm,
        "version",
        lambda view: {"type": "integer"},
    ),
    Tool(
        ProposalName.DECLINE_OFF_MENU,
        "The caller asked for something the menu does not cover. The caller is "
        "told it cannot be quoted here, that their current quote is unchanged, "
        "and that a person can help.",
        DeclineOffMenu,
    ),
    Tool(
        ProposalName.REQUEST_HANDOFF,
        "Hand the call to a person. caller_asked: the caller asked for a person "
        "or accepted the offer of one. cannot_understand: you cannot make "
        "progress with the caller.",
        RequestHandoff,
        "reason",
        lambda view: {"type": "string", "enum": sorted(MODEL_HANDOFF_REASONS)},
    ),
)

_BY_NAME: Mapping[str, Tool] = {tool.name: tool for tool in TOOLS}


def tool_definitions(view: MenuView) -> list[Schema]:
    """The tools offered to the model for this menu, in `TOOLS` order."""
    definitions = []
    for tool in TOOLS:
        if not tool.offered(view):
            continue
        properties: Schema = {}
        if tool.argument is not None and tool.schema is not None:
            properties[tool.argument] = tool.schema(view)
        definitions.append(
            {
                "name": tool.name,
                "description": tool.description,
                "strict": True,
                "input_schema": {
                    "type": "object",
                    "properties": properties,
                    "required": list(properties),
                    "additionalProperties": False,
                },
            }
        )
    return definitions


def decode(name: str, tool_input: object) -> object:
    """The call session's proposal for one tool call.

    The argument goes through as the model sent it. A missing argument, or an
    input that is not an object, becomes `None`, which the call session
    rejects for that proposal. An unknown name becomes `UnknownTool`.
    """
    tool = _BY_NAME.get(name)
    if tool is None:
        return UnknownTool(name)
    if tool.argument is None:
        return tool.proposal()
    value = tool_input.get(tool.argument) if isinstance(tool_input, Mapping) else None
    return tool.proposal(**{tool.argument: value})
