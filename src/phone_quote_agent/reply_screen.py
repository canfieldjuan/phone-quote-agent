"""What of a model reply may be spoken, and whether it asks the caller
anything: contract section 6.3, "Notes", "Backstop", "Sentences that name the
caller" and "The next question".

Notes in parentheses are removed first: the model's input shows what was said
to the caller as notes in that form, and a reply that copies it would speak a stage
direction. What is left is checked sentence by sentence before it is sent to
Twilio, and a money-shaped sentence is held back. The backstop is a backstop
only: the enforcing mechanism is that the model has no prices. Each other
sentence that names the caller is removed, as a note is: it speaks of them in
the third person, and it causes no neutral line.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from phone_quote_agent.money_shape import is_money_shaped

# A sentence ends after . ! or ? when whitespace or the end of the text
# follows, and at every line break. "1.50" has no whitespace after its full
# stop, so a money word cannot be cut off from the sentence it is in.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|[\r\n]+")

# The whole word "caller" or "callers" in any case (revision 23). A closed
# token: "caller's" holds it, and "calling", "called" and "recall" do not.
_NAMES_THE_CALLER = re.compile(r"\bcallers?\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ScreenedReply:
    text: str  # what may be spoken; empty when nothing is left
    # the backstop held back at least one sentence; neither a note nor a
    # sentence that names the caller sets this
    held_back: bool
    asks: bool  # a spoken sentence ends with a question mark; never true when text is empty


def remove_notes(text: str) -> str:
    """Remove every span from a `(` to the `)` that closes it, nested ones
    with it. A `(` never closed removes the rest of the text; a `)` with no
    `(` before it stays. Whitespace just before a removed span goes with it."""
    kept: list[str] = []
    depth = 0
    for char in text:
        if char == "(":
            # Inside a note nothing has been kept since its opening, so this
            # only ever removes the whitespace before the outermost `(`.
            while kept and kept[-1].isspace():
                kept.pop()
            depth += 1
        elif depth:
            if char == ")":
                depth -= 1
        else:
            kept.append(char)
    return "".join(kept)


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def _is_closing_quote(char: str) -> bool:
    # The straight quotes serve as opening and closing marks; Unicode puts every
    # other closing quotation mark (” ’ » ›) in category Pf, final punctuation.
    return char in "\"'" or unicodedata.category(char) == "Pf"


def ends_as_question(sentence: str) -> bool:
    """The sentence's last mark is a question mark, counting one that only
    closing quotation marks follow."""
    end = len(sentence)
    while end and _is_closing_quote(sentence[end - 1]):
        end -= 1
    return sentence[end - 1 : end] == "?"


def names_the_caller(sentence: str) -> bool:
    return _NAMES_THE_CALLER.search(sentence) is not None


def screen_reply(text: str) -> ScreenedReply:
    sentences = split_sentences(remove_notes(text))
    # The backstop reads every sentence first, so a money-shaped sentence is
    # held back whether or not it names the caller.
    plain = [s for s in sentences if not is_money_shaped(s)]
    spoken = [s for s in plain if not names_the_caller(s)]
    return ScreenedReply(
        text=" ".join(spoken),
        held_back=len(plain) != len(sentences),
        # Read from the spoken sentences only: a question mark in a removed
        # note, a held-back sentence or a sentence that names the caller is
        # never heard.
        asks=any(ends_as_question(s) for s in spoken),
    )
