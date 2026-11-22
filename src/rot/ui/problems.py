"""Problems list for Ruff diagnostics."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)


class ProblemsDialog(QDialog):
    locationChosen = Signal(int, int)

    def __init__(self, path: str, diagnostics, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Problems — {path}")
        self.resize(820, 420)
        heading = QLabel(f"{len(diagnostics)} problem(s) in {path}")
        heading.setObjectName("fieldLabel")
        listing = QListWidget()
        for diagnostic in diagnostics:
            item = QListWidgetItem(diagnostic.label)
            item.setData(
                0, Qt.ItemDataRole.UserRole, (diagnostic.line, diagnostic.column)
            )
            listing.addItem(item)
        listing.itemActivated.connect(self._activate)
        close = QPushButton("Close")
        close.setObjectName("pill")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(heading)
        layout.addWidget(listing, 1)
        layout.addLayout(row)

    def _activate(self, item: QListWidgetItem) -> None:
        payload = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(payload, tuple) and len(payload) == 2:
            self.locationChosen.emit(int(payload[0]), int(payload[1]))
            self.accept()
