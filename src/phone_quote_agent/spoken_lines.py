"""Lines built from menu data: the price templates and the package question,
contract section 6.3.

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
    """The read-back of a whole quote, ending with the confirmation question."""
    base, *add_ons = priced.lines
    sentences = [
        "Here is your quote.",
        f"{_sentence_start(base.label)} for your {vehicle_label}, {amount_words(base.cents)}.",
        *(f"{_sentence_start(line.label)}, {amount_words(line.cents)}." for line in add_ons),
        f"Your total is {amount_words(priced.total_cents)}.",
        "Does that sound right?",
    ]
    return " ".join(sentences)


def price_text(item_label: str, vehicle_label: str, cents: int) -> str:
    """The answer to "how much is X" for one package or add-on."""
    return f"{_sentence_start(item_label)} for your {vehicle_label} is {amount_words(cents)}."


def package_question(package_labels: Sequence[str]) -> str:
    """The next question when a vehicle class is set and no package (6.3): it
    names every package by its menu label, in menu order."""
    *first, last = package_labels
    if not first:
        choices = last
    elif len(first) == 1:
        choices = f"{first[0]} or {last}"
    else:
        choices = f"{', '.join(first)}, or {last}"
    return f"Which package would you like: {choices}?"


def _sentence_start(label: str) -> str:
    # Only the first letter changes: "SUV" must not become "Suv".
    return label[0].upper() + label[1:]
