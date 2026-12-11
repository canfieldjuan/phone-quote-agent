"""The log for one call: contract section 11, "Logs carry `callSid`".

Every line written through a `CallLog` starts with `callSid <sid>: ` and its
record has the attribute `call_sid`. Code that logs about a call writes through
the call's `CallLog`, so no line about a call can leave the callSid out.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any


class CallLog(logging.LoggerAdapter[logging.Logger]):
    """Writes to `logger` on behalf of one call.

    The callSid comes from the caller's `setup` message. It is passed as the
    first log argument, never placed in the format string, so a `%` in it
    cannot change how the line is formatted. `msg` is always a format string:
    it is formatted with the callSid as an argument even when the call passes
    no arguments of its own.
    """

    def __init__(self, logger: logging.Logger, call_sid: str) -> None:
        super().__init__(logger, {"call_sid": call_sid})
        self._call_sid = call_sid

    def log(
        self,
        level: int,
        msg: object,
        *args: object,
        exc_info: Any = None,
        stack_info: bool = False,
        stacklevel: int = 1,
        extra: Mapping[str, object] | None = None,
        **kwargs: Any,
    ) -> None:
        super().log(
            level,
            f"callSid %s: {msg}",
            self._call_sid,
            *args,
            exc_info=exc_info,
            stack_info=stack_info,
            # This method is one more frame between the caller and the logger;
            # the record names the line that logged, not this one.
            stacklevel=stacklevel + 1,
            extra=extra,
            **kwargs,
        )
