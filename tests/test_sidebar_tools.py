from pathlib import Path

from PySide6.QtWidgets import QStyleOptionViewItem

from rot.core.git_cli import GitStatus, parse_status
from rot.theme.tokens import ROW_H
from rot.ui.sidebar import Sidebar


def _repo_status() -> GitStatus:
    return parse_status(
        b"# branch.oid abc\0# branch.head main\0"
        b"# branch.upstream origin/main\0# branch.ab +1 -0\0"
        b"1 .M N... 100644 100644 100644 aaaa bbbb src/app.py\0"
    )


def test_explorer_rows_are_compact(qtbot, tmp_path: Path):
    source = tmp_path / "app.py"
    source.write_text("print('hi')\n")
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)
    sidebar.show()

    index = sidebar.proxy.index(0, 0)
    height = sidebar.tree.itemDelegate().sizeHint(QStyleOptionViewItem(), index).height()

    assert height == ROW_H <= 28
    assert sidebar.tree.iconSize().width() < 16


def test_explorer_toolbar_searches_and_collapses(qtbot, tmp_path: Path):
    folder = tmp_path / "src"
    folder.mkdir()
    (folder / "app.py").write_text("print('hi')\n")
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)
    sidebar.show()

    with qtbot.waitSignal(sidebar.fileSearchRequested, timeout=1000):
        sidebar.search_files_button.click()

    index = sidebar.proxy.mapFromSource(sidebar.model.index(str(folder)))
    sidebar.tree.expand(index)
    assert sidebar.tree.isExpanded(index)
    sidebar.collapse_button.click()
    assert not sidebar.tree.isExpanded(index)

    assert sidebar.new_file_button.accessibleName() == "New file"
    assert sidebar.new_folder_button.accessibleName() == "New folder"


def test_git_menu_offers_initialization_outside_repository(qtbot, tmp_path: Path):
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)

    sidebar.set_git_status(GitStatus(is_repo=False))
    assert sidebar.git_button.text() == "Set up Git"
    menu = sidebar._git_menu()
    labels = [action.text() for action in menu.actions() if action.text()]

    assert labels == ["Show Git Changes", "Initialize Repository"]
    with qtbot.waitSignal(sidebar.gitInitRequested, timeout=1000):
        menu.actions()[-1].trigger()


def test_git_menu_lists_branches_and_commit_actions(qtbot, tmp_path: Path):
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)
    sidebar.set_git_status(_repo_status())
    sidebar.set_git_branches(("main", "feature"))

    menu = sidebar._git_menu()
    labels = [action.text() for action in menu.actions() if action.text()]
    assert labels == [
        "Show Git Changes",
        "Commit…",
        "Commit and Sync…",
        "New Branch…",
        "Switch Branch",
        "Pull (fast-forward only)",
        "Push",
    ]

    switch = next(action for action in menu.actions() if action.text() == "Switch Branch")
    branches = switch.menu().actions()
    assert [action.text() for action in branches] == ["main", "feature"]
    assert branches[0].isChecked()
    assert not branches[0].isEnabled()

    with qtbot.waitSignal(sidebar.gitSwitchBranchRequested, timeout=1000) as blocker:
        branches[1].trigger()
    assert blocker.args == ["feature"]

    with qtbot.waitSignal(sidebar.gitCommitRequested, timeout=1000):
        next(action for action in menu.actions() if action.text() == "Commit…").trigger()
