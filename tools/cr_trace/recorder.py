"""Append-only JSON Lines recorder for one run. Every record is flushed at once,
so a crash or a dropped call still leaves everything seen so far on disk."""

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Requests that did not prove they came from Twilio are recorded in full only
# while this many bytes remain for the run. The public address is reachable by
# anyone while the tunnel is open, and the trace must not be a way to fill a disk.
UNVERIFIED_BUDGET_BYTES = 1024 * 1024


class Recorder:
    def __init__(self, trace_dir: Path, unverified_budget: int = UNVERIFIED_BUDGET_BYTES) -> None:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        self.path = trace_dir / f"raw-trace-{stamp}-{os.getpid()}.jsonl"
        # 0600 and exclusive: the file holds phone numbers and signatures.
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self._file = os.fdopen(fd, "w", encoding="utf-8")
        self._seq = 0
        self._start_ns = time.monotonic_ns()
        self._unverified_left = unverified_budget
        self._unverified_dropped = 0

    def record(self, kind: str, **fields: Any) -> None:
        """Record something that is known to come from Twilio, or from this tool."""
        self._write(self._line(kind, fields))

    def record_unverified(self, kind: str, **fields: Any) -> None:
        """Record something a stranger could have sent. Written in full while the
        run's budget lasts; after that only counted, and the count is written
        once, when the run closes."""
        line = self._line(kind, fields)
        size = len(line.encode("utf-8"))
        if size > self._unverified_left:
            self._unverified_dropped += 1
            return
        self._unverified_left -= size
        self._write(line)

    def close(self) -> None:
        if self._unverified_dropped:
            self._write(self._line("unverified_dropped", {"count": self._unverified_dropped}))
        self._file.close()

    def _line(self, kind: str, fields: dict[str, Any]) -> str:
        entry = {
            "seq": self._seq,
            "t_ms": round((time.monotonic_ns() - self._start_ns) / 1e6, 3),
            "wall": datetime.now(UTC).isoformat(),
            "kind": kind,
            **fields,
        }
        return json.dumps(entry, ensure_ascii=False) + "\n"

    def _write(self, line: str) -> None:
        self._seq += 1
        self._file.write(line)
        self._file.flush()
