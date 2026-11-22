from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from rot.core.pty_session import PtySession
from rot.ui.icons import folder_icon
from rot.ui.terminal_view import TerminalView


class TerminalPopup(QWidget):
    """Top-level window with a fresh view on the same session. Closing re-docks."""

    closed = Signal()
    activateRequested = Signal()

    def __init__(self, session: PtySession, root: Path):
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle(f"{root.name} — Terminal")
        self.resize(900, 560)

        self.icon = QLabel()
        name = QLabel(root.name)
        name.setObjectName("title")
        path = QLabel(str(root))
        path.setObjectName("meta")
        path.setToolTip(str(root))
        head = QHBoxLayout()
        head.setContentsMargins(14, 8, 14, 8)
        head.setSpacing(8)
        head.addWidget(self.icon)
        head.addWidget(name)
        head.addWidget(path, 1)

        self.view = TerminalView(session)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        header = QWidget()
        header.setObjectName("popupHeader")
        header.setFixedHeight(40)
        header.setLayout(head)
        lay.addWidget(header)
        lay.addWidget(self.view, 1)
        self.refresh_theme()

    def refresh_theme(self) -> None:
        self.icon.setPixmap(folder_icon(size=14).pixmap(14, 14))

    def focusInEvent(self, event) -> None:
        self.activateRequested.emit()
        super().focusInEvent(event)

    def closeEvent(self, e) -> None:
        self.view.dispose()
        self.closed.emit()
        super().closeEvent(e)
