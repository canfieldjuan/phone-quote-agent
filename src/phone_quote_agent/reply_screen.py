"""What of a model reply may be spoken: contract section 6.3, "Notes" and
"Backstop".

Notes in parentheses are removed first: the model's input shows what the agent
said as notes in that form, and a reply that copies it would speak a stage
direction. What is left is checked sentence by sentence before it is sent to
Twilio, and a money-shaped sentence is held back. The backstop is a backstop
only: the enforcing mechanism is that the model has no prices.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from phone_quote_agent.money_shape import is_money_shaped

# A sentence ends after . ! or ? when whitespace or the end of the text
# follows, and at every line break. "1.50" has no whitespace after its full
# stop, so a money word cannot be cut off from the sentence it is in.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|[\r\n]+")


@dataclass(frozen=True, slots=True)
class ScreenedReply:
    text: str  # what may be spoken; empty when nothing is left
    held_back: bool  # the backstop held back at least one sentence; notes never set this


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


def screen_reply(text: str) -> ScreenedReply:
    sentences = split_sentences(remove_notes(text))
    spoken = [s for s in sentences if not is_money_shaped(s)]
    return ScreenedReply(text=" ".join(spoken), held_back=len(spoken) != len(sentences))
