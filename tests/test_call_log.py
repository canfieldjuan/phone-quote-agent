"""Contract section 11: logs carry `callSid`. Every line written through a
call's `CallLog` starts with its callSid, and its record carries it."""

import logging

import pytest

from phone_quote_agent.call_log import CallLog

CALL = "CA00000000000000000000000000000003"
logger = logging.getLogger("phone_quote_agent.test_call_log")


def test_every_line_starts_with_the_call_sid(caplog):
    log = CallLog(logger, CALL)
    with caplog.at_level(logging.INFO, logger=logger.name):
        log.info("turn %d proposal %d %s", 1, 0, "accepted")
        log.warning("message for a closed socket dropped")
    assert [r.getMessage() for r in caplog.records] == [
        f"callSid {CALL}: turn 1 proposal 0 accepted",
        f"callSid {CALL}: message for a closed socket dropped",
    ]
    assert [r.call_sid for r in caplog.records] == [CALL, CALL]
    assert [r.levelno for r in caplog.records] == [logging.INFO, logging.WARNING]


@pytest.mark.parametrize("call_sid", ["CA%s", "CA%d%%", "%(x)s"])
def test_a_percent_sign_in_the_call_sid_is_logged_as_written(caplog, call_sid):
    """The callSid comes from the caller's setup message. It is an argument,
    never part of the format string."""
    log = CallLog(logger, call_sid)
    with caplog.at_level(logging.WARNING, logger=logger.name):
        log.warning("send failed: %s", "OSError")
        log.warning("Conversation Relay error")
    assert [r.getMessage() for r in caplog.records] == [
        f"callSid {call_sid}: send failed: OSError",
        f"callSid {call_sid}: Conversation Relay error",
    ]


def test_the_record_names_the_line_that_logged(caplog):
    with caplog.at_level(logging.WARNING, logger=logger.name):
        CallLog(logger, CALL).warning("send failed: %s", "OSError")
    [record] = caplog.records
    assert (record.filename, record.funcName) == (
        "test_call_log.py",
        "test_the_record_names_the_line_that_logged",
    )


def test_a_level_the_logger_does_not_emit_is_not_logged(caplog):
    with caplog.at_level(logging.WARNING, logger=logger.name):
        CallLog(logger, CALL).info("turn %d proposal %d %s", 1, 0, "accepted")
    assert caplog.records == []
