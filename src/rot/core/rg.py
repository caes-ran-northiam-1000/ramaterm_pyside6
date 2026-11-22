"""Project file indexing, fuzzy ranking, ripgrep search, and replace previews."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

from rot.core import file_ops

MAX_INDEX_FILES = 50_000
MAX_PREVIEW_FILES = 200
IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
}

_CAPTURE_REFERENCE = re.compile(r"\$\{(\d+)\}|\$(\d+)")


def executable() -> str:
    return shutil.which("rg") or "rg"


def is_available() -> bool:
    return shutil.which("rg") is not None


def fuzzy_score(query: str, text: str) -> int | None:
    """Subsequence match score; higher is better, ``None`` means no match."""
    if not query:
        return 0
    haystack = text.lower()
    needle = query.lower()
    score = 0
    position = 0
    previous = -2
    basename_start = haystack.rfind("/") + 1
    for character in needle:
        index = haystack.find(character, position)
        if index < 0:
            return None
        if index == previous + 1:
            score += 8
        elif previous >= 0:
            score -= 3
        if index == 0 or haystack[index - 1] in "/_-. ":
            score += 10
        if index >= basename_start:
            score += 4
        score += 1
        previous = index
        position = index + 1
    return score + max(0, 40 - len(text) // 4)


def rank_paths(
    query: str,
    paths: tuple[str, ...] | list[str],
    recent: tuple[str, ...] | list[str] = (),
    limit: int = 50,
) -> list[str]:
    recent_set = set(recent)
    scored = []
    for path in paths:
        score = fuzzy_score(query, path)
        if score is None:
            continue
        scored.append((score, path))
    scored.sort(key=lambda item: (-item[0], 0 if item[1] in recent_set else 1, item[1]))
    return [path for _score, path in scored[:limit]]


@dataclass(frozen=True)
class SearchOptions:
    case_sensitive: bool = False
    whole_word: bool = False
    regex: bool = False
    includes: tuple[str, ...] = ()
    excludes: tuple[str, ...] = ()


@dataclass(frozen=True)
class SearchMatch:
    path: Path
    line: int
    column: int
    text: str


@dataclass(frozen=True)
class SearchSummary:
    matches: int
    files: int
    cancelled: bool = False


def _common_flags(options: SearchOptions) -> list[str]:
    flags = ["--no-messages", "--no-config"]
    if not options.case_sensitive:
        flags.append("--ignore-case")
    if options.whole_word:
        flags.append("--word-regexp")
    if not options.regex:
        flags.append("--fixed-strings")
    for glob in options.includes:
        flags += ["-g", glob]
    for glob in options.excludes:
        flags += ["-g", f"!{glob}"]
    return flags


def build_search_args(query: str, root: Path, options: SearchOptions) -> list[str]:
    return ["--json", "--color", "never", *_common_flags(options), "--", query, str(root)]


def build_file_list_args(query: str, root: Path, options: SearchOptions) -> list[str]:
    return [
        "--files-with-matches",
        "--null",
        "--color",
        "never",
        *_common_flags(options),
        "--",
        query,
        str(root),
    ]


def parse_search_line(line: str) -> SearchMatch | None:
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(event, dict) or event.get("type") != "match":
        return None
    data = event.get("data")
    if not isinstance(data, dict):
        return None
    path_data = data.get("path")
    path = path_data.get("text") if isinstance(path_data, dict) else None
    if not isinstance(path, str) or not path:
        return None
    lines = data.get("lines")
    text = lines.get("text", "") if isinstance(lines, dict) else ""
    line_number = data.get("line_number", 1)
    submatches = data.get("submatches")
    column = 1
    if isinstance(submatches, list) and submatches:
        start = submatches[0].get("start", 0)
        if isinstance(start, int) and start >= 0:
            column = len(text.encode("utf-8")[:start].decode("utf-8", "ignore")) + 1
    return SearchMatch(
        path=Path(path),
        line=max(1, line_number if isinstance(line_number, int) else 1),
        column=column,
        text=text.rstrip("\r\n"),
    )


class FileIndex(QObject):
    """Cached ``rg --files`` listing for one project root."""

    loaded = Signal()

    def __init__(self, root: Path, parent: QObject | None = None):
        super().__init__(parent)
        self.root = Path(root)
        self._files: tuple[str, ...] = ()
        self._process: QProcess | None = None
        self._stale = False

    def files(self) -> tuple[str, ...]:
        return self._files

    def mark_stale(self) -> None:
        self._stale = True

    def ensure_loaded(self) -> None:
        if self._stale or (not self._files and self._process is None):
            self.refresh()

    def refresh(self) -> None:
        self._stale = False
        self._stop_process()
        if not is_available():
            self._files = self._walk()
            self.loaded.emit()
            return
        process = QProcess(self)
        process.setWorkingDirectory(str(self.root))
        process.setProgram(executable())
        process.setArguments(["--files", "--null", "--no-messages", "--no-config"])
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._failed)
        self._process = process
        process.start()

    def shutdown(self) -> None:
        self._stop_process()

    def _stop_process(self) -> None:
        process = self._process
        self._process = None
        if process is not None and process.state() != QProcess.ProcessState.NotRunning:
            process.kill()

    def _finished(self, _code: int, _status) -> None:
        process = self._process
        self._process = None
        if process is None:
            return
        raw = bytes(process.readAllStandardOutput())
        names = [
            name.decode("utf-8", "surrogateescape")
            for name in raw.split(b"\0")
            if name
        ]
        self._files = tuple(sorted(dict.fromkeys(names)))[:MAX_INDEX_FILES]
        self.loaded.emit()

    def _failed(self, _error) -> None:
        if self._process is None:
            return
        self._stop_process()
        self._files = self._walk()
        self.loaded.emit()

    def _walk(self) -> tuple[str, ...]:
        results: list[str] = []
        for directory, folders, files in os.walk(self.root):
            folders[:] = [
                name
                for name in folders
                if name not in IGNORED_DIRS and not name.startswith(".")
            ]
            for name in files:
                if name.startswith("."):
                    continue
                results.append(str(Path(directory, name).relative_to(self.root)))
                if len(results) >= MAX_INDEX_FILES:
                    return tuple(results)
        return tuple(results)


class ProjectSearch(QObject):
    """Streaming ``rg --json`` search with cancellation."""

    started = Signal()
    matchFound = Signal(object)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._process: QProcess | None = None
        self._buffer = b""
        self._matches = 0
        self._files: set[str] = set()
        self._cancelled = False

    def start(self, root: Path, query: str, options: SearchOptions) -> None:
        self.cancel()
        self._matches = 0
        self._files = set()
        self._cancelled = False
        self._buffer = b""
        if not query:
            self.finished.emit(SearchSummary(0, 0))
            return
        process = QProcess(self)
        process.setWorkingDirectory(str(root))
        process.setProgram(executable())
        process.setArguments(build_search_args(query, Path(root), options))
        process.readyReadStandardOutput.connect(self._read_output)
        process.finished.connect(self._process_finished)
        process.errorOccurred.connect(self._process_failed)
        self._process = process
        self.started.emit()
        process.start()

    def cancel(self) -> None:
        process = self._process
        if process is None or process.state() == QProcess.ProcessState.NotRunning:
            return
        self._cancelled = True
        process.kill()

    def shutdown(self) -> None:
        self.cancel()
        self._process = None

    def _read_output(self) -> None:
        process = self._process
        if process is None:
            return
        self._buffer += bytes(process.readAllStandardOutput())
        lines = self._buffer.split(b"\n")
        self._buffer = lines.pop() if lines else b""
        for line in lines:
            self._consume(line.decode("utf-8", "replace"))

    def _consume(self, line: str) -> None:
        match = parse_search_line(line)
        if match is None:
            return
        self._matches += 1
        self._files.add(str(match.path))
        self.matchFound.emit(match)

    def _process_finished(self, _code: int, _status) -> None:
        process = self._process
        if process is None:
            return
        self._read_output()
        self._process = None
        if self._buffer:
            self._consume(self._buffer.decode("utf-8", "replace"))
            self._buffer = b""
        self.finished.emit(
            SearchSummary(self._matches, len(self._files), self._cancelled)
        )

    def _process_failed(self, _error) -> None:
        self._process = None
        self.failed.emit("ripgrep is not available.")


def compile_query(query: str, options: SearchOptions) -> re.Pattern[str] | None:
    if not query:
        return None
    pattern = query if options.regex else re.escape(query)
    if options.whole_word:
        pattern = rf"\b(?:{pattern})\b"
    return re.compile(pattern, 0 if options.case_sensitive else re.IGNORECASE)


def normalize_replacement(template: str) -> str:
    return _CAPTURE_REFERENCE.sub(
        lambda match: rf"\g<{match.group(1) or match.group(2)}>", template
    )


@dataclass(frozen=True)
class FileChange:
    path: str
    replacements: int
    encoding: str
    crlf: bool
    samples: tuple[int, ...]


@dataclass(frozen=True)
class ReplacePreview:
    changes: tuple[FileChange, ...]
    skipped: tuple[str, ...] = ()

    @property
    def total_replacements(self) -> int:
        return sum(change.replacements for change in self.changes)


def list_matching_files(root: Path, query: str, options: SearchOptions) -> tuple[Path, ...]:
    completed = subprocess.run(  # noqa: S603
        [executable(), *build_file_list_args(query, root, options)],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if completed.returncode not in (0, 1):
        raise OSError(completed.stderr.decode("utf-8", "replace").strip() or "rg failed")
    names = [
        name.decode("utf-8", "surrogateescape")
        for name in completed.stdout.split(b"\0")
        if name
    ]
    return tuple(Path(name) for name in names)


def build_replace_preview(
    root: Path,
    query: str,
    replacement: str,
    options: SearchOptions,
    limit: int = MAX_PREVIEW_FILES,
) -> ReplacePreview:
    root = Path(root).resolve()
    expression = compile_query(query, options)
    if expression is None:
        return ReplacePreview(())
    files = list_matching_files(root, query, options)
    changes: list[FileChange] = []
    skipped: list[str] = []
    for path in files[:limit]:
        absolute = path if path.is_absolute() else root / path
        try:
            absolute.resolve(strict=False).relative_to(root)
        except ValueError:
            skipped.append(str(absolute))
            continue
        try:
            if file_ops.classify(absolute) != "text":
                skipped.append(str(absolute))
                continue
            text, encoding, crlf = file_ops.read_text(absolute)
        except OSError:
            skipped.append(str(absolute))
            continue
        new_text, count = expression.subn(normalize_replacement(replacement), text)
        if count == 0 or new_text == text:
            continue
        samples = []
        for match in expression.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            if line not in samples:
                samples.append(line)
            if len(samples) == 3:
                break
        changes.append(FileChange(str(absolute), count, encoding, crlf, tuple(samples)))
    skipped.extend(str(path) for path in files[limit:])
    return ReplacePreview(tuple(changes), tuple(skipped))


def apply_replace_preview(
    root: Path,
    preview: ReplacePreview,
    query: str,
    replacement: str,
    options: SearchOptions,
) -> tuple[str, ...]:
    root = Path(root).resolve()
    expression = compile_query(query, options)
    if expression is None:
        return ()
    template = normalize_replacement(replacement)
    failures: list[str] = []
    for change in preview.changes:
        path = Path(change.path)
        try:
            path.resolve(strict=False).relative_to(root)
            text, encoding, crlf = file_ops.read_text(path)
            new_text, count = expression.subn(template, text)
            if count:
                file_ops.atomic_write(path, new_text, encoding, crlf)
        except (OSError, UnicodeError) as error:
            failures.append(f"{path}: {error}")
    return tuple(failures)
