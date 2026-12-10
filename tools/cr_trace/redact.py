"""Turn a raw trace into one that can be committed to a public repository.

Two layers. First, structure: a value is copied only when its key is on an
allow-list; every other string is replaced by a placeholder that keeps its
length, so an unknown message shape stays visible without its contents. Second,
a check on the result: every sensitive value seen in the raw trace (host, run
token, phone numbers, ids, signatures, addresses) is searched for in the output,
and finding any of them is an error instead of a file.

Usage: uv run python -m cr_trace.redact RAW.jsonl REDACTED.jsonl
"""

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

# Keys inside Conversation Relay messages whose values are safe to publish.
# `voicePrompt` and `token` are what was said on the call; the README tells the
# caller to say nothing private. Extend this list only in a reviewed change.
MESSAGE_KEYS_KEPT = frozenset(
    {
        "type",
        "last",
        "lang",
        "voicePrompt",
        "token",
        "interruptible",
        "preemptible",
        "utteranceUntilInterrupt",
        "durationUntilInterruptMs",
        "digit",
        "description",
        "handoffData",
        "name",
        "value",
        "turnState",
        "state",
        "direction",
        "callStatus",
        "callType",
    }
)
# Settings Twilio reports back in an `info` message named `configUpdated`,
# under `value.session`. A value is kept only at that position, only for these
# names, and only when it is one of the values listed for its name. Anything
# else, free text such as `hints` or a voice name included, stays hidden. The
# contract pins these settings, so the trace has to show them.
_ON_OFF = frozenset({"true", "false"})
_INPUT_KINDS = frozenset({"none", "dtmf", "speech", "any", "true", "false"})
_PLAIN_NUMBER = re.compile(r"[0-9]{1,6}(\.[0-9]{1,6})?")
CONFIG_SESSION_VALUES_KEPT: dict[str, frozenset[str]] = {
    "interruptible": _INPUT_KINDS,
    "preemptible": _ON_OFF,
    "reportInputDuringAgentSpeech": _INPUT_KINDS,
    "ignoreBackchannel": _ON_OFF,
    "interruptSensitivity": frozenset({"low", "medium", "high"}),
    "echoPromptFiltering": _ON_OFF,
    "partialPrompts": _ON_OFF,
    "dtmfDetection": _ON_OFF,
    "speechTimeout": frozenset({"auto"}),
    "eotThreshold": frozenset(),
    "turnMinSilence": frozenset(),
}
CONFIG_SESSION_NUMBERS_KEPT = frozenset({"speechTimeout", "eotThreshold", "turnMinSilence"})
FORM_KEYS_KEPT = frozenset(
    {
        "CallStatus",
        "Direction",
        "ApiVersion",
        "SessionStatus",
        "SessionDuration",
        "HandoffData",
        "ErrorCode",
        "ErrorMessage",
    }
)
HEADER_VALUES_KEPT = frozenset({"content-type", "upgrade", "connection", "sec-websocket-version"})

# Where sensitive values are found in a raw trace, for the leak check.
_SENSITIVE_MESSAGE_KEYS = frozenset(
    {"from", "to", "callSid", "sessionId", "accountSid", "forwardedFrom", "callerName"}
)
_SENSITIVE_HEADERS = frozenset(
    {"x-twilio-signature", "host", "x-forwarded-for", "x-forwarded-host", "x-real-ip", "origin"}
)
ROUTES_KEPT = frozenset({"voice", "connect-action"})
_MIN_LITERAL = 6  # shorter values would match by accident and say nothing


class RedactionLeak(RuntimeError):
    """A sensitive value from the raw trace survived into the redacted output."""


def redact_lines(raw_lines: list[str]) -> list[str]:
    records = [json.loads(line) for line in raw_lines if line.strip()]
    redacted = [_redact_record(r) for r in records]
    # Search the decoded strings, not the serialized JSON: serializing escapes
    # quotes, backslashes and control characters, which would hide a match.
    published = list(_strings(redacted))
    literals = _sensitive_literals(records)
    leaked = {lit for lit in literals if any(lit in text for text in published)}
    if leaked:
        # Report how many, never the values themselves.
        raise RedactionLeak(f"{len(leaked)} sensitive value(s) would have been published")
    return [json.dumps(r, ensure_ascii=False) for r in redacted]


def _strings(value: Any) -> Iterator[str]:
    """Every string that would be published: values and keys, at any depth."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _redact_record(record: dict[str, Any]) -> dict[str, Any]:
    kind = record.get("kind")
    out: dict[str, Any] = {"seq": record.get("seq"), "t_ms": record.get("t_ms"), "kind": kind}
    if kind == "run_start":
        out["twiml_attributes"] = record.get("twiml_attributes")
    elif kind == "http_request":
        out["route"] = _route(record)
        # Only a valid signature proves Twilio sent the request. Anyone can send
        # the others while the tunnel is open, so nothing they chose is
        # published: not a field name, not a header name, only how many.
        signed = _sender_proved(record)
        out["signature_valid"] = signed
        if signed:
            out["headers"] = _headers(record.get("headers", []))
            out["form"] = {
                key: (value if key in FORM_KEYS_KEPT else _placeholder(value))
                for key, value in record.get("form", {}).items()
            }
        else:
            out["header_count"] = len(record.get("headers", []))
            out["form_field_count"] = len(record.get("form", {}))
    elif kind == "http_oversize":
        out["route"] = _route(record)
    elif kind == "unverified_dropped":
        count = record.get("count")
        out["count"] = count if type(count) is int else None
    elif kind == "ws_handshake":
        out["headers"] = _headers(record.get("headers", []))
        out["query_present"] = bool(record.get("query"))
        out["signature_forms"] = record.get("signature_forms")
    elif kind in ("ws_in", "ws_out"):
        try:
            out["message"] = _ws_message(json.loads(record.get("text", "")))
        except json.JSONDecodeError:
            out["message"] = _placeholder(record.get("text", ""))
    elif kind == "ws_close":
        out["code"] = record.get("code")
    return out


def _sender_proved(record: dict[str, Any]) -> bool:
    """False for the records a stranger could have caused: HTTP requests without
    a valid Twilio signature. Everything else was written by this tool or
    arrived on the WebSocket, which only the holder of the run token reaches."""
    if record.get("kind") == "http_request":
        return record.get("signature_valid") is True
    return record.get("kind") != "http_oversize"


def _route(record: dict[str, Any]) -> str:
    """The route by name, without the tunnel's path prefix. A closed set: the
    path of a request is chosen by its sender."""
    last = str(record.get("route", "")).rsplit("/", 1)[-1]
    return "/" + last if last in ROUTES_KEPT else "<other>"


def _headers(pairs: list[list[str]]) -> list[list[str]]:
    return [
        [name, value if name.lower() in HEADER_VALUES_KEPT else _placeholder(value)]
        for name, value in pairs
    ]


def _ws_message(message: Any) -> Any:
    """One whole WebSocket message. Only here, at the top level, is the message
    type known, so this is the only place a rule for one type can apply."""
    out = _message(message)
    if (
        isinstance(message, dict)
        and message.get("type") == "info"
        and message.get("name") == "configUpdated"
        and isinstance(message.get("value"), dict)
        and isinstance(message["value"].get("session"), dict)
    ):
        out["value"]["session"] = {
            key: _session_setting(key, value) for key, value in message["value"]["session"].items()
        }
    return out


def _session_setting(key: str, value: Any) -> Any:
    if not isinstance(value, str):
        return _message(value, None)
    if value in CONFIG_SESSION_VALUES_KEPT.get(key, ()):
        return value
    if key in CONFIG_SESSION_NUMBERS_KEPT and _PLAIN_NUMBER.fullmatch(value):
        return value
    return _placeholder(value)


def _message(value: Any, key: str | None = None) -> Any:
    if isinstance(value, dict):
        return {k: _message(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_message(v, key) for v in value]
    if isinstance(value, str):
        return value if key in MESSAGE_KEYS_KEPT else _placeholder(value)
    return value  # numbers, booleans and null carry timing and flags, not identity


def _placeholder(value: Any) -> str:
    return f"<redacted:{len(value)}>" if isinstance(value, str) else "<redacted>"


def _sensitive_literals(records: list[dict[str, Any]]) -> set[str]:
    found: set[str] = set()

    def add(value: Any) -> None:
        if isinstance(value, str) and len(value) >= _MIN_LITERAL:
            found.add(value)
            if value.startswith("+"):
                found.add(value[1:])  # a phone number without its plus sign

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                if k in _SENSITIVE_MESSAGE_KEYS:
                    add(v)
                if k == "customParameters" and isinstance(v, dict):
                    for item in v.values():
                        add(item)
                walk(v)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for record in records:
        kind = record.get("kind")
        if kind == "run_start":
            add(record.get("run_token"))
            add(urlsplit(str(record.get("public_url", ""))).hostname)
        if not _sender_proved(record):
            # Nothing from this record is published beyond counts, so nothing in
            # it can leak. Collecting its values would let any stranger stop the
            # redaction by sending a word the real session also contains.
            continue
        for name, value in record.get("headers", []) if kind != "run_start" else []:
            if name.lower() in _SENSITIVE_HEADERS:
                for part in str(value).split(","):
                    add(part.strip())
        for key, value in record.get("form", {}).items():
            if key not in FORM_KEYS_KEPT:
                add(value)
        if kind in ("ws_in", "ws_out"):
            try:
                walk(json.loads(record.get("text", "")))
            except json.JSONDecodeError:
                add(record.get("text"))
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    raw, redacted = Path(argv[1]), Path(argv[2])
    try:
        lines = redact_lines(raw.read_text(encoding="utf-8").splitlines())
    except RedactionLeak as exc:
        print(f"cr_trace.redact: refusing to write: {exc}", file=sys.stderr)
        return 1
    redacted.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
