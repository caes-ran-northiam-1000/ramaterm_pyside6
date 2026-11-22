"""Project-root path validation for user-initiated file operations."""
from __future__ import annotations

import os
import re
from pathlib import Path

_INVALID = re.compile(r"[\x00-\x1f]")


class PathPolicyError(ValueError):
    """A requested path violates the workspace's path policy."""


def validate_name(name: str) -> str:
    value = name.strip()
    if not value or value in {".", ".."}:
        raise PathPolicyError("Enter a valid file or folder name.")
    if Path(value).is_absolute() or "/" in value or "\\" in value:
        raise PathPolicyError("A name must not contain a path separator or be absolute.")
    if _INVALID.search(value):
        raise PathPolicyError("A name cannot contain control characters.")
    if os.name == "nt" and any(c in value for c in '<>:"|?*'):
        raise PathPolicyError("The name contains characters not supported by this platform.")
    return value


def ensure_within(root: Path, candidate: Path, *, allow_root: bool = False) -> Path:
    """Resolve symlinks and reject paths that escape the workspace root."""
    resolved_root = root.expanduser().resolve(strict=True)
    resolved = candidate.expanduser().resolve(strict=False)
    try:
        relative = resolved.relative_to(resolved_root)
    except ValueError as exc:
        raise PathPolicyError("This operation must stay inside the project folder.") from exc
    if not allow_root and not relative.parts:
        raise PathPolicyError("The project folder itself cannot be changed here.")
    return resolved


def child_path(root: Path, parent: Path, name: str) -> Path:
    safe_name = validate_name(name)
    ensure_within(root, parent, allow_root=True)
    candidate = parent / safe_name
    ensure_within(root, candidate)
    return candidate
