"""Text from outside the server, rendered for a log line: contract section 11.

A caller's words, a model's reply text, the `callSid` and the description of a
Conversation Relay `error` message are chosen by someone else. Written to a log
as they are, a line break in one starts a second log line that the server never
wrote. `log_text` is the one place such text is rendered.
"""

from __future__ import annotations

import unicodedata

# Control characters, line and paragraph separators, and lone surrogates. A
# surrogate can arrive in a JSON message, and a strict output stream refuses
# to write one.
_ESCAPED_CATEGORIES = frozenset({"Cc", "Zl", "Zp", "Cs"})
_NAMED = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}


def log_text(text: str) -> str:
    """`text` on one log line. Each character that would break or redraw the
    line is written as a backslash escape, and a backslash is written as two,
    so an escape in the log can only have come from here. Text with none of
    those characters is returned unchanged."""
    return "".join(_rendered(character) for character in text)


def _rendered(character: str) -> str:
    if character == "\\":
        return "\\\\"
    if unicodedata.category(character) not in _ESCAPED_CATEGORIES:
        return character
    if character in _NAMED:
        return _NAMED[character]
    code = ord(character)
    return f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}"
