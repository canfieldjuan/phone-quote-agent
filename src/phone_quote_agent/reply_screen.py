"""The backstop on model reply text: contract section 6.3, "Backstop".

Model reply text is checked sentence by sentence before it is sent to Twilio.
A money-shaped sentence is held back. This is a backstop only: the enforcing
mechanism is that the model has no prices.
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
    held_back: bool  # at least one sentence was not let through


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def screen_reply(text: str) -> ScreenedReply:
    sentences = split_sentences(text)
    spoken = [s for s in sentences if not is_money_shaped(s)]
    return ScreenedReply(text=" ".join(spoken), held_back=len(spoken) != len(sentences))
