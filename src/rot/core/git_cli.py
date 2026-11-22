"""Asynchronous Git adapter and porcelain v2 status parsing.

Git is always invoked as an argument array; no shell strings are built from user input.
Status paths are workspace-relative, POSIX-style strings decoded with surrogateescape so
unusual filenames survive a round trip.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

STATUS_LABELS = {
    "M": "Modified",
    "A": "Added",
    "D": "Deleted",
    "R": "Renamed",
    "C": "Copied",
    "T": "Type changed",
    "U": "Unmerged",
    "?": "Untracked",
    "!": "Ignored",
}

STATUS_ARGS = ("status", "--porcelain=v2", "-z", "--branch")


def executable() -> str:
    return shutil.which("git") or "git"


def resolve_executable(command: str = "") -> str:
    command = command.strip()
    if not command:
        return shutil.which("git") or ""
    if Path(command).is_file():
        return command
    return shutil.which(command) or ""


def is_available(command: str = "") -> bool:
    return bool(resolve_executable(command))


@dataclass(frozen=True)
class GitFile:
    path: str
    index_status: str = "."
    worktree_status: str = "."
    original_path: str = ""
    kind: str = "tracked"

    @property
    def status(self) -> str:
        if self.kind == "untracked":
            return "?"
        if self.kind == "ignored":
            return "!"
        if self.kind == "unmerged":
            return "U"
        for value in (self.index_status, self.worktree_status):
            if value not in (".", " "):
                return value
        return "M"

    @property
    def label(self) -> str:
        label = STATUS_LABELS.get(self.status, "Changed")
        if self.original_path:
            label = f"{label} from {self.original_path}"
        if self.kind == "unmerged":
            return "Unmerged (conflict)"
        return label

    @property
    def tone(self) -> str:
        status = self.status
        if self.kind == "ignored":
            return "muted"
        if self.kind == "untracked" or status == "A":
            return "added"
        if status == "D":
            return "deleted"
        if self.kind == "unmerged" or status == "U":
            return "conflict"
        return "modified"

    @property
    def staged(self) -> bool:
        return self.kind == "tracked" and self.index_status not in (".", " ")

    @property
    def unstaged(self) -> bool:
        return self.kind == "untracked" or (
            self.kind == "tracked" and self.worktree_status not in (".", " ")
        )

    @property
    def discardable(self) -> bool:
        return self.kind == "tracked" and self.worktree_status not in (".", " ")


@dataclass(frozen=True)
class GitStatus:
    is_repo: bool = False
    branch: str = ""
    upstream: str = ""
    ahead: int = 0
    behind: int = 0
    oid: str = ""
    files: tuple[GitFile, ...] = ()

    @property
    def changed(self) -> int:
        return sum(1 for file in self.files if file.kind != "ignored")

    @property
    def staged_count(self) -> int:
        return sum(1 for file in self.files if file.staged)

    @property
    def summary(self) -> str:
        if not self.is_repo:
            return "Not a Git repository"
        name = self.branch or "detached HEAD"
        parts = [name]
        if self.ahead:
            parts.append(f"↑{self.ahead}")
        if self.behind:
            parts.append(f"↓{self.behind}")
        if self.changed:
            parts.append(f"{self.changed} changed")
        return "  ".join(parts)


def parse_status(raw: bytes) -> GitStatus:
    tokens = [token for token in raw.split(b"\0") if token]
    branch = ""
    upstream = ""
    ahead = 0
    behind = 0
    oid = ""
    files: list[GitFile] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.startswith(b"# "):
            header = token[2:].decode("utf-8", "surrogateescape").strip()
            if header.startswith("branch.oid "):
                oid = header[len("branch.oid ") :]
            elif header.startswith("branch.head "):
                branch = header[len("branch.head ") :]
                if branch == "(detached)":
                    branch = ""
            elif header.startswith("branch.upstream "):
                upstream = header[len("branch.upstream ") :]
            elif header.startswith("branch.ab "):
                for part in header[len("branch.ab ") :].split():
                    if part.startswith("+"):
                        ahead = _count(part[1:])
                    elif part.startswith("-"):
                        behind = _count(part[1:])
            index += 1
            continue
        if token.startswith(b"1 "):
            fields = token.split(b" ", 8)
            if len(fields) == 9:
                statuses = _text(fields[1])
                files.append(
                    GitFile(
                        path=_text(fields[8]),
                        index_status=statuses[:1] or ".",
                        worktree_status=statuses[1:2] or ".",
                    )
                )
            index += 1
            continue
        if token.startswith(b"2 "):
            fields = token.split(b" ", 9)
            original = ""
            if index + 1 < len(tokens):
                original = _text(tokens[index + 1])
                index += 1
            if len(fields) == 10:
                statuses = _text(fields[1])
                files.append(
                    GitFile(
                        path=_text(fields[9]),
                        index_status=statuses[:1] or ".",
                        worktree_status=statuses[1:2] or ".",
                        original_path=original,
                    )
                )
            index += 1
            continue
        if token.startswith(b"u "):
            fields = token.split(b" ", 10)
            if len(fields) == 11:
                statuses = _text(fields[1])
                files.append(
                    GitFile(
                        path=_text(fields[10]),
                        index_status=statuses[:1] or ".",
                        worktree_status=statuses[1:2] or ".",
                        kind="unmerged",
                    )
                )
            index += 1
            continue
        if token.startswith(b"? "):
            files.append(GitFile(path=_text(token[2:]), kind="untracked"))
        elif token.startswith(b"! "):
            files.append(GitFile(path=_text(token[2:]), kind="ignored"))
        index += 1
    return GitStatus(
        is_repo=True,
        branch=branch,
        upstream=upstream,
        ahead=ahead,
        behind=behind,
        oid=oid,
        files=tuple(files),
    )


def _text(value: bytes) -> str:
    return value.decode("utf-8", "surrogateescape")


def _count(value: str) -> int:
    try:
        return max(0, int(value))
    except ValueError:
        return 0


def validate_branch(name: str) -> str:
    name = name.strip()
    if not name or name.startswith("-") or any(char in name for char in "\0\n\r"):
        raise ValueError("Enter a valid branch name")
    return name


class GitAdapter(QObject):
    """Runs Git operations one at a time and reports status asynchronously."""

    statusChanged = Signal(object)
    actionStarted = Signal(str)
    actionFinished = Signal(str, bool, str)
    diffReady = Signal(str, str, str)
    branchesReady = Signal(object)

    def __init__(self, root: Path, parent: QObject | None = None, command: str = ""):
        super().__init__(parent)
        self.root = Path(root).resolve()
        self._command = command
        self._status_process: QProcess | None = None
        self._processes: set[QProcess] = set()
        self._busy = False
        self._shutting_down = False

    @property
    def busy(self) -> bool:
        return self._busy

    def set_executable(self, command: str) -> None:
        self._command = command.strip()

    def _program(self) -> str:
        return resolve_executable(self._command)

    def refresh(self) -> None:
        if self._shutting_down:
            return
        program = self._program()
        if not program:
            self.statusChanged.emit(GitStatus(is_repo=False))
            return
        self._stop_status()
        process = QProcess(self)
        process.setWorkingDirectory(str(self.root))
        process.setProgram(program)
        process.setArguments(list(STATUS_ARGS))
        process.finished.connect(
            lambda code, status, item=process: self._status_finished(item, code, status)
        )
        process.errorOccurred.connect(
            lambda _error, item=process: self._status_failed(item)
        )
        self._status_process = process
        process.start()

    def _stop_status(self) -> None:
        process = self._status_process
        self._status_process = None
        if process is not None and process.state() != QProcess.ProcessState.NotRunning:
            process.kill()

    @staticmethod
    def _retire(process: QProcess) -> None:
        process.setParent(None)
        process.deleteLater()

    def _status_finished(self, process: QProcess, _code: int, _status) -> None:
        if process is not self._status_process:
            self._retire(process)
            return
        self._status_process = None
        raw = bytes(process.readAllStandardOutput())
        error = bytes(process.readAllStandardError()).decode("utf-8", "replace").strip()
        self._retire(process)
        if process.exitCode() != 0:
            if "not a git repository" in error.lower():
                self.statusChanged.emit(GitStatus(is_repo=False))
                return
            self.statusChanged.emit(GitStatus(is_repo=False))
            self.actionFinished.emit("Status", False, error or "git status failed")
            return
        self.statusChanged.emit(parse_status(raw))

    def _status_failed(self, process: QProcess) -> None:
        if process is not self._status_process:
            return
        self._status_process = None
        self._retire(process)
        self.statusChanged.emit(GitStatus(is_repo=False))

    def stage(self, paths: tuple[str, ...]) -> None:
        self._run("Stage", ["add", "--", *paths])

    def unstage(self, paths: tuple[str, ...]) -> None:
        self._run("Unstage", ["restore", "--staged", "--", *paths])

    def discard(self, paths: tuple[str, ...]) -> None:
        self._run("Discard", ["restore", "--worktree", "--", *paths])

    def commit(self, message: str, stage_all: bool = False) -> None:
        self._commit_then(message, stage_all)

    def commit_and_sync(self, message: str, stage_all: bool = False) -> None:
        steps = [["commit", "-m", message], ["pull", "--ff-only"], ["push"]]
        if stage_all:
            steps.insert(0, ["add", "-A"])
        self._run_steps("Commit and Sync", steps)

    def _commit_then(self, message: str, stage_all: bool) -> None:
        commit_args = ["commit", "-m", message]
        if stage_all:
            self._run(
                "Commit",
                ["add", "-A"],
                on_success=lambda: self._run("Commit", commit_args),
            )
        else:
            self._run("Commit", commit_args)

    def _run_steps(self, label: str, steps: list[list[str]]) -> None:
        head, tail = steps[0], steps[1:]
        follow_up = (lambda: self._run_steps(label, tail)) if tail else None
        self._run(label, head, on_success=follow_up)

    def push(self) -> None:
        self._run("Push", ["push"])

    def pull(self) -> None:
        self._run("Pull", ["pull", "--ff-only"])

    def init(self) -> None:
        self._run("Initialize Repository", ["init"])

    def checkout(self, branch: str) -> None:
        try:
            name = validate_branch(branch)
        except ValueError as error:
            self.actionFinished.emit("Switch Branch", False, str(error))
            return
        self._run("Switch Branch", ["switch", name])

    def create_branch(self, name: str) -> None:
        try:
            branch = validate_branch(name)
        except ValueError as error:
            self.actionFinished.emit("New Branch", False, str(error))
            return
        self._run("New Branch", ["switch", "-c", branch])

    def branches(self) -> None:
        self._run(
            "Branches",
            ["branch", "--format=%(refname:short)"],
            capture=lambda output: self.branchesReady.emit(
                tuple(line.strip() for line in output.splitlines() if line.strip())
            ),
        )

    def diff(self, path: str, staged: bool = False) -> None:
        args = ["diff", "--no-color", "--unified=3"]
        if staged:
            args.append("--cached")
        args += ["--", path]
        self._run(
            "Diff",
            args,
            capture=lambda output: self.diffReady.emit(
                path, output, "staged" if staged else "worktree"
            ),
            report=False,
        )

    def shutdown(self) -> None:
        self._shutting_down = True
        self._stop_status()
        for process in tuple(self._processes):
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
        self._processes.clear()

    def _run(self, label, args, on_success=None, capture=None, report=True) -> None:
        if self._shutting_down:
            return
        program = self._program()
        if not program:
            self.actionFinished.emit(label, False, "Git is not installed or not on PATH.")
            return
        process = QProcess(self)
        process.setWorkingDirectory(str(self.root))
        process.setProgram(program)
        process.setArguments(list(args))
        self._processes.add(process)
        self._busy = True
        self.actionStarted.emit(label)

        def finished(_code: int, _status) -> None:
            self._processes.discard(process)
            output = bytes(process.readAllStandardOutput()).decode(
                "utf-8", "replace"
            )
            error = bytes(process.readAllStandardError()).decode(
                "utf-8", "replace"
            ).strip()
            success = process.exitCode() == 0
            self._retire(process)
            if self._shutting_down:
                self._busy = False
                return
            if success and capture is not None:
                capture(output)
            if success and on_success is not None:
                on_success()
                return
            self._busy = False
            if report:
                self.actionFinished.emit(
                    label, success, (error or output).strip()
                )
            else:
                self.actionFinished.emit(label, success, "")
            self.refresh()

        process.finished.connect(finished)
        process.errorOccurred.connect(
            lambda _error: self.actionFinished.emit(
                label, False, f"Could not start Git: {_error}"
            )
        )
        process.start()
