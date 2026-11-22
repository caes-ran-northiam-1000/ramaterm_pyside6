from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from rot.core.git_cli import GitStatus, parse_status
from rot.ui.git_page import GitPage
from rot.ui.main import MainWindow


def _status() -> GitStatus:
    return parse_status(
        b"# branch.oid abc\0# branch.head main\0# branch.upstream origin/main\0"
        b"# branch.ab +2 -1\0"
        b"1 .M N... 100644 100644 100644 aaaa bbbb src/main.py\0"
        b"? notes.txt\0"
    )


class _CwdSession(QObject):
    finished = Signal()
    commandStarted = Signal(str)
    commandFinished = Signal(int, float)
    shell_name = "zsh"

    def __init__(self, root):
        super().__init__()
        self.root = Path(root)
        self.running = True
        self.closed = False

    def current_directory(self):
        return self.root

    def close(self):
        self.running = False
        self.closed = True


class _FakePanel(QWidget):
    toggleRequested = Signal()
    focusRequested = Signal()

    def __init__(self, session, _root):
        super().__init__()
        self.session = session

    def set_collapsed(self, _collapsed):
        pass

    def set_session_active(self, _active):
        pass

    def shutdown(self):
        pass


def test_git_page_renders_status(qtbot, tmp_path: Path):
    page = GitPage(tmp_path)
    qtbot.addWidget(page)

    page._on_status(_status())

    assert page.branch_label.text() == "main"
    assert "2 ahead" in page.sync_label.text()
    assert "1 behind" in page.sync_label.text()
    assert page.tree.topLevelItemCount() == 2
    assert page.tree.topLevelItem(0).text(1) == "src/main.py"
    assert page.tree.topLevelItem(1).text(0) == "?"
    assert page.commit_button.isEnabled()
    assert page.stage_button.isEnabled()
    page.shutdown()


def test_git_page_disables_actions_outside_repository(qtbot, tmp_path: Path):
    page = GitPage(tmp_path)
    qtbot.addWidget(page)

    page._on_status(GitStatus(is_repo=False))

    assert page.branch_label.text() == "Not a Git repository"
    assert not page.commit_button.isEnabled()
    assert not page.diff_button.isEnabled()
    assert page.tree.topLevelItemCount() == 0
    page.shutdown()


def test_git_refresh_setting_controls_timer_and_executable(
    qtbot, tmp_path: Path, monkeypatch
):
    page = GitPage(tmp_path)
    qtbot.addWidget(page)
    monkeypatch.setattr(page, "refresh", lambda: None)
    page.show()
    qtbot.wait(20)

    assert page.timer.isActive()
    page.configure("", 0)
    assert page._refresh_seconds == 0
    assert not page.timer.isActive()
    assert page.adapter._command == ""

    page.configure("", 5)
    assert page._refresh_seconds == 5
    assert page.timer.interval() == 5000
    assert page.timer.isActive()

    executable = tmp_path / "git"
    executable.write_text("#!/bin/sh\n", encoding="utf-8")
    executable.chmod(0o755)
    page.configure(str(executable), 0)
    assert page.adapter._command == str(executable)
    assert not page.timer.isActive()
    page.shutdown()


def test_new_branch_rejects_option_like_names(qtbot, tmp_path: Path, monkeypatch):
    page = GitPage(tmp_path)
    qtbot.addWidget(page)
    monkeypatch.setattr(
        "rot.ui.git_page.QMessageBox.warning", lambda *args, **kwargs: None
    )

    with qtbot.waitSignal(page.adapter.actionFinished, timeout=1000) as blocker:
        page.adapter.create_branch("--force")

    assert blocker.args[1] is False
    assert "valid branch" in blocker.args[2]
    page.shutdown()


def test_window_git_status_reaches_drawer_and_header(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _CwdSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.git_page.refresh = lambda: None

    window._on_git_status(_status())

    assert not window.git_chip.isHidden()
    assert "main" in window.git_chip.text()
    assert "2 changed" in window.git_chip.text()
    assert not window.sidebar.git_button.isHidden()
    assert "main" in window.sidebar.git_button.text()

    window.open_git_page()

    assert window.stack.currentWidget() is window.git_page
    assert window.page_title.text() == "Git"

    window.sidebar.gitCommitRequested.emit()
    assert window.stack.currentWidget() is window.git_page

    window.sidebar.fileSearchRequested.emit()
    assert window.sidebar.file_search_active
    assert not window.file_search_popup.isHidden()

    window.open_git_page()
    assert not window.sidebar.file_search_active
    assert window.file_search_popup.isHidden()
    window.close()
