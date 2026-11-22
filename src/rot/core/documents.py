from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from rot.core import file_ops


class ExternalChangeError(OSError):
    """Raised when a save would overwrite a change made outside the editor."""


class UnsavedDocumentError(ValueError):
    """Raised when a destructive document operation lacks explicit discard approval."""


@dataclass
class Document:
    path: Path
    kind: str
    encoding: str
    crlf: bool
    disk_identity: tuple[int, int, int] | None
    text: str | None = None
    saved_text: str | None = None
    document_id: str = field(default_factory=lambda: str(uuid4()))

    @property
    def is_dirty(self) -> bool:
        return self.text is not None and self.text != self.saved_text


class DocumentService:
    """Owns canonical document identity, loaded content, and safe persistence."""

    def __init__(self, max_open_bytes: int = file_ops.MAX_BYTES):
        self.max_open_bytes = max_open_bytes
        self._documents: dict[str, Document] = {}
        self._paths: dict[Path, str] = {}

    def get(self, path: Path) -> Document | None:
        document_id = self._paths.get(path.resolve(strict=False))
        return self._documents.get(document_id) if document_id else None

    def open(self, path: Path, *, reload: bool = False, discard_dirty: bool = False) -> Document:
        canonical = path.expanduser().resolve(strict=True)
        if not canonical.is_file():
            raise OSError(f"Not a regular file: {canonical}")
        existing = self.get(canonical)
        if existing and not reload:
            return existing
        if existing and existing.is_dirty and not discard_dirty:
            raise UnsavedDocumentError(f"{canonical} has unsaved changes")
        kind = file_ops.classify(canonical, self.max_open_bytes)
        text_data = file_ops.read_text(canonical) if kind == "text" else None
        canonical.stat()
        if text_data is not None:
            text, encoding, crlf = text_data
            document = Document(
                canonical, kind, encoding, crlf, file_ops.file_identity(canonical), text, text
            )
        else:
            document = Document(canonical, kind, "UTF-8", False, file_ops.file_identity(canonical))
        if existing:
            self._documents.pop(existing.document_id, None)
        self._documents[document.document_id] = document
        self._paths[canonical] = document.document_id
        return document

    def save(self, document: Document, *, allow_external_overwrite: bool = False) -> None:
        if document.text is None:
            raise ValueError("Only text documents can be saved")
        current_identity = file_ops.file_identity(document.path)
        if (
            not allow_external_overwrite
            and document.disk_identity is not None
            and current_identity != document.disk_identity
        ):
            raise ExternalChangeError(f"{document.path} changed outside the editor")
        file_ops.atomic_write(document.path, document.text, document.encoding, document.crlf)
        document.disk_identity = file_ops.file_identity(document.path)
        document.saved_text = document.text

    def close(self, document: Document, *, discard_dirty: bool = False) -> None:
        if document.is_dirty and not discard_dirty:
            raise UnsavedDocumentError(f"{document.path} has unsaved changes")
        self._documents.pop(document.document_id, None)
        if self._paths.get(document.path) == document.document_id:
            self._paths.pop(document.path, None)

    def move(self, old: Path, new: Path) -> None:
        old = old.resolve(strict=False)
        new = new.resolve(strict=False)
        for document in self._documents.values():
            try:
                relative = document.path.relative_to(old)
            except ValueError:
                continue
            self._paths.pop(document.path, None)
            document.path = new / relative
            self._paths[document.path] = document.document_id
