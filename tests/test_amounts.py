"""Contract section 12 item 2, the `amount_words` part. The reference
conversion below is written separately from the code under test: it works on
the decimal digits as text and looks words up by digit, with no arithmetic
shared with `amounts.py`."""

from itertools import combinations

import pytest

from phone_quote_agent.amounts import MAX_SPOKEN_CENTS, amount_words
from phone_quote_agent.menu import PRICE_MAX_CENTS
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.pricing import item_price, quote
from phone_quote_agent.quote_form import Selection

DIGIT = dict(
    zip(
        "123456789",
        ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"],
        strict=True,
    )
)
TEEN = dict(
    zip(
        "0123456789",
        [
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
        ],
        strict=True,
    )
)
TY = dict(
    zip(
        "23456789",
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
        strict=True,
    )
)
GROUP_NAMES = ["", " thousand", " million", " billion"]


def _three(digits: str) -> str:
    h, t, o = digits
    out = []
    if h != "0":
        out += [DIGIT[h], "hundred"]
    if t == "1":
        out.append(TEEN[o])
    else:
        if t != "0":
            out.append(TY[t])
        if o != "0":
            out.append(DIGIT[o])
    return " ".join(out)


def reference(cents: int) -> str:
    text = str(cents).rjust(3, "0")
    dollar_digits, cent_digits = text[:-2], text[-2:]
    padded = dollar_digits.rjust(-(-len(dollar_digits) // 3) * 3, "0")
    groups = [padded[i : i + 3] for i in range(0, len(padded), 3)]
    spoken = [
        _three(g) + GROUP_NAMES[len(groups) - 1 - i] for i, g in enumerate(groups) if g != "000"
    ]
    out = []
    if spoken:
        out.append(" ".join(spoken) + (" dollar" if int(dollar_digits) == 1 else " dollars"))
    if cent_digits != "00":
        out.append(_three("0" + cent_digits) + (" cent" if cent_digits == "01" else " cents"))
    return " and ".join(out)


def _every_amount_on_the_sample_menu(menu) -> set[int]:
    amounts = set()
    add_ons = [a.id for a in menu.add_ons]
    for vehicle in menu.vehicle_class_ids():
        for item in (*menu.package_ids(), *add_ons):
            amounts.add(item_price(item, vehicle, menu))
        for package in menu.package_ids():
            for size in range(len(add_ons) + 1):
                for subset in combinations(add_ons, size):
                    priced = quote(Selection(vehicle, package, frozenset(subset)), menu)
                    amounts.add(priced.total_cents)
                    amounts.update(line.cents for line in priced.lines)
    return amounts


def test_every_amount_the_sample_menu_can_produce(menu):
    amounts = _every_amount_on_the_sample_menu(menu)
    assert len(amounts) > 20
    for cents in sorted(amounts):
        assert amount_words(cents) == reference(cents), cents


@pytest.mark.parametrize(
    ("cents", "words"),
    [
        (1, "one cent"),
        (2, "two cents"),
        (99, "ninety nine cents"),
        (100, "one dollar"),
        (101, "one dollar and one cent"),
        (200, "two dollars"),
        (1000, "ten dollars"),
        (1100, "eleven dollars"),
        (1300, "thirteen dollars"),
        (1900, "nineteen dollars"),
        (2000, "twenty dollars"),
        (2100, "twenty one dollars"),
        (4000, "forty dollars"),
        (7500, "seventy five dollars"),
        (10_000, "one hundred dollars"),
        (11_000, "one hundred ten dollars"),
        (11_500, "one hundred fifteen dollars"),
        (17_000, "one hundred seventy dollars"),
        (34_000, "three hundred forty dollars"),
        (90_000, "nine hundred dollars"),
        (100_000, "one thousand dollars"),
        (100_100, "one thousand one dollars"),
        (101_000, "one thousand ten dollars"),
        (200_000, "two thousand dollars"),
        (123_456, "one thousand two hundred thirty four dollars and fifty six cents"),
        (34_050, "three hundred forty dollars and fifty cents"),
        (34_005, "three hundred forty dollars and five cents"),
        (1_000_000, "ten thousand dollars"),
        (PRICE_MAX_CENTS, "one hundred thousand dollars"),
        (100_000_000, "one million dollars"),
        (100_000_100, "one million one dollars"),
        (
            123_456_789_012,
            "one billion two hundred thirty four million five hundred sixty seven"
            " thousand eight hundred ninety dollars and twelve cents",
        ),
    ],
)
def test_boundaries(cents, words):
    assert amount_words(cents) == words
    assert reference(cents) == words


def test_matches_the_reference_over_a_wide_range():
    for cents in (*range(1, 250_000), *range(250_000, 10**9, 99_991), MAX_SPOKEN_CENTS):
        assert amount_words(cents) == reference(cents), cents


def test_largest_amount_is_spoken_and_one_more_raises():
    assert amount_words(MAX_SPOKEN_CENTS).startswith("nine hundred ninety nine billion")
    assert amount_words(MAX_SPOKEN_CENTS).endswith("dollars and ninety nine cents")
    with pytest.raises(ValueError):
        amount_words(MAX_SPOKEN_CENTS + 1)


@pytest.mark.parametrize("bad", [0, -1, -100])
def test_zero_and_negative_raise(bad):
    with pytest.raises(ValueError):
        amount_words(bad)


@pytest.mark.parametrize("bad", [1.0, 150.5, "100", None, True, False, [100]])
def test_non_integers_raise(bad):
    with pytest.raises(TypeError):
        amount_words(bad)


def test_words_carry_no_digits_or_symbols_and_are_one_plain_line(menu):
    for cents in (*_every_amount_on_the_sample_menu(menu), 1, 101, PRICE_MAX_CENTS):
        words = amount_words(cents)
        assert words == " ".join(words.split())
        assert words.replace(" ", "").isalpha() and words.islower()


def test_spoken_amounts_are_money_shaped(menu):
    """The backstop predicate must recognize what the templates speak."""
    for cents in (1, 100, 17_000, PRICE_MAX_CENTS):
        assert is_money_shaped(amount_words(cents))
