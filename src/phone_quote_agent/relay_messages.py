"""Conversation Relay messages on the socket: contract section 6.2c.

Pure code, no socket: a frame of text in, a typed message out; a session effect
in, a frame of text out. The socket itself, the call registry and the close are
in the edge that uses this.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never, cast

from phone_quote_agent.session import CallSession, Effect, EndCall, Say

# The types of 6.2c. A malformed message is logged with its type only when the
# type is one of these, never with an unknown type's value (11).
KNOWN_TYPES = frozenset({"setup", "prompt", "interrupt", "dtmf", "info", "error"})


class MalformedReason(StrEnum):
    NOT_JSON_OBJECT = "not a JSON object"
    MISSING_TYPE = "missing type"
    UNKNOWN_TYPE = "unknown type"
    UNKNOWN_INFO_NAME = "unknown info name"
    MISSING_FIELD = "required field missing"
    WRONG_FIELD_TYPE = "required field of another type"
    NOT_ON_OFF = "on/off value that is neither"
    NO_CALL_SID = "setup without a callSid"
    SETUP_NOT_FIRST = "setup after the first message"
    FIRST_NOT_SETUP = "first message is not a setup"


@dataclass(frozen=True, slots=True)
class Malformed:
    """Ignored and logged by reason; the call's state is unchanged (section 7)."""

    reason: MalformedReason
    known_type: str | None  # set only when the type is in KNOWN_TYPES

    def log_line(self) -> str:
        if self.known_type is None:
            return f"malformed message: {self.reason}"
        return f"malformed {self.known_type} message: {self.reason}"


@dataclass(frozen=True, slots=True)
class Setup:
    call_sid: str


@dataclass(frozen=True, slots=True)
class Prompt:
    text: str
    last: bool


@dataclass(frozen=True, slots=True)
class Interrupt:
    pass


@dataclass(frozen=True, slots=True)
class Dtmf:
    digit: str


@dataclass(frozen=True, slots=True)
class ClientSpeakingOn:
    pass


@dataclass(frozen=True, slots=True)
class AgentSpeakingOff:
    pass


@dataclass(frozen=True, slots=True)
class TokensPlayed:
    value: str


@dataclass(frozen=True, slots=True)
class KnownUnused:
    """`clientSpeaking` `off`, `agentSpeaking` `on` or `configUpdated`."""


@dataclass(frozen=True, slots=True)
class TwilioError:
    description: str | None  # logged when Twilio sent it as a string (7)


@dataclass(frozen=True, slots=True)
class Refused:
    """The first message on a socket was not a valid `setup`: the socket is
    closed and no call state is made."""

    malformed: Malformed


Message = Prompt | Interrupt | Dtmf | ClientSpeakingOn | AgentSpeakingOff | TokensPlayed
Inbound = Setup | Message | KnownUnused | TwilioError | Malformed

_INFO_NAMES = frozenset({"clientSpeaking", "agentSpeaking", "tokensPlayed", "configUpdated"})


class _Bad(Exception):
    def __init__(self, reason: MalformedReason) -> None:
        self.reason = reason


def _field[T](message: dict[str, object], name: str, kind: type[T]) -> T:
    """A required field of exactly this JSON type: `"true"` is not a `bool`,
    and `null` is not a `str`."""
    if name not in message:
        raise _Bad(MalformedReason.MISSING_FIELD)
    value = message[name]
    if type(value) is not kind:
        raise _Bad(MalformedReason.WRONG_FIELD_TYPE)
    return cast(T, value)  # its exact type was checked above


def _on_off(message: dict[str, object]) -> bool:
    value = _field(message, "value", str)
    if value not in ("on", "off"):
        raise _Bad(MalformedReason.NOT_ON_OFF)
    return value == "on"


def parse(text: str) -> Inbound:
    """One frame, read on its own. The rule that `setup` comes first, and only
    first, belongs to `SocketReader`."""
    try:
        message = json.loads(text)
    except (ValueError, RecursionError):  # RecursionError: nesting too deep to parse
        return Malformed(MalformedReason.NOT_JSON_OBJECT, None)
    if type(message) is not dict:
        return Malformed(MalformedReason.NOT_JSON_OBJECT, None)
    if "type" not in message:
        return Malformed(MalformedReason.MISSING_TYPE, None)
    kind = message["type"]
    # The type test comes first: a list or object `type` cannot be looked up in a set.
    if type(kind) is not str or kind not in KNOWN_TYPES:
        return Malformed(MalformedReason.UNKNOWN_TYPE, None)
    try:
        return _parse_known(kind, message)
    except _Bad as bad:
        return Malformed(bad.reason, kind)


def _parse_known(kind: str, message: dict[str, object]) -> Inbound:
    match kind:
        case "setup":
            call_sid = message.get("callSid")
            if type(call_sid) is not str or not call_sid:
                raise _Bad(MalformedReason.NO_CALL_SID)
            return Setup(call_sid)
        case "prompt":
            return Prompt(_field(message, "voicePrompt", str), _field(message, "last", bool))
        case "interrupt":
            return Interrupt()
        case "dtmf":
            return Dtmf(_field(message, "digit", str))
        case "error":
            description = message.get("description")
            return TwilioError(description if type(description) is str else None)
        case _:  # "info"
            return _parse_info(message)


def _parse_info(message: dict[str, object]) -> Inbound:
    name = _field(message, "name", str)
    if name not in _INFO_NAMES:
        raise _Bad(MalformedReason.UNKNOWN_INFO_NAME)
    if name == "clientSpeaking":
        return ClientSpeakingOn() if _on_off(message) else KnownUnused()
    if name == "agentSpeaking":
        return KnownUnused() if _on_off(message) else AgentSpeakingOff()
    if name == "tokensPlayed":
        return TokensPlayed(_field(message, "value", str))
    return KnownUnused()  # configUpdated


class SocketReader:
    """Reads one socket's frames in order. The first must be a valid `setup`;
    any later `setup` is malformed."""

    def __init__(self) -> None:
        self._started = False

    def read(self, text: str) -> Inbound | Refused:
        parsed = parse(text)
        if not self._started:
            if isinstance(parsed, Setup):
                self._started = True
                return parsed
            if isinstance(parsed, Malformed):
                return Refused(parsed)
            return Refused(Malformed(MalformedReason.FIRST_NOT_SETUP, _type_of(parsed)))
        if isinstance(parsed, Setup) or (
            isinstance(parsed, Malformed) and parsed.known_type == "setup"
        ):
            return Malformed(MalformedReason.SETUP_NOT_FIRST, "setup")
        return parsed

    def read_binary(self) -> Malformed | Refused:
        """A binary frame: the socket carries JSON text messages (6.2c), so a
        binary frame is not a JSON object, first or later."""
        malformed = Malformed(MalformedReason.NOT_JSON_OBJECT, None)
        return malformed if self._started else Refused(malformed)


def _type_of(message: Inbound) -> str:
    match message:
        case Prompt():
            return "prompt"
        case Interrupt():
            return "interrupt"
        case Dtmf():
            return "dtmf"
        case TwilioError():
            return "error"
        case _:
            return "info"


def session_event(message: Message) -> Callable[[CallSession], list[Effect]]:
    """How a message reaches the call session (the table of 6.2c), as an event
    for the call's queue."""
    match message:
        case Prompt(text=text, last=last):
            return lambda session: session.on_prompt(text, last=last)
        case Interrupt():
            return lambda session: session.on_interrupt()
        case Dtmf():
            return lambda session: session.on_dtmf()
        case ClientSpeakingOn():
            return lambda session: session.on_client_speaking_on()
        case AgentSpeakingOff():
            return lambda session: session.on_agent_speaking_off()
        case TokensPlayed(value=value):
            return lambda session: session.on_tokens_played(value)
        case _:
            assert_never(message)


def outbound(effect: Say | EndCall) -> str:
    """The frame for a session effect that goes to Twilio: speech is one `text`
    message with the whole text and `last` true; a hand-off is one `end` whose
    `handoffData` is a JSON object, as a string, with the reason."""
    match effect:
        case Say(text=text):
            return json.dumps({"type": "text", "token": text, "last": True})
        case EndCall(handoff_reason=reason):
            return json.dumps({"type": "end", "handoffData": json.dumps({"reason": reason})})
        case _:
            assert_never(effect)
