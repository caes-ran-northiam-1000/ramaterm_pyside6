"""Interaction tests for Rama Term widgets hosted inside the supplied shell."""

from pathlib import Path

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QLabel, QSplitterHandle, QWidget

from rot.ui.main import MainWindow
from rot.ui.shell import (
    ANIM_MS,
    FULL_WIDTH,
    HEADER_HEIGHT,
    MAX_WIDTH,
    MIN_WIDTH,
    Drawer,
)
from rot.ui.shell import MainWindow as ShellMainWindow


class _FakeSession(QObject):
    finished = Signal()
    shell_name = "test shell"

    def __init__(self, _root):
        super().__init__()
        self.closed = False
        self.running = True

    def close(self):
        self.closed = True


class _FakePanel(QWidget):
    toggleRequested = Signal()
    focusRequested = Signal()

    def __init__(self, session, _root):
        super().__init__()
        self.session = session
        self.collapsed = False
        self.active = False

    def set_collapsed(self, collapsed: bool):
        self.collapsed = collapsed

    def set_session_active(self, active: bool):
        self.active = active

    def shutdown(self):
        pass


def test_supplied_shell_hosts_real_project_widgets(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.show()
    qtbot.wait(80)

    assert isinstance(window, ShellMainWindow)
    assert isinstance(window.drawer, Drawer)
    assert window.drawer.layout() is None
    assert window.drawer.body.layout().itemAt(0).widget() is window.sidebar
    assert abs(window.drawer.width() - FULL_WIDTH) <= 2
    assert window.anim.duration() == ANIM_MS
    assert window.drawer.minimumWidth() == MIN_WIDTH
    assert window.drawer.maximumWidth() == MAX_WIDTH
    assert window.shell_splitter.widget(0) is window.drawer
    assert window.shell_splitter.widget(1) is window.right
    handle: QSplitterHandle = window.shell_splitter.handle(1)
    assert handle.sizeHint().width() == 6
    assert handle.width() == 6
    assert window.right.x() == window.drawer.width() + 6
    assert window.header.height() == HEADER_HEIGHT
    assert window.header.findChild(QLabel, "title") is None
    assert window.sidebar.header.isHidden()
    assert window.sidebar.search_button.parent() is window.header
    assert window.header.layout().indexOf(window.viewer.tabs) == 2
    assert window.header.layout().indexOf(window.sidebar.search_button) >= 0
    assert window.header.layout().indexOf(window.terminal_btn) >= 0
    assert not hasattr(window.sidebar, "back_button")
    assert not hasattr(window.sidebar, "forward_button")
    assert (
        window.header.layout().itemAt(window.header.layout().count() - 1).widget()
        is window.terminal_btn
    )
    assert window.viewer.tabs.height() == 36
    assert window.menuWidget() is window.menuBar()
    assert [action.text() for action in window.menuBar().actions()] == [
        "Rama Open Terminal",
        "File",
        "Edit",
        "View",
        "Navigate",
        "Git",
        "Terminal",
        "Window",
        "Help",
    ]
    assert not hasattr(window.viewer, "save_btn")
    assert not hasattr(window.viewer, "reload_btn")
    assert not hasattr(window.viewer, "toggle")
    assert all(
        label.text() != "No file selected" and label.text() != "Local workspace"
        for label in window.findChildren(QLabel)
    )
    assert window.commands.get("file.save").title == "Save"
    assert window.commands.get("file.reload").title == "Reload from Disk"
    assert window.commands.get("edit.replace").title == "Find and Replace"
    assert window.commands.get("edit.gotoLine").title == "Go to Line…"
    assert window.commands.get("edit.reopenClosed").title == "Reopen Closed Tab"
    assert window.commands.get("file.quickOpen").title == "Quick Open…"
    assert window.commands.get("view.commandPalette").title == "Command Palette…"
    assert window.commands.get("edit.findInProject").title == "Search in Project…"
    assert window.command_actions["file.save"].shortcut().toString() == "Ctrl+S"
    assert window.command_actions["file.reload"].shortcut().toString() == "Ctrl+Shift+R"
    assert window.command_actions["edit.replace"].shortcut().toString() == "Ctrl+H"
    assert window.command_actions["edit.gotoLine"].shortcut().toString() == "Ctrl+G"
    assert window.command_actions["edit.reopenClosed"].shortcut().toString() == "Ctrl+Shift+T"
    assert window.viewer.tabs.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
    assert window.centralWidget().layout().count() == 1
    assert window.centralWidget().layout().itemAt(0).widget() is window.shell_splitter
    assert window.right.layout().itemAt(0).widget() is window.header
    assert window.right.layout().itemAt(1).widget() is window.stack
    assert window.stack.widget(0) is window.main_panel
    assert window.stack.widget(1) is window.settings_page
    assert window.workspace.count() == 2
    assert window.workspace.widget(0) is window.viewer
    assert window.workspace.widget(1) is window.terminal_workspace
    assert window.terminal_workspace.tabs.count() == 1
    assert window.terminal_workspace.isHidden()
    assert not window.terminal_btn.isChecked()

    window.drawer.toggle_btn.click()
    assert not window.expanded
    qtbot.waitUntil(lambda: window.drawer.width() == MIN_WIDTH, timeout=1000)
    assert window.sidebar.tree.isHidden()
    assert window.drawer.toggle_btn.isVisible()
    assert window.drawer.settings_btn.isVisible()

    window.drawer.toggle_btn.click()
    assert window.expanded
    qtbot.waitUntil(lambda: window.drawer.width() == FULL_WIDTH, timeout=1000)
    assert not window.sidebar.tree.isHidden()
    assert window.drawer.toggle_btn.isVisible()

    window.drawer.settings_btn.click()
    assert window.stack.currentWidget() is window.settings_page
    assert not window.back_btn.isHidden()
    assert window.page_title.text() == "Settings"
    assert window.viewer.tabs.isHidden()
    assert window.sidebar.search_button.isHidden()
    assert window.terminal_btn.isHidden()
    window.back_btn.click()
    assert window.stack.currentWidget() is window.main_panel
    assert window.back_btn.isHidden()
    assert not window.viewer.tabs.isHidden()
    assert not window.sidebar.search_button.isHidden()
    assert not window.terminal_btn.isHidden()

    window.terminal_btn.click()
    assert window._terminal_visible
    assert not window.terminal_workspace.isHidden()
    assert window.terminal_btn.isChecked()
    window.terminal_btn.click()
    assert not window._terminal_visible
    assert window.terminal_workspace.isHidden()
    assert not window.terminal_btn.isChecked()

    window.terminal_workspace.confirm_shutdown = lambda: False
    assert not window.close()
    assert window.isVisible()
    window.terminal_workspace.confirm_shutdown = lambda: True


def test_shell_file_open_routes_to_editor_tabs(tmp_path: Path, qtbot, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    first.write_text("print('first')\n")
    second.write_text("print('second')\n")
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True

    window.sidebar.fileActivated.emit(str(first))
    window.sidebar.fileActivated.emit(str(second))

    assert window.viewer.tabs.count() == 2
    assert window.viewer.path == second
    assert not hasattr(window, "_file_history")
    window.close()


def test_drawer_width_follows_splitter_drag(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.show()
    qtbot.wait(80)
    total = sum(window.shell_splitter.sizes())

    window.shell_splitter.setSizes([420, total - 420])
    window.shell_splitter.splitterMoved.emit(420, 1)
    qtbot.wait(20)
    assert window.drawer.width() == 420
    assert window.expanded
    assert not window.sidebar.tree.isHidden()

    window.shell_splitter.setSizes([MIN_WIDTH, total - MIN_WIDTH])
    window.shell_splitter.splitterMoved.emit(MIN_WIDTH, 1)
    qtbot.wait(20)
    assert window.drawer.width() == MIN_WIDTH
    assert not window.expanded
    assert window.sidebar.tree.isHidden()

    window.toggle()
    qtbot.waitUntil(lambda: window.drawer.width() == 420, timeout=1000)
    assert window.expanded
    assert not window.sidebar.tree.isHidden()
    window.close()


def test_application_registry_opens_supplied_shell(qtbot, tmp_path: Path, monkeypatch):
    from rot.app import open_window

    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = open_window(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True

    assert isinstance(window, MainWindow)
    assert window.centralWidget().layout().itemAt(0).widget() is window.shell_splitter
    window.close()


def test_drawer_blank_double_click_opens_an_untitled_file(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True

    window.drawer.settings_btn.click()
    window.sidebar.newUntitledRequested.emit()

    assert window.stack.currentWidget() is window.main_panel
    assert window.viewer.tabs.count() == 1
    assert window.viewer.tabs.tabText(0) == "Untitled"
    assert window.command_actions["file.new"].shortcut().toString() == "Ctrl+N"
    window.close()


def test_settings_page_theme_choice_routes_to_registry(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    chosen: list[str] = []
    monkeypatch.setattr("rot.app.set_theme", chosen.append)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True

    window.drawer.settings_btn.click()
    window.settings_page.cards["paper"].click()

    assert chosen == ["paper"]
    assert window.settings_page.cards["paper"].isChecked()
    assert window.stack.currentWidget() is window.settings_page
    window.close()


def test_settings_page_font_choice_routes_to_registry(qtbot, tmp_path: Path, monkeypatch):
    from rot.ui import fonts

    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    chosen: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        "rot.app.set_font", lambda area, family, style="": chosen.append((area, family, style))
    )
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True

    target = next(family for family in fonts.available_families() if fonts.styles(family))
    window.settings_page.fontChosen.emit("browser", target, fonts.styles(target)[-1])

    assert chosen and chosen[0][0] == "browser"
    assert chosen[0][1] == target
    assert chosen[0][2] == fonts.styles(target)[-1]
    window.close()


def test_apply_fonts_updates_tree_and_open_editor(qtbot, tmp_path: Path, monkeypatch):
    from rot.ui import fonts

    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    source = tmp_path / "font_test.py"
    source.write_text("value = 1\n", encoding="utf-8")
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.viewer.open_file(source)

    target = next(f for f in fonts.available_families() if f != fonts.family("editor"))
    try:
        fonts.set_choice("editor", target)
        fonts.set_choice("browser", target)
        window.apply_fonts()
        assert window.viewer.editor.font().family() == target
        assert window.sidebar.tree.font().family() == target
    finally:
        fonts.configure()
    window.close()


def test_zoom_commands_scale_and_reset_editor_and_tree(qtbot, tmp_path: Path, monkeypatch):
    from rot.ui import zoom

    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    source = tmp_path / "zoom.py"
    source.write_text("value = 1\n", encoding="utf-8")
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.viewer.open_file(source)
    base_editor = window.viewer.editor.font().pointSizeF()
    base_tree = window.sidebar.tree.font().pointSizeF()

    try:
        assert window.commands.get("view.zoomIn").title == "Zoom In"
        assert window.command_actions["view.zoomIn"].shortcut().toString()
        window.command_actions["view.zoomIn"].trigger()
        assert zoom.factor() == pytest.approx(1.1)
        assert window.viewer.editor.font().pointSizeF() > base_editor
        assert window.sidebar.tree.font().pointSizeF() > base_tree

        window.command_actions["view.zoomOut"].trigger()
        assert zoom.factor() == pytest.approx(1.0)
        window.command_actions["view.zoomIn"].trigger()
        window.command_actions["view.zoomReset"].trigger()
        assert zoom.factor() == 1.0
        assert window.viewer.editor.font().pointSizeF() == base_editor
        assert window.sidebar.tree.font().pointSizeF() == base_tree
    finally:
        zoom.reset()
    window.close()
