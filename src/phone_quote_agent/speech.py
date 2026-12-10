"""Agent speech tracking: contract section 6.2a.

One stretch of agent speech is in progress at a time. The tracker matches the
text Twilio reports as played against the text that was sent, and says when a
stretch has ended and whether it was played in full. It holds no clock: the
caller schedules the watchdog from `watchdog_seconds` and reports it back with
the stretch id it was set for.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

WATCHDOG_BASE_SECONDS = 5.0
WATCHDOG_SECONDS_PER_CHARACTER = 0.1


class EndCause(Enum):
    SPEECH_END = "speech_end"
    INTERRUPT = "interrupt"
    WATCHDOG = "watchdog"


@dataclass(frozen=True)
class StretchEnded:
    stretch_id: int
    cause: EndCause
    played_in_full: bool


@dataclass
class _Stretch:
    stretch_id: int
    remaining: str  # sent text not yet reported played, whitespace removed
    mismatched: bool = False
    off_seen: bool = False


def _squeeze(text: str) -> str:
    return "".join(text.split())


def watchdog_seconds(
    text: str,
    base_seconds: float = WATCHDOG_BASE_SECONDS,
    seconds_per_character: float = WATCHDOG_SECONDS_PER_CHARACTER,
) -> float:
    """How long to wait for a stretch to end after its last token was sent."""
    return base_seconds + seconds_per_character * len(text)


class SpeechTracker:
    def __init__(self, opening_line: str) -> None:
        """The opening line is a stretch in progress from the moment of connection."""
        self._next_id = 0
        self._current: _Stretch | None = None
        self.ignored_messages = 0
        self.mismatches = 0
        self.opening_stretch_id = self.begin(opening_line)

    @property
    def in_progress(self) -> bool:
        return self._current is not None

    @property
    def current_stretch_id(self) -> int | None:
        return None if self._current is None else self._current.stretch_id

    def begin(self, text: str) -> int:
        """Record that `text` is being sent to Twilio as one stretch of speech."""
        if self._current is not None:
            raise RuntimeError("a stretch of agent speech is already in progress")
        remaining = _squeeze(text)
        if not remaining:
            raise ValueError("a stretch of speech needs text")
        stretch = _Stretch(stretch_id=self._next_id, remaining=remaining)
        self._next_id += 1
        self._current = stretch
        return stretch.stretch_id

    def tokens_played(self, value: str) -> StretchEnded | None:
        stretch = self._current
        if stretch is None:
            self.ignored_messages += 1
            return None
        if stretch.mismatched:
            return None
        played = _squeeze(value)
        if stretch.remaining.startswith(played):
            stretch.remaining = stretch.remaining[len(played) :]
        else:
            stretch.mismatched = True
            self.mismatches += 1
        return self._end_if_speech_ended(stretch)

    def agent_speaking_off(self) -> StretchEnded | None:
        stretch = self._current
        if stretch is None:
            self.ignored_messages += 1
            return None
        stretch.off_seen = True
        return self._end_if_speech_ended(stretch)

    def interrupt(self) -> StretchEnded | None:
        stretch = self._current
        if stretch is None:
            return None
        return self._end(stretch, EndCause.INTERRUPT, played_in_full=False)

    def watchdog(self, stretch_id: int) -> StretchEnded | None:
        """The watchdog set for `stretch_id` fired. Stale watchdogs are discarded."""
        stretch = self._current
        if stretch is None or stretch.stretch_id != stretch_id:
            return None
        return self._end(stretch, EndCause.WATCHDOG, played_in_full=False)

    def _end_if_speech_ended(self, stretch: _Stretch) -> StretchEnded | None:
        if not stretch.off_seen:
            return None
        if stretch.mismatched:
            return self._end(stretch, EndCause.SPEECH_END, played_in_full=False)
        if not stretch.remaining:
            return self._end(stretch, EndCause.SPEECH_END, played_in_full=True)
        return None

    def _end(self, stretch: _Stretch, cause: EndCause, *, played_in_full: bool) -> StretchEnded:
        self._current = None
        return StretchEnded(stretch.stretch_id, cause, played_in_full)
