"""The fixed lines in production: what the contract requires each to say, and
that none of them states money (6.3: only the price templates do)."""

import dataclasses

import pytest

from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.reply_screen import split_sentences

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
    # 6.4, first form: cannot quote it, the quote is unchanged, a person can help.
    assert "can't give a price" in FIXED_LINES.off_menu
    assert "quote hasn't changed" in FIXED_LINES.off_menu
    assert "person can help" in FIXED_LINES.off_menu
    # 6.4, second form: the same, and nothing on whether the quote changed.
    assert "can't give a price" in FIXED_LINES.off_menu_changed
    assert "person can help" in FIXED_LINES.off_menu_changed
    assert "chang" not in FIXED_LINES.off_menu_changed
    assert "quote" not in FIXED_LINES.off_menu_changed
    # 6.2a: the line is having trouble and a person will help.
    assert "having trouble" in FIXED_LINES.read_back_failed
    assert "person will help" in FIXED_LINES.read_back_failed
    # Section 7: the "one moment" line.
    assert FIXED_LINES.one_moment.startswith("One moment")
    # 6.4: asks what vehicle the caller has.
    assert FIXED_LINES.ask_vehicle == "What kind of vehicle do you have?"


def test_the_neutral_line_repeats_nothing_a_model_might_have_said():
    # 6.3: it does not repeat what was held back, so it is one fixed sentence
    # with no amount, whatever the held-back text was.
    assert split_sentences(FIXED_LINES.neutral) == [FIXED_LINES.neutral]
