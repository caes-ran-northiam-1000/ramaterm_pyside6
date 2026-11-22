"""Persisted window and terminal session layout.

Only state is serialized: no widgets, file handles, or process handles. Restoring a
terminal creates a fresh shell; it never resurrects a process.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

SCHEMA_VERSION = 1
MIN_DRAWER_WIDTH = 54
MAX_DRAWER_WIDTH = 560
DEFAULT_DRAWER_WIDTH = 360
DEFAULT_EDITOR_SIZES = (560, 260)


class SessionValidationError(ValueError):
    pass


@dataclass(frozen=True)
class TabState:
    path: str
    line: int = 1
    column: int = 1
    scroll: int = 0
    selection_start: int = 0
    selection_end: int = 0


@dataclass(frozen=True)
class TerminalState:
    name: str
    cwd: str
    scrollback: str = ""


@dataclass(frozen=True)
class WindowState:
    root: str
    window_id: str = field(default_factory=lambda: uuid4().hex)
    geometry: tuple[int, int, int, int] | None = None
    drawer_width: int = DEFAULT_DRAWER_WIDTH
    drawer_expanded: bool = True
    terminal_visible: bool = False
    editor_sizes: tuple[int, int] = DEFAULT_EDITOR_SIZES
    tabs: tuple[TabState, ...] = ()
    active_tab: str = ""
    terminals: tuple[TerminalState, ...] = ()
    active_terminal: int = 0

    @classmethod
    def from_json(cls, raw: object) -> WindowState:
        if not isinstance(raw, dict):
            raise SessionValidationError("Window state must be an object")
        root = raw.get("root")
        window_id = raw.get("window_id")
        if not isinstance(root, str) or not root:
            raise SessionValidationError("Window root must be a non-empty string")
        if not isinstance(window_id, str) or not window_id:
            raise SessionValidationError("Window id must be a non-empty string")
        geometry = raw.get("geometry")
        if geometry is not None:
            if (
                not isinstance(geometry, list)
                or len(geometry) != 4
                or not all(_is_int(value) for value in geometry)
            ):
                raise SessionValidationError("Window geometry must be four integers")
            geometry = tuple(geometry)
        sizes = raw.get("editor_sizes", list(DEFAULT_EDITOR_SIZES))
        if (
            not isinstance(sizes, list)
            or len(sizes) != 2
            or not all(_is_int(value) and value > 0 for value in sizes)
        ):
            sizes = list(DEFAULT_EDITOR_SIZES)
        drawer_width = raw.get("drawer_width", DEFAULT_DRAWER_WIDTH)
        if not _is_int(drawer_width):
            drawer_width = DEFAULT_DRAWER_WIDTH
        tabs = tuple(_tab_from_json(item) for item in _list(raw.get("tabs")))
        terminals = tuple(_terminal_from_json(item) for item in _list(raw.get("terminals")))
        active_terminal = raw.get("active_terminal", 0)
        if not _is_int(active_terminal):
            active_terminal = 0
        active_tab = raw.get("active_tab", "")
        if not isinstance(active_tab, str):
            active_tab = ""
        return cls(
            root=root,
            window_id=window_id,
            geometry=geometry,
            drawer_width=max(MIN_DRAWER_WIDTH, min(MAX_DRAWER_WIDTH, drawer_width)),
            drawer_expanded=bool(raw.get("drawer_expanded", True)),
            terminal_visible=bool(raw.get("terminal_visible", False)),
            editor_sizes=(sizes[0], sizes[1]),
            tabs=tabs,
            active_tab=active_tab,
            terminals=terminals,
            active_terminal=max(0, min(active_terminal, max(0, len(terminals) - 1))),
        )

    def to_json(self) -> dict:
        return {
            "root": self.root,
            "window_id": self.window_id,
            "geometry": list(self.geometry) if self.geometry else None,
            "drawer_width": self.drawer_width,
            "drawer_expanded": self.drawer_expanded,
            "terminal_visible": self.terminal_visible,
            "editor_sizes": list(self.editor_sizes),
            "tabs": [
                {
                    "path": tab.path,
                    "line": tab.line,
                    "column": tab.column,
                    "scroll": tab.scroll,
                    "selection_start": tab.selection_start,
                    "selection_end": tab.selection_end,
                }
                for tab in self.tabs
            ],
            "active_tab": self.active_tab,
            "terminals": [
                {
                    "name": terminal.name,
                    "cwd": terminal.cwd,
                    "scrollback": terminal.scrollback,
                }
                for terminal in self.terminals
            ],
            "active_terminal": self.active_terminal,
        }


@dataclass(frozen=True)
class SessionLoad:
    windows: tuple[WindowState, ...] = ()
    warning: str | None = None


class SessionStore:
    """One atomic JSON file holding every restorable window."""

    def __init__(self, path: Path):
        self.path = path

    @classmethod
    def default_path(cls) -> Path:
        from rot.core.settings import SettingsService

        return Path(SettingsService.default_path()).with_name("sessions.json")

    def load(self) -> SessionLoad:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise SessionValidationError("Session root must be an object")
            version = raw.get("schema_version")
            if not _is_int(version) or version != SCHEMA_VERSION:
                raise SessionValidationError("Unsupported session schema version")
            windows = tuple(WindowState.from_json(item) for item in _list(raw.get("windows")))
            return SessionLoad(windows)
        except FileNotFoundError:
            return SessionLoad()
        except (OSError, json.JSONDecodeError, SessionValidationError) as error:
            backup = self._backup_invalid_file()
            suffix = f" Invalid session state was backed up to {backup}." if backup else ""
            return SessionLoad((), f"Could not restore the previous workspace: {error}.{suffix}")

    def save(self, windows: tuple[WindowState, ...]) -> None:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "windows": [window.to_json() for window in windows],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(
            prefix=".sessions-", suffix=".tmp", dir=self.path.parent
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except BaseException:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise

    def forget(self, window_id: str) -> None:
        loaded = self.load()
        remaining = tuple(
            window for window in loaded.windows if window.window_id != window_id
        )
        if len(remaining) != len(loaded.windows):
            self.save(remaining)

    def _backup_invalid_file(self) -> Path | None:
        if not self.path.exists():
            return None
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        backup = self.path.with_name(
            f"{self.path.name}.invalid-{timestamp}-{uuid4().hex}"
        )
        try:
            os.replace(self.path, backup)
        except OSError:
            return None
        return backup


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _list(value: object) -> list:
    return value if isinstance(value, list) else []


def _tab_from_json(raw: object) -> TabState:
    if not isinstance(raw, dict):
        raise SessionValidationError("Tab state must be an object")
    path = raw.get("path")
    if not isinstance(path, str) or not path:
        raise SessionValidationError("Tab path must be a non-empty string")
    line = raw.get("line", 1)
    column = raw.get("column", 1)
    scroll = raw.get("scroll", 0)
    selection_start = raw.get("selection_start", 0)
    selection_end = raw.get("selection_end", 0)
    selection_start = max(0, selection_start if _is_int(selection_start) else 0)
    selection_end = max(0, selection_end if _is_int(selection_end) else 0)
    if selection_end < selection_start:
        selection_start = selection_end = 0
    return TabState(
        path=path,
        line=max(1, line if _is_int(line) else 1),
        column=max(1, column if _is_int(column) else 1),
        scroll=max(0, scroll if _is_int(scroll) else 0),
        selection_start=selection_start,
        selection_end=selection_end,
    )


def _terminal_from_json(raw: object) -> TerminalState:
    if not isinstance(raw, dict):
        raise SessionValidationError("Terminal state must be an object")
    name = raw.get("name", "Terminal")
    cwd = raw.get("cwd")
    if not isinstance(name, str) or not name.strip():
        name = "Terminal"
    if not isinstance(cwd, str) or not cwd:
        raise SessionValidationError("Terminal cwd must be a non-empty string")
    scrollback = raw.get("scrollback", "")
    if not isinstance(scrollback, str):
        scrollback = ""
    return TerminalState(
        name=name.strip()[:80], cwd=cwd, scrollback=scrollback[:1_000_000]
    )
