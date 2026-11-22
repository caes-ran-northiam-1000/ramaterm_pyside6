from pathlib import Path

from PySide6.QtGui import QTextCursor

from rot.ui.viewer import CLOSED_TAB_LIMIT, Viewer


def _viewer_with(qtbot, tmp_path: Path, text: str, name: str = "sample.py") -> Viewer:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.open_file(path)
    return viewer


def test_replace_is_case_sensitive_only_when_requested(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "Foo foo FOO\n")
    viewer.find_input.setText("foo")
    viewer.replace_input.setText("bar")

    assert viewer.replace()
    assert viewer.editor.toPlainText() == "bar foo FOO\n"

    viewer.editor.goto(1, 1)
    viewer.find_case.setChecked(True)
    viewer.find_input.setText("foo")
    assert viewer.replace()
    assert viewer.editor.toPlainText() == "bar bar FOO\n"


def test_replace_all_whole_word_skips_substrings(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "foo foobar foo\n")
    viewer.find_input.setText("foo")
    viewer.find_word.setChecked(True)
    viewer.replace_input.setText("bar")

    assert viewer.replace_all() == 2
    assert viewer.editor.toPlainText() == "bar foobar bar\n"
    assert viewer.is_dirty()


def test_regex_replace_expands_captures(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "name: alice\nname: bob\n")
    viewer.find_regex.setChecked(True)
    viewer.find_input.setText(r"name: (\w+)")
    viewer.replace_input.setText(r"user=$1")

    assert viewer.replace()
    assert viewer.editor.toPlainText() == "user=alice\nname: bob\n"
    assert viewer.replace_all() == 1
    assert viewer.editor.toPlainText() == "user=alice\nuser=bob\n"


def test_invalid_regex_reports_status_without_editing(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "value = 1\n")
    viewer.find_regex.setChecked(True)
    viewer.find_input.setText("(")
    viewer.replace_input.setText("x")

    assert viewer.replace_all() == 0
    assert viewer.editor.toPlainText() == "value = 1\n"
    assert viewer.find_status.text() == "Invalid pattern"


def test_goto_line_positions_the_cursor_and_updates_indicator(qtbot, tmp_path: Path):
    path = tmp_path / "lines.py"
    path.write_text("one\ntwo\nthree\nfour", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.open_file(path)

    assert viewer.goto_line(3)
    cursor = viewer.editor.textCursor()
    assert cursor.blockNumber() == 2
    assert cursor.positionInBlock() == 0
    assert viewer.position_label.text() == "Ln 3, Col 1"

    assert viewer.goto_line(99)
    assert viewer.editor.textCursor().blockNumber() == 3


def test_close_others_and_close_to_the_right_keep_the_active_tab(qtbot, tmp_path: Path):
    paths = []
    for index in range(3):
        path = tmp_path / f"file{index}.py"
        path.write_text(f"value = {index}\n", encoding="utf-8")
        paths.append(path)
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    for path in paths:
        assert viewer.open_file(path)

    viewer.close_others()
    assert viewer.tabs.count() == 1
    assert viewer.path == paths[2].resolve()

    for path in paths[:2]:
        assert viewer.open_file(path)
    viewer.tabs.setCurrentIndex(viewer._tab_index(str(paths[0].resolve())))
    viewer.close_tabs_to_right()
    assert viewer.tabs.count() == 2
    assert viewer.path == paths[0].resolve()
    assert [viewer.tabs.tabData(index) for index in range(2)] == [
        str(paths[2].resolve()),
        str(paths[0].resolve()),
    ]

    viewer.tabs.setCurrentIndex(0)
    viewer.close_tabs_to_right()
    assert viewer.tabs.count() == 1
    assert viewer.path == paths[2].resolve()


def test_reopen_closed_tab_restores_path_and_cursor(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "one\ntwo\nthree\n")
    viewer.editor.goto(3, 2)
    closed_path = viewer.path

    viewer.close_tab(0)
    assert viewer.tabs.count() == 0

    assert viewer.reopen_closed_tab()
    assert viewer.path == closed_path
    cursor = viewer.editor.textCursor()
    assert cursor.blockNumber() == 2
    assert cursor.positionInBlock() == 1


def test_closed_tab_stack_is_bounded(qtbot, tmp_path: Path):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    for index in range(CLOSED_TAB_LIMIT + 2):
        path = tmp_path / f"tab{index}.py"
        path.write_text(f"value = {index}\n", encoding="utf-8")
        assert viewer.open_file(path)
        viewer.close_tab(0)

    assert len(viewer._closed_tabs) == CLOSED_TAB_LIMIT
    reopened = 0
    while viewer.reopen_closed_tab():
        reopened += 1
    assert reopened == CLOSED_TAB_LIMIT


def test_reopening_an_untitled_buffer_keeps_its_text(
    qtbot, tmp_path: Path, monkeypatch
):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    assert viewer.new_untitled()
    viewer.editor.insertPlainText("draft text")
    monkeypatch.setattr(viewer, "confirm_document_discard", lambda _document: True)

    viewer.close_tab(0)
    assert viewer.tabs.count() == 0

    assert viewer.reopen_closed_tab()
    assert viewer.tabs.count() == 1
    assert viewer.tabs.tabText(0).endswith("•")
    assert viewer.editor.toPlainText() == "draft text"


def test_tab_selection_round_trips_through_state(qtbot, tmp_path: Path):
    viewer = _viewer_with(qtbot, tmp_path, "alpha\nbeta\ngamma\n")
    cursor = viewer.editor.textCursor()
    cursor.setPosition(6)
    cursor.setPosition(10, QTextCursor.MoveMode.KeepAnchor)
    viewer.editor.setTextCursor(cursor)

    states = viewer.tab_states()
    assert states[0].selection_start == 6
    assert states[0].selection_end == 10

    restored = Viewer(tmp_path)
    qtbot.addWidget(restored)
    restored.restore_tabs(states)
    restored_cursor = restored.editor.textCursor()
    assert restored_cursor.selectedText() == "beta"
    assert restored_cursor.selectionStart() == 6
    assert restored_cursor.selectionEnd() == 10
