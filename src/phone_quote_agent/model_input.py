"""The model's input, built from the model view: contract 6.3 and 6.4.

`system_prompt` is built once per menu from the menu view: the instructions
and the menu's ids, labels and descriptions, with no price. `render` turns the
call's view events into the Messages API `messages` list, with labels from the
menu view. Both read only the model view, the adapter's one input (section 2),
so nothing here can show the model an amount: no event and no menu view field
holds one.

How the view is shown:

- Caller speech is a user text block, "Caller: <text>", passed through as
  Twilio transcribed it (6.3, I9).
- The model's own response for a turn is one assistant message: the reply text
  that was sent, then one tool call per recorded outcome, in proposal order.
  Each tool call's result opens the next user message: accepted with its
  reason, or rejected as a tool error with its reason (6.3, 6.4).
- An outcome with no recorded name gets no tool call. It is one fixed line in
  that next user message, after the tool results, with its reason (6.3,
  revision 11).
- What the call session said, its fixed lines, read-backs and price answers,
  are notes in parentheses in the user message, never the model's own words.
  A note names a read-back's version and what it read, and a price answer's
  ids, never an amount.
- The current quote is a note just before the caller's words: each part by
  label and id, add-ons in menu order (6.3, "The current quote"). Every one
  stays where it was recorded, so the input only grows.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from phone_quote_agent.model_tools import TOOLS
from phone_quote_agent.model_view import (
    AddOnPriceLineSpoken,
    AddOnsOffered,
    CallerSpeech,
    ChangeAcknowledged,
    CurrentQuote,
    FixedLineSpoken,
    ItemView,
    MeantAsked,
    MenuView,
    ModelReply,
    NameAcknowledged,
    PriceLineSpoken,
    PriceSpoken,
    ProposalName,
    ProposalOutcome,
    QuoteConfirmed,
    QuoteRead,
    SelectionView,
    ViewEvent,
)
from phone_quote_agent.session import SpeechKind

Block = dict[str, Any]
Message = dict[str, Any]

_ARGUMENT: Mapping[ProposalName, str | None] = {tool.name: tool.argument for tool in TOOLS}

# What each fixed line told the caller. The view names the line; its wording
# is the call session's own (fixed_lines.py, opening.py), so a note says what
# it meant rather than repeating it. A note names the model as the one who
# said it, because the model is the voice the caller hears (6.3, whose voice).
# The model's input speaks of the caller as "they" and "them", never as "the
# caller" (6.3, revision 23): a model shown that word spoke it back.
# Every fixed line the call session speaks has its own note: there is no
# fallback, so a line without one fails loudly instead of being shown in
# another voice.
FIXED_LINE_NOTES: Mapping[str, str] = {
    SpeechKind.OPENING.value: (
        "You greeted them on behalf of {business_name}, told them the business "
        "is closed right now and that you are its automated after-hours assistant and "
        "can give them a quote, and asked how you can help."
    ),
    SpeechKind.ONE_MOMENT.value: (
        "No usable reply from you arrived, so you asked them to wait a moment."
    ),
    SpeechKind.OFF_MENU.value: (
        "You told them you cannot give a price for that here, and that their "
        "current quote has not changed."
    ),
    SpeechKind.OFF_MENU_CHANGED.value: ("You told them you cannot give a price for that here."),
    SpeechKind.ASK_VEHICLE.value: (
        "You asked them what kind of vehicle they have, because no vehicle class is set yet."
    ),
    SpeechKind.ASK_PACKAGE.value: (
        "You asked them which package they want, naming each package on the menu, "
        "because a vehicle class is set and no package is."
    ),
    SpeechKind.NEUTRAL.value: (
        "A sentence of your reply spoke about money, so it was not said. You told "
        "them instead that you can only give prices from the menu."
    ),
    SpeechKind.READ_BACK_FAILED.value: (
        "You told them the line is having trouble and asked them to call again."
    ),
    SpeechKind.CANNOT_HELP.value: (
        "You told them you cannot help any further on this call and asked them to call again."
    ),
    SpeechKind.NO_ONE_AVAILABLE.value: (
        "You told them no one is available right now because the business is "
        "closed, and that you can still help with their quote."
    ),
    SpeechKind.CONFIRM_QUESTION.value: ("You asked them whether the quote they heard is right."),
    SpeechKind.ALL_SET.value: ("You told them they are all set and thanked them for calling."),
}

UNNAMED_CALL_NOTE = "A tool call in your last reply named no tool you have, and was rejected: {}."

# 6.3, a change of the caller's name for the vehicle alone. It says what they
# heard and nothing of what the quote holds.
NAME_ACKNOWLEDGED_NOTE = "You told them you had their vehicle as they said it."

# 6.3, the caller's name for the vehicle: what the result of an accepted
# `set_vehicle_class` adds when the name it brought was not used. Fixed
# words. They do not say the call holds no name, because a refused name for
# the same class keeps the earlier one, and they do not ask for it again. A
# name that was used adds nothing: the quote note carries it.
NAME_NOT_USED_NOTE = "the name was not used: a name must be words they said"


def system_prompt(view: MenuView) -> str:
    """The instructions and the menu, from the menu view alone."""

    def items(title: str, group: tuple[ItemView, ...]) -> str:
        lines = [f"- {item.id}: {item.label}. {item.description}" for item in group]
        return "\n".join([f"{title}:", *(lines or ["- none"])])

    menu = "\n\n".join(
        [
            items("Vehicle classes", view.vehicle_classes),
            items("Packages", view.packages),
            items("Add-ons", view.add_ons),
        ]
    )
    return f"""\
You answer the phone for {view.business_name}, a mobile auto detailing \
business, while it is closed, as its automated after-hours assistant. Someone \
has called the business, and you are talking with them. You help them put \
together a quote from the menu below: a vehicle class, one package, and any \
add-ons. Everything you write is spoken aloud to them, so reply in one or two \
short, plain sentences, with no lists, symbols or formatting.

You know nothing about the business beyond the menu and these instructions. If \
they ask about anything else, such as opening hours, where the business works, \
or when someone can come out, say that you cannot help with that on this call \
and offer to help with a quote. Never state such a fact. Such a question asks \
for neither a service nor a price, so answer it in your reply and do not call \
decline_off_menu for it. A request for a service, a vehicle or a discount the \
menu does not list is different: call decline_off_menu for it.

You are the voice they hear: what you write is said to them as your own words. \
Speak to them as "you" and of yourself as "I", and never speak of them in the \
third person. Never describe them, the call or the quote the way a note does. \
Acknowledge a change by saying what you did or will do, such as "I've removed \
the add-ons." Never tell them what will be said for you next, such as that the \
quote is complete or that you will read the quote back.

Record what they want with the tools as soon as they say it, using only ids \
from the menu. Call a tool only for what they have just asked for: never set \
again a part the quote already holds as they want it, and never add an add-on \
they did not ask for. When the quote has no vehicle class yet and your reply \
asks them something, ask what vehicle they have.

When they say the year, make or model of their vehicle, pass it to \
set_vehicle_class as spoken_name: the year, make and model only, in the words \
they used, and no other word, such as "my" or whose it is. Do this when the \
quote already has that vehicle class too: when they give or correct the \
year, make or model later, call set_vehicle_class again with the same id and \
the name. Their vehicle is then called that when prices and the read-back are \
said for you. A tool result says when a name was not used: a name must be \
words they said.

When the quote first has a vehicle class and a package, its price is said for \
you, and then the extras that go with that package are offered for you. Do not \
offer an add-on yourself. Record an add-on they choose with add_add_on; what \
follows is said for you. An add-on is added only after they have heard its \
price: when a tool result says they were told its price first and nothing was \
added, wait for their answer, and call add_add_on again if they say yes.

Never state, estimate, agree with, deny or repeat a price or an amount of \
money, including an amount they say. When they ask what something costs, call \
say_price, and the price is said for you, in your voice, right after your \
reply. Never say that you cannot give a price, do not know one, or have to \
look one up or check it: write no reply beside say_price, or only a short \
lead-in such as "Sure." When they ask the prices of several items, call \
say_price for each of them. When they ask to hear about the extras that were \
just offered, call say_price for each add-on that offer named, which its note \
lists, and for no other. When you cannot tell which item they mean, ask. \
Prices and the read-back are said for you when they are due.

When you are not sure which package or add-on they named, call did_you_mean \
for the one you think they meant, and write no reply beside it: they are \
asked whether they meant it, for you. Then act on their answer: if they say \
yes, call set_package or add_add_on for it.

When they ask what a package or an add-on includes or does, answer in your \
reply from its description in the menu, in your own words, and state no price.

After a read-back, if they say yes to that quote, call confirm with the \
version of that read-back. Call confirm for nothing else: never for a yes to a \
question about an add-on, to did_you_mean, or to a question of your own.

If they ask for something the menu does not cover, such as another kind of \
vehicle or service, or a discount, call decline_off_menu. No person can be \
reached on this call: never offer one, a transfer or a call back. If they ask \
for a person, call request_handoff with caller_asked, and they are told that \
no one is available. If you cannot make progress with them, call \
request_handoff with cannot_understand.

Lines that begin "Caller:" are the words of the person you are talking with, \
as transcribed, which can contain errors. Lines in parentheses are notes about \
what you said to them or what happened in the call, not their words. The note \
just before their words says what the quote holds now, and only your tool \
calls change the quote. A tool result tells you whether your call was \
accepted; a rejected call changed nothing.

Menu

{menu}"""


def render(events: Iterable[ViewEvent], menu: MenuView) -> list[Message]:
    """The `messages` list for one request, from the view in recorded order.
    The menu view gives the labels the quote notes name."""
    events = list(events)
    labels = {
        item.id: item.label for item in (*menu.vehicle_classes, *menu.packages, *menu.add_ons)
    }
    packages = {item.id for item in menu.packages}
    replies = {e.turn: e.text for e in events if isinstance(e, ModelReply)}
    outcomes: dict[int, list[ProposalOutcome]] = {}
    for event in events:
        if isinstance(event, ProposalOutcome):
            outcomes.setdefault(event.turn, []).append(event)

    messages: list[Message] = []
    shown: set[int] = set()  # turns whose response is already an assistant message

    def add(role: str, blocks: list[Block]) -> None:
        if not blocks:
            return
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"].extend(blocks)
        else:
            messages.append({"role": role, "content": blocks})

    for event in events:
        match event:
            case CallerSpeech(text=text):
                add("user", [_text(f"Caller: {text}")])
            case ModelReply(turn=turn) | ProposalOutcome(turn=turn):
                if turn in shown:
                    continue
                shown.add(turn)
                calls, results = _response(turn, replies.get(turn), outcomes.get(turn, []))
                add("assistant", calls)
                add("user", results)
            case FixedLineSpoken(line=line):
                # A note may name the business; the name is an argument, so
                # braces in it are text.
                note = FIXED_LINE_NOTES[line].format(business_name=menu.business_name)
                add("user", [_text(f"({note})")])
            case CurrentQuote(selection=selection, vehicle_name=vehicle_name):
                parts = _parts(selection, labels, vehicle_name)
                add("user", [_text(f"(The quote now holds: {parts}.)")])
            case QuoteRead(version=version, selection=selection):
                note = (
                    f"(You read the quote back to them as version {version}: "
                    f"{_parts(selection, labels)}. You asked them to confirm it.)"
                )
                add("user", [_text(note)])
            case QuoteConfirmed(version=version):
                note = (
                    f"(You told them their quote, version {version}, is confirmed, and "
                    "asked whether they want to change anything.)"
                )
                add("user", [_text(note)])
            case PriceSpoken(item=item, vehicle_class=vehicle_class):
                note = f"(You told them the price of {item} for {vehicle_class}.)"
                add("user", [_text(note)])
            case AddOnsOffered(add_ons=(item_id,)):
                note = (
                    f"(You told them about the add-on {_named(item_id, labels)}, and asked "
                    "whether they would like to hear about it or keep their quote as it is.)"
                )
                add("user", [_text(note)])
            case AddOnsOffered(add_ons=add_ons):
                named = ", ".join(_named(item_id, labels) for item_id in add_ons)
                note = (
                    f"(You told them about the add-ons {named}, and asked whether they "
                    "would like to hear about any of them or keep their quote as it is.)"
                )
                add("user", [_text(note)])
            case AddOnPriceLineSpoken(add_ons=(item_id,)):
                note = (
                    f"(You told them what the add-on {_named(item_id, labels)} would add and "
                    "what their total would be with it, and asked whether to include it. "
                    "It is not in their quote.)"
                )
                add("user", [_text(note)])
            case AddOnPriceLineSpoken(add_ons=add_ons):
                named = ", ".join(_named(item_id, labels) for item_id in add_ons)
                note = (
                    f"(You told them what each of the add-ons {named} would add, and asked "
                    "whether they would like to add any of them. None of them is in their "
                    "quote.)"
                )
                add("user", [_text(note)])
            case PriceLineSpoken(held=held):
                add("user", [_text(f"({_price_line(held, labels)})")])
            case ChangeAcknowledged(held=held):
                add("user", [_text(f"({_change_acknowledged(held, labels)})")])
            case NameAcknowledged():
                add("user", [_text(f"({NAME_ACKNOWLEDGED_NOTE})")])
            case MeantAsked(item=item):
                kind = "package" if item in packages else "add-on"
                note = (
                    f"(You asked them whether they meant the {kind} {_named(item, labels)}. "
                    "Nothing in their quote changed.)"
                )
                add("user", [_text(note)])
    if not messages or messages[-1]["role"] != "user":
        # A request is made for a caller turn, recorded before it is sent.
        raise ValueError("the view does not end with input for the model")
    return messages


def _response(
    turn: int, reply: str | None, outcomes: list[ProposalOutcome]
) -> tuple[list[Block], list[Block]]:
    """One turn's response: the assistant blocks, and the user blocks that
    answer them (tool results first, then a line for each unnamed call)."""
    calls: list[Block] = []
    results: list[Block] = []
    unnamed: list[Block] = []
    if reply:
        calls.append(_text(reply))
    for outcome in sorted(outcomes, key=lambda o: o.index):
        name = outcome.proposal.name
        if name is None:
            unnamed.append(_text(UNNAMED_CALL_NOTE.format(outcome.reason.value)))
            continue
        call_id = f"turn{turn}_call{outcome.index}"
        argument = _ARGUMENT[name]
        tool_input = {}
        if argument is not None and outcome.proposal.argument is not None:
            tool_input[argument] = outcome.proposal.argument
        calls.append({"type": "tool_use", "id": call_id, "name": name.value, "input": tool_input})
        result: Block = {"type": "tool_result", "tool_use_id": call_id}
        if outcome.accepted:
            result["content"] = f"accepted: {outcome.reason.value}"
            if outcome.name_used is False:
                result["content"] += f"; {NAME_NOT_USED_NOTE}"
        else:
            result["content"] = outcome.reason.value
            result["is_error"] = True
        results.append(result)
    return calls, results + unnamed


def _parts(
    selection: SelectionView, labels: Mapping[str, str], vehicle_name: str | None = None
) -> str:
    """Each part of a selection by label and menu id. Built from ids and menu
    labels only, and a money-shaped label is refused at menu load (6.3). The
    current-quote note adds the caller's name for the vehicle after the
    label, as words they used: it is admitted from their own speech, and is
    never money-shaped (revision 34)."""

    vehicle = selection.vehicle_class
    package = selection.package
    add_ons = ", ".join(_named(item_id, labels) for item_id in selection.add_ons) or "none"
    in_the_menu = "not set"
    if vehicle is not None:
        in_the_menu = _named(vehicle, labels)
        if vehicle_name is not None:
            in_the_menu += f', which they called "{vehicle_name}"'
    return "; ".join(
        [
            f"vehicle class {in_the_menu}",
            f"package {_named(package, labels) if package is not None else 'not set'}",
            f"add-ons {add_ons}",
        ]
    )


def _price_line(held: SelectionView, labels: Mapping[str, str]) -> str:
    """What the price line told the caller (6.2 rule 2, revision 33), in the
    model's voice: everything the quote holds, each by label and menu id, and
    that it asked how that sounds. No amount."""
    assert held.package is not None and held.vehicle_class is not None
    add_ons = ", ".join(f"the add-on {_named(item_id, labels)}" for item_id in held.add_ons)
    return (
        "You told them what their quote costs so far: the package "
        f"{_named(held.package, labels)} for the vehicle class "
        f"{_named(held.vehicle_class, labels)}"
        + (f", with {add_ons}" if add_ons else "")
        + ", and asked how that sounds."
    )


def _change_acknowledged(held: SelectionView, labels: Mapping[str, str]) -> str:
    """What the acknowledgement of a change told the caller the quote holds
    (6.3, revision 29), in the model's voice: each item by label and menu id,
    or that the quote holds nothing yet."""
    items = []
    if held.vehicle_class is not None:
        items.append(f"the vehicle class {_named(held.vehicle_class, labels)}")
    if held.package is not None:
        items.append(f"the package {_named(held.package, labels)}")
    items.extend(f"the add-on {_named(item_id, labels)}" for item_id in held.add_ons)
    if not items:
        return "You told them you had taken the change, and that their quote holds nothing yet."
    return f"You told them what their quote holds: {', '.join(items)}."


def _named(item_id: str, labels: Mapping[str, str]) -> str:
    """A menu item by label and id, as every note names one."""
    return f"{labels[item_id]} (id {item_id})"


def _text(text: str) -> Block:
    return {"type": "text", "text": text}
