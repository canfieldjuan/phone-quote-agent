"""The fixed lines in production: what the contract requires each to say, and
that none of them states money (6.3: only the price templates do)."""

import dataclasses

import pytest

from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.reply_screen import split_sentences
from phone_quote_agent.spoken_lines import all_set_line

LINES = {f.name: getattr(FIXED_LINES, f.name) for f in dataclasses.fields(FIXED_LINES)}


@pytest.mark.parametrize("name", sorted(LINES))
def test_no_fixed_line_states_money(name):
    line = LINES[name]
    assert not is_money_shaped(line)
    assert not any(is_money_shaped(sentence) for sentence in split_sentences(line))
    assert not any(ch.isdigit() for ch in line)


@pytest.mark.parametrize("name", sorted(LINES))
def test_each_fixed_line_is_whole_sentences_in_the_traced_form(name):
    line = LINES[name]
    assert line == line.strip() and line
    sentences = split_sentences(line)
    assert " ".join(sentences) == line  # single spaces between sentences
    assert all(sentence[-1] in ".?" for sentence in sentences)


def test_each_line_says_what_the_contract_requires():
    # 6.4, first form: cannot quote it, and the quote is unchanged. Since part
    # B of revision 32 neither form says a person can help (item 31 (h)).
    assert "can't give a price" in FIXED_LINES.off_menu
    assert "quote hasn't changed" in FIXED_LINES.off_menu
    assert "person" not in FIXED_LINES.off_menu
    # 6.4, second form: the same, and nothing on whether the quote changed.
    assert "can't give a price" in FIXED_LINES.off_menu_changed
    assert "person" not in FIXED_LINES.off_menu_changed
    assert "chang" not in FIXED_LINES.off_menu_changed
    assert "quote" not in FIXED_LINES.off_menu_changed
    # 6.2a, 6.6, the trouble line: the line is having trouble; call again.
    assert "having trouble" in FIXED_LINES.read_back_failed
    assert "call again" in FIXED_LINES.read_back_failed
    # 6.6, the cannot-help line: sorry, cannot help further, call again.
    assert FIXED_LINES.cannot_help.startswith("Sorry")
    assert "can't help any further on this call" in FIXED_LINES.cannot_help
    assert "call again" in FIXED_LINES.cannot_help
    # 6.6: no one is available because the business is closed, and the agent
    # can still help with the quote.
    assert "No one is available right now" in FIXED_LINES.no_one_available
    assert "closed" in FIXED_LINES.no_one_available
    assert "still help you with your quote" in FIXED_LINES.no_one_available
    # 6.3, the confirm question: asks whether the quote they heard is right.
    assert FIXED_LINES.confirm_question.endswith("?")
    assert "quote you heard" in FIXED_LINES.confirm_question
    # Section 7: the "one moment" line.
    assert FIXED_LINES.one_moment.startswith("One moment")
    # 6.4: asks what vehicle the caller has.
    assert FIXED_LINES.ask_vehicle == "What kind of vehicle are we working with?"


def test_the_neutral_line_repeats_nothing_a_model_might_have_said():
    # 6.3: it does not repeat what was held back, so it is one fixed sentence
    # with no amount, whatever the held-back text was.
    assert split_sentences(FIXED_LINES.neutral) == [FIXED_LINES.neutral]


# Item 31 (f): every line the call session can speak that is not built from a
# price, the all-set line included. Since part B of revision 32 the off-menu
# lines name no person either (item 31 (h)): no fixed line holds the word.
SPOKEN = {**LINES, "all_set": all_set_line("Curbside Shine Mobile Detailing")}


@pytest.mark.parametrize("name", sorted(SPOKEN))
def test_no_line_offers_a_person_a_transfer_or_a_callback(name):
    line = SPOKEN[name].lower()
    assert not any(ch.isdigit() for ch in line)
    assert not is_money_shaped(SPOKEN[name])
    assert "dollar" not in line and "cent" not in line.split()
    for word in ("transfer", "connect", "call you back", "callback"):
        assert word not in line, (name, word)
    assert "person" not in line, name


def test_the_closing_lines_and_the_answer_promise_nothing():
    for line in (
        FIXED_LINES.cannot_help,
        FIXED_LINES.read_back_failed,
        FIXED_LINES.no_one_available,
    ):
        assert "will help" not in line and "someone" not in line.lower()


def test_the_all_set_line_names_the_business_and_asks_nothing():
    line = all_set_line("Curbside Shine Mobile Detailing")
    assert line == "You're all set. Thanks for calling Curbside Shine Mobile Detailing."
    assert "?" not in line
