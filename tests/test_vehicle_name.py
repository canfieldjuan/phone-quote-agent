"""The caller's name for the vehicle: contract 6.3 (revision 34), section 12
item 33 (a) and the read-back part of (b). The pure check; the call session's
use of it is tested with the session."""

import pytest

from phone_quote_agent.amounts import AMOUNT_WORDS, amount_words
from phone_quote_agent.vehicle_name import admit_name, read_back_name

JEEP = "I have a 2017 Jeep Cherokee... Grand Cherokee."
FORD = "A Ford, uh, F-150."


@pytest.mark.parametrize(
    ("name", "prompts", "kept"),
    [
        ("2017 Jeep Grand Cherokee", [JEEP], "2017 Jeep Grand Cherokee"),
        ("2017 Grand Cherokee", [JEEP], "2017 Grand Cherokee"),
        ("Ford F-150", [FORD], "Ford F-150"),
        # A letter meeting a digit ends a word, so F150 is the same two words.
        ("Ford F150", [FORD], "Ford F150"),
        # Split over two final prompts in a row.
        ("Jeep Grand Cherokee", ["It's a Jeep.", "The Grand Cherokee."], "Jeep Grand Cherokee"),
        # Another letter case than the prompt's.
        ("grand cherokee", [JEEP], "grand cherokee"),
        ("GRAND CHEROKEE", ["a grand cherokee"], "GRAND CHEROKEE"),
        # Digits the caller said are their own word.
        ("Tahoe 60", ["It's a Tahoe 60."], "Tahoe 60"),
        # Exactly six words.
        (
            "2017 Jeep Grand Cherokee Trail Hawk",
            [JEEP + " Trail Hawk."],
            "2017 Jeep Grand Cherokee Trail Hawk",
        ),
        ("2017 Jeep Grand Cherokee Trail Hawk X", [JEEP + " Trail Hawk X."], None),
        (
            "2017 Jeep Grand Cherokee Trailhawk",
            [JEEP + " Trailhawk."],
            "2017 Jeep Grand Cherokee Trailhawk",
        ),
        ("Ford F-150 King Ranch", ["A Ford F-150 King Ranch."], "Ford F-150 King Ranch"),
        # "and" is admitted by name.
        (
            "Chrysler Town and Country",
            ["A Chrysler Town and Country."],
            "Chrysler Town and Country",
        ),
        # Kept with one space between words and none at the ends.
        ("Grand  Cherokee ", [JEEP], "Grand Cherokee"),
        (" Grand Cherokee", [JEEP], "Grand Cherokee"),
        # An apostrophe between letters, straight in the name, curly in the prompt.
        ("O'Brien Special", ["An O\u2019Brien Special."], "O'Brien Special"),
        # One word, and an earlier prompt of several.
        ("Wagoneer", ["An SUV.", "No, it's a Wagoneer.", "Yes."], "Wagoneer"),
    ],
)
def test_a_name_made_of_the_callers_words_is_kept(name, prompts, kept):
    assert admit_name(name, prompts) == kept


def test_six_words_are_kept_and_seven_are_not():
    said = "a b c d e f g"
    assert admit_name("a b c d e f", [said]) == "a b c d e f"
    assert admit_name("a b c d e f g", [said]) is None
    # A letter meeting a digit counts as two words.
    assert admit_name("a b c d e9", [said + " e9"]) == "a b c d e9"
    assert admit_name("a b c d e f9", [said + " f9"]) is None


@pytest.mark.parametrize(
    ("name", "prompts"),
    [
        # Words the caller never said.
        ("Honda Civic", [JEEP]),
        ("Jeep Cherokee", []),
        # The right words in another order.
        ("Cherokee Jeep 2017", ["A 2017 Jeep Cherokee."]),
        ("Grand Jeep", [JEEP]),
        # Words from two prompts with a third between them.
        ("Jeep Grand Cherokee", ["It's a Jeep.", "Um.", "The Grand Cherokee."]),
        # A word said once cannot be used twice.
        ("Jeep Jeep", ["A Jeep."]),
        # Part of a word is not the word.
        ("Cherok", [JEEP]),
        # A character outside the five kinds.
        ("Grand Cherokee!", [JEEP]),
        ("Grand_Cherokee", [JEEP]),
        ("Grand\tCherokee", [JEEP]),
        ("Grand\nCherokee", [JEEP]),
        # Empty.
        ("", [JEEP]),
        ("   ", [JEEP]),
        # A hyphen or an apostrophe that does not stand between letters or digits.
        ("-Tahoe", ["A Tahoe."]),
        ("Tahoe-", ["A Tahoe."]),
        ("F--150", [FORD]),
        ("'Tahoe", ["A Tahoe."]),
        ("Tahoe'", ["A Tahoe."]),
        ("Ford - F150", [FORD]),
        # A number word or a unit, though the caller said it.
        ("Tahoe for sixty", ["A Tahoe for sixty."]),
        ("Model three", ["A Model three."]),
        ("Tahoe dollars", ["A Tahoe, how many dollars?"]),
        ("Tahoe bucks", ["A Tahoe, how many bucks?"]),
        ("Tahoe cent", ["A Tahoe, one cent."]),
        ("Hundred", ["Hundred."]),
    ],
)
def test_a_name_that_fails_any_clause_is_not_used(name, prompts):
    assert admit_name(name, prompts) is None


def test_every_word_an_amount_is_written_with_is_refused_except_and():
    # The list is the one the amounts module owns, and it covers what
    # `amount_words` writes.
    written = set()
    for cents in (1, 100, 101, 7550, 1999, 123456789, 99999999999):
        written.update(amount_words(cents).split())
    assert written <= AMOUNT_WORDS
    for word in sorted(AMOUNT_WORDS - {"and"}):
        assert admit_name(f"Tahoe {word}", [f"a Tahoe {word}"]) is None, word
    assert admit_name("Tahoe and", ["a Tahoe and"]) == "Tahoe and"


@pytest.mark.parametrize(
    ("name", "spoken"),
    [
        ("Grand Cherokee", "Grand Cherokee"),
        ("Wagoneer", "Wagoneer"),
        # A year in front is left out.
        ("2017 Jeep Grand Cherokee", "Jeep Grand Cherokee"),
        ("2017 Grand Cherokee", "Grand Cherokee"),
        ("1900 Cherokee", "Cherokee"),
        ("2099 Cherokee", "Cherokee"),
        ("1987 Chrysler Town and Country", "Chrysler Town and Country"),
        # Nothing left, a year elsewhere, or four digits that are no year.
        ("2017", None),
        ("Cherokee 2017", None),
        ("1899 Cherokee", None),
        ("2100 Cherokee", None),
        ("3500 Ram", None),
        ("017 Cherokee", None),
        ("20170 Cherokee", None),
        ("2017 2018 Cherokee", None),
        # Any other digit, a hyphen, an apostrophe, a letter outside a to z.
        ("Ford F-150", None),
        ("Ford F150", None),
        ("Tahoe 60", None),
        ("O'Brien Special", None),
        ("Citro\u00ebn", None),
    ],
)
def test_the_read_back_leaves_out_a_year_in_front_and_says_only_letters(name, spoken):
    assert read_back_name(name) == spoken
