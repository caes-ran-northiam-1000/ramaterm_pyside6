from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPlainTextEdit

from rot.core.settings import Settings
from rot.ui.viewer import Viewer


def _viewer_with(qtbot, tmp_path: Path, text: str, name: str = "sample.py") -> Viewer:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.open_file(path)
    return viewer


def test_editor_applies_tabs_indent_wrap_and_line_number_settings(
    qtbot, tmp_path: Path
):
    viewer = _viewer_with(qtbot, tmp_path, "abc\n")
    viewer.show()
    editor = viewer.editor
    assert editor is not None
    editor.setFocus()
    qtbot.wait(20)

    viewer.apply_preferences(
        Settings(
            editor_tab_size=2,
            editor_insert_spaces=True,
            editor_auto_indent=True,
            editor_word_wrap=True,
            editor_line_numbers=False,
        )
    )

    assert editor.lineWrapMode() == QPlainTextEdit.LineWrapMode.WidgetWidth
    assert editor.gutter.isHidden()
    assert editor.gutter_width() == 0

    editor.goto(1, 1)
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.toPlainText().startswith("  abc")

    editor.setPlainText("    value\n")
    editor.goto(1, 10)
    QTest.keyClick(editor, Qt.Key.Key_Return)
    lines = editor.toPlainText().split("\n")
    assert lines[1] == "    "

    viewer.apply_preferences(
        Settings(
            editor_tab_size=4,
            editor_insert_spaces=False,
            editor_auto_indent=False,
            editor_line_numbers=True,
        )
    )

    assert not editor.gutter.isHidden()
    assert editor.gutter_width() > 0
    editor.setPlainText("x")
    editor.goto(1, 2)
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.toPlainText() == "x\t"


def test_editor_shift_tab_unindents_the_selected_block(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "    one\n    two\n")
    viewer.show()
    editor = viewer.editor
    assert editor is not None
    editor.setFocus()
    viewer.apply_preferences(Settings(editor_tab_size=4, editor_insert_spaces=True))
    cursor = editor.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.End)
    cursor.movePosition(
        QTextCursor.MoveOperation.Start, QTextCursor.MoveMode.KeepAnchor
    )
    editor.setTextCursor(cursor)
    qtbot.wait(10)

    QTest.keyClick(editor, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)

    assert editor.toPlainText() == "one\ntwo\n"


def test_autosave_after_delay_saves_dirty_path_documents(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "start = 1\n")
    viewer.apply_preferences(Settings(editor_autosave="after_delay"))
    editor = viewer.editor
    assert editor is not None
    editor.goto(1, 1)
    editor.insertPlainText("# changed\n")

    path = tmp_path / "sample.py"
    qtbot.waitUntil(lambda: "# changed" in path.read_text(encoding="utf-8"), timeout=3000)
    assert not viewer.is_dirty()


def test_format_on_save_rewrites_python_and_only_python(
    qtbot, tmp_path: Path, monkeypatch
):
    calls = []

    def fake_format(path, text, timeout=10.0):
        calls.append((Path(path).suffix, text))
        return "value = 2\n"

    monkeypatch.setattr("rot.ui.viewer.format_text", fake_format)
    viewer = _viewer_with(qtbot, tmp_path, "value=1\n")
    viewer.apply_preferences(Settings(editor_format_on_save=True))
    editor = viewer.editor
    assert editor is not None
    editor.selectAll()
    editor.insertPlainText("value=2")

    assert viewer.save()

    assert calls == [(".py", "value=2")]
    assert (tmp_path / "sample.py").read_text(encoding="utf-8") == "value = 2\n"
    assert editor.toPlainText() == "value = 2\n"
    assert not viewer.is_dirty()

    notes = tmp_path / "notes.txt"
    notes.write_text("value=3\n", encoding="utf-8")
    assert viewer.open_file(notes)
    notes_editor = viewer.editor
    assert notes_editor is not None
    notes_editor.selectAll()
    notes_editor.insertPlainText("value=4")
    assert viewer.save()

    assert calls == [(".py", "value=2")]
    assert notes.read_text(encoding="utf-8") == "value=4"
