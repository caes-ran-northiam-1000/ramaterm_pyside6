from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from rot.core.pty_session import PtySession
from rot.theme.tokens import R_DOCK, T
from rot.ui.icons import icon, tint
from rot.ui.terminal_panel import TerminalPanel

TERMINAL_HEADER_HEIGHT = 32
SCROLLBACK_LIMIT = 128 * 1024


@dataclass
class _TerminalEntry:
    session: PtySession
    panel: TerminalPanel
    name: str
    restored: bool = False
    command_running: bool = False
    last_command: str = ""
    last_exit: int | None = None
    last_duration: float | None = None


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def _action(name: str, tip: str, slot) -> QToolButton:
    button = QToolButton()
    button.setObjectName("terminalAction")
    tint(button, name)
    button.setIconSize(QSize(15, 15))
    button.setFixedSize(24, 24)
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.clicked.connect(lambda *_: slot())
    return button


class _SessionTabs(QTabBar):
    """Tab strip that reports its hovered tab so close buttons can fade in."""

    hoveredChanged = Signal(int)

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self._hovered = -1

    def mouseMoveEvent(self, event) -> None:
        self._set_hovered(self.tabAt(event.position().toPoint()))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        # Entering the close button counts as a leave, so re-check once settled.
        QTimer.singleShot(0, self._clear_hover_if_outside)

    def _clear_hover_if_outside(self) -> None:
        if not self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            self._set_hovered(-1)

    def _set_hovered(self, index: int) -> None:
        if index != self._hovered:
            self._hovered = index
            self.hoveredChanged.emit(index)


class TerminalGroup(QWidget):
    """One pane: its own tab strip, session stack, and header actions."""

    sessionChanged = Signal()
    linkRequested = Signal(str, str)
    splitRequested = Signal(object)
    activated = Signal()
    emptied = Signal()
    maximizeRequested = Signal()

    def __init__(
        self,
        root: Path,
        parent=None,
        session_factory=None,
        panel_factory=None,
        initial_session: bool = True,
    ):
        super().__init__(parent)
        self.root = root
        self._session_factory = session_factory or PtySession
        self._panel_factory = panel_factory or TerminalPanel
        self._session_options: dict[str, object] = {}
        self.confirm_enabled = True
        self._entries: dict[QWidget, _TerminalEntry] = {}
        self._shutting_down = False
        self.group_active = True
        self.name_source = None
        self.confirm_hook = None
        self._hovered_tab = -1
        self._compact_actions = False
        self._close_icon = icon("close", T["muted"], 10)
        self.setObjectName("terminalGroup")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.tabs = _SessionTabs()
        self.tabs.setObjectName("terminalSessionTabs")
        self.tabs.setAccessibleName("Terminal sessions")
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setExpanding(False)
        self.tabs.setMovable(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setIconSize(QSize(14, 14))
        self.tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self._tab_context_menu)
        self.tabs.tabBarDoubleClicked.connect(self.rename_session)
        self.tabs.tabBarClicked.connect(lambda *_: self.activated.emit())
        self.tabs.currentChanged.connect(self._current_changed)
        self.tabs.tabCloseRequested.connect(self.close_session)
        self.tabs.tabMoved.connect(lambda *_: self.sessionChanged.emit())
        self.tabs.hoveredChanged.connect(self._hover_changed)

        self.new_button = QToolButton()
        self.new_button.setObjectName("terminalNewSession")
        tint(self.new_button, "plus")
        self.new_button.setIconSize(QSize(15, 15))
        self.new_button.setToolTip("New terminal session (⌘⇧`)")
        self.new_button.setAccessibleName("New terminal session")
        self.new_button.setFixedSize(24, 24)
        self.new_button.clicked.connect(self.add_session)

        self.max_button = _action(
            "maximize",
            "Maximize pane (⌘⇧Return)",
            lambda *_: self.maximizeRequested.emit(),
        )
        self.max_button.setCheckable(True)
        self.max_button.hide()

        head = QHBoxLayout()
        head.setContentsMargins(6, 2, 4, 2)
        head.setSpacing(1)
        head.addWidget(self.tabs, 1)
        head.addWidget(self.new_button)
        head.addWidget(
            _action(
                "split_h",
                "Split right (⌘D)",
                lambda: self.splitRequested.emit(Qt.Orientation.Horizontal),
            )
        )
        head.addWidget(
            _action(
                "split_v",
                "Split down (⌘⇧D)",
                lambda: self.splitRequested.emit(Qt.Orientation.Vertical),
            )
        )
        head.addWidget(self.max_button)
        head.addSpacing(2)
        self.search_button = _action("search", "Find in terminal (⌘⌥F)", self.show_search)
        self.popout_button = _action("popout", "Pop out terminal", self.pop_out)
        head.addWidget(self.search_button)
        head.addWidget(self.popout_button)
        head.addWidget(_action("close", "Close terminal (⌘⌥W)", self.close_current))
        self.header = QWidget()
        self.header.setObjectName("terminalHeader")
        self.header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.header.setFixedHeight(TERMINAL_HEADER_HEIGHT)
        self.header.setProperty("corner", "both")
        self.header.setProperty("active", True)
        self.header.setLayout(head)

        self.body = QStackedWidget()
        self.body.setObjectName("terminalBody")
        self.empty = self._build_empty_state()
        self.body.addWidget(self.empty)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        layout.addWidget(self.body, 1)
        if initial_session:
            self.add_session()

    def _build_empty_state(self) -> QWidget:
        page = QWidget()
        page.setObjectName("terminalEmpty")
        hint = QLabel("No terminal sessions")
        hint.setObjectName("terminalEmptyHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        button = QPushButton("New Terminal")
        button.setObjectName("pill")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(self.add_session)
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        column.addStretch(1)
        column.addWidget(hint)
        column.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch(1)
        return page

    # -- session access
    @property
    def sessions(self) -> tuple[PtySession, ...]:
        return tuple(
            self._entries[self.panel_at(index)].session for index in range(self.tabs.count())
        )

    def busy_count(self) -> int:
        return sum(
            1
            for entry in self._entries.values()
            if entry.session.running and entry.command_running
        )

    def panel_at(self, index: int) -> QWidget | None:
        return self.tabs.tabData(index) if 0 <= index < self.tabs.count() else None

    def current_panel(self) -> QWidget | None:
        return self.panel_at(self.tabs.currentIndex())

    def _panel_index(self, panel: QWidget) -> int:
        for index in range(self.tabs.count()):
            if self.tabs.tabData(index) is panel:
                return index
        return -1

    def set_session_options(self, options: dict[str, object]) -> None:
        self._session_options = dict(options)

    def apply_display_options(
        self,
        cursor_style: str,
        scrollback: int,
        line_height: float,
        copy_on_select: bool,
    ) -> None:
        for entry in self._entries.values():
            panel = entry.panel
            apply = getattr(panel, "apply_display_options", None)
            if callable(apply):
                apply(cursor_style, scrollback, line_height, copy_on_select)

    def apply_text_scale(self, size: float, line_height: float) -> None:
        for entry in self._entries.values():
            panel = entry.panel
            apply = getattr(panel, "apply_text_scale", None)
            if callable(apply):
                apply(size, line_height)

    def add_session(
        self,
        *_args,
        name: str | None = None,
        cwd: Path | None = None,
        scrollback: bytes = b"",
    ) -> PtySession:
        if self._shutting_down:
            raise RuntimeError("Cannot create a terminal after shutdown")
        if cwd is None:
            cwd = self._active_cwd()
        if self._session_options:
            session = self._session_factory(cwd or self.root, **self._session_options)
        else:
            session = self._session_factory(cwd or self.root)
        if scrollback:
            session.restore_scrollback = scrollback
        if hasattr(session, "setParent"):
            session.setParent(self)
        panel = self._panel_factory(session, self.root)
        panel.focusRequested.connect(lambda p=panel: self._activate_panel(p))
        panel.set_session_active(False)
        if hasattr(panel, "linkActivated"):
            panel.linkActivated.connect(
                lambda text, p=panel: self.linkRequested.emit(
                    text, str(self._session_cwd(p.session))
                )
            )
        terminal_name = name or self._default_name(session)
        self._entries[panel] = _TerminalEntry(session, panel, terminal_name)
        session.finished.connect(lambda p=panel: self._session_finished(p))
        started = getattr(session, "commandStarted", None)
        if started is not None:
            started.connect(lambda command, p=panel: self._command_started(p, command))
        finished = getattr(session, "commandFinished", None)
        if finished is not None:
            finished.connect(
                lambda code, duration, p=panel: self._command_finished(p, code, duration)
            )
        index = self.tabs.addTab(terminal_name)
        self.tabs.setTabData(index, panel)
        self.tabs.setTabToolTip(index, terminal_name)
        self._install_close_button(index, panel)
        self.body.addWidget(panel)
        self.tabs.setCurrentIndex(index)
        self.body.setCurrentWidget(panel)
        self._refresh_close_buttons()
        self.sessionChanged.emit()
        return session

    def duplicate_session(self, index: int) -> PtySession | None:
        if index < 0 or index >= self.tabs.count():
            return None
        entry = self._entries[self.panel_at(index)]
        cwd = self._session_cwd(entry.session)
        return self.add_session(name=self._unique_name(f"{entry.name} copy"), cwd=cwd)

    def _session_cwd(self, session) -> Path:
        getter = getattr(session, "current_directory", None)
        if callable(getter):
            try:
                cwd = Path(getter() or self.root)
                if cwd.is_dir():
                    return cwd
            except (OSError, RuntimeError):
                pass
        return self.root

    def _active_cwd(self) -> Path:
        panel = self.current_panel()
        entry = self._entries.get(panel)
        if entry is not None:
            return self._session_cwd(entry.session)
        return self.root

    def _unique_name(self, candidate: str) -> str:
        if self.name_source is not None:
            existing = set(self.name_source())
        else:
            existing = {entry.name for entry in self._entries.values()}
        if candidate not in existing:
            return candidate
        suffix = 2
        while f"{candidate} {suffix}" in existing:
            suffix += 1
        return f"{candidate} {suffix}"

    def _command_started(self, panel: QWidget, command: str) -> None:
        entry = self._entries.get(panel)
        if entry is not None:
            entry.command_running = True
            entry.last_command = command
            entry.last_exit = None
            entry.last_duration = None

    def _command_finished(self, panel: QWidget, code: int, duration: float) -> None:
        entry = self._entries.get(panel)
        if entry is not None:
            entry.command_running = False
            entry.last_exit = code
            entry.last_duration = duration
            self._update_tab_title(panel)

    def _session_finished(self, panel: QWidget) -> None:
        entry = self._entries.get(panel)
        if entry is not None:
            entry.command_running = False
        self._update_tab_title(panel)

    def session_states(self) -> tuple[tuple[str, str, str], ...]:
        """Names, live working folders, and bounded scrollback in tab order."""
        states = []
        for index in range(self.tabs.count()):
            entry = self._entries.get(self.panel_at(index))
            if entry is None:
                continue
            buffer = getattr(entry.session, "buffer", b"")
            data = bytes(buffer)[-SCROLLBACK_LIMIT:] if buffer else b""
            states.append(
                (
                    entry.name,
                    str(self._session_cwd(entry.session)),
                    base64.b64encode(data).decode("ascii") if data else "",
                )
            )
        return tuple(states)

    def restore_sessions(self, states, active: int = 0) -> None:
        """Replace every session with fresh shells at the saved folders."""
        for index in reversed(range(self.tabs.count())):
            self._discard_session(index)
        for state in states:
            name, cwd = state[0], state[1]
            encoded = state[2] if len(state) > 2 else ""
            try:
                scrollback = base64.b64decode(encoded) if encoded else b""
            except (ValueError, TypeError):
                scrollback = b""
            folder = Path(cwd)
            session = self.add_session(
                name=name,
                cwd=folder if folder.is_dir() else self.root,
                scrollback=scrollback,
            )
            entry = self._entries.get(self.panel_at(self.tabs.count() - 1))
            if entry is not None and entry.session is session:
                entry.restored = True
                self._update_tab_title(entry.panel)
        if states:
            self.tabs.setCurrentIndex(max(0, min(active, len(states) - 1)))
        self.sessionChanged.emit()

    def _install_close_button(self, index: int, panel: QWidget) -> None:
        button = QToolButton()
        button.setObjectName("tabClose")
        button.setIconSize(QSize(10, 10))
        button.setFixedSize(16, 16)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip("Close terminal")
        button.setAccessibleName("Close terminal")
        button.clicked.connect(
            lambda *_, p=panel: self.close_session(self._panel_index(p))
        )
        self.tabs.setTabButton(index, QTabBar.ButtonPosition.RightSide, button)

    def _hover_changed(self, index: int) -> None:
        self._hovered_tab = index
        self._refresh_close_buttons()

    def _refresh_close_buttons(self) -> None:
        current = self.tabs.currentIndex()
        for index in range(self.tabs.count()):
            button = self.tabs.tabButton(index, QTabBar.ButtonPosition.RightSide)
            if not isinstance(button, QToolButton):
                continue
            visible = index in (self._hovered_tab, current)
            button.setIcon(self._close_icon if visible else QIcon())
            button.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, not visible
            )

    def _default_name(self, session: PtySession) -> str:
        return self._unique_name(getattr(session, "shell_name", "Terminal"))

    def rename_session(self, index: int, name: str | None = None) -> bool:
        if index < 0 or index >= self.tabs.count():
            return False
        entry = self._entries[self.panel_at(index)]
        if name is None:
            name, accepted = QInputDialog.getText(
                self, "Rename Terminal", "Terminal name:", text=entry.name
            )
            if not accepted:
                return False
        name = name.strip()
        if not name:
            QMessageBox.warning(self, "Rename Terminal", "Terminal name cannot be empty.")
            return False
        entry.name = name
        self._update_tab_title(entry.panel)
        self.sessionChanged.emit()
        return True

    def close_session(self, index: int) -> bool:
        if index < 0 or index >= self.tabs.count():
            return False
        panel = self.panel_at(index)
        entry = self._entries[panel]
        if entry.session.running and entry.command_running and self.confirm_enabled:
            allowed = (
                self.confirm_hook(entry)
                if self.confirm_hook is not None
                else self.confirm_close_session(entry)
            )
            if not allowed:
                return False
        self._discard_session(index)
        self.sessionChanged.emit()
        if self.tabs.count() == 0:
            self.emptied.emit()
        return True

    def close_current(self) -> bool:
        return self.close_session(self.tabs.currentIndex())

    def cycle_session(self, step: int) -> None:
        count = self.tabs.count()
        if count < 2:
            return
        self.tabs.setCurrentIndex((self.tabs.currentIndex() + step) % count)
        self.activated.emit()

    def _discard_session(self, index: int) -> None:
        panel = self.panel_at(index)
        if panel is None:
            return
        entry = self._entries.pop(panel, None)
        if entry is None:
            return
        self.tabs.removeTab(index)
        self.body.removeWidget(panel)
        panel.shutdown()
        entry.session.close()
        panel.deleteLater()
        self._hovered_tab = -1
        if self.tabs.count() == 0:
            self.body.setCurrentWidget(self.empty)
        self._refresh_close_buttons()

    def confirm_close_session(self, entry: _TerminalEntry) -> bool:
        command = f" ({entry.last_command})" if entry.last_command else ""
        response = QMessageBox.question(
            self,
            "Close Terminal",
            f"A command is still running{command} in {entry.name}.\n\n"
            "Closing this terminal will stop it.",
            QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return response == QMessageBox.StandardButton.Close

    def confirm_shutdown(self) -> bool:
        busy = self.busy_count()
        if not busy or not self.confirm_enabled:
            return True
        detail = (
            "A terminal is still running a command."
            if busy == 1
            else f"{busy} terminals are still running commands."
        )
        response = QMessageBox.question(
            self,
            "Close Project Window",
            f"{detail} Closing the window will stop {'it' if busy == 1 else 'them'}.",
            QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return response == QMessageBox.StandardButton.Close

    # -- header actions
    def save_text(self) -> None:
        panel = self.current_panel()
        if panel is not None:
            panel.save_text()

    def copy_selection(self) -> None:
        panel = self.current_panel()
        if panel is not None:
            panel.copy_selection()

    def clear_screen(self) -> None:
        panel = self.current_panel()
        if panel is not None:
            panel.active_view().clear_screen()

    def pop_out(self) -> None:
        panel = self.current_panel()
        if panel is not None:
            panel.pop_out()

    def show_search(self) -> None:
        panel = self.current_panel()
        if panel is not None and hasattr(panel, "show_search"):
            panel.show_search()

    def refresh_theme(self) -> None:
        self._close_icon = icon("close", T["muted"], 10)
        self._refresh_close_buttons()

    def apply_fonts(self) -> None:
        for index in range(self.tabs.count()):
            panel = self.panel_at(index)
            apply = getattr(panel, "apply_fonts", None)
            if callable(apply):
                apply()

    def apply_zoom(self) -> None:
        for index in range(self.tabs.count()):
            panel = self.panel_at(index)
            apply = getattr(panel, "apply_zoom", None)
            if callable(apply):
                apply()

    def refit(self) -> None:
        if self._shutting_down or not isValid(self.tabs):
            return
        panel = self.current_panel()
        if panel is not None:
            panel.set_session_active(self.group_active)

    def set_group_active(self, active: bool) -> None:
        self.group_active = active
        if self.header.property("active") != active:
            self.header.setProperty("active", active)
            _repolish(self.header)
        current = self.tabs.currentIndex()
        for index in range(self.tabs.count()):
            panel = self.panel_at(index)
            if panel is not None:
                panel.set_session_active(active and index == current)

    def set_corner_flags(self, left: bool, right: bool) -> None:
        value = "both" if left and right else "left" if left else "right" if right else "none"
        if self.header.property("corner") != value:
            self.header.setProperty("corner", value)
            _repolish(self.header)

    def set_maximized_state(self, maximized: bool) -> None:
        self.max_button.setChecked(maximized)
        tint(self.max_button, "restore" if maximized else "maximize")
        tip = "Restore panes (⌘⇧Return)" if maximized else "Maximize pane (⌘⇧Return)"
        self.max_button.setToolTip(tip)
        self.max_button.setAccessibleName(tip)

    def set_maximize_available(self, available: bool) -> None:
        self.max_button.setVisible(available)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # The dock can start hidden, so the first fit may have measured a zero width.
        QTimer.singleShot(0, self.refit)
        self._update_compact_actions()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_compact_actions()

    def _update_compact_actions(self) -> None:
        """Drop secondary header actions when the pane is too narrow for them."""
        compact = self._compact_actions
        if not compact and self.width() < 420:
            compact = True
        elif compact and self.width() > 480:
            compact = False
        if compact == self._compact_actions:
            return
        self._compact_actions = compact
        self.search_button.setVisible(not compact)
        self.popout_button.setVisible(not compact)

    def focusInEvent(self, event) -> None:
        self.activated.emit()
        super().focusInEvent(event)

    def _current_changed(self, index: int) -> None:
        panel = self.panel_at(index)
        if panel is not None:
            self.body.setCurrentWidget(panel)
        self._refresh_close_buttons()
        for current_index in range(self.tabs.count()):
            current = self.panel_at(current_index)
            if current is not None:
                current.set_session_active(
                    self.group_active and current_index == index
                )
        self.activated.emit()
        self.sessionChanged.emit()

    def _activate_panel(self, panel: QWidget) -> None:
        index = self._panel_index(panel)
        if index >= 0:
            self.tabs.setCurrentIndex(index)
            self.activated.emit()

    def _update_tab_title(self, panel: QWidget) -> None:
        index = self._panel_index(panel)
        entry = self._entries.get(panel)
        if index < 0 or entry is None:
            return
        self.tabs.setTabText(index, entry.name)
        details = [entry.name]
        if not entry.session.running:
            details.append("Session exited — open a new terminal")
        elif entry.restored:
            details.append("Restored from the previous launch — new shell")
        details.append(str(self._session_cwd(entry.session)))
        if entry.last_exit is not None:
            line = f"Last command exited {entry.last_exit}"
            if entry.last_duration is not None:
                line += f" in {entry.last_duration:.2f}s"
            details.append(line)
        self.tabs.setTabToolTip(index, "\n".join(details))

    def _tab_context_menu(self, pos) -> None:
        index = self.tabs.tabAt(pos)
        if index >= 0:
            self.tabs.setCurrentIndex(index)
        menu = QMenu(self)
        menu.addAction("New Terminal", self.add_session)
        menu.addAction(
            "Split Right", lambda: self.splitRequested.emit(Qt.Orientation.Horizontal)
        )
        menu.addAction(
            "Split Down", lambda: self.splitRequested.emit(Qt.Orientation.Vertical)
        )
        menu.addAction("Maximize Pane", lambda *_: self.maximizeRequested.emit())
        if index >= 0:
            menu.addSeparator()
            menu.addAction("Duplicate Terminal", lambda: self.duplicate_session(index))
            menu.addAction("Rename Terminal", lambda: self.rename_session(index))
            menu.addSeparator()
            menu.addAction("Copy Selection", self.copy_selection)
            menu.addAction("Save Terminal Text…", self.save_text)
            menu.addAction("Clear Screen", self.clear_screen)
            menu.addSeparator()
            menu.addAction("Close Terminal", lambda *_: self.close_session(index))
        menu.exec(self.tabs.mapToGlobal(pos))

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        for index in reversed(range(self.tabs.count())):
            self._discard_session(index)


class _DockCorners(QWidget):
    """Paints the dock's bottom corner arcs above the terminal surface.

    Terminal content is a web view that paints square corners over the dock's
    rounded border; a style-sheet radius cannot clip it.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width, height = self.width(), self.height()
        for x in (0.0, width - R_DOCK):
            center = QPointF(x + R_DOCK, height - R_DOCK)
            corner = QPainterPath()
            corner.addRect(x, height - R_DOCK, R_DOCK, R_DOCK)
            for radius, color in ((R_DOCK - 2.0, T["card"]), (R_DOCK, T["window"])):
                disc = QPainterPath()
                disc.addEllipse(center, radius, radius)
                painter.fillPath(corner.subtracted(disc), QColor(color))
            stroke = R_DOCK - 0.5
            painter.setPen(QPen(QColor(T["border"]), 1))
            painter.drawArc(
                QRectF(center.x() - stroke, center.y() - stroke, stroke * 2, stroke * 2),
                180 * 16 if x == 0.0 else 270 * 16,
                90 * 16,
            )


class TerminalWorkspace(QWidget):
    """Splitter of terminal groups with shared session and link signaling."""

    sessionChanged = Signal()
    linkRequested = Signal(str, str)

    def __init__(self, root: Path, parent=None, session_factory=None, panel_factory=None):
        super().__init__(parent)
        self.root = root
        self._session_factory = session_factory or PtySession
        self._panel_factory = panel_factory or TerminalPanel
        self.groups: list[TerminalGroup] = []
        self.active_group: TerminalGroup | None = None
        self._session_options: dict[str, object] = {}
        self._restoring = False
        self._shutting_down = False
        self.confirm_enabled = True
        self._maximized: TerminalGroup | None = None
        self._split_sizes: dict[QSplitter, list[int]] = {}
        self.setObjectName("terminalDock")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._host = QWidget()
        self._host.setObjectName("terminalHost")
        self._host_layout = QVBoxLayout(self._host)
        self._host_layout.setContentsMargins(0, 0, 0, 0)
        self._host_layout.setSpacing(0)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        layout.addWidget(self._host)
        self._new_group()
        self._corners = _DockCorners(self)
        self._corners.setGeometry(self.rect())
        self._corners.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._corners.setGeometry(self.rect())
        self._sync_corners()

    # -- group management
    def _create_group(self, initial_session: bool = True, attach: bool = True) -> TerminalGroup:
        group = TerminalGroup(
            self.root,
            session_factory=self._session_factory,
            panel_factory=self._panel_factory,
            initial_session=initial_session,
        )
        group.name_source = self._all_names
        group.confirm_hook = lambda entry: self.confirm_close_session(entry)
        group.set_session_options(self._session_options)
        group.sessionChanged.connect(self.sessionChanged)
        group.linkRequested.connect(self.linkRequested)
        group.splitRequested.connect(
            lambda orientation, g=group: self.split_group(g, orientation)
        )
        group.activated.connect(lambda g=group: self._set_active_group(g))
        group.emptied.connect(lambda g=group: self._group_emptied(g))
        group.maximizeRequested.connect(lambda g=group: self.toggle_maximized(g))
        self.groups.append(group)
        if attach:
            self._host_layout.addWidget(group)
        self._update_max_buttons()
        return group

    def _new_group(self, initial_session: bool = True) -> TerminalGroup:
        group = self._create_group(initial_session=initial_session)
        self._set_active_group(group)
        self.sessionChanged.emit()
        return group

    def _all_names(self) -> set[str]:
        return {entry.name for group in self.groups for entry in group._entries.values()}

    def _set_active_group(self, group: TerminalGroup) -> None:
        if group not in self.groups:
            return
        changed = group is not self.active_group
        self.active_group = group
        for candidate in self.groups:
            candidate.set_group_active(candidate is group)
        if changed:
            self.sessionChanged.emit()

    def activate_group(self, group: TerminalGroup) -> None:
        self._set_active_group(group)

    def split_active(self, orientation: Qt.Orientation) -> TerminalGroup | None:
        if self.active_group is None:
            return None
        return self.split_group(self.active_group, orientation)

    def split_group(
        self, group: TerminalGroup, orientation: Qt.Orientation
    ) -> TerminalGroup | None:
        if group not in self.groups or self._shutting_down:
            return None
        if self._maximized is not None:
            self.restore_layout()
        if group.tabs.count() == 0:
            group.add_session()
        parent = group.parentWidget()
        new_group = self._create_group(attach=False)
        container = QSplitter(orientation)
        container.setObjectName("terminalSplit")
        container.setChildrenCollapsible(False)
        container.setHandleWidth(6)
        container.splitterMoved.connect(self._sync_corners)
        parent_sizes = parent.sizes() if isinstance(parent, QSplitter) else None
        if isinstance(parent, QSplitter):
            index = parent.indexOf(group)
            group.setParent(None)
            parent.insertWidget(index, container)
        else:
            self._host_layout.removeWidget(group)
            group.setParent(None)
            self._host_layout.addWidget(container)
        container.addWidget(group)
        container.addWidget(new_group)
        if parent_sizes is not None:
            parent.setSizes(parent_sizes)
        dimension = group.width() if orientation == Qt.Orientation.Horizontal else group.height()
        half = max(1, dimension // 2)
        container.setSizes([half, half])
        self._set_active_group(new_group)
        self._update_max_buttons()
        QTimer.singleShot(0, self._sync_corners)
        self.sessionChanged.emit()
        return new_group

    def _group_emptied(self, group: TerminalGroup) -> None:
        if self._restoring or self._shutting_down:
            return
        if len(self.groups) > 1:
            if self._maximized is not None:
                self.restore_layout()
            self._remove_group(group)
            self._update_max_buttons()
            self._sync_corners()
            self.sessionChanged.emit()

    def _remove_group(self, group: TerminalGroup) -> None:
        if group not in self.groups:
            return
        self.groups.remove(group)
        if self._maximized is group:
            self._maximized = None
            self._split_sizes.clear()
        parent = group.parentWidget()
        if isinstance(parent, QSplitter):
            group.setParent(None)
            group.shutdown()
            group.deleteLater()
            if parent.count() == 1:
                survivor = parent.widget(0)
                grand = parent.parentWidget()
                survivor.setParent(None)
                if isinstance(grand, QSplitter):
                    grand.insertWidget(grand.indexOf(parent), survivor)
                else:
                    self._host_layout.addWidget(survivor)
                parent.deleteLater()
        else:
            group.shutdown()
            group.deleteLater()
        if group is self.active_group:
            self.active_group = None
            if self.groups:
                self._set_active_group(self.groups[0])

    # -- maximize / restore
    def toggle_maximized(self, group: TerminalGroup | None = None) -> None:
        if self._maximized is not None:
            self.restore_layout()
            return
        target = group or self._active()
        if target is None or target not in self.groups or len(self.groups) < 2:
            return
        self._set_active_group(target)
        self._split_sizes = {
            splitter: splitter.sizes()
            for splitter in self._host.findChildren(QSplitter)
        }
        self._maximized = target
        for candidate in self.groups:
            candidate.setVisible(candidate is target)
        self._update_max_buttons()
        self._sync_corners()
        QTimer.singleShot(0, self._sync_corners)
        self.sessionChanged.emit()

    def restore_layout(self) -> None:
        if self._maximized is None:
            return
        self._maximized = None
        for candidate in self.groups:
            candidate.show()
        for splitter, sizes in self._split_sizes.items():
            if isValid(splitter):
                splitter.setSizes(sizes)
        self._split_sizes.clear()
        self._update_max_buttons()
        QTimer.singleShot(0, self._sync_corners)
        self.sessionChanged.emit()

    def _update_max_buttons(self) -> None:
        available = len(self.groups) > 1
        for group in self.groups:
            group.set_maximize_available(available)
            group.set_maximized_state(group is self._maximized)

    def _sync_corners(self) -> None:
        """Round only the header corners that touch the dock's outer edges."""
        if self._shutting_down:
            return
        right_edge = self.width()
        for group in self.groups:
            if group.isHidden():
                continue
            origin = group.header.mapTo(self, QPoint(0, 0))
            left = origin.x() <= 2
            right = origin.x() + group.header.width() >= right_edge - 2
            top = origin.y() <= 2
            group.set_corner_flags(top and left, top and right)

    # -- delegated access to the active pane
    def _active(self) -> TerminalGroup | None:
        return self.active_group or (self.groups[0] if self.groups else None)

    @property
    def header(self):
        active = self._active()
        return active.header if active else None

    @property
    def tabs(self):
        active = self._active()
        return active.tabs if active else None

    @property
    def body(self):
        active = self._active()
        return active.body if active else None

    @property
    def new_button(self):
        active = self._active()
        return active.new_button if active else None

    @property
    def sessions(self) -> tuple[PtySession, ...]:
        return tuple(session for group in self.groups for session in group.sessions)

    def panel_at(self, index: int) -> QWidget | None:
        active = self._active()
        return active.panel_at(index) if active else None

    def current_panel(self) -> QWidget | None:
        active = self._active()
        return active.current_panel() if active else None

    def add_session(self, *_args, **kwargs) -> PtySession:
        if self._shutting_down:
            raise RuntimeError("Cannot create a terminal after workspace shutdown")
        active = self._active()
        if active is None:
            active = self._new_group(initial_session=False)
        self._set_active_group(active)
        return active.add_session(*_args, **kwargs)

    def duplicate_session(self, index: int) -> PtySession | None:
        active = self._active()
        return active.duplicate_session(index) if active else None

    def rename_session(self, index: int, name: str | None = None) -> bool:
        active = self._active()
        return active.rename_session(index, name) if active else False

    def close_session(self, index: int) -> bool:
        active = self._active()
        return active.close_session(index) if active else False

    def close_active_session(self) -> bool:
        active = self._active()
        if active is None:
            return False
        return active.close_current()

    def next_session(self) -> None:
        active = self._active()
        if active is not None:
            active.cycle_session(1)

    def prev_session(self) -> None:
        active = self._active()
        if active is not None:
            active.cycle_session(-1)

    def focus_next_group(self) -> None:
        self._cycle_group(1)

    def focus_prev_group(self) -> None:
        self._cycle_group(-1)

    def _cycle_group(self, step: int) -> None:
        visible = [group for group in self.groups if not group.isHidden()]
        if len(visible) < 2:
            return
        current = self._active()
        if current not in visible:
            current = visible[0]
        target = visible[(visible.index(current) + step) % len(visible)]
        self._set_active_group(target)
        panel = target.current_panel()
        view = getattr(panel, "active_view", None)
        if callable(view):
            view().setFocus()
        target.refit()

    def confirm_close_session(self, entry: _TerminalEntry) -> bool:
        command = f" ({entry.last_command})" if entry.last_command else ""
        response = QMessageBox.question(
            self,
            "Close Terminal",
            f"A command is still running{command} in {entry.name}.\n\n"
            "Closing this terminal will stop it.",
            QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return response == QMessageBox.StandardButton.Close

    def session_states(self) -> tuple[tuple[str, str, str], ...]:
        return tuple(state for group in self.groups for state in group.session_states())

    def restore_sessions(self, states, active: int = 0) -> None:
        self._restoring = True
        self._maximized = None
        self._split_sizes.clear()
        try:
            for group in list(self.groups):
                group.shutdown()
            self.groups.clear()
            self.active_group = None
            while self._host_layout.count():
                item = self._host_layout.takeAt(0)
                if item.widget() is not None:
                    item.widget().deleteLater()
            group = self._create_group(initial_session=False)
            group.restore_sessions(states, active)
            self._set_active_group(group)
        finally:
            self._restoring = False
        self.sessionChanged.emit()

    # -- header actions
    def save_text(self) -> None:
        active = self._active()
        if active is not None:
            active.save_text()

    def copy_selection(self) -> None:
        active = self._active()
        if active is not None:
            active.copy_selection()

    def clear_screen(self) -> None:
        active = self._active()
        if active is not None:
            active.clear_screen()

    def pop_out(self) -> None:
        active = self._active()
        if active is not None:
            active.pop_out()

    def show_search(self) -> None:
        active = self._active()
        if active is not None:
            active.show_search()

    def configure_sessions(
        self, shell: str = "", environment: str = "", shell_integration: bool = True
    ) -> None:
        options: dict[str, object] = {}
        if shell.strip():
            options["shell"] = shell.strip()
        if environment.strip():
            options["environment"] = environment
        if not shell_integration:
            options["shell_integration"] = False
        self._session_options = options
        for group in self.groups:
            group.set_session_options(options)

    def set_confirm_enabled(self, enabled: bool) -> None:
        self.confirm_enabled = enabled
        for group in self.groups:
            group.confirm_enabled = enabled

    def apply_display_options(
        self,
        cursor_style: str,
        scrollback: int,
        line_height: float,
        copy_on_select: bool,
    ) -> None:
        for group in self.groups:
            group.apply_display_options(
                cursor_style, scrollback, line_height, copy_on_select
            )

    def apply_text_scale(self, size: float, line_height: float) -> None:
        for group in self.groups:
            group.apply_text_scale(size, line_height)

    def refresh_theme(self) -> None:
        for group in self.groups:
            group.refresh_theme()
        self._corners.update()

    def apply_fonts(self) -> None:
        for group in self.groups:
            group.apply_fonts()

    def apply_zoom(self) -> None:
        for group in self.groups:
            group.apply_zoom()

    def refit(self) -> None:
        active = self._active()
        if active is not None:
            active.refit()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._corners.raise_()
        QTimer.singleShot(0, self.refit)
        QTimer.singleShot(0, self._sync_corners)

    # -- shutdown
    def confirm_shutdown(self) -> bool:
        busy = sum(group.busy_count() for group in self.groups)
        if not busy or not self.confirm_enabled:
            return True
        detail = (
            "A terminal is still running a command."
            if busy == 1
            else f"{busy} terminals are still running commands."
        )
        response = QMessageBox.question(
            self,
            "Close Project Window",
            f"{detail} Closing the window will stop {'it' if busy == 1 else 'them'}.",
            QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return response == QMessageBox.StandardButton.Close

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self._maximized = None
        self._split_sizes.clear()
        for group in self.groups:
            group.shutdown()
        self.groups.clear()
        self.active_group = None
