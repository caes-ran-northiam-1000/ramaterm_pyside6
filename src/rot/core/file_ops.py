from __future__ import annotations

import os
import tempfile
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
MAX_BYTES = 5 * 1024 * 1024


def human_size(n: float) -> str:
    if n < 1024:
        return f"{int(n)} B"
    for unit in ("KB", "MB", "GB"):
        n /= 1024
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
    return f"{n} B"


def classify(path: Path, max_bytes: int = MAX_BYTES) -> str:
    """Return 'image', 'text' or 'unsupported', treating I/O races safely."""
    if path.suffix.lower() in IMAGE_EXTS:
        return "image"
    try:
        if path.stat().st_size > max_bytes:
            return "unsupported"
        with path.open("rb") as f:
            if b"\0" in f.read(8192):
                return "unsupported"
    except OSError:
        return "unsupported"
    return "text"


def read_text(path: Path) -> tuple[str, str, bool]:
    """Return (text, encoding, crlf). Newlines are normalised to \\n."""
    raw = path.read_bytes()
    try:
        text, enc = raw.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        text, enc = raw.decode("latin-1"), "Latin-1"
    crlf = "\r\n" in text
    return text.replace("\r\n", "\n"), enc, crlf


def file_identity(path: Path) -> tuple[int, int, int] | None:
    """Cheap on-disk identity used to detect external edits."""
    try:
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size, stat.st_ino
    except OSError:
        return None


def atomic_write(path: Path, text: str, encoding: str = "UTF-8", crlf: bool = False) -> None:
    """Atomically replace a file, syncing data and preserving existing mode."""
    if crlf:
        text = text.replace("\n", "\r\n")
    codec = "utf-8" if encoding == "UTF-8" else "latin-1"
    payload = text.encode(codec)
    if not path.parent.is_dir():
        raise FileNotFoundError(f"Parent directory does not exist: {path.parent}")
    old_mode = path.stat().st_mode & 0o777 if path.exists() else None
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".rot-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        if old_mode is not None:
            os.chmod(tmp, old_mode)
        os.replace(tmp, path)
        try:
            dir_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            # Directory fsync is not supported on every filesystem/platform.
            pass
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
