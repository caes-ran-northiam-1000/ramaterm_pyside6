"""Optional Ruff subprocess diagnostics."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal
from shiboken6 import isValid


@dataclass(frozen=True)
class Diagnostic:
    path: str
    line: int
    column: int
    end_line: int
    end_column: int
    code: str
    message: str

    @property
    def label(self) -> str:
        return f"Ln {self.line}, Col {self.column}  {self.code}  {self.message}"


def executable() -> str:
    found = shutil.which("ruff")
    if found:
        return found
    beside = Path(sys.executable).with_name("ruff")
    return str(beside) if beside.exists() else ""


def is_available() -> bool:
    return bool(executable())


def format_text(path: Path, text: str, timeout: float = 10.0) -> str | None:
    """Return Ruff-formatted text, or None when the formatter is unavailable or fails."""
    program = executable()
    if not program:
        return None
    try:
        result = subprocess.run(
            [program, "format", "--stdin-filename", str(path), "-"],
            input=text.encode("utf-8"),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    try:
        return result.stdout.decode("utf-8")
    except UnicodeError:
        return None


def parse_ruff_json(raw: bytes) -> tuple[Diagnostic, ...]:
    if not raw.strip():
        return ()
    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
    except (ValueError, UnicodeError):
        return ()
    if not isinstance(payload, list):
        return ()
    diagnostics: list[Diagnostic] = []
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        location = entry.get("location")
        if not isinstance(location, dict):
            continue
        end = entry.get("end_location")
        if not isinstance(end, dict):
            end = location
        diagnostics.append(
            Diagnostic(
                path=str(entry.get("filename", "")),
                line=_positive(location.get("row")),
                column=_positive(location.get("column")),
                end_line=_positive(end.get("row")),
                end_column=_positive(end.get("column")),
                code=str(entry.get("code") or ""),
                message=str(entry.get("message") or ""),
            )
        )
    diagnostics.sort(key=lambda item: (item.path, item.line, item.column))
    return tuple(diagnostics)


def _positive(value: object) -> int:
    return value if isinstance(value, int) and value > 0 else 1


class RuffRunner(QObject):
    checked = Signal(str, object, str)
    unavailable = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._process: QProcess | None = None

    def check(self, path: Path) -> None:
        program = executable()
        if not program:
            self.unavailable.emit()
            return
        if self._process is not None:
            if self._process.state() != QProcess.ProcessState.NotRunning:
                self._process.kill()
            self._process = None
        process = QProcess(self)
        process.setProgram(program)
        process.setArguments(
            ["check", "--output-format=json", "--no-fix", "--", str(path)]
        )
        process.setProperty("path", str(path))
        process.finished.connect(
            lambda code, status, item=process, target=str(path): self._finished(
                item, target, code, status
            )
        )
        process.errorOccurred.connect(
            lambda _error, item=process, target=str(path): self._failed(item, target)
        )
        self._process = process
        process.start()

    def shutdown(self) -> None:
        process = self._process
        self._process = None
        if process is not None and process.state() != QProcess.ProcessState.NotRunning:
            process.kill()

    def _finished(self, process: QProcess, path: str, _code: int, _status) -> None:
        if not isValid(self):
            return
        if process is not self._process:
            return
        self._process = None
        if not isValid(process):
            return
        raw = bytes(process.readAllStandardOutput())
        error = bytes(process.readAllStandardError()).decode("utf-8", "replace").strip()
        code = process.exitCode()
        process.setParent(None)
        process.deleteLater()
        if code not in (0, 1):
            self.checked.emit(path, (), error or "Ruff could not check the file.")
            return
        self.checked.emit(path, parse_ruff_json(raw), "")

    def _failed(self, process: QProcess, path: str) -> None:
        if not isValid(self):
            return
        if process is not self._process:
            return
        self._process = None
        if isValid(process):
            process.setParent(None)
            process.deleteLater()
        self.checked.emit(path, (), "Ruff check could not run.")
