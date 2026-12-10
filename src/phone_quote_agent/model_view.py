"""What the model is shown of a call: contract section 6.3, "The model view".

The model adapter builds its input from these typed events and from
`menu_view`, never from a transcript of what was spoken. No type here has a
field that holds an amount, and the menu view has no price maps, so text with
a system-produced price is never constructed for the model.
"""

from __future__ import annotations

from dataclasses import dataclass

from phone_quote_agent.menu import Menu


@dataclass(frozen=True, slots=True)
class CallerSpeech:
    """The text of one final prompt, as Twilio transcribed it."""

    turn: int
    text: str


@dataclass(frozen=True, slots=True)
class ModelReply:
    """Model reply text that was sent to Twilio, after the backstop."""

    turn: int
    text: str


@dataclass(frozen=True, slots=True)
class ProposalOutcome:
    turn: int
    index: int
    accepted: bool
    reason: str  # one of a fixed list written in the code


@dataclass(frozen=True, slots=True)
class FixedLineSpoken:
    """A fixed line was sent. `line` names which one; its wording is not here."""

    line: str


@dataclass(frozen=True, slots=True)
class QuoteRead:
    version: int


@dataclass(frozen=True, slots=True)
class PriceSpoken:
    item: str
    vehicle_class: str


ViewEvent = CallerSpeech | ModelReply | ProposalOutcome | FixedLineSpoken | QuoteRead | PriceSpoken


@dataclass(frozen=True, slots=True)
class ItemView:
    id: str
    label: str
    description: str


@dataclass(frozen=True, slots=True)
class MenuView:
    vehicle_classes: tuple[ItemView, ...]
    packages: tuple[ItemView, ...]
    add_ons: tuple[ItemView, ...]


def menu_view(menu: Menu) -> MenuView:
    """The menu as the model sees it: ids, labels and descriptions only."""

    def items(group: tuple) -> tuple[ItemView, ...]:
        return tuple(ItemView(i.id, i.label, i.description) for i in group)

    return MenuView(items(menu.vehicle_classes), items(menu.packages), items(menu.add_ons))
