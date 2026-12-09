import pytest

from phone_quote_agent.money_shape import is_money_shaped


@pytest.mark.parametrize(
    "text",
    [
        "$5",
        "our $199 special",
        "that is 40 €",
        "£",
        "five dollars",
        "one DOLLAR",
        "20 bucks",
        "Bucks.",
        "a buck fifty",
        "99 cents",
        "one cent",
        "50dollars",
    ],
)
def test_money_shaped(text):
    assert is_money_shaped(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "a 2019 Tahoe, got it",
        "that takes about 3 hours",
        "one fifty",  # the stated miss: an amount with no money word
        "ten percent of callers",
        "buckle up",
        "a recent model",
        "centre console",
        "Dollarama parking lot",
    ],
)
def test_not_money_shaped(text):
    assert not is_money_shaped(text)
