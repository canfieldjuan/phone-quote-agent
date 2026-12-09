"""Append-only JSON Lines recorder for one run. Every record is flushed at once,
so a crash or a dropped call still leaves everything seen so far on disk."""

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class Recorder:
    def __init__(self, trace_dir: Path) -> None:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        self.path = trace_dir / f"raw-trace-{stamp}-{os.getpid()}.jsonl"
        # 0600 and exclusive: the file holds phone numbers and signatures.
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self._file = os.fdopen(fd, "w", encoding="utf-8")
        self._seq = 0
        self._start_ns = time.monotonic_ns()

    def record(self, kind: str, **fields: Any) -> None:
        entry = {
            "seq": self._seq,
            "t_ms": round((time.monotonic_ns() - self._start_ns) / 1e6, 3),
            "wall": datetime.now(UTC).isoformat(),
            "kind": kind,
            **fields,
        }
        self._seq += 1
        self._file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._file.flush()

    def close(self) -> None:
        self._file.close()
