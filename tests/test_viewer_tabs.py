from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QFrame

from rot.ui.sidebar import Sidebar
from rot.ui.viewer import Viewer


def test_open_files_in_tabs_preserves_dirty_edits_and_saves(qtbot, tmp_path: Path):
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    first.write_text("first = 1\n", encoding="utf-8")
    second.write_text("second = 2\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)

    assert viewer.open_file(first)
    viewer.editor.moveCursor(QTextCursor.MoveOperation.End)
    viewer.editor.insertPlainText("unsaved = True\n")
    assert viewer.document_service.get(first).is_dirty
    assert viewer.tabs.tabText(0).endswith("•")

    assert viewer.open_file(second)
    assert viewer.tabs.count() == 2
    assert viewer.path == second.resolve()

    viewer.tabs.setCurrentIndex(0)
    assert viewer.path == first.resolve()
    assert viewer.is_dirty()
    assert "unsaved = True" in viewer.editor.toPlainText()

    assert viewer.open_file(first)
    assert viewer.tabs.count() == 2
    assert viewer.save()
    assert first.read_text(encoding="utf-8") == "first = 1\nunsaved = True\n"
    assert not viewer.is_dirty()


def test_closing_dirty_tab_respects_discard_confirmation(qtbot, tmp_path: Path, monkeypatch):
    path = tmp_path / "open.py"
    path.write_text("value = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.open_file(path)
    viewer.editor.insertPlainText("changed")

    monkeypatch.setattr(viewer, "confirm_document_discard", lambda _document: False)
    viewer.close_tab(0)
    assert viewer.tabs.count() == 1
    assert viewer.is_dirty()

    monkeypatch.setattr(viewer, "confirm_document_discard", lambda _document: True)
    viewer.close_tab(0)
    assert viewer.tabs.count() == 0
    assert viewer.path is None


def test_reloading_one_tab_preserves_another_tabs_dirty_state(qtbot, tmp_path: Path, monkeypatch):
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    first.write_text("first = 1\n", encoding="utf-8")
    second.write_text("second = 2\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)

    viewer.open_file(first)
    viewer.editor.insertPlainText("unsaved")
    viewer.open_file(second)
    viewer.editor.insertPlainText("local change")
    second.write_text("second = 3\n", encoding="utf-8")
    monkeypatch.setattr(viewer, "confirm_document_discard", lambda _document: True)
    viewer.reload()
    assert viewer.editor.toPlainText() == "second = 3\n"
    assert not viewer.tabs.tabText(1).endswith("•")

    viewer.tabs.setCurrentIndex(0)
    assert viewer.is_dirty()
    assert "unsaved" in viewer.editor.toPlainText()


def test_sidebar_opens_file_on_single_click(qtbot, tmp_path: Path):
    path = tmp_path / "one-click.py"
    path.write_text("value = 1\n", encoding="utf-8")
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)
    sidebar.show()
    source_index = sidebar.model.index(str(path))
    qtbot.waitUntil(source_index.isValid)
    index = sidebar.proxy.mapFromSource(source_index)
    rect = sidebar.tree.visualRect(index)
    assert rect.isValid()

    with qtbot.waitSignal(sidebar.fileActivated, timeout=2000) as emitted:
        QTest.mouseClick(
            sidebar.tree.viewport(),
            Qt.MouseButton.LeftButton,
            pos=rect.center(),
        )

    assert emitted.args == [str(path)]


def test_editor_view_has_no_card_or_side_insets(qtbot, tmp_path: Path):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)

    margins = viewer.layout().contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (0, 0, 0, 0)
    assert viewer.findChild(QFrame, "card") is None
    assert viewer.tabs.objectName() == "editorTabs"


def test_double_click_editor_tab_strip_opens_untitled_file(qtbot, tmp_path: Path):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    viewer.resize(720, 320)
    viewer.show()
    qtbot.wait(30)

    point = QPoint(viewer.tabs.width() - 6, viewer.tabs.height() // 2)
    assert viewer.tabs.tabAt(point) < 0
    QTest.mouseDClick(viewer.tabs, Qt.MouseButton.LeftButton, pos=point)

    assert viewer.tabs.count() == 1
    assert viewer.tabs.tabText(0) == "Untitled"
    assert viewer.tabs.tabToolTip(0) == "Unsaved file"
    assert viewer.path is None
    assert viewer.editor is not None


def test_untitled_gesture_reuses_a_blank_buffer(qtbot, tmp_path: Path):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)

    assert viewer.new_untitled()
    assert not viewer.new_untitled()
    assert viewer.tabs.count() == 1

    viewer.editor.insertPlainText("draft")
    assert viewer.new_untitled()
    assert viewer.tabs.count() == 2


def test_untitled_gesture_ignores_double_click_bursts(
    qtbot, tmp_path: Path, monkeypatch
):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    clock = [100.0]
    monkeypatch.setattr("rot.ui.viewer.time.monotonic", lambda: clock[0])

    viewer.tabs.emptyDoubleClicked.emit()
    clock[0] += 0.05
    viewer.tabs.emptyDoubleClicked.emit()
    assert viewer.tabs.count() == 1

    clock[0] += 1.0
    viewer.tabs.emptyDoubleClicked.emit()
    assert viewer.tabs.count() == 1


def test_untitled_file_saves_as_and_renames_its_tab(qtbot, tmp_path: Path, monkeypatch):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.new_untitled()
    assert viewer.tabs.count() == 1
    assert viewer.tabs.tabText(0) == "Untitled"
    assert viewer.path is None

    viewer.editor.insertPlainText("print('hello')\n")
    assert viewer.is_dirty()
    assert viewer.tabs.tabText(0).endswith("•")

    target = tmp_path / "saved.py"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(target), "")
    )
    assert viewer.save()

    assert target.read_text(encoding="utf-8") == "print('hello')\n"
    assert viewer.path == target
    assert viewer.tabs.tabText(0) == "saved.py"
    assert viewer.tabs.tabToolTip(0) == str(target)
    assert not viewer.is_dirty()

    viewer.editor.insertPlainText("x = 1\n")
    assert viewer.save()
    assert target.read_text(encoding="utf-8") == "print('hello')\nx = 1\n"


def test_sidebar_double_click_on_empty_space_starts_new_file(qtbot, tmp_path: Path):
    sidebar = Sidebar(tmp_path)
    qtbot.addWidget(sidebar)
    sidebar.resize(300, 400)
    sidebar.show()
    qtbot.wait(30)

    point = QPoint(40, sidebar.tree.viewport().height() - 20)
    assert not sidebar.tree.indexAt(point).isValid()
    with qtbot.waitSignal(sidebar.newUntitledRequested, timeout=2000):
        QTest.mouseDClick(sidebar.tree.viewport(), Qt.MouseButton.LeftButton, pos=point)
