from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rot.core.pty_session import PtySession
from rot.theme.tokens import TERMINAL_FONT_SIZE
from rot.ui import fonts, zoom
from rot.ui.icons import tint
from rot.ui.terminal_popup import TerminalPopup
from rot.ui.terminal_view import TerminalView


class TerminalPanel(QWidget):
    focusRequested = Signal()
    linkActivated = Signal(str)

    def __init__(self, session: PtySession, root: Path):
        super().__init__()
        self.session, self.root = session, root
        self.popup: TerminalPopup | None = None
        self.session_active = True
        self._search_query = ""
        self._display_options = ("bar", 10_000, 1.0, False)
        self._base_font_size = TERMINAL_FONT_SIZE

        self.view = TerminalView(session)
        self.view.resized.connect(lambda c, r: self._resize(self.view, c, r))
        self._attach_view(self.view)

        placeholder = QWidget()
        pl = QHBoxLayout(placeholder)
        pl.addStretch(1)
        pl.addWidget(QLabel("Terminal is in a separate window ·"))
        redock = QPushButton("Re-dock")
        redock.setObjectName("pill")
        redock.clicked.connect(self.redock)
        pl.addWidget(redock)
        pl.addStretch(1)

        self.body = QStackedWidget()
        self.body.addWidget(self.view)
        self.body.addWidget(placeholder)

        self.truncation_label = QLabel("Output truncated — oldest bytes were dropped")
        self.truncation_label.setObjectName("terminalNotice")
        self.truncation_label.hide()
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.setInterval(4000)
        self._notice_timer.timeout.connect(self.truncation_label.hide)

        self.search_bar = self._build_search_bar()
        self.search_bar.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.truncation_label)
        lay.addWidget(self.search_bar)
        lay.addWidget(self.body, 1)

    def _attach_view(self, view) -> None:
        if hasattr(view, "linkActivated"):
            view.linkActivated.connect(self.linkActivated)
        if hasattr(view, "truncated"):
            view.truncated.connect(self._on_truncated)
        if hasattr(view, "searchResults"):
            view.searchResults.connect(self._search_results)

    def _build_search_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("terminalSearchBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 2, 6, 2)
        row.setSpacing(4)
        self.search_input = QLineEdit()
        self.search_input.setObjectName("terminalSearchInput")
        self.search_input.setPlaceholderText("Find in terminal")
        self.search_input.returnPressed.connect(lambda: self._search_run(False))
        self.search_status = QLabel("")
        self.search_status.setObjectName("meta")
        self.search_status.setFixedWidth(72)
        self.search_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.search_input, 1)
        row.addWidget(self.search_status)
        row.addWidget(
            self._search_button("chevron_up", "Previous match", lambda: self._search_run(True))
        )
        row.addWidget(
            self._search_button("chevron_down", "Next match", lambda: self._search_run(False))
        )
        row.addWidget(self._search_button("close", "Close search", self.hide_search))
        self.search_input.textEdited.connect(self._search_edited)
        return bar

    @staticmethod
    def _search_button(name: str, tip: str, slot) -> QToolButton:
        button = QToolButton()
        button.setObjectName("terminalAction")
        tint(button, name)
        button.setIconSize(QSize(14, 14))
        button.setFixedSize(24, 24)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.clicked.connect(lambda *_: slot())
        return button

    def _on_truncated(self) -> None:
        self.truncation_label.show()
        self._notice_timer.start()

    def _search_edited(self, _text: str) -> None:
        self._search_query = ""

    def _search_run(self, backwards: bool) -> None:
        query = self.search_input.text()
        if not query:
            return
        view = self.active_view()
        search = getattr(view, "search", None)
        if not callable(search):
            return
        if query != self._search_query:
            self._search_query = query
            search(query, backwards)
        else:
            view.search_next(backwards)

    def _search_results(self, count: int) -> None:
        self.search_status.setText(f"{count} match" if count == 1 else f"{count} matches")

    def show_search(self) -> None:
        self.focusRequested.emit()
        self.search_bar.show()
        self.search_input.selectAll()
        self.search_input.setFocus()
        if self.search_input.text():
            self._search_run(False)

    def hide_search(self) -> None:
        self.search_bar.hide()
        self._search_query = ""
        self.active_view().setFocus()

    # -- helpers
    def active_view(self) -> TerminalView:
        return self.popup.view if self.popup else self.view

    def _resize(self, view: TerminalView, cols: int, rows: int) -> None:
        if self.session_active and view is self.active_view():
            self.session.resize(cols, rows)

    def set_session_active(self, active: bool) -> None:
        self.session_active = active
        if active:
            self.active_view().refit()

    def apply_fonts(self) -> None:
        selected = fonts.choice("terminal")
        self.view.set_font_choice(selected)
        if self.popup is not None:
            self.popup.view.set_font_choice(selected)

    def apply_zoom(self) -> None:
        size = self._base_font_size * zoom.factor()
        self.view.set_font_size(size)
        if self.popup is not None:
            self.popup.view.set_font_size(size)

    def apply_text_scale(self, size: float, line_height: float) -> None:
        self._base_font_size = size
        cursor, scrollback, _line_height, copy = self._display_options
        self._display_options = (cursor, scrollback, line_height, copy)
        self.apply_zoom()
        for view in (self.view, self.popup.view if self.popup else None):
            if view is not None:
                view.set_display_options(cursor, scrollback, line_height, copy)

    def apply_display_options(
        self,
        cursor_style: str,
        scrollback: int,
        line_height: float,
        copy_on_select: bool,
    ) -> None:
        self._display_options = (cursor_style, scrollback, line_height, copy_on_select)
        for view in (self.view, self.popup.view if self.popup else None):
            if view is not None:
                view.set_display_options(
                    cursor_style, scrollback, line_height, copy_on_select
                )

    # -- header actions
    def copy_selection(self) -> None:
        self.active_view().get_selection(lambda s: s and QApplication.clipboard().setText(s))

    def save_text(self) -> None:
        def write(text):
            path, _ = QFileDialog.getSaveFileName(
                self, "Save terminal text", str(self.root / "terminal.txt")
            )
            if path and text is not None:
                Path(path).write_text(text, encoding="utf-8")

        self.active_view().get_text(write)

    # -- pop-out / re-dock
    def pop_out(self) -> None:
        if self.popup:
            self.popup.raise_()
            return
        self.focusRequested.emit()
        self.popup = TerminalPopup(self.session, self.root)
        self.popup.view.resized.connect(lambda c, r, v=self.popup.view: self._resize(v, c, r))
        self._attach_view(self.popup.view)
        if hasattr(self.popup.view, "set_display_options"):
            self.popup.view.set_display_options(*self._display_options)
        if hasattr(self.popup.view, "set_font_size"):
            self.popup.view.set_font_size(self._base_font_size * zoom.factor())
        self.popup.activateRequested.connect(self.focusRequested)
        self.popup.closed.connect(self._on_popup_closed)
        self.body.setCurrentIndex(1)
        self.popup.show()

    def _on_popup_closed(self) -> None:
        popup, self.popup = self.popup, None
        if popup:
            popup.deleteLater()
        self.body.setCurrentIndex(0)
        self.view.refit()

    def redock(self) -> None:
        if self.popup:
            self.popup.close()  # -> _on_popup_closed

    def shutdown(self) -> None:
        if self.popup:
            self.popup.close()
        self.view.dispose()
