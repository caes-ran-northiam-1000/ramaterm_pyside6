"""Hot-exit backups for dirty editor buffers.

Snapshots are written while editing, so a crash or forced quit can offer the text back on the
next launch. Backups never replace the original file and are removed only after an explicit
recovery decision or a clean window close.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

SCHEMA_VERSION = 1
MAX_AGE_SECONDS = 30 * 24 * 60 * 60


@dataclass(frozen=True)
class RecoveryDraft:
    document_id: str
    path: str | None
    text: str
    encoding: str = "UTF-8"
    crlf: bool = False


@dataclass(frozen=True)
class RecoveryEntry:
    window_id: str
    project: str
    document_id: str
    path: str | None
    text: str
    encoding: str
    crlf: bool
    timestamp: float


class RecoveryStore:
    """Manifest plus one text file per dirty buffer."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.manifest_path = directory / "manifest.json"

    @classmethod
    def default_directory(cls) -> Path:
        from rot.core.settings import SettingsService

        return Path(SettingsService.default_path()).parent / "recovery"

    def replace_window(
        self, window_id: str, project: str, drafts: Iterable[RecoveryDraft]
    ) -> None:
        """Atomically replace the snapshots owned by one window."""
        drafts = tuple(drafts)
        existing = self._read_manifest()
        stale = [entry for entry in existing if entry.get("window_id") == window_id]
        kept = [entry for entry in existing if entry.get("window_id") != window_id]

        fresh = []
        written: set[str] = set()
        self.directory.mkdir(parents=True, exist_ok=True)
        for draft in drafts:
            file_name = f"{_snapshot_id(window_id, draft.document_id)}.txt"
            _atomic_write(self.directory / file_name, draft.text.encode("utf-8"))
            written.add(file_name)
            fresh.append(
                {
                    "window_id": window_id,
                    "project": project,
                    "document_id": draft.document_id,
                    "path": draft.path,
                    "encoding": draft.encoding,
                    "crlf": draft.crlf,
                    "timestamp": time.time(),
                    "file": file_name,
                }
            )
        for entry in stale:
            file_name = entry.get("file")
            if isinstance(file_name, str) and file_name not in written:
                _unlink(self.directory / file_name)
        self._write_manifest(kept + fresh)
        if not kept and not fresh:
            _unlink(self.manifest_path)

    def entries(self) -> tuple[RecoveryEntry, ...]:
        raw = self._read_manifest()
        entries = []
        for entry in raw:
            window_id = entry.get("window_id")
            project = entry.get("project")
            document_id = entry.get("document_id")
            file_name = entry.get("file")
            required = (window_id, document_id, file_name)
            if not all(isinstance(value, str) and value for value in required):
                continue
            try:
                text = (self.directory / file_name).read_text(encoding="utf-8")
            except OSError:
                continue
            path = entry.get("path")
            encoding = entry.get("encoding")
            entries.append(
                RecoveryEntry(
                    window_id=window_id,
                    project=project if isinstance(project, str) else "",
                    document_id=document_id,
                    path=path if isinstance(path, str) else None,
                    text=text,
                    encoding=encoding if isinstance(encoding, str) else "UTF-8",
                    crlf=bool(entry.get("crlf", False)),
                    timestamp=float(entry.get("timestamp", 0.0)),
                )
            )
        return tuple(entries)

    def clear_window(self, window_id: str) -> None:
        entries = self._read_manifest()
        removed = [entry for entry in entries if entry.get("window_id") == window_id]
        kept = [entry for entry in entries if entry.get("window_id") != window_id]
        for entry in removed:
            file_name = entry.get("file")
            if isinstance(file_name, str):
                _unlink(self.directory / file_name)
        self._write_manifest(kept)
        if not kept:
            _unlink(self.manifest_path)

    def prune(self, max_age: float = MAX_AGE_SECONDS) -> None:
        entries = self._read_manifest()
        cutoff = time.time() - max_age
        kept = []
        for entry in entries:
            timestamp = entry.get("timestamp", 0)
            if isinstance(timestamp, (int, float)) and timestamp >= cutoff:
                kept.append(entry)
                continue
            file_name = entry.get("file")
            if isinstance(file_name, str):
                _unlink(self.directory / file_name)
        self._write_manifest(kept)
        if not kept:
            _unlink(self.manifest_path)

    def clear(self) -> None:
        try:
            for child in self.directory.iterdir():
                if child.is_file() and (
                    child.name == self.manifest_path.name or child.suffix == ".txt"
                ):
                    _unlink(child)
        except OSError:
            pass
        _unlink(self.manifest_path)

    def _read_manifest(self) -> list[dict]:
        try:
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
            return []
        entries = raw.get("entries")
        if not isinstance(entries, list):
            return []
        return [entry for entry in entries if isinstance(entry, dict)]

    def _write_manifest(self, entries: list[dict]) -> None:
        if not entries:
            _unlink(self.manifest_path)
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"schema_version": SCHEMA_VERSION, "entries": entries}, indent=2
        ).encode("utf-8")
        _atomic_write(self.manifest_path, payload)


def _snapshot_id(window_id: str, document_id: str) -> str:
    return hashlib.sha1(f"{window_id}\0{document_id}".encode()).hexdigest()[:24]


def _atomic_write(path: Path, payload: bytes) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".rot-recovery-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        _unlink(Path(temporary))
        raise


def _unlink(path: Path) -> None:
    with suppress(FileNotFoundError):
        path.unlink()
