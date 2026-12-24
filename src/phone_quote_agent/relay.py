"""The Conversation Relay socket: contract 6.2c and section 8.

One socket per call. The first message must be a valid `setup`; its `callSid`
keys the call's state in one process-wide registry, checked and added with no
await between, so two sockets never feed one call session. Everything the call
session sends goes out through one writer per socket, in the order it was
produced. The call's timers and model requests are cancelled when its own
socket closes. A model adapter that finishes anyway is discarded by the call
session, which has ended (section 8).

The handshake signature is checked before this runs (`web.py`).

With the speech debug setting on (section 11) the call's log also holds the
caller's words, each line sent to be spoken and each model answer's reply
text. The setting only adds log lines: what is sent, asked and held is the
same with it off.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, assert_never

from phone_quote_agent.call_log import CallLog
from phone_quote_agent.call_loop import CallLoop, Event
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import Menu
from phone_quote_agent.model_view import ViewEvent
from phone_quote_agent.relay_messages import (
    AgentSpeakingOff,
    ClientSpeakingOn,
    Dtmf,
    Inbound,
    Interrupt,
    KnownUnused,
    Malformed,
    Prompt,
    Refused,
    Setup,
    SocketReader,
    TokensPlayed,
    TwilioError,
    outbound,
    session_event,
)
from phone_quote_agent.session import (
    CallSession,
    Effect,
    EndCall,
    ProposalResult,
    RequestModel,
    Say,
    SetReplyDeadline,
    SetWatchdog,
    Timing,
)

log = logging.getLogger(__name__)

# Close code for a socket that never gets call state: its first message was not
# a valid `setup`, or its `callSid` already has state (6.2c).
CLOSE_REFUSED = 1008


class Socket(Protocol):
    async def receive(self) -> str | bytes | None:
        """The next frame, or None once the socket has closed."""
        ...

    async def send(self, text: str) -> None: ...

    async def close(self, code: int) -> None: ...


@dataclass(frozen=True, slots=True)
class ModelAnswer:
    proposals: Sequence[object]
    reply_text: str | None


class Model(Protocol):
    """The model port; slice 7 provides the adapter. An exception from `answer`
    is a failure of that one request (section 7)."""

    async def answer(self, request: RequestModel, view: tuple[ViewEvent, ...]) -> ModelAnswer: ...


class ModelUnavailableError(Exception):
    """No model adapter is configured yet."""


class UnavailableModel:
    """A port with no model behind it. Every request fails, so a call takes the
    model-failure row of section 7: the "one moment" line, the retry, the
    hand-off."""

    async def answer(self, request: RequestModel, view: tuple[ViewEvent, ...]) -> ModelAnswer:
        raise ModelUnavailableError


class _Timers:
    """The call's timers on the running event loop. All are cancelled when the
    call's socket closes; a cancelled asyncio timer never runs."""

    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._handles: set[asyncio.TimerHandle] = set()

    def call_later(self, seconds: float, callback: Callable[[], None]) -> None:
        # Fired handles stay until the close, which is at most the call's length.
        self._handles.add(self._loop.call_later(seconds, callback))

    def cancel_all(self) -> None:
        for handle in self._handles:
            handle.cancel()
        self._handles.clear()


class _Call:
    """One call's state: its session, event loop, writer, timers and model requests."""

    def __init__(
        self,
        socket: Socket,
        call_sid: str,
        menu: Menu,
        timing: Timing,
        model: Model,
        debug_speech: bool,
    ) -> None:
        self._socket = socket
        self._model = model
        self._debug_speech = debug_speech
        self._reply_deadline = timing.reply_deadline_seconds
        self.log = CallLog(log, call_sid)  # every line about this call (section 11)
        self._send_failed = False
        self._outbox: asyncio.Queue[str] = asyncio.Queue()
        self._timers = _Timers()
        self._requests: set[asyncio.Task[None]] = set()
        self._session = CallSession(call_sid, menu, FIXED_LINES, timing)
        self._loop = CallLoop(self._session, self._timers, self._carry_out)
        self._writer = asyncio.create_task(self._write())

    def start(self) -> None:
        self._loop.start()

    def post(self, event: Event) -> None:
        self._loop.post(event)

    def _carry_out(self, effect: Effect) -> None:
        match effect:
            case Say(kind=kind, text=text):
                if self._debug_speech:
                    # Written at the hand-over to the send queue, so the lines
                    # are in the order sent, heard in full or not.
                    self.log.warning("agent line (%s): %s", kind.value, text)
                self._send(outbound(effect))
            case EndCall():
                self._send(outbound(effect))
            case RequestModel(turn=turn, attempt=attempt, caller_text=caller_text):
                if self._debug_speech and attempt == 1:
                    # The session asks attempt 1 once for each utterance it
                    # takes, and only then; attempt 2 repeats the same words.
                    self.log.warning("turn %d caller said: %s", turn, caller_text)
                self._ask(effect)
            case ProposalResult(turn=turn, index=index, accepted=accepted, reason=reason):
                outcome = "accepted" if accepted else f"rejected: {reason}"
                self.log.info("turn %d proposal %d %s", turn, index, outcome)
            case SetWatchdog() | SetReplyDeadline():
                raise AssertionError("the call loop sets timers; they never reach the sink")
            case _:
                assert_never(effect)

    def _send(self, frame: str) -> None:
        # A frame still queued when the socket closes is counted as dropped there.
        self._outbox.put_nowait(frame)

    async def _write(self) -> None:
        # The one writer for this socket, so frames go out in the order queued.
        while True:
            frame = await self._outbox.get()
            if self._send_failed:
                self.log.warning("message for a closed socket dropped")
                continue
            try:
                await self._socket.send(frame)
            except Exception as exc:
                # The socket is gone; its close arrives on the read side.
                self._send_failed = True
                self.log.warning("send failed: %s", type(exc).__name__)

    def _ask(self, request: RequestModel) -> None:
        view = tuple(self._session.view)
        task = asyncio.create_task(self._answer(request, view))
        self._requests.add(task)
        task.add_done_callback(self._requests.discard)

    async def _answer(self, request: RequestModel, view: tuple[ViewEvent, ...]) -> None:
        """One model request. It is cancelled at its reply deadline (section 8,
        model request lifetime): the session's own deadline event, set for the
        same moment, reports that failure, so a request fails once."""
        turn, attempt = request.turn, request.attempt
        lifetime = asyncio.timeout(self._reply_deadline)
        try:
            async with lifetime:
                answer = await self._model.answer(request, view)
        except Exception as exc:
            if not lifetime.expired():
                self.log.warning("model request failed: %s", type(exc).__name__)
                self.post(lambda s: s.on_model_failure(turn, attempt))
                return
        if lifetime.expired():
            # Also when the adapter swallowed the cancellation and answered after
            # it: the result of a request past its deadline never reaches the call.
            self.log.warning("model request cancelled at its reply deadline")
            return
        if self._debug_speech:
            # Every answer within its deadline, spoken later or not. The
            # answer holds no thinking: the adapter keeps none of it.
            if answer.reply_text:
                self.log.warning(
                    "turn %d attempt %d model reply text: %s", turn, attempt, answer.reply_text
                )
            else:
                self.log.warning("turn %d attempt %d model answer: no reply text", turn, attempt)
        self.post(lambda s: s.on_model_result(turn, attempt, answer.proposals, answer.reply_text))

    async def close(self) -> None:
        """The call's own socket closed: the closed connection of 6.2 rule 8.
        The session has ended and discards anything later; cancelling what is
        pending releases the call."""
        self.post(lambda s: s.on_closed())
        self._timers.cancel_all()
        for task in list(self._requests):
            task.cancel()
        self._writer.cancel()
        # wait() does not raise the writer's cancellation, and a cancellation of
        # this close itself still propagates.
        await asyncio.wait([self._writer])
        if dropped := self._outbox.qsize():
            self.log.warning("%d messages for a closed socket dropped", dropped)


class Relay:
    """Every call on this process, keyed by `callSid` (section 8)."""

    def __init__(
        self, menu: Menu, timing: Timing, model: Model, *, debug_speech: bool = False
    ) -> None:
        self._menu = menu
        self._timing = timing
        self._model = model
        self._debug_speech = debug_speech  # off unless the configuration turns it on
        self._calls: dict[str, _Call] = {}

    def has_call(self, call_sid: str) -> bool:
        return call_sid in self._calls

    async def serve(self, socket: Socket) -> None:
        """Run one accepted socket until it closes."""
        reader = SocketReader()
        frame = await socket.receive()
        if frame is None:
            return  # closed before any message: no call state was made
        first = _read(reader, frame)
        if isinstance(first, Refused):
            log.warning("socket closed: first message refused: %s", first.malformed.log_line())
            await socket.close(CLOSE_REFUSED)
            return
        if not isinstance(first, Setup):
            raise AssertionError("SocketReader returns a setup or a refusal first")
        call_sid = first.call_sid
        # Check and add with no await between them (section 8).
        if call_sid in self._calls:
            CallLog(log, call_sid).warning("socket closed: its callSid already has call state")
            await socket.close(CLOSE_REFUSED)
            return
        call = _Call(socket, call_sid, self._menu, self._timing, self._model, self._debug_speech)
        self._calls[call_sid] = call
        try:
            call.start()
            while (frame := await socket.receive()) is not None:
                _deliver(call, _read(reader, frame))
        finally:
            try:
                await call.close()
            finally:
                # Removed only after the close, so a socket arriving meanwhile
                # with this callSid is still refused (6.2c).
                del self._calls[call_sid]


def _read(reader: SocketReader, frame: str | bytes) -> Inbound | Refused:
    return reader.read_binary() if isinstance(frame, bytes) else reader.read(frame)


def _deliver(call: _Call, message: Inbound | Refused) -> None:
    match message:
        case (
            Prompt()
            | Interrupt()
            | Dtmf()
            | ClientSpeakingOn()
            | AgentSpeakingOff()
            | TokensPlayed()
        ):
            call.post(session_event(message))
        case Malformed():
            call.log.warning("%s", message.log_line())
        case TwilioError(description=description):
            if description is None:
                call.log.warning("Conversation Relay error")
            else:
                call.log.warning("Conversation Relay error: %s", description)
        case KnownUnused():
            pass
        case Setup() | Refused():
            raise AssertionError("SocketReader makes a later setup malformed")
        case _:
            assert_never(message)
