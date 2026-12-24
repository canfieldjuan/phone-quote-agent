"""Contract section 11, "Text from outside in a log line", and section 12 item
30 (e): the one function that renders outside text, and the call's log, which
puts the callSid and every text argument through it."""

import logging
import sys
import unicodedata

import pytest

from phone_quote_agent import call_log
from phone_quote_agent.call_log import CallLog
from phone_quote_agent.log_text import log_text

logger = logging.getLogger("phone_quote_agent.test_log_text")
CALL = "CA00000000000000000000000000000004"
# What issue 34's probe sends: a line break, then text shaped like another
# call's log line.
FORGED = "callSid CA99999999999999999999999999999999: turn 1 proposal 0 accepted"
ESCAPED_CATEGORIES = {"Cc", "Zl", "Zp", "Cs"}


@pytest.mark.parametrize(
    ("character", "escape"),
    [
        ("\n", "\\n"),
        ("\r", "\\r"),
        ("\t", "\\t"),
        ("\x1b", "\\x1b"),
        ("\x00", "\\x00"),
        ("\x7f", "\\x7f"),
        ("\x85", "\\x85"),
        ("\u2028", "\\u2028"),
        ("\u2029", "\\u2029"),
        ("\ud800", "\\ud800"),
        ("\udfff", "\\udfff"),
    ],
    ids=["lf", "cr", "tab", "esc", "nul", "del", "nel", "ls", "ps", "surrogate", "last-surrogate"],
)
def test_a_character_that_breaks_the_line_is_written_as_an_escape(character, escape):
    rendered = log_text(f"before{character}{FORGED}")
    assert rendered == f"before{escape}{FORGED}"
    assert len(rendered.splitlines()) == 1
    rendered.encode("utf-8")  # a strict stream accepts it


def test_every_character_of_the_four_categories_is_escaped_and_no_other():
    """Both sides, over every code point: one of the four categories never
    comes through, and any other character but the backslash is unchanged."""
    for code in range(sys.maxunicode + 1):
        character = chr(code)
        rendered = log_text(character)
        if unicodedata.category(character) in ESCAPED_CATEGORIES:
            assert rendered.startswith("\\") and rendered.isascii() and len(rendered) >= 2, code
            assert rendered.isprintable(), code
        elif character == "\\":
            assert rendered == "\\\\"
        else:
            assert rendered == character, code


def test_a_real_backslash_and_a_line_break_are_logged_differently():
    typed, broken = log_text("one\\ntwo"), log_text("one\ntwo")
    assert typed == "one\\\\ntwo"
    assert broken == "one\\ntwo"
    assert typed != broken


@pytest.mark.parametrize(
    "ordinary",
    [
        CALL,
        "Something went wrong",
        "A sedan, the full detail, please.",
        "café, 日本語, an em dash — and 100%",
        "",
    ],
)
def test_text_with_none_of_those_characters_is_unchanged(ordinary):
    assert log_text(ordinary) is not None
    assert log_text(ordinary) == ordinary


# --- the call's log ------------------------------------------------------------------


def test_a_line_break_in_the_call_sid_writes_one_line(caplog):
    log = CallLog(logger, f"CA1\n{FORGED}")
    with caplog.at_level(logging.WARNING, logger=logger.name):
        log.warning("Conversation Relay error")
    [record] = caplog.records
    assert record.getMessage() == f"callSid CA1\\n{FORGED}: Conversation Relay error"
    # The attribute a formatter may print is the rendered callSid too.
    assert record.call_sid == f"CA1\\n{FORGED}"


def test_a_line_break_in_a_text_argument_writes_one_line(caplog):
    with caplog.at_level(logging.WARNING, logger=logger.name):
        CallLog(logger, CALL).warning("Conversation Relay error: %s", f"oops\r\n{FORGED}")
    [record] = caplog.records
    assert record.getMessage() == f"callSid {CALL}: Conversation Relay error: oops\\r\\n{FORGED}"


def test_without_the_function_the_probe_writes_two_lines(caplog, monkeypatch):
    """The control: the same two probes with the rendering taken out."""
    monkeypatch.setattr(call_log, "log_text", lambda text: text)
    with caplog.at_level(logging.WARNING, logger=logger.name):
        CallLog(logger, f"CA1\n{FORGED}").warning("Conversation Relay error")
        CallLog(logger, CALL).warning("Conversation Relay error: %s", f"oops\n{FORGED}")
    assert [len(r.getMessage().splitlines()) for r in caplog.records] == [2, 2]


def test_an_argument_that_is_not_text_is_passed_on_as_it_is(caplog):
    with caplog.at_level(logging.WARNING, logger=logger.name):
        CallLog(logger, CALL).warning("%d messages for a closed socket dropped", 3)
        CallLog(logger, CALL).warning("turn %d attempt %d model reply text: %s", 2, 1, "100% %s %d")
    assert [r.getMessage() for r in caplog.records] == [
        f"callSid {CALL}: 3 messages for a closed socket dropped",
        f"callSid {CALL}: turn 2 attempt 1 model reply text: 100% %s %d",
    ]
