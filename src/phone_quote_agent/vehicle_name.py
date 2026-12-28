"""The caller's name for the vehicle: contract section 6.3, revisions 34 and 35.

The model may pass the year, make and model the caller said beside the vehicle
class. `admit_name` is the one check that decides whether such a name is kept:
it must be made of words the caller said in this call, so the model can choose
among their words and cannot write a name. Beside the name the call already
holds it also keeps a year alone, or a corrected year, as that year and the
held name. `read_back_name` is what the read-back says of a kept name, where
no digit, hyphen or apostrophe is spoken, and `read_back_says` is whether that
is the whole name.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from phone_quote_agent.amounts import AMOUNT_WORDS
from phone_quote_agent.money_shape import is_money_shaped

MAX_WORDS = 6
# How many final prompts in a row a name's words may be spread over.
MAX_PROMPTS = 2

# `amount_words` writes "seventy five dollars and fifty cents", and "Chrysler
# Town and Country" is a vehicle: "and" is admitted by name.
_REFUSED_WORDS = AMOUNT_WORDS - {"and"}

_LETTER = r"[^\W\d_]"
# A word: letters, with apostrophes only between them, or a run of digits. So
# a word ends where a letter meets a digit, and at every other character.
_WORD = re.compile(rf"{_LETTER}+(?:'{_LETTER}+)*|[0-9]+")
_YEAR = re.compile(r"(?:19|20)[0-9]{2}")
_READ_BACK = re.compile(r"[A-Za-z]+(?: [A-Za-z]+)*")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.replace("\u2019", "'").casefold())


def _is_name_character(ch: str) -> bool:
    return ch.isalpha() or ch in "0123456789 -'"


def _joiners_stand_between(name: str) -> bool:
    """Each hyphen or apostrophe has a letter or a digit on both sides."""
    for at, ch in enumerate(name):
        if ch in "-'":
            around = name[at - 1 : at] + name[at + 1 : at + 2]
            if len(around) != 2 or not all(c.isalpha() or c in "0123456789" for c in around):
                return False
    return True


def _in_order(words: Sequence[str], heard: Sequence[str]) -> bool:
    """`words` appear in `heard` in the same order; other words may lie between."""
    rest = iter(heard)
    return all(word in rest for word in words)


def _well_formed(kept: str) -> bool:
    """Every test of a name that does not read the caller's prompts."""
    words = _words(kept)
    return (
        _joiners_stand_between(kept)
        and 1 <= len(words) <= MAX_WORDS
        and not is_money_shaped(kept)
        and not any(word in _REFUSED_WORDS for word in words)
    )


def _year_and_rest(name: str) -> tuple[str | None, str]:
    """A name's year and the name without it, by the words admission splits
    a name into (6.3): at spaces, at hyphens and wherever a letter meets a
    digit. The year is its first word when that is a year, and otherwise its
    last word when that is one. The rest keeps its own spelling, without the
    space, hyphen or apostrophe that joined the year to it."""
    words = list(_WORD.finditer(name.replace("\u2019", "'")))
    if words and _YEAR.fullmatch(words[0].group()):
        return words[0].group(), name[words[0].end() :].lstrip(" -'")
    if words and _YEAR.fullmatch(words[-1].group()):
        return words[-1].group(), name[: words[-1].start()].rstrip(" -'")
    return None, name


def _with_new_year(kept: str, held: str) -> str | None:
    """ "A year alone, or a corrected year" (revision 35): the new year and
    then the held name without its year, when `kept` is a year alone or a year
    followed by exactly those words. Every part of it reads words as
    admission does, so "F150" and "F-150" are the same two words and
    "2017-Grand Cherokee" holds the year 2017, and the result keeps the held
    name's own spelling. None for any other name, which is judged as a name
    is."""
    words = _words(kept)
    if not words or not _YEAR.fullmatch(words[0]) or not _joiners_stand_between(kept):
        return None
    _, held_rest = _year_and_rest(held)
    if words[1:] and words[1:] != _words(held_rest):
        return None
    return f"{words[0]} {held_rest}".rstrip()


def admit_name(name: str, prompts: Sequence[str], *, held: str | None = None) -> str | None:
    """The name as it is kept, or None when it is not used.

    `prompts` are the final prompts of this call, oldest first. `held` is the
    name the call holds when the name comes for the vehicle class the quote
    already holds, and None otherwise.
    """
    kept = " ".join(name.split())
    if not all(_is_name_character(ch) for ch in name):
        return None
    heard = [_words(prompt) for prompt in prompts]
    if held is not None:
        corrected = _with_new_year(kept, held)
        if corrected is not None:
            # The year must be a word they said. The rest was admitted when
            # it was said. Over six words, the name is not used.
            year = corrected.partition(" ")[0]
            said = any(year in prompt for prompt in heard)
            return corrected if said and _well_formed(corrected) else None
    if not _well_formed(kept):
        return None
    words = _words(kept)
    for first in range(len(heard)):
        for count in range(1, MAX_PROMPTS + 1):
            together = [word for prompt in heard[first : first + count] for word in prompt]
            if _in_order(words, together):
                return kept
    return None


def name_after(holds: str | None, admitted: str | None, *, class_changed: bool) -> str | None:
    """The name the call holds after an accepted `set_vehicle_class` ("When it
    is kept and when it goes"). A different class takes the name the proposal
    brings, or none. The same class keeps the name unless it brings an
    admitted one."""
    return admitted if class_changed or admitted is not None else holds


def read_back_name(name: str) -> str | None:
    """What the read-back says for a kept name, or None for the menu's label.

    A year in front is left out; what is left is used when it holds only the
    letters a to z and spaces.
    """
    first, _, rest = name.partition(" ")
    spoken = rest if _YEAR.fullmatch(first) else name
    return spoken if _READ_BACK.fullmatch(spoken) else None


def read_back_says(name: str) -> bool:
    """The read-back says this name whole, so it can acknowledge a change of
    the name alone (6.3, revision 35). The same check decides both."""
    return read_back_name(name) == name
