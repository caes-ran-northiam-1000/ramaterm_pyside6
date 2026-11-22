"""Minimal OSC 133 shell-integration parsing shared by zsh and future shells."""

from __future__ import annotations

import re
from dataclasses import dataclass

_MARKER = re.compile(rb"\x1b\]133;([A-D])(?:;([^\x07\x1b]*))?(?:\x07|\x1b\\)")
_MAX_PENDING = 4096


@dataclass(frozen=True)
class ShellEvent:
    kind: str
    value: str = ""


class ShellEventParser:
    """Incremental parser for OSC 133 prompt/command markers."""

    def __init__(self) -> None:
        self._pending = b""

    def feed(self, data: bytes) -> tuple[ShellEvent, ...]:
        text = self._pending + data
        events: list[ShellEvent] = []
        end = 0
        for match in _MARKER.finditer(text):
            events.append(ShellEvent(match.group(1).decode("ascii"), _payload(match)))
            end = match.end()
        tail = text[end:]
        start = tail.rfind(b"\x1b]133;")
        self._pending = b""
        if start >= 0 and len(tail) - start <= _MAX_PENDING:
            candidate = tail[start:]
            if b"\x07" not in candidate and b"\x1b\\" not in candidate:
                self._pending = candidate
        return tuple(events)

    def reset(self) -> None:
        self._pending = b""


def _payload(match: re.Match[bytes]) -> str:
    raw = match.group(2) or b""
    return raw.decode("utf-8", "replace")


def exit_code(event: ShellEvent) -> int | None:
    if event.kind != "D":
        return None
    try:
        return int(event.value or "0")
    except ValueError:
        return None
