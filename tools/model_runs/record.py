"""Turn the measured exchanges into files that can be committed.

Request bodies are written as sent: they are built from the menu and the
scripted call alone, and carry no key (the key travels only in a header, and no
header is kept). Responses are parsed, and every value the API assigned that
is tied to the account or the request is replaced: each string under an `id`,
`request_id` or `signature` key (thinking blocks carry signatures), and the
`data` of a `redacted_thinking` block. A placeholder names the key and a
number and copies no part of the value. A response that is neither a stream
nor JSON is kept as its length only.

Then a check on the result: the key, every replaced value and every response's
request-id header are searched for in all the text to be written. Finding any
of them is an error, and nothing is written.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from model_runs.guard import Exchange, events

SCRUBBED_KEYS = frozenset({"id", "request_id", "signature"})
# Keys replaced only inside a block of this type.
SCRUBBED_IN_BLOCK = {"redacted_thinking": frozenset({"data"})}


class LeakError(Exception):
    """A value that must not be written was found in the output. The message
    never contains the value."""


class Scrubber:
    def __init__(self) -> None:
        self.replaced: set[str] = set()
        self._placeholders: dict[str, str] = {}

    def response(self, body: bytes) -> Any:
        found = events(body)
        if found:
            return [self._walk(event) for event in found]
        try:
            return self._walk(json.loads(body))
        except ValueError:
            return {"unparsed_bytes": len(body)}

    def _walk(self, value: Any) -> Any:
        if isinstance(value, dict):
            kind = value.get("type")
            in_block = SCRUBBED_IN_BLOCK.get(kind, frozenset()) if isinstance(kind, str) else None
            scrubbed = SCRUBBED_KEYS | (in_block or frozenset())
            return {
                k: (
                    self._placeholder(k, v)
                    if k in scrubbed and isinstance(v, str) and v
                    else self._walk(v)
                )
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [self._walk(v) for v in value]
        return value

    def _placeholder(self, key: str, value: str) -> str:
        if value not in self._placeholders:
            self._placeholders[value] = f"scrubbed_{key}_{len(self._placeholders) + 1}"
            self.replaced.add(value)
        return self._placeholders[value]


def request_hash(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def build(rows: list[dict[str, Any]], exchanges: list[Exchange]) -> tuple[dict[str, str], set[str]]:
    """The files to write, by name, and the values that must not appear in them.
    `rows[i]` describes `exchanges[i]`."""
    if len(rows) != len(exchanges):
        raise ValueError("every row needs its exchange")
    scrubber = Scrubber()
    requests: dict[str, Any] = {}
    lines = []
    for row, exchange in zip(rows, exchanges, strict=True):
        digest = request_hash(exchange.request_body)
        requests.setdefault(digest, json.loads(exchange.request_body))
        lines.append(
            {
                **row,
                "status": exchange.status,
                "headers_seconds": round(exchange.headers_seconds, 3),
                "whole_seconds": round(exchange.whole_seconds, 3),
                "usage": exchange.usage,
                "dollars": round(exchange.dollars, 6),
                "request": digest,
                "response": scrubber.response(exchange.body),
            }
        )
    files = {
        "requests.jsonl": _jsonl({"request": k, "body": v} for k, v in requests.items()),
        "exchanges.jsonl": _jsonl(lines),
    }
    banned = scrubber.replaced | {e.request_id for e in exchanges}
    return files, {value for value in banned if value}


def check(files: dict[str, str], key: str, banned: set[str]) -> None:
    for name, text in files.items():
        if key and key in text:
            raise LeakError(f"the API key is in {name}")
        if any(value in text for value in banned):
            raise LeakError(f"an id the API assigned is in {name}")


def write(out_dir: Path, files: dict[str, str]) -> None:
    out_dir.mkdir(parents=True)
    for name, text in files.items():
        (out_dir / name).write_text(text, encoding="utf-8")


def _jsonl(items: Iterable[Any]) -> str:
    return "".join(json.dumps(item, sort_keys=True) + "\n" for item in items)
