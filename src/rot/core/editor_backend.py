from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class EditorOptions:
    tab_size: int = 4
    word_wrap: bool = False
    insert_spaces: bool = True
    auto_indent: bool = True
    line_numbers: bool = True


@runtime_checkable
class EditorBackend(Protocol):
    """Small behavioral contract shared by native and future web editors."""

    def get_text(self) -> str: ...

    def set_text(self, text: str) -> None: ...

    def is_dirty(self) -> bool: ...

    def mark_clean(self) -> None: ...

    def goto(self, line: int, column: int = 1) -> None: ...

    def reveal_range(self, start: int, end: int) -> None: ...

    def set_options(self, options: EditorOptions) -> None: ...
