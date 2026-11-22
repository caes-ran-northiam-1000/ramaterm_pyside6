import os
import shutil
import tempfile
import time
from pathlib import Path

from ptyprocess import PtyProcess
from PySide6.QtCore import QObject, QSocketNotifier, Signal

from rot.core.shell_integration import ShellEventParser, exit_code

RING_MAX = 1024 * 1024
MINIMAL_PROMPT = "%1~ %# "


def write_zsh_config(directory: Path, cwd_file: Path | None = None) -> None:
    """Source the user's zsh files, then keep only the folder name in the prompt."""
    for name in (".zshenv", ".zprofile", ".zlogin"):
        (directory / name).write_text(
            f'[[ -f "$HOME/{name}" ]] && source "$HOME/{name}"\n', encoding="utf-8"
        )
    record_cwd = (
        f'    builtin printf "%s" "$PWD" > "{cwd_file}" 2>/dev/null\n'
        if cwd_file is not None
        else ""
    )
    (directory / ".zshrc").write_text(
        '[[ -f "$HOME/.zshrc" ]] && source "$HOME/.zshrc"\n'
        "autoload -Uz add-zsh-hook\n"
        "_rot_prompt() {\n"
        "    local _rot_status=$?\n"
        "    builtin printf '\\033]133;D;%d\\007' \"$_rot_status\"\n"
        f"    PROMPT='{MINIMAL_PROMPT}'\n"
        "    RPROMPT=''\n"
        f"{record_cwd}"
        "    builtin printf '\\033]133;A\\007'\n"
        "}\n"
        "_rot_preexec() {\n"
        "    builtin printf '\\033]133;C;%s\\007' \"$1\"\n"
        "}\n"
        "add-zsh-hook precmd _rot_prompt\n"
        "add-zsh-hook preexec _rot_preexec\n",
        encoding="utf-8",
    )


def parse_environment(text: str) -> dict[str, str]:
    """Parse KEY=VALUE lines, ignoring blanks, comments, and malformed entries."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or not key.replace("_", "").isalnum():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key] = value
    return values


def resolve_shell(configured: str) -> str:
    if configured.strip():
        candidate = Path(configured.strip()).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
        found = shutil.which(configured.strip())
        if found:
            return found
    return os.environ.get("SHELL") or "/bin/zsh"


class PtySession(QObject):
    """A login shell on a pty. No UI; views attach via signals."""

    output = Signal(bytes)
    finished = Signal()
    commandStarted = Signal(str)
    commandFinished = Signal(int, float)

    def __init__(
        self,
        root,
        parent=None,
        *,
        shell: str = "",
        environment: str = "",
        shell_integration: bool = True,
    ):
        super().__init__(parent)
        self.root = Path(root).resolve()
        shell_path = resolve_shell(shell)
        self.shell_name = os.path.basename(shell_path)
        env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor")
        env.update(parse_environment(environment))
        self._shell_config: tempfile.TemporaryDirectory | None = None
        self._cwd_file: Path | None = None
        if self.shell_name == "zsh" and shell_integration:
            self._shell_config = tempfile.TemporaryDirectory(prefix="rot-zsh-")
            config = Path(self._shell_config.name)
            self._cwd_file = config / "cwd"
            write_zsh_config(config, self._cwd_file)
            env["ZDOTDIR"] = str(config)
        self.proc = PtyProcess.spawn(
            [shell_path, "-l"], cwd=str(self.root), env=env, dimensions=(24, 80)
        )
        self.buffer = bytearray()
        self.running = True
        self._events = ShellEventParser()
        self._command_started: float | None = None
        self._notifier = QSocketNotifier(self.proc.fd, QSocketNotifier.Type.Read, self)
        self._notifier.activated.connect(self._read)

    def _read(self, *_):
        try:
            data = os.read(self.proc.fd, 65536)
        except OSError:
            data = b""
        if not data:
            self._exit()
            return
        self.buffer += data
        if len(self.buffer) > RING_MAX:
            del self.buffer[: len(self.buffer) - RING_MAX]
        for event in self._events.feed(data):
            if event.kind == "C":
                self._command_started = time.monotonic()
                self.commandStarted.emit(event.value)
            elif event.kind == "D":
                started = self._command_started
                self._command_started = None
                duration = time.monotonic() - started if started is not None else 0.0
                self.commandFinished.emit(exit_code(event) or 0, duration)
        self.output.emit(data)

    def _exit(self):
        if not self.running:
            return
        self.running = False
        self._notifier.setEnabled(False)
        self._discard_shell_config()
        self.finished.emit()

    def _discard_shell_config(self) -> None:
        if self._shell_config is not None:
            self._shell_config.cleanup()
            self._shell_config = None

    def write(self, data: bytes) -> None:
        if self.running:
            try:
                view = memoryview(data)
                while view:
                    written = os.write(self.proc.fd, view)
                    if written <= 0:
                        raise OSError("PTY write returned no data")
                    view = view[written:]
            except OSError:
                self._exit()

    def write_text(self, text: str) -> None:
        self.write(text.encode("utf-8"))

    def resize(self, cols: int, rows: int) -> None:
        if self.running and cols > 0 and rows > 0:
            try:
                self.proc.setwinsize(rows, cols)
            except OSError:
                pass

    def current_directory(self) -> Path:
        if self.running and self._cwd_file is not None:
            try:
                text = self._cwd_file.read_text(encoding="utf-8").strip()
            except OSError:
                text = ""
            if text:
                candidate = Path(text)
                if candidate.is_dir():
                    return candidate
        return self.root

    def close(self) -> None:
        self._notifier.setEnabled(False)
        self.running = False
        try:
            if self.proc.isalive():
                self.proc.terminate(force=True)
        except Exception:
            pass
        self._discard_shell_config()
