from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QRect, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QInputDialog,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QToolButton,
    QVBoxLayout,
)

from rot.core.commands import Command, CommandRegistry
from rot.core.logging import get_logger, log_directory
from rot.core.rg import FileIndex
from rot.core.session import TerminalState, WindowState
from rot.core.settings import Settings, SettingsValidationError
from rot.core.terminal_links import is_web_url, resolve_local_link
from rot.theme import active_theme
from rot.ui import fonts, shell, zoom
from rot.ui.git_page import GitPage
from rot.ui.icons import tint
from rot.ui.search_page import SearchPage
from rot.ui.search_popup import FileSearchPopup, SearchPopover
from rot.ui.sidebar import Sidebar
from rot.ui.terminal_workspace import TerminalWorkspace
from rot.ui.viewer import Viewer


class MainWindow(shell.MainWindow):
    """Project tools hosted inside the animated drawer shell."""

    closed = Signal(object)

    def __init__(
        self,
        root: Path,
        restore: WindowState | None = None,
        settings: Settings | None = None,
    ):
        super().__init__()
        from rot import app as registry

        self.root = root.resolve()
        self._settings = settings or registry.current_settings()
        self._window_id = restore.window_id if restore is not None else uuid4().hex
        self._closing_state: WindowState | None = None
        self.recovery_store = None
        self.setWindowTitle(self.root.name)
        self.setWindowFilePath(str(self.root))
        header_layout = self.header_layout  # shell-owned; Back/Appearance live first

        self.sidebar = Sidebar(self.root)
        self.sidebar.setMinimumWidth(0)
        self.sidebar.toggle_button.hide()
        self.sidebar._header_layout.removeWidget(self.sidebar.toggle_button)
        self.sidebar.header.hide()
        self.sidebar._header_layout.removeWidget(self.sidebar.search_button)
        header_layout.addWidget(
            self.sidebar.search_button, 0, Qt.AlignmentFlag.AlignVCenter
        )
        drawer_layout = QVBoxLayout(self.drawer.body)
        drawer_layout.setContentsMargins(6, 6, 6, 6)
        drawer_layout.setSpacing(0)
        drawer_layout.addWidget(self.sidebar)

        self.viewer = Viewer(self.root)
        header_layout.insertWidget(2, self.viewer.tabs)
        header_divider = QFrame()
        header_divider.setObjectName("headerDivider")
        header_divider.setFixedSize(1, 18)
        header_layout.insertWidget(3, header_divider, 0, Qt.AlignmentFlag.AlignVCenter)

        self.terminal_btn = QToolButton()
        self.terminal_btn.setObjectName("icon")
        self.terminal_btn.setCheckable(True)
        self.terminal_btn.setChecked(False)
        tint(self.terminal_btn, "terminal")
        self.terminal_btn.setIconSize(QSize(16, 16))
        self.terminal_btn.setFixedSize(30, 30)
        self.terminal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.terminal_btn.setAccessibleName("Toggle terminal panel")
        self.terminal_btn.setToolTip("Show terminal (⌘`)")
        self.terminal_btn.clicked.connect(self.toggle_terminal)
        header_layout.addWidget(self.terminal_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.git_chip = QPushButton("Git")
        self.git_chip.setObjectName("pill")
        self.git_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.git_chip.setToolTip("Show Git changes (⌘⇧G)")
        self.git_chip.hide()
        self.git_chip.clicked.connect(self.open_git_page)
        header_layout.insertWidget(
            header_layout.count() - 1, self.git_chip, 0, Qt.AlignmentFlag.AlignVCenter
        )

        self._workspace_header_widgets = [
            self.viewer.tabs,
            header_divider,
            self.sidebar.search_button,
            self.git_chip,
            self.terminal_btn,
        ]
        self.terminal_workspace = TerminalWorkspace(self.root)
        self.terminal_workspace.linkRequested.connect(self._open_terminal_link)
        self.panel = self.terminal_workspace
        self.search_page = SearchPage(self.root, self)
        self.search_page.resultActivated.connect(self._open_search_result)
        self.search_page.replaceApplied.connect(lambda _summary: self.git_page.refresh())
        self.git_page = GitPage(self.root, self)
        self.stack.addWidget(self.git_page)
        self.git_page.statusChanged.connect(self._on_git_status)
        self._file_index = FileIndex(self.root, self)

        self.content_search_popup = SearchPopover("Search", self.search_page, self.right)
        self.content_search_popup.closed.connect(self._close_content_search)
        self.file_search_popup = FileSearchPopup(self.right)
        self.file_search_popup.changed.connect(self._queue_file_search)
        self.file_search_popup.openRequested.connect(self._open_file_search_result)
        self.file_search_popup.stepRequested.connect(self.sidebar.step_file_results)
        self.file_search_popup.closed.connect(self._close_file_search)
        self._pending_file_query: tuple[str, bool, bool, bool] | None = None
        self._file_search_timer = QTimer(self)
        self._file_search_timer.setSingleShot(True)
        self._file_search_timer.setInterval(90)
        self._file_search_timer.timeout.connect(self._apply_file_search)

        self._saved_workspace_sizes = [560, 260]
        self._git_is_repo = False
        self.commands = CommandRegistry()
        self.command_actions = {}

        workspace_layout = QVBoxLayout(self.main_panel)
        workspace_layout.setContentsMargins(4, 2, 8, 8)
        workspace_layout.setSpacing(0)
        self.workspace = QSplitter(Qt.Orientation.Vertical)
        self.workspace.setObjectName("workspaceSplitter")
        self.workspace.setChildrenCollapsible(False)
        self.workspace.addWidget(self.viewer)
        self.workspace.addWidget(self.terminal_workspace)
        self.workspace.setSizes(self._saved_workspace_sizes)
        self.workspace.setStretchFactor(0, 1)
        workspace_layout.addWidget(self.workspace)
        self._terminal_visible = False
        self.terminal_workspace.hide()

        self._register_commands()
        self.viewer.tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.viewer.tabs.customContextMenuRequested.connect(self._editor_tab_menu)
        self.sidebar.toggleRequested.connect(self.toggle)
        self.sidebar.fileActivated.connect(lambda value: self._open_file(Path(value)))
        self.sidebar.newUntitledRequested.connect(self.new_untitled_file)
        self.sidebar.searchRequested.connect(self.viewer.show_find)
        self.sidebar.fileSearchRequested.connect(self.open_file_search)
        self.sidebar.pathTrashed.connect(self._on_trashed)
        self.sidebar.pathRenamed.connect(self._on_renamed)
        self.sidebar.pathTrashed.connect(lambda _path: self._file_index.mark_stale())
        self.sidebar.pathRenamed.connect(
            lambda _old, _new: self._file_index.mark_stale()
        )
        self.sidebar.pathTrashed.connect(lambda _path: self.git_page.refresh())
        self.sidebar.pathRenamed.connect(lambda *_args: self.git_page.refresh())
        self.sidebar.gitRequested.connect(self.open_git_page)
        self.sidebar.gitCommitRequested.connect(self._git_commit_from_drawer)
        self.sidebar.gitSyncRequested.connect(self._git_sync_from_drawer)
        self.sidebar.gitNewBranchRequested.connect(self.git_page.prompt_new_branch)
        self.sidebar.gitSwitchBranchRequested.connect(self.git_page.switch_branch)
        self.sidebar.gitPullRequested.connect(self.git_page.adapter.pull)
        self.sidebar.gitPushRequested.connect(self.git_page.adapter.push)
        self.sidebar.gitInitRequested.connect(self._git_init)
        self.sidebar.gitBranchesRequested.connect(self.git_page.adapter.branches)
        self.git_page.branchesChanged.connect(self.sidebar.set_git_branches)
        self.viewer.saved.connect(lambda _path: self.git_page.refresh())
        self.sidebar.beforeTrash = self._confirm_trash
        self.settingsShown.connect(self._hide_workspace_header)
        self.workspaceShown.connect(self._show_workspace_header)
        self.themeRequested.connect(self._choose_theme)
        self.settings_page.fontChosen.connect(self._choose_font)
        self.settings_page.set_active(active_theme())
        self.apply_fonts()
        self.apply_zoom()

        self._session_timer = QTimer(self)
        self._session_timer.setSingleShot(True)
        self._session_timer.setInterval(900)
        self._session_timer.timeout.connect(self._persist_session)
        self.viewer.tabs.currentChanged.connect(self._mark_session_dirty)
        self.viewer.tabs.tabMoved.connect(self._mark_session_dirty)
        self.terminal_workspace.sessionChanged.connect(self._mark_session_dirty)
        self.workspace.splitterMoved.connect(self._mark_session_dirty)
        self.shell_splitter.splitterMoved.connect(self._mark_session_dirty)

        self._recovery_timer = QTimer(self)
        self._recovery_timer.setSingleShot(True)
        self._recovery_timer.setInterval(700)
        self._recovery_timer.timeout.connect(self._snapshot_recovery)

        if restore is not None:
            self.apply_window_state(restore)
        self.settings_page.settingsChanged.connect(self._settings_changed)
        self.settings_page.keybindingsChanged.connect(self._keybindings_changed)
        self.settings_page.set_commands(self.commands)
        self._build_menu_bar()
        self.apply_preferences(self._settings)
        if restore is None:
            self.apply_startup_layout()
        self.commands.refresh_actions()
        self.viewer.documentChanged.connect(self.commands.refresh_actions)
        self.viewer.documentChanged.connect(self._recovery_timer.start)
        self.git_page.refresh()

    def _snapshot_recovery(self) -> None:
        if self.recovery_store is None:
            return
        self._recovery_timer.stop()
        try:
            self.recovery_store.replace_window(
                self._window_id, str(self.root), self.viewer.recovery_drafts()
            )
        except OSError:
            pass

    def _mark_session_dirty(self, *_args) -> None:
        self._session_timer.start()

    @property
    def window_id(self) -> str:
        return self._window_id

    def _persist_session(self) -> None:
        from rot import app

        app.save_sessions()

    def window_state(self) -> WindowState:
        geometry = None
        if not self.isMinimized():
            frame = self.frameGeometry()
            geometry = (frame.x(), frame.y(), frame.width(), frame.height())
        if self._terminal_visible:
            sizes = self.workspace.sizes()
            if len(sizes) > 1 and sizes[1] > 1:
                self._saved_workspace_sizes = list(sizes)
        editor_sizes = (
            max(1, self._saved_workspace_sizes[0]),
            max(1, self._saved_workspace_sizes[1]),
        )
        terminals = tuple(
            TerminalState(name=name, cwd=cwd, scrollback=scrollback)
            for name, cwd, scrollback in self.terminal_workspace.session_states()
        )
        tabs = self.terminal_workspace.tabs
        active_terminal = max(0, tabs.currentIndex()) if tabs is not None else 0
        return WindowState(
            root=str(self.root),
            window_id=self._window_id,
            geometry=geometry,
            drawer_width=self.expanded_width,
            drawer_expanded=self.expanded,
            terminal_visible=self._terminal_visible,
            editor_sizes=editor_sizes,
            tabs=self.viewer.tab_states(),
            active_tab=self.viewer.active_path(),
            terminals=terminals,
            active_terminal=active_terminal,
        )

    def apply_window_state(self, state: WindowState) -> None:
        self._session_timer.stop()
        if state.geometry is not None:
            x, y, width, height = state.geometry
            rect = QRect(x, y, width, height)
            on_screen = any(
                screen.availableGeometry().intersects(rect)
                for screen in QGuiApplication.screens()
            )
            if on_screen:
                self.setGeometry(rect)
        self.set_drawer_state(state.drawer_width, state.drawer_expanded)
        self.viewer.restore_tabs(state.tabs, state.active_tab)
        self._saved_workspace_sizes = list(state.editor_sizes)
        self.workspace.setSizes(self._saved_workspace_sizes)
        if state.terminals:
            self.terminal_workspace.restore_sessions(
                tuple(
                    (terminal.name, terminal.cwd, terminal.scrollback)
                    for terminal in state.terminals
                ),
                state.active_terminal,
            )
        if state.terminal_visible != self._terminal_visible:
            self.toggle_terminal()
        self._session_timer.stop()

    def _hide_workspace_header(self) -> None:
        for widget in self._workspace_header_widgets:
            widget.hide()

    def _show_workspace_header(self) -> None:
        for widget in self._workspace_header_widgets:
            widget.show()
        self.git_chip.setVisible(self._git_is_repo)

    def _choose_theme(self, name: str) -> None:
        from rot import app as registry

        registry.set_theme(name)
        self.settings_page.set_active(name)

    def _choose_font(self, area: str, family: str, style: str) -> None:
        from rot import app as registry

        registry.set_font(area, family, style)

    def apply_fonts(self) -> None:
        self.sidebar.set_font_choice(fonts.choice("browser"))
        self.viewer.apply_fonts()
        self.terminal_workspace.apply_fonts()
        self.settings_page.set_fonts(fonts.current())

    def apply_zoom(self) -> None:
        self.sidebar.apply_zoom()
        self.viewer.apply_zoom()
        self.terminal_workspace.apply_zoom()

    def _has_editor(self) -> bool:
        return self.viewer.editor is not None

    def _has_document(self) -> bool:
        return self.viewer.path is not None

    @staticmethod
    def _editor_reason() -> str:
        return "Open a file in the editor first."

    def _git_reason(self) -> str:
        return "This project is not a Git repository."

    def _has_recent(self) -> bool:
        from rot import app as registry

        return registry.persistence_enabled() and bool(registry.recent_projects())

    def _has_repo(self) -> bool:
        return self._git_is_repo

    def _ruff_reason(self) -> str:
        return "Open a saved file to check it with Ruff."

    def _recent_reason(self) -> str:
        return "There are no recent projects to clear."

    def _register_commands(self) -> None:
        commands = (
            ("file.new", "New File", QKeySequence.StandardKey.New, self.new_untitled_file),
            ("file.save", "Save", QKeySequence.StandardKey.Save, self.viewer.save),
            ("file.reload", "Reload from Disk", "Ctrl+Shift+R", self.viewer.reload),
            (
                "editor.checkRuff",
                "Check File with Ruff",
                None,
                self.viewer.check_diagnostics,
            ),
            ("window.new", "New Window", "Ctrl+Shift+N", self.new_window),
            ("file.openFolder", "Open Folder…", "Ctrl+O", self.open_folder),
            ("file.closeWindow", "Close Window", "Ctrl+W", self.close),
            ("edit.find", "Find", QKeySequence.StandardKey.Find, self.viewer.show_find),
            ("edit.replace", "Find and Replace", "Ctrl+H", self.viewer.show_replace),
            ("edit.findNext", "Find Next", "F3", self.viewer.find_next),
            ("edit.gotoLine", "Go to Line…", "Ctrl+G", self.viewer.goto_line),
            (
                "edit.findInProject",
                "Search in Project…",
                "Ctrl+Shift+F",
                self.open_search_page,
            ),
            (
                "project.replace",
                "Replace in Project…",
                "Ctrl+Shift+H",
                self.focus_project_replace,
            ),
            ("file.quickOpen", "Quick Open…", "Ctrl+P", self.quick_open),
            ("git.show", "Git Changes", "Ctrl+Shift+G", self.open_git_page),
            (
                "view.commandPalette",
                "Command Palette…",
                "Ctrl+Shift+P",
                self.command_palette,
            ),
            (
                "edit.reopenClosed",
                "Reopen Closed Tab",
                "Ctrl+Shift+T",
                self.viewer.reopen_closed_tab,
            ),
            ("file.closeOthers", "Close Other Tabs", None, self.viewer.close_others),
            (
                "file.closeRight",
                "Close Tabs to the Right",
                None,
                self.viewer.close_tabs_to_right,
            ),
            (
                "view.toggleSidebar",
                "Toggle File Drawer",
                "Ctrl+B",
                self.toggle,
            ),
            ("view.toggleTerminal", "Toggle Terminal", "Ctrl+`", self.toggle_terminal),
            ("terminal.newSession", "New Terminal Session", "Ctrl+Shift+`", self.new_terminal),
            (
                "terminal.splitRight",
                "Split Terminal Right",
                "Ctrl+D",
                lambda: self.split_terminal(Qt.Orientation.Horizontal),
            ),
            (
                "terminal.splitDown",
                "Split Terminal Down",
                "Ctrl+Shift+D",
                lambda: self.split_terminal(Qt.Orientation.Vertical),
            ),
            (
                "terminal.maximize",
                "Maximize Terminal Pane",
                "Ctrl+Shift+Return",
                self.maximize_terminal,
            ),
            ("terminal.closeSession", "Close Terminal Session", "Ctrl+Alt+W", self.close_terminal),
            ("terminal.find", "Find in Terminal", "Ctrl+Alt+F", self.find_in_terminal),
            (
                "terminal.nextSession",
                "Next Terminal Session",
                "Ctrl+PgDown",
                self.terminal_workspace.next_session,
            ),
            (
                "terminal.prevSession",
                "Previous Terminal Session",
                "Ctrl+PgUp",
                self.terminal_workspace.prev_session,
            ),
            (
                "terminal.nextPane",
                "Focus Next Terminal Pane",
                "Ctrl+Alt+]",
                self.terminal_workspace.focus_next_group,
            ),
            (
                "terminal.prevPane",
                "Focus Previous Terminal Pane",
                "Ctrl+Alt+[",
                self.terminal_workspace.focus_prev_group,
            ),
            ("terminal.clear", "Clear Terminal", None, self.terminal_workspace.clear_screen),
            (
                "terminal.copy",
                "Copy Terminal Selection",
                None,
                self.terminal_workspace.copy_selection,
            ),
            ("terminal.save", "Save Terminal Text…", None, self.terminal_workspace.save_text),
            ("terminal.popOut", "Pop Out Terminal", None, self.terminal_workspace.pop_out),
            ("view.zoomIn", "Zoom In", QKeySequence.StandardKey.ZoomIn, self.zoom_in),
            ("view.zoomOut", "Zoom Out", QKeySequence.StandardKey.ZoomOut, self.zoom_out),
            ("view.zoomReset", "Actual Size", "Ctrl+0", self.zoom_reset),
            ("window.minimize", "Minimize", "Ctrl+M", self.showMinimized),
            ("window.zoom", "Zoom", None, self._toggle_zoom),
            ("window.fullScreen", "Toggle Full Screen", "Ctrl+Meta+F", self._toggle_full_screen),
            ("window.bringAllToFront", "Bring All to Front", None, self._bring_all_to_front),
            ("app.settings", "Settings…", "Ctrl+,", self.open_settings),
            ("app.about", "About Rama Open Terminal", None, self.show_about),
            ("help.notices", "Third-Party Notices", None, self.show_notices),
            ("help.revealLogs", "Reveal Logs", None, self.reveal_logs),
            ("file.clearRecent", "Clear Recent Projects", None, self.clear_recent),
        )
        editor_state = {
            "file.save",
            "file.reload",
            "editor.checkRuff",
            "edit.find",
            "edit.replace",
            "edit.findNext",
            "edit.gotoLine",
            "file.closeOthers",
            "file.closeRight",
        }
        for command_id, title, shortcut, handler in commands:
            enabled = None
            reason = None
            if command_id in editor_state:
                enabled = self._has_editor
                reason = self._editor_reason
            if command_id == "editor.checkRuff":
                enabled = self._has_document
                reason = self._ruff_reason
            elif command_id == "git.show":
                enabled = self._has_repo
                reason = self._git_reason
            elif command_id == "file.clearRecent":
                enabled = self._has_recent
                reason = self._recent_reason
            self.commands.register(
                Command(command_id, title, handler, shortcut, enabled, reason)
            )
        self.commands.set_overrides(self._settings.keybindings)
        for command_id, _title, _shortcut, _handler in commands:
            action = self.commands.create_action(command_id, self)
            if command_id == "view.zoomIn":
                action.setShortcuts(
                    [QKeySequence(QKeySequence.StandardKey.ZoomIn), QKeySequence("Ctrl+=")]
                )
            self.addAction(action)
            self.command_actions[command_id] = action

    def _add_standard(
        self, menu: QMenu, text: str, shortcut: QKeySequence.StandardKey, method: str
    ) -> QAction:
        action = QAction(text, self)
        action.setShortcut(shortcut)
        action.triggered.connect(lambda: self._invoke_focused(method))
        menu.addAction(action)
        return action

    @staticmethod
    def _invoke_focused(method: str) -> None:
        widget = QApplication.focusWidget()
        handler = getattr(widget, method, None) if widget is not None else None
        if callable(handler):
            handler()

    def _build_menu_bar(self) -> None:
        bar = self.menuBar()
        bar.setNativeMenuBar(True)
        bar.setAccessibleName("Application menu")

        app_menu = bar.addMenu("Rama Open Terminal")
        app_menu.setAccessibleName("Application menu")
        app_menu.addAction(self.command_actions["app.about"])
        self.command_actions["app.about"].setMenuRole(QAction.MenuRole.AboutRole)
        app_menu.addAction(self.command_actions["app.settings"])
        self.command_actions["app.settings"].setMenuRole(QAction.MenuRole.PreferencesRole)
        app_menu.addSeparator()
        services = app_menu.addMenu("Services")
        services.setObjectName("servicesMenu")
        app_menu.addSeparator()
        hide = QAction("Hide Rama Open Terminal", self)
        hide.setShortcut(QKeySequence("Ctrl+H"))
        hide.triggered.connect(self.hide)
        app_menu.addAction(hide)
        quit_action = QAction("Quit Rama Open Terminal", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(QApplication.quit)
        quit_action.setMenuRole(QAction.MenuRole.QuitRole)
        app_menu.addAction(quit_action)

        file_menu = bar.addMenu("File")
        file_menu.addAction(self.command_actions["file.new"])
        file_menu.addAction(self.command_actions["window.new"])
        file_menu.addAction(self.command_actions["file.openFolder"])
        self._recent_menu = file_menu.addMenu("Open Recent")
        self._recent_menu.aboutToShow.connect(self._populate_recent_menu)
        file_menu.addSeparator()
        file_menu.addAction(self.command_actions["file.save"])
        file_menu.addAction(self.command_actions["file.reload"])
        file_menu.addAction(self.command_actions["editor.checkRuff"])
        file_menu.addSeparator()
        file_menu.addAction(self.command_actions["file.closeWindow"])

        edit_menu = bar.addMenu("Edit")
        self._add_standard(edit_menu, "Undo", QKeySequence.StandardKey.Undo, "undo")
        self._add_standard(edit_menu, "Redo", QKeySequence.StandardKey.Redo, "redo")
        edit_menu.addSeparator()
        self._add_standard(edit_menu, "Cut", QKeySequence.StandardKey.Cut, "cut")
        self._add_standard(edit_menu, "Copy", QKeySequence.StandardKey.Copy, "copy")
        self._add_standard(edit_menu, "Paste", QKeySequence.StandardKey.Paste, "paste")
        self._add_standard(
            edit_menu, "Select All", QKeySequence.StandardKey.SelectAll, "selectAll"
        )
        edit_menu.addSeparator()
        edit_menu.addAction(self.command_actions["edit.find"])
        edit_menu.addAction(self.command_actions["edit.findNext"])
        edit_menu.addAction(self.command_actions["edit.replace"])
        edit_menu.addAction(self.command_actions["edit.gotoLine"])

        view_menu = bar.addMenu("View")
        view_menu.addAction(self.command_actions["view.toggleSidebar"])
        view_menu.addAction(self.command_actions["view.toggleTerminal"])
        view_menu.addSeparator()
        view_menu.addAction(self.command_actions["view.zoomIn"])
        view_menu.addAction(self.command_actions["view.zoomOut"])
        view_menu.addAction(self.command_actions["view.zoomReset"])
        view_menu.addSeparator()
        view_menu.addAction(self.command_actions["window.fullScreen"])

        navigate_menu = bar.addMenu("Navigate")
        navigate_menu.addAction(self.command_actions["file.quickOpen"])
        navigate_menu.addAction(self.command_actions["edit.findInProject"])
        navigate_menu.addAction(self.command_actions["project.replace"])
        navigate_menu.addAction(self.command_actions["view.commandPalette"])
        navigate_menu.addSeparator()
        navigate_menu.addAction(self.command_actions["edit.reopenClosed"])

        git_menu = bar.addMenu("Git")
        git_menu.addAction(self.command_actions["git.show"])

        terminal_menu = bar.addMenu("Terminal")
        terminal_menu.addAction(self.command_actions["terminal.newSession"])
        terminal_menu.addSeparator()
        terminal_menu.addAction(self.command_actions["terminal.splitRight"])
        terminal_menu.addAction(self.command_actions["terminal.splitDown"])
        terminal_menu.addAction(self.command_actions["terminal.maximize"])
        terminal_menu.addAction(self.command_actions["terminal.closeSession"])
        terminal_menu.addSeparator()
        terminal_menu.addAction(self.command_actions["terminal.find"])
        terminal_menu.addSeparator()
        terminal_menu.addAction(self.command_actions["terminal.copy"])
        terminal_menu.addAction(self.command_actions["terminal.save"])
        terminal_menu.addAction(self.command_actions["terminal.clear"])
        terminal_menu.addAction(self.command_actions["terminal.popOut"])

        window_menu = bar.addMenu("Window")
        window_menu.addAction(self.command_actions["window.minimize"])
        window_menu.addAction(self.command_actions["window.zoom"])
        window_menu.addAction(self.command_actions["window.fullScreen"])
        window_menu.addSeparator()
        window_menu.addAction(self.command_actions["window.bringAllToFront"])

        help_menu = bar.addMenu("Help")
        help_menu.addAction(self.command_actions["help.notices"])
        help_menu.addAction(self.command_actions["help.revealLogs"])

    def _populate_recent_menu(self) -> None:
        from rot import app as registry

        self._recent_menu.clear()
        recent = [path for path in registry.recent_projects() if Path(path).is_dir()]
        if not recent:
            empty = self._recent_menu.addAction("No Recent Projects")
            empty.setEnabled(False)
        for path in recent:
            action = self._recent_menu.addAction(path)
            action.triggered.connect(
                lambda _checked=False, folder=path: registry.open_window(Path(folder))
            )
        self._recent_menu.addSeparator()
        self._recent_menu.addAction(self.command_actions["file.clearRecent"])

    def _settings_changed(self, settings: Settings) -> None:
        from rot import app as registry

        if not registry.persistence_enabled():
            self.apply_preferences(settings)
            return
        try:
            registry.update_settings(settings)
        except (OSError, SettingsValidationError) as error:
            get_logger("settings").warning("Could not save settings: %s", error)
            self.apply_preferences(settings)

    def _keybindings_changed(self, overrides: dict[str, str]) -> None:
        from dataclasses import replace

        from rot import app as registry

        settings = replace(self._settings, keybindings=dict(overrides))
        self._settings = settings
        self.commands.refresh_actions()
        if not registry.persistence_enabled():
            return
        try:
            registry.update_settings(settings)
        except (OSError, SettingsValidationError) as error:
            get_logger("settings").warning("Could not save keybindings: %s", error)

    def apply_preferences(self, settings: Settings) -> None:
        self._settings = settings
        self.settings_page.set_settings(settings)
        self.sidebar.set_show_hidden(settings.show_hidden_files)
        self.viewer.apply_preferences(settings)
        self.search_page.apply_default_globs(settings.search_includes, settings.search_excludes)
        self.git_page.configure(settings.git_executable, settings.git_refresh_seconds)
        self.terminal_workspace.configure_sessions(
            settings.terminal_shell,
            settings.terminal_environment,
            settings.terminal_shell_integration,
        )
        self.terminal_workspace.set_confirm_enabled(settings.confirm_terminal_close)
        self.terminal_workspace.apply_display_options(
            settings.terminal_cursor_style,
            settings.terminal_scrollback,
            settings.terminal_line_height,
            settings.terminal_copy_on_select,
        )
        self.terminal_workspace.apply_text_scale(
            settings.terminal_font_size, settings.terminal_line_height
        )
        self._apply_terminal_dock(settings.terminal_dock_position)
        previous_overrides = self.commands.overrides
        self.commands.set_overrides(dict(settings.keybindings))
        if self.commands.overrides != previous_overrides:
            self.settings_page.set_commands(self.commands)
        self.commands.refresh_actions()

    def _apply_terminal_dock(self, position: str) -> None:
        orientation = (
            Qt.Orientation.Horizontal
            if position == "right"
            else Qt.Orientation.Vertical
        )
        if self.workspace.orientation() == orientation:
            return
        self.workspace.setOrientation(orientation)
        if orientation == Qt.Orientation.Horizontal:
            width = max(400, self.width() - 360)
            self.workspace.setSizes([width, 360])
        else:
            self.workspace.setSizes(self._saved_workspace_sizes)

    def apply_startup_layout(self) -> None:
        self.set_drawer_state(self._settings.sidebar_width, self._settings.drawer_expanded)
        if self._settings.terminal_visible != self._terminal_visible:
            self.toggle_terminal()

    def _editor_tab_menu(self, position) -> None:
        menu = QMenu(self.viewer.tabs)
        menu.addAction(self.command_actions["file.save"])
        menu.addAction(self.command_actions["file.reload"])
        menu.addSeparator()
        menu.addAction(self.command_actions["edit.find"])
        menu.addAction(self.command_actions["edit.replace"])
        menu.addAction(self.command_actions["edit.gotoLine"])
        menu.addSeparator()
        menu.addAction(self.command_actions["edit.reopenClosed"])
        menu.addAction(self.command_actions["file.closeOthers"])
        menu.addAction(self.command_actions["file.closeRight"])
        menu.exec(self.viewer.tabs.mapToGlobal(position))

    def new_window(self) -> None:
        from rot import app

        app.open_window(self.root)

    def open_folder(self) -> None:
        from rot import app

        folder = QFileDialog.getExistingDirectory(self, "Open Folder", str(self.root.parent))
        if folder:
            app.open_window(Path(folder))

    def new_terminal(self) -> None:
        self.terminal_workspace.add_session()
        if not self._terminal_visible:
            self.toggle_terminal()

    def _ensure_terminal_visible(self) -> None:
        if not self._terminal_visible:
            self.toggle_terminal()

    def split_terminal(self, orientation: Qt.Orientation) -> None:
        self._ensure_terminal_visible()
        self.terminal_workspace.split_active(orientation)

    def maximize_terminal(self) -> None:
        if self._terminal_visible:
            self.terminal_workspace.toggle_maximized()

    def close_terminal(self) -> None:
        if self._terminal_visible:
            self.terminal_workspace.close_active_session()

    def find_in_terminal(self) -> None:
        self._ensure_terminal_visible()
        self.terminal_workspace.show_search()

    def _toggle_zoom(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _toggle_full_screen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _bring_all_to_front(self) -> None:
        from rot import app as registry

        for window in registry.windows():
            window.show()
            window.raise_()
            window.activateWindow()

    def clear_recent(self) -> None:
        from rot import app

        app.clear_recent_projects()
        self.commands.refresh_actions()

    def show_about(self) -> None:
        from PySide6 import __version__ as qt_version

        from rot import __version__

        QMessageBox.about(
            self,
            "About Rama Open Terminal",
            "<h3>Rama Open Terminal</h3>"
            f"<p>Version {__version__}</p>"
            "<p>A keyboard-first coding workspace with an editor, terminals, "
            "project search, and Git changes.</p>"
            f"<p>Qt {qt_version} · PySide6 · xterm.js</p>",
        )

    def show_notices(self) -> None:
        QMessageBox.information(
            self,
            "Third-Party Notices",
            "Rama Open Terminal bundles or depends on:\n\n"
            "• Qt and PySide6 — LGPLv3\n"
            "• CPython — PSF License\n"
            "• PyInstaller bootloader — GPLv2 with exception\n"
            "• xterm.js — MIT\n"
            "• Pygments — BSD-2-Clause\n"
            "• send2trash — BSD-3-Clause\n"
            "• ptyprocess — ISC\n"
            "• ripgrep, Git, and Ruff — optional tools found on PATH\n\n"
            "Full license texts ship in the bundle's notices directory and in the "
            "repository's docs/licenses.",
        )

    def reveal_logs(self) -> None:
        directory = log_directory()
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.warning(self, "Reveal Logs", f"Could not create the log folder: {error}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def quick_open(self) -> None:
        from rot.ui.palette import QuickOpenDialog

        dialog = QuickOpenDialog(
            self.root, self._file_index, self.viewer.recent_paths, self
        )
        dialog.chosen.connect(lambda path: self._open_file(Path(path)))
        dialog.exec()

    def command_palette(self) -> None:
        from rot.ui.palette import CommandPaletteDialog

        CommandPaletteDialog(self.commands, self).exec()

    def open_file_search(self) -> None:
        if self.file_search_popup.isVisible():
            self._close_file_search()
            return
        if not self.expanded:
            self.set_drawer_state(self.expanded_width, True)
        self.content_search_popup.hide()
        self.sidebar.begin_file_search()
        self.file_search_popup.query.clear()
        self._position_search_popups()
        self.file_search_popup.show_animated()
        self.file_search_popup.focus_query()

    def _queue_file_search(
        self, text: str, case_sensitive: bool, whole_word: bool, regex: bool
    ) -> None:
        self._pending_file_query = (text, case_sensitive, whole_word, regex)
        self._file_search_timer.start()

    def _apply_file_search(self) -> None:
        if self._pending_file_query is None:
            return
        self.sidebar.update_file_search(*self._pending_file_query)

    def _open_file_search_result(self) -> None:
        if self.sidebar.results_list.count() == 0:
            return
        self.sidebar.open_selected_result()

    def _close_file_search(self) -> None:
        if not self.sidebar.file_search_active:
            return
        self._file_search_timer.stop()
        self.file_search_popup.hide_animated()
        self.sidebar.end_file_search()

    def _close_content_search(self) -> None:
        self.content_search_popup.hide_animated()

    def _dismiss_search_popups(self) -> None:
        self.file_search_popup.hide()
        self.content_search_popup.hide()
        self._file_search_timer.stop()
        if self.sidebar.file_search_active:
            self.sidebar.end_file_search()

    def _position_search_popups(self) -> None:
        if not hasattr(self, "file_search_popup"):
            return
        area = self.right.rect()
        top = shell.HEADER_HEIGHT + 18
        file_width = max(300, min(560, area.width() - 32))
        self.file_search_popup.setFixedWidth(file_width)
        self.file_search_popup.adjustSize()
        self.file_search_popup.move((area.width() - file_width) // 2, top)
        content_width = max(380, min(820, area.width() - 48))
        content_height = max(260, min(600, area.height() - top - 44))
        self.content_search_popup.resize(content_width, content_height)
        self.content_search_popup.move((area.width() - content_width) // 2, top)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_search_popups()

    def open_search_page(self) -> None:
        self._show_content_search(focus_replace=False)

    def open_git_page(self) -> None:
        self.git_page.refresh()
        self._show_page(self.git_page, "Git")

    def _git_commit_from_drawer(self) -> None:
        self.open_git_page()
        self.git_page.focus_commit()

    def _git_sync_from_drawer(self) -> None:
        self.open_git_page()
        message, ok = QInputDialog.getText(
            self, "Commit and Sync", "Commit message:"
        )
        if ok and message.strip():
            self.git_page.adapter.commit_and_sync(message.strip(), stage_all=True)

    def _git_init(self) -> None:
        self.git_page.init_repository()
        self.open_git_page()

    def _on_git_status(self, status) -> None:
        self._git_is_repo = status.is_repo
        self.commands.refresh_actions()
        self.sidebar.set_git_status(status)
        if not status.is_repo:
            self.git_chip.hide()
            return
        label = status.branch or "detached"
        if status.ahead:
            label += f"  ↑{status.ahead}"
        if status.behind:
            label += f"  ↓{status.behind}"
        if status.changed:
            label += f"  {status.changed} changed"
        self.git_chip.setText(label)
        self.git_chip.setToolTip(
            f"Git · {status.summary}\n{status.upstream or 'No upstream'}\n"
            "Click to review changes (⌘⇧G)"
        )
        if self.stack.currentWidget() is not self.git_page:
            self.git_chip.show()

    def focus_project_replace(self) -> None:
        self._show_content_search(focus_replace=True)

    def _show_content_search(self, focus_replace: bool) -> None:
        if self.stack.currentWidget() is not self.main_panel:
            self._return_to_workspace()
        self._close_file_search()
        self._position_search_popups()
        self.content_search_popup.show_animated()
        if focus_replace:
            self.search_page.focus_replace()
        else:
            self.search_page.focus_query()

    def _show_page(self, widget, title: str) -> None:
        self._dismiss_search_popups()
        self.stack.setCurrentWidget(widget)
        self.page_title.setText(title)
        self.page_title.show()
        self.back_btn.show()
        self.settingsShown.emit()

    def open_settings(self) -> None:
        self._dismiss_search_popups()
        self.page_title.setText("Settings")
        super().open_settings()

    def close_settings(self) -> None:
        if self.stack.currentWidget() not in (self.main_panel, self.settings_page):
            self._return_to_workspace()
            return
        super().close_settings()

    def _return_to_workspace(self) -> None:
        self.stack.setCurrentWidget(self.main_panel)
        self.page_title.hide()
        self.back_btn.hide()
        self.workspaceShown.emit()

    def _open_search_result(self, path: str, line: int, column: int) -> None:
        if not self.viewer.open_file(Path(path)):
            return
        self.viewer.editor.goto(line, column)
        self.viewer._update_position_label()
        self._return_to_workspace()

    def _open_terminal_link(self, text: str, cwd: str) -> None:
        resolved = resolve_local_link(text, Path(cwd), self.root)
        if resolved is not None:
            path, line, column = resolved
            self._open_search_result(str(path), line, column)
            return
        if not is_web_url(text):
            return
        response = QMessageBox.question(
            self,
            "Open Link",
            f"Open this link in your browser?\n\n{text}",
            QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if response == QMessageBox.StandardButton.Open:
            QDesktopServices.openUrl(QUrl(text))

    def zoom_in(self) -> None:
        zoom.zoom_in()

    def zoom_out(self) -> None:
        zoom.zoom_out()

    def zoom_reset(self) -> None:
        zoom.reset()

    def drawer_state_changed(self) -> None:
        self.sidebar.set_drawer_collapsed(not self.expanded)

    def toggle_terminal(self) -> None:
        if self._terminal_visible:
            sizes = self.workspace.sizes()
            if len(sizes) > 1 and sizes[1] > 1:
                self._saved_workspace_sizes = sizes
            self.terminal_workspace.hide()
            self._terminal_visible = False
        else:
            self.terminal_workspace.show()
            self._terminal_visible = True
            self.workspace.setSizes(self._saved_workspace_sizes)
        self.terminal_btn.setChecked(self._terminal_visible)
        self.terminal_btn.setToolTip(
            ("Hide" if self._terminal_visible else "Show") + " terminal (⌘`)"
        )

    def _open_file(self, path: Path) -> None:
        if self.sidebar.file_search_active:
            self._close_file_search()
        self.viewer.open_file(path.resolve(strict=False))

    def new_untitled_file(self) -> None:
        if self.stack.currentWidget() is not self.main_panel:
            self._return_to_workspace()
        self.viewer.new_untitled()

    def _confirm_trash(self, path: Path) -> bool:
        return self.viewer.confirm_discard_under(path)

    def _on_trashed(self, path: str) -> None:
        self.viewer.close_paths_under(Path(path))

    def _on_renamed(self, old: str, new: str) -> None:
        self.viewer.update_path_after_move(Path(old), Path(new))

    def closeEvent(self, event) -> None:
        if not self.viewer.confirm_all_discard() or not self.terminal_workspace.confirm_shutdown():
            event.ignore()
            return
        self._session_timer.stop()
        self._recovery_timer.stop()
        if self.recovery_store is not None:
            try:
                self.recovery_store.clear_window(self._window_id)
            except OSError:
                pass
        self._closing_state = self.window_state()
        self.search_page.shutdown()
        self.viewer.shutdown()
        self.git_page.shutdown()
        self._file_index.shutdown()
        self.terminal_workspace.shutdown()
        self.closed.emit(self)
        super().closeEvent(event)
