"""Detect whether a path lives in a macOS cloud-sync location."""
from __future__ import annotations

from pathlib import Path

CLOUD_HOME_DIRS = (
    "Library/Mobile Documents",
    "Library/CloudStorage",
)


def cloud_roots(home: Path | None = None) -> tuple[Path, ...]:
    base = (home or Path.home()).expanduser()
    return tuple((base / relative).resolve(strict=False) for relative in CLOUD_HOME_DIRS)


def is_cloud_path(path: Path, roots: tuple[Path, ...] | None = None) -> bool:
    target = Path(path).expanduser().resolve(strict=False)
    for root in roots if roots is not None else cloud_roots():
        try:
            target.relative_to(root)
        except ValueError:
            continue
        return True
    return False


def cloud_kind(path: Path, roots: tuple[Path, ...] | None = None) -> str:
    return "cloud" if is_cloud_path(path, roots) else "local"
