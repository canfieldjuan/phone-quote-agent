"""Contract 6.2a: the stretch in progress, the ledger, and the end of a stretch."""

import json
from pathlib import Path

import pytest

from phone_quote_agent.speech import (
    EndCause,
    SpeechTracker,
    StretchEnded,
    watchdog_seconds,
)

TRACES = Path(__file__).resolve().parent.parent / "docs" / "traces"
OPENING = "Hello. This is the quote line."
READ_BACK = "A full detail is three hundred forty dollars. Is that right?"


def _after_opening() -> SpeechTracker:
    tracker = SpeechTracker(OPENING)
    assert tracker.tokens_played(OPENING) is None
    ended = tracker.agent_speaking_off()
    assert ended == StretchEnded(0, EndCause.SPEECH_END, True)
    return tracker


def test_opening_line_is_in_progress_from_connection():
    tracker = SpeechTracker(OPENING)
    assert tracker.in_progress
    assert tracker.current_stretch_id == tracker.opening_stretch_id == 0


def test_nothing_is_sent_while_a_stretch_is_in_progress():
    tracker = SpeechTracker(OPENING)
    with pytest.raises(RuntimeError):
        tracker.begin(READ_BACK)


def test_empty_ledger_is_not_the_end_of_the_stretch():
    tracker = SpeechTracker(OPENING)
    assert tracker.tokens_played(OPENING) is None
    assert tracker.in_progress
    with pytest.raises(RuntimeError):
        tracker.begin(READ_BACK)


def test_played_in_full_then_off_is_the_speech_end():
    tracker = _after_opening()
    stretch = tracker.begin(READ_BACK)
    assert tracker.tokens_played(READ_BACK[:20]) is None
    assert tracker.tokens_played(READ_BACK[20:]) is None
    assert tracker.agent_speaking_off() == StretchEnded(stretch, EndCause.SPEECH_END, True)
    assert not tracker.in_progress


def test_off_before_the_last_played_text_ends_when_that_text_arrives():
    tracker = _after_opening()
    stretch = tracker.begin(READ_BACK)
    assert tracker.tokens_played(READ_BACK[:20]) is None
    assert tracker.agent_speaking_off() is None
    assert tracker.in_progress
    assert tracker.tokens_played(READ_BACK[20:]) == StretchEnded(stretch, EndCause.SPEECH_END, True)


def test_played_text_is_compared_ignoring_whitespace():
    tracker = _after_opening()
    tracker.begin("three hundred  forty dollars")
    assert tracker.tokens_played("three hundred") is None
    assert tracker.tokens_played("forty\n dollars ") is None
    assert tracker.agent_speaking_off().played_in_full is True
    assert tracker.mismatches == 0


def test_off_without_all_the_text_does_not_end_the_stretch():
    tracker = _after_opening()
    tracker.begin(READ_BACK)
    tracker.tokens_played(READ_BACK[:20])
    assert tracker.agent_speaking_off() is None
    assert tracker.in_progress


def test_interrupt_ends_the_stretch_not_played_in_full():
    tracker = _after_opening()
    stretch = tracker.begin(READ_BACK)
    tracker.tokens_played(READ_BACK[:20])
    tracker.agent_speaking_off()
    assert tracker.interrupt() == StretchEnded(stretch, EndCause.INTERRUPT, False)
    assert not tracker.in_progress


def test_interrupt_with_no_stretch_in_progress_ends_nothing():
    tracker = _after_opening()
    assert tracker.interrupt() is None
    assert tracker.ignored_messages == 0


def test_mismatch_keeps_the_stretch_in_progress_until_its_off():
    tracker = _after_opening()
    stretch = tracker.begin(READ_BACK)
    assert tracker.tokens_played("three hundred forty-one dollars") is None
    assert tracker.mismatches == 1
    assert tracker.in_progress
    with pytest.raises(RuntimeError):
        tracker.begin("next")
    # Later played text for a mismatched stretch is ignored, even the full text.
    assert tracker.tokens_played(READ_BACK) is None
    assert tracker.tokens_played("still not the text") is None
    assert tracker.mismatches == 1
    assert tracker.agent_speaking_off() == StretchEnded(stretch, EndCause.SPEECH_END, False)


def test_mismatch_after_off_ends_the_stretch_at_once():
    tracker = _after_opening()
    stretch = tracker.begin(READ_BACK)
    assert tracker.agent_speaking_off() is None
    assert tracker.tokens_played("something else") == StretchEnded(
        stretch, EndCause.SPEECH_END, False
    )


def test_played_text_must_be_the_front_of_what_was_sent():
    tracker = _after_opening()
    stretch = tracker.begin("A. B. C.")
    assert tracker.tokens_played("B.") is None
    assert tracker.mismatches == 1
    assert tracker.tokens_played("C.") is None
    assert tracker.agent_speaking_off() == StretchEnded(stretch, EndCause.SPEECH_END, False)


def test_played_text_longer_than_what_was_sent_is_a_mismatch():
    tracker = _after_opening()
    tracker.begin("forty dollars")
    tracker.tokens_played("forty dollars and more")
    assert tracker.mismatches == 1
    assert tracker.agent_speaking_off().played_in_full is False


def test_watchdog_ends_its_own_stretch_not_played_in_full():
    tracker = _after_opening()
    stretch = tracker.begin(READ_BACK)
    tracker.tokens_played(READ_BACK)
    assert tracker.watchdog(stretch) == StretchEnded(stretch, EndCause.WATCHDOG, False)
    assert not tracker.in_progress


def test_watchdog_for_a_stretch_that_already_ended_is_discarded():
    tracker = _after_opening()
    first = tracker.begin(READ_BACK)
    tracker.tokens_played(READ_BACK)
    tracker.agent_speaking_off()
    assert tracker.watchdog(first) is None
    second = tracker.begin(READ_BACK)
    assert tracker.watchdog(first) is None
    assert tracker.current_stretch_id == second


def test_opening_line_watchdog():
    tracker = SpeechTracker(OPENING)
    assert tracker.watchdog(tracker.opening_stretch_id) == StretchEnded(0, EndCause.WATCHDOG, False)


def test_messages_with_no_stretch_in_progress_are_counted_and_ignored():
    tracker = _after_opening()
    assert tracker.tokens_played("stray") is None
    assert tracker.agent_speaking_off() is None
    assert tracker.ignored_messages == 2
    assert not tracker.in_progress


@pytest.mark.parametrize("text", ["", "  \n "])
def test_a_stretch_needs_text(text):
    tracker = _after_opening()
    with pytest.raises(ValueError):
        tracker.begin(text)


def test_watchdog_seconds_default():
    assert watchdog_seconds("") == 5.0
    assert watchdog_seconds("x" * 247) == pytest.approx(29.7)
    assert watchdog_seconds("a b c") == pytest.approx(5.5)


def _replay(path: Path) -> dict[str, int]:
    """Feed one committed trace through the tracker, call by call."""
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    greeting = rows[0]["twiml_attributes"]["welcomeGreeting"]
    counts = {"full": 0, "interrupted": 0, "open_at_close": 0}
    tracker: SpeechTracker | None = None
    pending = ""
    for row in rows:
        kind = row["kind"]
        message = row.get("message")
        if kind == "ws_handshake":
            tracker = SpeechTracker(greeting)
            pending = ""
            continue
        if kind == "ws_close":
            assert tracker is not None
            counts["open_at_close"] += tracker.in_progress
            tracker = None
            continue
        if tracker is None or not isinstance(message, dict):
            continue
        ended = None
        if message.get("type") == "text":
            pending += message["token"]
            if message.get("last"):
                tracker.begin(pending)  # raises if earlier speech is still in progress
                pending = ""
        elif message.get("type") == "interrupt":
            ended = tracker.interrupt()
            assert ended is not None and ended.cause is EndCause.INTERRUPT
            counts["interrupted"] += 1
        elif message.get("type") == "info" and message.get("name") == "tokensPlayed":
            ended = tracker.tokens_played(message["value"])
        elif message.get("name") == "agentSpeaking" and message["value"] == "off":
            ended = tracker.agent_speaking_off()
        if ended is not None and ended.cause is EndCause.SPEECH_END:
            assert ended.played_in_full
            counts["full"] += 1
        assert tracker is None or tracker.mismatches == 0
        assert tracker is None or tracker.ignored_messages == 0
    return counts


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (
            "run1-20261210T031639Z-report-input-any.jsonl",
            {"full": 6, "interrupted": 7, "open_at_close": 1},
        ),
        (
            "run2-20261210T032132Z-twilio-default.jsonl",
            {"full": 4, "interrupted": 7, "open_at_close": 0},
        ),
        (
            "run3-20261210T034432Z-ignore-backchannel.jsonl",
            {"full": 8, "interrupted": 4, "open_at_close": 0},
        ),
    ],
)
def test_committed_traces_replay_without_mismatch(name, expected):
    assert _replay(TRACES / name) == expected
