"""One event queue and one consumer per call: contract section 8.

Twilio messages, model results and timers all reach the session as events on
this queue, and the session is changed only here, one event at a time. Timers
are set through a scheduler the caller supplies, so nothing here reads a clock.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from typing import Protocol

from phone_quote_agent.call_log import CallLog
from phone_quote_agent.session import CallSession, Effect, SetReplyDeadline, SetWatchdog

Event = Callable[[CallSession], list[Effect]]

log = logging.getLogger(__name__)


class Scheduler(Protocol):
    def call_later(self, seconds: float, callback: Callable[[], None]) -> None: ...


class CallLoop:
    def __init__(
        self, session: CallSession, scheduler: Scheduler, sink: Callable[[Effect], None]
    ) -> None:
        self._session = session
        self._scheduler = scheduler
        self._sink = sink
        self._log = CallLog(log, session.call_sid)
        self._events: deque[Event] = deque()
        self._consuming = False

    def start(self) -> None:
        self.post(lambda session: session.start())

    def post(self, event: Event) -> None:
        """Queue an event. Events posted while one is being handled wait their turn."""
        self._events.append(event)
        if self._consuming:
            return
        self._consuming = True
        try:
            while self._events:
                for effect in self._events.popleft()(self._session):
                    self._carry_out(effect)
        finally:
            self._consuming = False

    def _carry_out(self, effect: Effect) -> None:
        # Each timer is an event stamped with what it was set for; the session
        # discards it if that is no longer current.
        match effect:
            case SetWatchdog(stretch_id=stretch_id, seconds=seconds):
                self._scheduler.call_later(
                    seconds, lambda: self.post(lambda s: s.on_watchdog(stretch_id))
                )
            case SetReplyDeadline(turn=turn, attempt=attempt, seconds=seconds):
                self._scheduler.call_later(
                    seconds, lambda: self.post(lambda s: s.on_reply_deadline(turn, attempt))
                )
            case _:
                # 6.2c: the effects of one event are carried out in order, and a
                # send that fails does not stop the ones after it.
                try:
                    self._sink(effect)
                except Exception as exc:
                    self._log.warning(
                        "%s not carried out: %s", type(effect).__name__, type(exc).__name__
                    )
