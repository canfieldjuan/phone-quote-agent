"""Spoken amounts: contract section 6.3.

In speech an amount is written out in words, and `amount_words` is the one
function that produces them. The wording follows the committed traces, where
Twilio reported the played text for amounts in this form: no hyphens and no
"and" inside the dollar figure ("one hundred seventy dollars").
"""

from __future__ import annotations

_ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_SCALES = ("", "thousand", "million", "billion")

MAX_SPOKEN_CENTS = 1000 ** len(_SCALES) * 100 - 1

# Every word `amount_words` can write, units and the joining "and" included,
# and "zero", which it never writes and which is a number word all the same.
# A text that must hold no number from outside the quote is checked against it
# (6.3, the caller's name for the vehicle).
AMOUNT_WORDS = frozenset(
    {*_ONES, *_TENS[2:], "hundred", *_SCALES[1:], "dollar", "dollars", "cent", "cents", "and"}
)


def amount_words(cents: int) -> str:
    """The words for a positive whole number of cents.

    >>> amount_words(34000)
    'three hundred forty dollars'
    >>> amount_words(7550)
    'seventy five dollars and fifty cents'
    """
    # `type(...) is int` on purpose: True is an int subclass and 150.0 is a float.
    if type(cents) is not int:
        raise TypeError(f"cents must be an int, not {type(cents).__name__}")
    if not 1 <= cents <= MAX_SPOKEN_CENTS:
        raise ValueError(f"cents must be 1 to {MAX_SPOKEN_CENTS}, not {cents}")
    dollars, rest = divmod(cents, 100)
    parts = []
    if dollars:
        parts.append(f"{_whole_number(dollars)} {'dollar' if dollars == 1 else 'dollars'}")
    if rest:
        parts.append(f"{_whole_number(rest)} {'cent' if rest == 1 else 'cents'}")
    return " and ".join(parts)


def _whole_number(n: int) -> str:
    groups = []
    scale = 0
    while n:
        n, group = divmod(n, 1000)
        if group:
            groups.append(f"{_below_thousand(group)} {_SCALES[scale]}".strip())
        scale += 1
    return " ".join(reversed(groups))


def _below_thousand(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    words = [_ONES[hundreds], "hundred"] if hundreds else []
    if rest >= 20:
        tens, ones = divmod(rest, 10)
        words.append(_TENS[tens])
        if ones:
            words.append(_ONES[ones])
    elif rest:
        words.append(_ONES[rest])
    return " ".join(words)
