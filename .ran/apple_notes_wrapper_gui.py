"""Apple Notes-style PySide6 editor with the Rama Term font picker.

Run from the project headless of the main app:
    .venv/bin/python .ran/apple_notes_wrapper_gui.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
if str(PROJECT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT / "src"))

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from rot.theme.service import ThemeService
from rot.theme.tokens import T
from rot.ui import fonts
from rot.ui.font_picker import FontPickerDialog

SAMPLES = [
    (
        "Welcome to Notes\n\n"
        "This is a small PySide6 wrapper around an Apple Notes-style layout.\n\n"
        "Type here, switch notes in the sidebar, or press ⌘N for a new note.\n\n"
        "Use the font button in the top-right (⌘T) to open the Rama Term font "
        "picker. Pick any installed family and face — Thin, Light, Medium, "
        "Semibold, Bold, ExtraBold, italics — then hit Apply."
    ),
    (
        "Font experiments\n\n"
        "Menlo Bold\nHelvetica Neue Light\nHelvetica Neue Bold Italic\n\n"
        "Every family and face installed on this Mac is available in the picker."
    ),
    "Grocery list\n\n- Coffee beans\n- Oat milk\n- Sourdough\n- Apples\n- Dark chocolate",
]

EDITOR_POINT_SIZE = 15


def notes_qss() -> str:
    c = T
    return f"""
QWidget#notesWindow {{ background: {c["window"]}; }}
QFrame#notesSidebar {{
    background: {c["sidebar"]};
    border: none;
    border-right: 1px solid {c["border"]};
}}
QLabel#notesTitle {{ color: {c["text"]}; font-size: 18px; font-weight: 700; }}
QLabel#notesHeading {{ color: {c["text"]}; font-size: 22px; font-weight: 600; }}
QLabel#notesHint {{ color: {c["muted"]}; font-size: 11px; }}
QListWidget#notesList {{
    background: transparent;
    color: {c["text"]};
    border: none;
    outline: 0;
}}
QListWidget#notesList::item {{
    color: {c["text"]};
    border-radius: 9px;
    padding: 9px 11px;
    margin: 2px 4px;
}}
QListWidget#notesList::item:hover {{ background: {c["hover"]}; }}
QListWidget#notesList::item:selected {{ background: {c["active"]}; color: {c["text"]}; }}
QPushButton#notesAdd {{
    background: {c["button"]};
    color: {c["text"]};
    border: none;
    border-radius: 8px;
    padding: 2px 11px;
    font-size: 17px;
    font-weight: 600;
}}
QPushButton#notesAdd:hover {{ background: {c["hover"]}; }}
QPushButton#notesFont {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 9px;
    padding: 7px 14px;
}}
QPushButton#notesFont:hover {{ border-color: {c["focus"]}; }}
QPlainTextEdit#notesEditor {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
    padding: 18px 20px;
    selection-background-color: {c["selected"]};
    selection-color: {c["text"]};
}}
QSplitter#notesSplitter::handle:horizontal {{
    width: 1px;
    background: {c["border"]};
}}
"""


def note_title(body: str) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped[:42]
    return "New Note"


class NotesWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("notesWindow")
        self.setWindowTitle("Apple Notes")
        self.resize(980, 640)
        self.choice = fonts.FontChoice(fonts.default_family("browser"), "")
        self.notes = [{"body": body} for body in SAMPLES]
        self.current = 0
        self._build()
        self._apply_font()
        QShortcut(QKeySequence.StandardKey.New, self).activated.connect(self.add_note)
        QShortcut(QKeySequence("Ctrl+T"), self).activated.connect(self.choose_font)

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("notesSplitter")
        splitter.setChildrenCollapsible(False)

        sidebar = QFrame()
        sidebar.setObjectName("notesSidebar")
        sidebar.setMinimumWidth(200)
        sidebar.setMaximumWidth(340)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(12, 16, 12, 14)
        side.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(6)
        title = QLabel("Notes")
        title.setObjectName("notesTitle")
        add = QPushButton("＋")
        add.setObjectName("notesAdd")
        add.setToolTip("New note (⌘N)")
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.setFixedSize(30, 28)
        add.clicked.connect(self.add_note)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(add)
        side.addLayout(header)

        self.note_list = QListWidget()
        self.note_list.setObjectName("notesList")
        self.note_list.currentRowChanged.connect(self._load)
        for body in SAMPLES:
            item = QListWidgetItem(note_title(body))
            item.setToolTip(body)
            self.note_list.addItem(item)
        side.addWidget(self.note_list, 1)

        hint = QLabel("⌘N new note · ⌘T font")
        hint.setObjectName("notesHint")
        side.addWidget(hint)
        splitter.addWidget(sidebar)

        body = QFrame()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(28, 22, 28, 24)
        body_layout.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.heading = QLabel("")
        self.heading.setObjectName("notesHeading")
        self.font_button = QPushButton()
        self.font_button.setObjectName("notesFont")
        self.font_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.font_button.setToolTip("Choose note font (⌘T)")
        self.font_button.clicked.connect(self.choose_font)
        top.addWidget(self.heading, 1)
        top.addWidget(self.font_button)
        body_layout.addLayout(top)

        self.editor = QPlainTextEdit()
        self.editor.setObjectName("notesEditor")
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.editor.textChanged.connect(self._edited)
        body_layout.addWidget(self.editor, 1)
        splitter.addWidget(body)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([250, 730])
        root.addWidget(splitter)
        self.note_list.setCurrentRow(0)

    def _load(self, row: int) -> None:
        if not 0 <= row < len(self.notes):
            return
        self.current = row
        body = self.notes[row]["body"]
        self.editor.blockSignals(True)
        self.editor.setPlainText(body)
        self.editor.blockSignals(False)
        self.heading.setText(note_title(body))

    def _edited(self) -> None:
        body = self.editor.toPlainText()
        self.notes[self.current]["body"] = body
        title = note_title(body)
        self.heading.setText(title)
        item = self.note_list.item(self.current)
        if item is not None:
            item.setText(title)

    def add_note(self) -> None:
        self.notes.append({"body": ""})
        self.note_list.addItem(QListWidgetItem("New Note"))
        self.note_list.setCurrentRow(len(self.notes) - 1)
        self.editor.setFocus()

    def choose_font(self) -> None:
        picked = FontPickerDialog.choose(
            "editor", self, initial=self.choice, title="Notes Font"
        )
        if picked is not None:
            self.choice = picked
            self._apply_font()

    def _apply_font(self) -> None:
        self.editor.setFont(fonts.font(self.choice, EDITOR_POINT_SIZE))
        self.font_button.setText(self.choice.label)
        self.font_button.setFont(fonts.font(self.choice, 13))
        self.font_button.setMinimumWidth(self.font_button.sizeHint().width() + 16)


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Apple Notes")
    app.setOrganizationName("Rama")
    ThemeService("paper").apply(app)
    app.setStyleSheet(app.styleSheet() + notes_qss())
    window = NotesWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
