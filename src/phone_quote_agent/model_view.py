"""What the model is shown of a call: contract section 6.3, "The model view".

The model adapter builds its input from these typed events and from
`menu_view`, never from a transcript of what was spoken. No type here has a
field that holds an amount, and the menu view has no price maps, so text with
a system-produced price is never constructed for the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from phone_quote_agent.menu import Menu


class Reason(StrEnum):
    """Why a proposal was accepted or rejected: the fixed list of section 6.3.

    A closed type, so a reason cannot be built from menu data or from a price.
    """

    CHANGED = "changed"
    NO_OP = "no_op"
    NOT_IN_MENU = "id is not in the menu"
    CONFIRMED = "confirmed"
    NOTHING_HEARD = "no quote has been heard in full"
    NOT_THE_VERSION_READ = "that is not the version that was read back"
    VERSION_NOT_CURRENT = "that version is not current"
    CALLER_BEGAN_EARLY = "they began speaking before the quote had been heard"
    ANOTHER_QUESTION = "they were answering another question, and the quote was not confirmed"
    ASKED_ANOTHER_QUESTION = (
        "the same reply asked them another question, and the quote was not confirmed"
    )
    PRICE_TOLD_FIRST = "they were told its price first, and nothing was added"
    OFF_MENU_LINE = "off-menu line queued"
    NOT_PRICED_ITEM = "item is not a package or an add-on"
    ASKED_FOR_VEHICLE = "asked for the vehicle"
    PRICE_ANSWER = "price answer queued"
    MEANT_ASKED = "they were asked whether they meant it"
    MEANT_NOT_ASKED = (
        "they were not asked: the rest of the same reply settled it, asked a question "
        "of its own, or ended the call"
    )
    SECOND_DID_YOU_MEAN = "only the first did_you_mean of a reply is asked"
    HANDOFF_STARTED = "hand-off started"
    NO_ONE_AVAILABLE = "they were told no one is available right now, and the call goes on"
    UNKNOWN_HANDOFF_REASON = "unknown hand-off reason"
    HANDING_OFF = "the call is being handed off"
    UNKNOWN_PROPOSAL = "unknown proposal"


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


class ProposalName(StrEnum):
    """The names of 6.4's proposals that the call session handles. Each is also
    the name of that proposal's tool (model_tools.py). `set_sms_consent` joins
    with slice 9, which owns the SMS and its proposal."""

    SET_VEHICLE_CLASS = "set_vehicle_class"
    SET_PACKAGE = "set_package"
    ADD_ADD_ON = "add_add_on"
    REMOVE_ADD_ON = "remove_add_on"
    SAY_PRICE = "say_price"
    DID_YOU_MEAN = "did_you_mean"
    CONFIRM = "confirm"
    DECLINE_OFF_MENU = "decline_off_menu"
    REQUEST_HANDOFF = "request_handoff"


@dataclass(frozen=True, slots=True)
class RecordedProposal:
    """A proposal as its outcome records it (6.3): its name and its argument,
    each only from a closed set. The call session builds it, and `None` means
    absent: a name that is not one of `ProposalName`, a proposal that takes no
    argument, or an argument outside its set. An argument is a menu id, a
    version number of this call's quote, or a hand-off reason from the model's
    enum, so no free text from the model reaches the view through a proposal."""

    name: ProposalName | None
    argument: str | int | None


@dataclass(frozen=True, slots=True)
class ProposalOutcome:
    turn: int
    index: int
    proposal: RecordedProposal
    accepted: bool
    reason: Reason
    # 6.3, the caller's name for the vehicle: whether the name an accepted
    # `set_vehicle_class` brought was used. None when it brought none.
    name_used: bool | None = None


@dataclass(frozen=True, slots=True)
class FixedLineSpoken:
    """A fixed line was sent. `line` names which one; its wording is not here."""

    line: str


@dataclass(frozen=True, slots=True)
class SelectionView:
    """A selection as the model is shown it (6.3, "The current quote"): menu ids
    only, taken from the quote form, with add-ons in menu order. No version and
    no amount."""

    vehicle_class: str | None
    package: str | None
    add_ons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CurrentQuote:
    """What the quote holds, recorded just before each caller speech event.
    `vehicle_name` is the caller's name for the vehicle, when the call holds
    one: words they said in this call (6.3, revision 34)."""

    selection: SelectionView
    vehicle_name: str | None = None


@dataclass(frozen=True, slots=True)
class QuoteRead:
    """A read-back was sent: the version read and the selection it states."""

    version: int
    selection: SelectionView


@dataclass(frozen=True, slots=True)
class QuoteConfirmed:
    """The confirmation line was sent (6.3, revision 32): the version it said
    is confirmed. No text and no amount."""

    version: int


@dataclass(frozen=True, slots=True)
class PriceSpoken:
    item: str
    vehicle_class: str


@dataclass(frozen=True, slots=True)
class AddOnsOffered:
    """The add-on question was sent (6.2 rule 2). `add_ons` are the menu ids it
    offered, in the order of the menu's offer list for the package: each one
    the selection did not hold. Its total is not recorded."""

    add_ons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AddOnPriceLineSpoken:
    """The add-on price line was sent (6.3, revision 33). `add_ons` are the
    menu ids whose price it stated, in the order of the proposals that
    caused it. No amount is recorded."""

    add_ons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PriceLineSpoken:
    """The price line was sent (6.2 rule 2, revision 33). `held` is the
    complete selection whose price it stated. No amount is recorded."""

    held: SelectionView


@dataclass(frozen=True, slots=True)
class ChangeAcknowledged:
    """The acknowledgement of a change was sent (6.3, revision 29). `held` is
    the selection the sentence said the quote holds. It is complete only
    beside a `did_you_mean` line (revision 34). The sentence's wording is not
    here."""

    held: SelectionView


@dataclass(frozen=True, slots=True)
class NameAcknowledged:
    """The acknowledgement of a change of the caller's name for the vehicle
    alone was sent (6.3, revision 34). It holds no name: the current-quote
    note carries the name, and the sentence's wording is not here."""


@dataclass(frozen=True, slots=True)
class MeantAsked:
    """The `did_you_mean` line was sent (6.3, revision 34). `item` is the
    menu id of the package or add-on it named. Its wording is not here."""

    item: str


ViewEvent = (
    CallerSpeech
    | CurrentQuote
    | ModelReply
    | ProposalOutcome
    | FixedLineSpoken
    | QuoteRead
    | QuoteConfirmed
    | PriceSpoken
    | AddOnsOffered
    | PriceLineSpoken
    | AddOnPriceLineSpoken
    | ChangeAcknowledged
    | NameAcknowledged
    | MeantAsked
)


@dataclass(frozen=True, slots=True)
class ItemView:
    id: str
    label: str
    description: str


@dataclass(frozen=True, slots=True)
class MenuView:
    business_name: str  # whose phone the model answers (section 3, 6.3)
    vehicle_classes: tuple[ItemView, ...]
    packages: tuple[ItemView, ...]
    add_ons: tuple[ItemView, ...]


def menu_view(menu: Menu) -> MenuView:
    """The menu as the model sees it: the business's name, and the items' ids,
    labels and descriptions only."""

    def items(group: tuple) -> tuple[ItemView, ...]:
        return tuple(ItemView(i.id, i.label, i.description) for i in group)

    return MenuView(
        menu.business_name,
        items(menu.vehicle_classes),
        items(menu.packages),
        items(menu.add_ons),
    )
