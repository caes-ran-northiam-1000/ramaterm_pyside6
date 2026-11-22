from pathlib import Path

from rot.ui.sidebar import Sidebar


def test_file_search_filters_drawer_and_restores_the_tree(qtbot, tmp_path: Path):
    folder = tmp_path / "src"
    folder.mkdir()
    (folder / "app.py").write_text("print('hi')\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("notes\n", encoding="utf-8")
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)
    sidebar.show()
    index = sidebar.proxy.mapFromSource(sidebar.model.index(str(folder)))
    sidebar.tree.expand(index)

    sidebar.begin_file_search()
    assert sidebar.file_search_active
    sidebar.update_file_search("app")
    assert sidebar.results_list.count() == 1
    assert sidebar.results_list.item(0).text() == "src/app.py"

    sidebar.update_file_search("notes")
    assert sidebar.results_list.item(0).text() == "notes.md"

    sidebar.update_file_search("absent")
    assert sidebar.results_empty.text() == "No files match."

    sidebar.update_file_search("(", regex=True)
    assert sidebar.results_empty.text() == "Invalid regular expression."

    sidebar.end_file_search()
    qtbot.waitUntil(lambda: not sidebar.tree.isHidden(), timeout=2000)
    assert not sidebar.file_search_active
    assert sidebar.tree.isExpanded(index)
    assert sidebar.results_panel.isHidden()
