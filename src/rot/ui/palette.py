"""Quick Open and command palette dialogs."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from rot.core.commands import CommandRegistry
from rot.core.rg import FileIndex, fuzzy_score, rank_paths


class PaletteDialog(QDialog):
    """Search field over a filtered list; Enter activates the current row."""

    chosen = Signal(object)

    def __init__(self, placeholder: str, window_title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(window_title)
        self.resize(680, 420)
        self.input = QLineEdit()
        self.input.setPlaceholderText(placeholder)
        self.input.setClearButtonEnabled(True)
        self.input.textChanged.connect(self._refresh)
        self.input.returnPressed.connect(self.activate_current)
        self.list = QListWidget()
        self.list.itemActivated.connect(self._activate_item)
        self.list.itemClicked.connect(self._activate_item)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addWidget(self.input)
        layout.addWidget(self.list, 1)
        self._entries: list[tuple[str, str, object, str]] = []
        self._shown: list[object] = []

    def set_entries(self, entries: list[tuple[str, str, object, str]]) -> None:
        self._entries = entries
        self._refresh()

    def _refresh(self, _text: str = "") -> None:
        query = self.input.text().strip()
        rows = []
        for order, (label, detail, payload, keywords) in enumerate(self._entries):
            score = fuzzy_score(query, f"{label} {keywords}")
            if score is None:
                continue
            rows.append((score, order, label, detail, payload))
        rows.sort(key=lambda row: (-row[0], row[1]))
        self.list.clear()
        self._shown = []
        for _score, _order, label, detail, payload in rows[:100]:
            text = f"{label}    {detail}" if detail else label
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, payload)
            self.list.addItem(item)
            self._shown.append(payload)
        if self.list.count():
            self.list.setCurrentRow(0)

    def activate_current(self) -> None:
        item = self.list.currentItem()
        if item is None and self.list.count():
            item = self.list.item(0)
        if item is not None:
            self._activate_item(item)

    def _activate_item(self, item: QListWidgetItem) -> None:
        payload = item.data(Qt.ItemDataRole.UserRole)
        self.chosen.emit(payload)
        self.accept()


class QuickOpenDialog(PaletteDialog):
    def __init__(
        self,
        root: Path,
        index: FileIndex,
        recent: tuple[str, ...] = (),
        parent=None,
    ):
        super().__init__("Search files by name…", "Quick Open", parent)
        self.root = Path(root)
        self.index = index
        self.recent = tuple(recent)
        self.index.ensure_loaded()
        self.index.loaded.connect(self._populate)
        self._populate()

    def _populate(self) -> None:
        files = self.index.files()
        known = {str(self.root / relative) for relative in files}
        entries = [
            (relative, str(self.root / relative)) for relative in files
        ]
        for absolute in self.recent:
            if absolute in known:
                continue
            try:
                label = os.path.relpath(absolute, self.root)
            except ValueError:
                label = absolute
            entries.append((label, absolute))
        recent_labels = {
            os.path.relpath(path, self.root) for path in self.recent
        }
        ranked = rank_paths(
            "", [label for label, _ in entries], recent=recent_labels, limit=200
        )
        remaining = [label for label, _ in entries if label not in set(ranked)]
        ordered = ranked + remaining
        lookup = dict(entries)
        self._all = [(label, lookup[label]) for label in ordered]
        self.set_entries(
            [(label, "", lookup[label], label) for label in ordered]
        )

    def _refresh(self, _text: str = "") -> None:
        query = self.input.text().strip()
        labels = [label for label, _ in getattr(self, "_all", ())]
        ranked = rank_paths(
            query,
            labels,
            recent={os.path.relpath(path, self.root) for path in self.recent},
            limit=100,
        )
        lookup = dict(getattr(self, "_all", ()))
        self.list.clear()
        for label in ranked:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, lookup[label])
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)


class CommandPaletteDialog(PaletteDialog):
    def __init__(self, registry: CommandRegistry, parent=None):
        super().__init__("Type a command…", "Command Palette", parent)
        self.registry = registry
        entries = []
        for command in registry.commands():
            enabled = registry.is_enabled(command.command_id)
            detail = registry.binding(command.command_id)
            if not enabled:
                detail = f"Unavailable — {registry.disabled_reason(command.command_id)}"
            entries.append(
                (command.title, detail, command, command.command_id)
            )
        self.set_entries(entries)

    def _activate_item(self, item: QListWidgetItem) -> None:
        command = item.data(Qt.ItemDataRole.UserRole)
        if command is not None and not self.registry.is_enabled(command.command_id):
            return
        self.chosen.emit(command)
        self.accept()
        if command is not None:
            command.handler()
