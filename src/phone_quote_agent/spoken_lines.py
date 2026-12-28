"""Lines built from menu data: the price templates, the package question, the
add-on question and its follow-up, and the acknowledgement of a change,
contract sections 6.2 and 6.3.

Every utterance that contains a price is built here, from `quote` or
`item_price` output, and every amount in it comes from `amount_words`. The
package question names menu labels only, and the menu refuses a label that
states money. Each sentence ends with a full stop or a question mark and a
single space joins them, which is the form the committed traces show Twilio
reporting as played.
"""

from __future__ import annotations

from collections.abc import Sequence

from phone_quote_agent.amounts import amount_words
from phone_quote_agent.pricing import Quote


def read_back_text(priced: Quote, vehicle_label: str) -> str:
    """The read-back of a whole quote, ending with the confirmation question
    (6.3, revision 34). It says "You have", with no apostrophe: it is the line
    a mismatch can fail."""
    base, *add_ons = priced.lines
    package = f"You have {article(base.label)} {base.label} for your {vehicle_label}"
    total = amount_words(priced.total_cents)
    if not add_ons:
        return f"{package}. Your total is {total}. Does everything sound right?"
    # Each add-on with its amount, a comma after each part and "and" before
    # the last, however many there are.
    parts = [
        f"{package} for {amount_words(base.cents)}",
        *(f"{line.label} for another {amount_words(line.cents)}" for line in add_ons),
    ]
    return (
        f"{', '.join(parts[:-1])}, and {parts[-1]}. "
        f"That brings your total to {total}. Does everything sound right?"
    )


def confirmation_line(total_cents: int) -> str:
    """The confirmation line (6.3, revision 32): the total of the confirmed
    snapshot, and a question whether the caller wants to change anything."""
    return (
        f"Your quote is confirmed at {amount_words(total_cents)}. "
        "Would you like to change anything, or are you all set?"
    )


def all_set_line(business_name: str) -> str:
    """The all-set line (6.3, revision 32): the caller is all set, and thanks
    for calling the business by its name. It holds no amount and asks nothing."""
    return f"You're all set. Thanks for calling {business_name}."


def price_text(item_label: str, vehicle_label: str, cents: int) -> str:
    """The answer to "how much is X" for one package or add-on."""
    return f"{_sentence_start(item_label)} for your {vehicle_label} is {amount_words(cents)}."


def package_question(menu_words: str | None, package_labels: Sequence[str]) -> str:
    """The next question when a vehicle class is set and no package (6.3): the
    menu's own words when it holds any (revision 34), and otherwise every
    package by its menu label, in menu order."""
    if menu_words is not None:
        return menu_words
    return f"Which package would you like: {_one_of(package_labels, 'or')}?"


def price_line(priced: Quote, vehicle_label: str, *, package_changed: bool = False) -> str:
    """The price line (6.2 rule 2, revision 33): what the quote costs before
    any add-on is offered. The package for the vehicle class with its amount,
    each add-on held with its amount, the total so far when add-ons are held,
    and a question. It names everything the quote holds, so it is also the
    acknowledgement of the response that completed the quote."""
    base, *add_ons = priced.lines
    if package_changed:
        # Revision 34: the package is not the one the last price line named.
        opening = [
            f"Sure, we can do the {base.label}.",
            f"For your {vehicle_label}, that's {amount_words(base.cents)}.",
        ]
    else:
        opening = [
            "Got it.",
            f"The {base.label} for your {vehicle_label} is {amount_words(base.cents)}.",
        ]
    sentences = [
        *opening,
        *(f"{_sentence_start(line.label)} is {amount_words(line.cents)}." for line in add_ons),
    ]
    if add_ons:
        sentences.append(f"That's {amount_words(priced.total_cents)} so far.")
    sentences.append("How does that sound?")
    return " ".join(sentences)


def add_on_question(package_label: str, add_on_labels: Sequence[str], total_cents: int) -> str:
    """The add-on question (6.2 rule 2, revision 33). It names by menu label,
    in the order of the menu's offer list, each add-on it offers, and asks
    whether the caller wants to hear about any or keep the quote at its total
    so far. It names no price of an add-on."""
    total = amount_words(total_cents)
    if len(add_on_labels) == 1:
        return (
            f"We also have one extra that goes with the {package_label}: {add_on_labels[0]}. "
            f"Would you like to hear about that, or keep it at {total}?"
        )
    return (
        f"We also have a few extras that go with the {package_label}: "
        f"{_one_of(add_on_labels, 'and')}. "
        f"Would you like to hear about any of those, or keep it at {total}?"
    )


def change_acknowledgement(
    vehicle_label: str | None,
    package_label: str | None,
    held_labels: Sequence[str],
    *,
    beside_did_you_mean: bool = False,
) -> str:
    """The acknowledgement of a change (6.3, revision 29): what the selection
    holds, by menu label, and no amount. An incomplete selection holds a
    vehicle class or a package, never both, and can hold add-ons alone or
    nothing. A complete one is acknowledged here in one case only, beside a
    `did_you_mean` line, which holds the price line and the read-back that
    would have acknowledged it (revision 34). Built from the quote alone, so
    no word of it is the model's."""
    complete = vehicle_label is not None and package_label is not None
    if complete and not beside_did_you_mean:
        raise ValueError("a complete selection is acknowledged by the price line or the read-back")
    held = _one_of(held_labels, "and") if held_labels else None
    main = f"your {vehicle_label}" if vehicle_label is not None else None
    if package_label is not None:
        main = f"the {package_label} for {main}" if complete else f"the {package_label}"
    if main is None:
        return f"Got it, {held}." if held else "Got it."
    return f"Got it, {main}, with {held}." if held else f"Got it, {main}."


def add_on_price_line(
    add_ons: Sequence[tuple[str, int]], total_cents: int | None, description: str | None = None
) -> str:
    """The add-on price line (6.3, revision 33): what each add-on the caller
    asked about would add, by menu label, before anything is added. For one,
    the total the quote would come to with it, and whether to include it.
    For several no total is said: the caller has not said which they want,
    and the read-back states the total of what they pick.

    `description` (revision 34): the menu's description of the one add-on,
    which opens its line. None when the line is said again after a yes sent
    as `confirm`: they have just heard it. Several add-ons take none."""
    if total_cents is not None:
        [(label, cents)] = add_ons
        opening = f"{_sentence_start(label)} is" if description is None else f"{description} That's"
        return (
            f"{opening} an additional {amount_words(cents)}, which would "
            f"bring your total to {amount_words(total_cents)}. Would you like me to include that?"
        )
    if description is not None:
        raise ValueError("the line for several add-ons holds no description")
    each = [
        f"{_sentence_start(label)} is an additional {amount_words(cents)}."
        for label, cents in add_ons
    ]
    return " ".join([*each, "Would you like to add any of those?"])


def did_you_mean_line(label: str, *, package: bool) -> str:
    """6.3, "Did you mean a full detail?" (revision 34): whether the caller
    meant one item of the menu, by its label, and nothing else. A package
    takes an article and an add-on takes none."""
    return f"Did you mean {article(label)} {label}?" if package else f"Did you mean {label}?"


def article(label: str) -> str:
    """ "an" before a label whose first letter is a, e, i, o or u, and "a"
    before any other (6.3, revision 34)."""
    return "an" if label[:1].lower() in ("a", "e", "i", "o", "u") else "a"


def _one_of(labels: Sequence[str], conjunction: str) -> str:
    """Menu labels as a spoken list: "a", "a or b", "a, b, or c". Two joined
    by "and" take a comma when either holds the word "and" itself, or the
    caller hears three things: "clay bar and wax, and odor treatment"
    (revision 34)."""
    *first, last = labels
    if not first:
        return last
    if len(first) == 1:
        if conjunction == "and" and any("and" in label.casefold().split() for label in labels):
            return f"{first[0]}, and {last}"
        return f"{first[0]} {conjunction} {last}"
    return f"{', '.join(first)}, {conjunction} {last}"


def _sentence_start(label: str) -> str:
    # Only the first letter changes: "SUV" must not become "Suv".
    return label[0].upper() + label[1:]
