"""The one predicate for "this text looks like it states money" (contract 6.3).

Used at startup to keep prices out of menu labels and descriptions (contract 3)
and, later, as the backstop on model reply text. It is lexical on purpose: it
catches a currency symbol or a money word, and it does not catch an amount said
without one ("one fifty").
"""

import re
import unicodedata

# A money word standing alone: not glued to another letter on either side, so
# "percent" and "buckle" pass while "50dollars" and "Bucks." are caught.
_LETTER = r"[^\W\d_]"
_MONEY_WORD = re.compile(
    rf"(?<!{_LETTER})(?:dollars?|bucks?|cents?)(?!{_LETTER})",
    re.IGNORECASE,
)


def is_money_shaped(text: str) -> bool:
    if any(unicodedata.category(ch) == "Sc" for ch in text):
        return True
    return _MONEY_WORD.search(text) is not None
