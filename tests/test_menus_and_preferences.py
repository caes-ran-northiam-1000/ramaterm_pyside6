from pathlib import Path

from PySide6.QtCore import QDir, QObject, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget

from rot.core.git_cli import GitStatus
from rot.core.settings import Settings
from rot.ui.main import MainWindow


class _FakeSession(QObject):
    finished = Signal()
    shell_name = "test shell"

    def __init__(self, _root, **_options):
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


def _window(qtbot, tmp_path: Path, monkeypatch) -> MainWindow:
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    return window


def test_menu_bar_exposes_standard_roles_and_routes_settings(qtbot, tmp_path, monkeypatch):
    window = _window(qtbot, tmp_path, monkeypatch)
    bar = window.menuBar()

    assert window.command_actions["app.about"].menuRole() == QAction.MenuRole.AboutRole
    assert (
        window.command_actions["app.settings"].menuRole()
        == QAction.MenuRole.PreferencesRole
    )
    assert (
        window.command_actions["view.toggleTerminal"].shortcut().toString()
        == "Ctrl+`"
    )
    assert [action.text() for action in bar.actions()] == [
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
    services = window.findChild(QWidget, "servicesMenu")
    assert services is not None and services.objectName() == "servicesMenu"

    window.command_actions["app.settings"].trigger()

    assert window.stack.currentWidget() is window.settings_page
    assert window.page_title.text() == "Settings"


def test_menu_new_window_and_open_recent_use_window_registry(
    qtbot, tmp_path, monkeypatch
):
    from rot import app as registry

    window = _window(qtbot, tmp_path, monkeypatch)
    opened = []
    monkeypatch.setattr(registry, "open_window", lambda root, *a: opened.append(root))
    existing = tmp_path / "recent-project"
    existing.mkdir()
    missing = tmp_path / "missing-project"
    monkeypatch.setattr(registry, "recent_projects", lambda: (str(existing), str(missing)))
    monkeypatch.setattr(registry, "persistence_enabled", lambda: True)

    window.command_actions["window.new"].trigger()
    assert opened == [window.root]

    window._populate_recent_menu()
    recent_actions = [
        action for action in window._recent_menu.actions() if action.text() == str(existing)
    ]
    assert len(recent_actions) == 1
    assert all(action.text() != str(missing) for action in window._recent_menu.actions())
    recent_actions[0].trigger()
    assert opened[-1] == existing

    window.commands.refresh_actions()
    assert window.command_actions["file.clearRecent"].isEnabled()


def test_commands_expose_enablement_reasons_until_context_exists(
    qtbot, tmp_path, monkeypatch
):
    window = _window(qtbot, tmp_path, monkeypatch)
    window.commands.refresh_actions()

    assert not window.command_actions["file.save"].isEnabled()
    assert (
        window.command_actions["file.save"].toolTip()
        == "Open a file in the editor first."
    )
    assert window.commands.disabled_reason("editor.checkRuff") == (
        "Open a saved file to check it with Ruff."
    )
    assert window.commands.disabled_reason("git.show") == (
        "This project is not a Git repository."
    )
    assert window.commands.disabled_reason("file.clearRecent") == (
        "There are no recent projects to clear."
    )
    assert not window.command_actions["file.clearRecent"].isEnabled()

    source = tmp_path / "main.py"
    source.write_text("value = 1\n", encoding="utf-8")
    window.sidebar.fileActivated.emit(str(source))
    window.commands.refresh_actions()

    assert window.command_actions["file.save"].isEnabled()
    assert window.command_actions["file.save"].statusTip() == ""

    window._on_git_status(GitStatus(is_repo=True, branch="main"))
    window.commands.refresh_actions()

    assert window.command_actions["git.show"].isEnabled()


def test_apply_preferences_updates_editor_terminal_search_git_and_bindings(
    qtbot, tmp_path, monkeypatch
):
    window = _window(qtbot, tmp_path, monkeypatch)
    window.commands.set_overrides({})
    settings = Settings(
        show_hidden_files=True,
        terminal_shell="/bin/zsh",
        terminal_environment="ROT_TEST=1",
        terminal_shell_integration=False,
        confirm_terminal_close=False,
        terminal_cursor_style="block",
        terminal_scrollback=1234,
        terminal_line_height=1.2,
        terminal_copy_on_select=True,
        terminal_font_size=12.5,
        terminal_dock_position="right",
        search_includes="*.py",
        search_excludes="build",
        git_executable="/custom/git",
        git_refresh_seconds=0,
        keybindings={"file.save": "Ctrl+Alt+S"},
    )

    window.apply_preferences(settings)

    assert window.viewer._settings is settings
    assert window.sidebar.model.filter() & QDir.Filter.Hidden
    assert window.search_page.include_input.text() == "*.py"
    assert window.search_page.exclude_input.text() == "build"
    assert window.git_page.adapter._command == "/custom/git"
    assert window.git_page._refresh_seconds == 0
    assert not window.git_page.timer.isActive()
    assert window.workspace.orientation() == Qt.Orientation.Horizontal
    workspace = window.terminal_workspace
    assert workspace._session_options == {
        "shell": "/bin/zsh",
        "environment": "ROT_TEST=1",
        "shell_integration": False,
    }
    assert workspace.groups[0]._session_options == workspace._session_options
    assert not workspace.groups[0].confirm_enabled
    assert (
        window.command_actions["file.save"].shortcut().toString()
        == "Ctrl+Alt+S"
    )
    assert (
        window.settings_page._binding_editors["file.save"]
        .keySequence()
        .toString()
        == "Ctrl+Alt+S"
    )
