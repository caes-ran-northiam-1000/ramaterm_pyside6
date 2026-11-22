"""Resolve terminal link text into editor targets or external URLs."""

from __future__ import annotations

import re
from pathlib import Path

_WITH_LINE = re.compile(r"^(?P<path>.+?):(?P<line>\d{1,7})(?::(?P<column>\d{1,7}))?$")
_URL = re.compile(r"^https?://", re.IGNORECASE)


def is_web_url(text: str) -> bool:
    return bool(_URL.match(text))


def resolve_local_link(
    text: str, cwd: Path, root: Path
) -> tuple[Path, int, int] | None:
    """Return an existing file under ``root`` plus 1-based line and column."""
    text = text.strip().strip("'\"`()[]{}<>,;")
    if not text or is_web_url(text):
        return None
    path_text = text
    line = 1
    column = 1
    match = _WITH_LINE.match(text)
    if match is not None:
        path_text = match.group("path")
        line = int(match.group("line"))
        column = int(match.group("column") or 1)
    candidate = Path(path_text).expanduser()
    if not candidate.is_absolute():
        candidate = Path(cwd) / candidate
    try:
        resolved = candidate.resolve(strict=False)
        resolved.relative_to(Path(root).resolve(strict=False))
    except (OSError, ValueError):
        return None
    if not resolved.is_file():
        return None
    return resolved, max(1, line), max(1, column)
