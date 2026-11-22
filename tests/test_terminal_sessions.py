from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox, QWidget

from rot.ui.terminal_panel import TerminalPanel
from rot.ui.terminal_workspace import TerminalWorkspace


class _FakeSession(QObject):
    finished = Signal()
    commandStarted = Signal(str)
    commandFinished = Signal(int, float)
    shell_name = "zsh"

    def __init__(self, root):
        super().__init__()
        self.root = Path(root)
        self.cwd = None
        self.running = True
        self.closed = False
        self.resizes = []

    def current_directory(self):
        return self.cwd or self.root

    def resize(self, cols, rows):
        self.resizes.append((cols, rows))

    def close(self):
        self.running = False
        self.closed = True


class _FakeView(QWidget):
    resized = Signal(int, int)
    truncated = Signal()
    linkActivated = Signal(str)
    searchResults = Signal(int)

    def __init__(self, _session, _parent=None):
        super().__init__()
        self.disposed = False
        self.refits = 0
        self.searches = []
        self.search_nexts = []

    def dispose(self):
        self.disposed = True

    def refit(self):
        self.refits += 1

    def clear_screen(self):
        pass

    def search(self, query, backwards=False):
        self.searches.append((query, backwards))
        self.searchResults.emit(1)

    def search_next(self, backwards=False):
        self.search_nexts.append(backwards)
        self.searchResults.emit(2)

    def get_selection(self, callback):
        callback("")

    def get_text(self, callback):
        callback("")


class _FakePopup(QWidget):
    closed = Signal()
    activateRequested = Signal()

    def __init__(self, session, root):
        super().__init__()
        self.session = session
        self.view = _FakeView(session)

    def raise_(self):
        pass

    def show(self):
        pass

    def close(self):
        self.view.dispose()
        self.closed.emit()


class _FakePanel(QWidget):
    toggleRequested = Signal()
    focusRequested = Signal()
    linkActivated = Signal(str)

    def __init__(self, session, _root):
        super().__init__()
        self.session = session
        self.collapsed = False
        self.active = False
        self.shutdown_count = 0

    def set_collapsed(self, collapsed):
        self.collapsed = collapsed

    def set_session_active(self, active):
        self.active = active

    def shutdown(self):
        self.shutdown_count += 1


def test_terminal_sessions_can_be_created_named_switched_and_closed(qtbot, tmp_path: Path):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    first = workspace.sessions[0]
    second = workspace.add_session()

    assert workspace.tabs.count() == 2
    assert workspace.tabs.tabText(0) == "zsh"
    assert workspace.tabs.tabText(1) == "zsh 2"
    assert workspace.tabs.usesScrollButtons()
    assert not workspace.tabs.expanding()
    assert workspace.tabs.tabsClosable()
    assert workspace.tabs.isMovable()
    assert workspace.new_button.accessibleName() == "New terminal session"
    assert workspace.rename_session(1, "Build")
    workspace.tabs.setCurrentIndex(0)
    assert workspace.panel_at(0).active
    assert not workspace.panel_at(1).active

    workspace.confirm_close_session = lambda _entry: False
    second.commandStarted.emit("sleep 5")
    assert not workspace.close_session(1)
    assert second.running
    assert workspace.tabs.count() == 2
    workspace.confirm_close_session = lambda _entry: True
    assert workspace.close_session(1)
    assert second.closed
    assert workspace.tabs.count() == 1
    workspace.shutdown()
    assert first.closed


def test_terminal_confirms_only_while_a_command_is_running(qtbot, tmp_path, monkeypatch):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    close_prompts: list[object] = []
    workspace.confirm_close_session = lambda entry: close_prompts.append(entry) or True

    assert workspace.close_session(0)
    assert close_prompts == []
    assert workspace.tabs.count() == 0

    session = workspace.add_session()
    session.commandStarted.emit("sleep 30")
    assert workspace.groups[0].busy_count() == 1

    prompts: list[bool] = []
    monkeypatch.setattr(
        "rot.ui.terminal_workspace.QMessageBox.question",
        lambda *args, **kwargs: prompts.append(True) or QMessageBox.StandardButton.Close,
    )
    assert workspace.confirm_shutdown()
    assert prompts == [True]

    session.commandFinished.emit(0, 1.0)
    assert workspace.groups[0].busy_count() == 0
    prompts.clear()
    assert workspace.confirm_shutdown()
    assert prompts == []


def test_terminal_workspace_uses_one_compact_header(qtbot, tmp_path: Path):
    from rot.ui.terminal_workspace import TERMINAL_HEADER_HEIGHT

    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)

    assert workspace.header.height() == TERMINAL_HEADER_HEIGHT
    assert workspace.tabs.parent() is workspace.header
    assert workspace.new_button.parent() is workspace.header
    assert workspace.objectName() == "terminalDock"


def test_inactive_terminal_does_not_resize_its_pty(qtbot, tmp_path: Path, monkeypatch):
    from rot.ui import terminal_panel

    monkeypatch.setattr(terminal_panel, "TerminalView", _FakeView)
    monkeypatch.setattr(terminal_panel, "TerminalPopup", _FakePopup)
    session = _FakeSession(tmp_path)
    panel = TerminalPanel(session, tmp_path)
    qtbot.addWidget(panel)

    panel.set_session_active(False)
    panel._resize(panel.view, 100, 30)
    assert session.resizes == []
    panel.set_session_active(True)
    panel._resize(panel.view, 100, 30)
    assert session.resizes == [(100, 30)]


def test_terminal_popout_redocks_without_closing_session(qtbot, tmp_path: Path, monkeypatch):
    from rot.ui import terminal_panel

    monkeypatch.setattr(terminal_panel, "TerminalView", _FakeView)
    monkeypatch.setattr(terminal_panel, "TerminalPopup", _FakePopup)
    session = _FakeSession(tmp_path)
    panel = TerminalPanel(session, tmp_path)
    qtbot.addWidget(panel)
    assert panel.findChild(QWidget, "termHeader") is None

    panel.pop_out()
    popup = panel.popup
    assert popup is not None
    assert popup.session is session
    assert panel.body.currentIndex() == 1
    activated = []
    panel.focusRequested.connect(lambda: activated.append(True))
    popup.activateRequested.emit()
    assert activated == [True]
    popup.close()

    assert panel.popup is None
    assert panel.body.currentIndex() == 0
    assert not session.closed
    panel.shutdown()
    assert panel.view.disposed


def test_terminal_popup_header_is_compact(qtbot, tmp_path: Path, monkeypatch):
    from rot.ui import terminal_popup

    monkeypatch.setattr(terminal_popup, "TerminalView", _FakeView)
    popup = terminal_popup.TerminalPopup(_FakeSession(tmp_path), tmp_path)
    qtbot.addWidget(popup)

    header = popup.findChild(QWidget, "popupHeader")
    assert header is not None
    assert header.height() == 40
    assert header.layout().contentsMargins().top() == 8
    popup.close()


def test_new_and_duplicated_sessions_inherit_the_active_directory(qtbot, tmp_path: Path):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    sub = tmp_path / "pkg"
    sub.mkdir()
    first = workspace.sessions[0]
    first.cwd = sub

    second = workspace.add_session()
    assert second.root == sub

    workspace.rename_session(1, "Build")
    duplicate = workspace.duplicate_session(0)
    assert duplicate.root == sub
    assert workspace.tabs.count() == 3
    assert workspace.tabs.tabText(2) == "zsh copy"
    assert workspace.sessions[1].root == sub
    assert workspace.sessions[2].root == sub
    workspace.shutdown()


def test_shell_integration_reports_command_status_in_the_tab(qtbot, tmp_path: Path):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    session = workspace.sessions[0]

    session.commandStarted.emit("pytest -q")
    session.commandFinished.emit(1, 1.5)
    assert workspace.tabs.tabText(0) == "zsh"
    assert "Last command exited 1 in 1.50s" in workspace.tabs.tabToolTip(0)

    session.commandFinished.emit(0, 0.2)
    assert workspace.tabs.tabText(0) == "zsh"
    assert "Last command exited 0" in workspace.tabs.tabToolTip(0)
    workspace.shutdown()


def test_terminal_links_reach_the_workspace_with_the_session_cwd(qtbot, tmp_path: Path):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    sub = tmp_path / "pkg"
    sub.mkdir()
    workspace.sessions[0].cwd = sub
    received = []
    workspace.linkRequested.connect(lambda text, cwd: received.append((text, cwd)))

    workspace.panel_at(0).linkActivated.emit("main.py:3:4")

    assert received == [("main.py:3:4", str(sub))]
    workspace.shutdown()


def test_terminal_scrollback_round_trips_through_session_state(qtbot, tmp_path: Path):
    import base64

    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    workspace.sessions[0].buffer = b"build output\n"
    states = workspace.session_states()
    assert states[0][2] == base64.b64encode(b"build output\n").decode("ascii")

    restored = TerminalWorkspace(
        tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel
    )
    qtbot.addWidget(restored)
    restored.restore_sessions(states, 0)
    assert restored.sessions[0].restore_scrollback == b"build output\n"
    assert "restored" in restored.tabs.tabToolTip(0).lower()
    workspace.shutdown()
    restored.shutdown()


def test_terminal_workspace_splits_panes_and_prunes_empty_groups(qtbot, tmp_path: Path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QSplitter

    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    workspace.show()
    qtbot.wait(20)
    assert len(workspace.groups) == 1

    second = workspace.split_active(Qt.Orientation.Horizontal)
    assert second is not None
    assert len(workspace.groups) == 2
    assert workspace.active_group is second
    assert second.tabs.count() == 1
    assert len(workspace.sessions) == 2
    root = workspace.groups[0].parentWidget()
    assert isinstance(root, QSplitter)
    assert root.orientation() == Qt.Orientation.Horizontal

    nested = workspace.split_active(Qt.Orientation.Vertical)
    assert nested is not None
    assert len(workspace.groups) == 3
    nested_parent = nested.parentWidget()
    assert isinstance(nested_parent, QSplitter)
    assert nested_parent.orientation() == Qt.Orientation.Vertical

    workspace.confirm_close_session = lambda _entry: True
    assert workspace.close_session(0)
    assert len(workspace.groups) == 2
    assert nested not in workspace.groups
    assert workspace.active_group is not None
    workspace.shutdown()


def test_session_tab_close_icons_follow_hover(qtbot, tmp_path: Path):
    from PySide6.QtWidgets import QTabBar

    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    workspace.add_session()
    group = workspace.groups[0]
    first = group.tabs.tabButton(0, QTabBar.ButtonPosition.RightSide)
    current = group.tabs.tabButton(1, QTabBar.ButtonPosition.RightSide)
    assert first is not None and current is not None
    assert first.icon().isNull()
    assert not current.icon().isNull()

    group._hover_changed(0)
    assert not first.icon().isNull()

    group._hover_changed(-1)
    assert first.icon().isNull()
    assert not current.icon().isNull()
    workspace.shutdown()


def test_terminal_workspace_maximizes_and_restores_a_pane(qtbot, tmp_path: Path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QSplitter

    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    workspace.resize(1100, 420)
    workspace.show()
    qtbot.wait(20)
    workspace.split_active(Qt.Orientation.Horizontal)
    qtbot.wait(10)
    first, second = workspace.groups
    splitter = first.parentWidget()
    assert isinstance(splitter, QSplitter)
    splitter.setSizes([700, 350])
    qtbot.wait(10)
    before = splitter.sizes()

    workspace.toggle_maximized()
    assert workspace._maximized is second
    assert second.isVisible()
    assert first.isHidden()

    workspace.toggle_maximized()
    assert workspace._maximized is None
    assert not first.isHidden()
    assert not second.isHidden()
    assert splitter.sizes() == before
    workspace.shutdown()


def test_terminal_session_cycling_and_close_active(qtbot, tmp_path: Path):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    workspace.add_session()
    workspace.add_session()
    workspace.confirm_close_session = lambda _entry: True

    assert workspace.tabs.currentIndex() == 2
    workspace.prev_session()
    assert workspace.tabs.currentIndex() == 1
    workspace.next_session()
    assert workspace.tabs.currentIndex() == 2
    workspace.next_session()
    assert workspace.tabs.currentIndex() == 0

    assert workspace.close_active_session()
    assert workspace.tabs.count() == 2
    workspace.shutdown()


def test_terminal_group_shows_an_empty_state_after_the_last_close(qtbot, tmp_path: Path):
    workspace = TerminalWorkspace(tmp_path, session_factory=_FakeSession, panel_factory=_FakePanel)
    qtbot.addWidget(workspace)
    workspace.confirm_close_session = lambda _entry: True

    assert workspace.close_active_session()
    assert len(workspace.groups) == 1
    group = workspace.groups[0]
    assert group.tabs.count() == 0
    assert group.body.currentWidget() is group.empty
    workspace.shutdown()


def test_terminal_panel_search_bar_truncation_and_link_forwarding(
    qtbot, tmp_path: Path, monkeypatch
):
    from rot.ui import terminal_panel

    monkeypatch.setattr(terminal_panel, "TerminalView", _FakeView)
    monkeypatch.setattr(terminal_panel, "TerminalPopup", _FakePopup)
    panel = terminal_panel.TerminalPanel(_FakeSession(tmp_path), tmp_path)
    qtbot.addWidget(panel)
    links = []
    panel.linkActivated.connect(links.append)

    assert panel.search_bar.isHidden()
    panel.show_search()
    assert not panel.search_bar.isHidden()
    panel.search_input.setText("needle")
    panel._search_run(False)
    assert panel.view.searches == [("needle", False)]
    assert panel.search_status.text() == "1 match"
    panel._search_run(False)
    assert panel.view.search_nexts == [False]
    assert panel.search_status.text() == "2 matches"
    panel.hide_search()
    assert panel.search_bar.isHidden()

    panel.view.truncated.emit()
    assert not panel.truncation_label.isHidden()
    panel.view.linkActivated.emit("src/main.py:2")
    assert links == ["src/main.py:2"]
    panel.shutdown()


class _OptionSession(_FakeSession):
    def __init__(self, root, **options):
        super().__init__(root)
        self.options = options


class _OptionPanel(_FakePanel):
    def __init__(self, session, root):
        super().__init__(session, root)
        self.display_options = []
        self.text_scales = []

    def apply_display_options(self, cursor_style, scrollback, line_height, copy_on_select):
        self.display_options.append(
            (cursor_style, scrollback, line_height, copy_on_select)
        )

    def apply_text_scale(self, size, line_height):
        self.text_scales.append((size, line_height))


def test_terminal_preferences_reach_new_sessions_and_existing_panels(
    qtbot, tmp_path: Path
):
    workspace = TerminalWorkspace(
        tmp_path, session_factory=_OptionSession, panel_factory=_OptionPanel
    )
    qtbot.addWidget(workspace)
    original = workspace.sessions[0]

    workspace.configure_sessions("/bin/zsh", "ROT_TEST=1", False)
    workspace.set_confirm_enabled(False)
    created = workspace.add_session()
    workspace.apply_display_options("block", 1234, 1.2, True)
    workspace.apply_text_scale(12.5, 1.2)

    assert original.options == {}
    assert created.options == {
        "shell": "/bin/zsh",
        "environment": "ROT_TEST=1",
        "shell_integration": False,
    }
    assert not workspace.groups[0].confirm_enabled
    for index in range(workspace.tabs.count()):
        panel = workspace.panel_at(index)
        assert panel.display_options == [("block", 1234, 1.2, True)]
        assert panel.text_scales == [(12.5, 1.2)]
