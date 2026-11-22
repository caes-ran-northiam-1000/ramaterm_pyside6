from pathlib import Path

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog

from rot.core import rg
from rot.core.commands import Command, CommandRegistry
from rot.ui.palette import CommandPaletteDialog, QuickOpenDialog
from rot.ui.search_page import ReplacePreviewDialog, SearchPage

requires_rg = pytest.mark.skipif(not rg.is_available(), reason="ripgrep is not installed")


class _FakeIndex(QObject):
    loaded = Signal()

    def __init__(self, files: tuple[str, ...]):
        super().__init__()
        self._files = files

    def files(self) -> tuple[str, ...]:
        return self._files

    def ensure_loaded(self) -> None:
        pass


def test_quick_open_filters_and_emits_the_chosen_path(qtbot, tmp_path: Path):
    dialog = QuickOpenDialog(
        tmp_path,
        _FakeIndex(("alpha.py", "src/beta.py")),
        recent=(),
    )
    qtbot.addWidget(dialog)

    dialog.input.setText("beta")
    chosen = []
    dialog.chosen.connect(chosen.append)
    dialog.activate_current()

    assert chosen == [str(tmp_path / "src/beta.py")]


def test_quick_open_places_recent_files_first_without_a_query(qtbot, tmp_path: Path):
    dialog = QuickOpenDialog(
        tmp_path, _FakeIndex(("alpha.py", "beta.py")), recent=(str(tmp_path / "beta.py"),)
    )
    qtbot.addWidget(dialog)

    assert dialog.list.item(0).text() == "beta.py"


def test_command_palette_filters_and_runs_the_command(qtbot):
    calls = []
    registry = CommandRegistry()
    registry.register(Command("test.say", "Say Hello", lambda: calls.append("hello")))
    registry.register(Command("test.other", "Do Nothing", lambda: calls.append("other")))
    dialog = CommandPaletteDialog(registry)
    qtbot.addWidget(dialog)

    dialog.input.setText("say")
    dialog.activate_current()

    assert calls == ["hello"]
    assert dialog.result() == QDialog.DialogCode.Accepted


@requires_rg
def test_search_page_streams_results_and_navigates(qtbot, tmp_path: Path):
    target = tmp_path / "app.py"
    target.write_text("first = 0\nneedle = 1\n", encoding="utf-8")
    page = SearchPage(tmp_path)
    qtbot.addWidget(page)
    page.query.setText("needle")

    with qtbot.waitSignal(page.search.finished, timeout=5000):
        page.start_search()

    assert page.tree.topLevelItemCount() == 1
    group = page.tree.topLevelItem(0)
    assert group.text(0) == "app.py"
    child = group.child(0)
    with qtbot.waitSignal(page.resultActivated) as emitted:
        page._activate(child)

    assert emitted.args == [str(target.resolve()), 2, 1]
    assert "1 match" in page.status.text()


@requires_rg
def test_search_page_reports_no_matches(qtbot, tmp_path: Path):
    (tmp_path / "app.py").write_text("value = 1\n", encoding="utf-8")
    page = SearchPage(tmp_path)
    qtbot.addWidget(page)
    page.query.setText("absent")

    with qtbot.waitSignal(page.search.finished, timeout=5000):
        page.start_search()

    assert page.tree.topLevelItemCount() == 0
    assert page.status.text() == "No matches."


@requires_rg
def test_search_page_builds_and_applies_a_replace_preview(
    qtbot, tmp_path: Path, monkeypatch
):
    target = tmp_path / "app.py"
    target.write_text("one = 1\ntwo = 1\n", encoding="utf-8")
    monkeypatch.setattr(
        ReplacePreviewDialog, "exec", lambda _self: QDialog.DialogCode.Rejected
    )
    page = SearchPage(tmp_path)
    qtbot.addWidget(page)
    page.query.setText("one")
    page.replace_input.setText("three")

    with qtbot.waitSignal(page.previewReady, timeout=5000) as blocker:
        page.replace_all()
    preview = blocker.args[0]

    assert preview.total_replacements == 1
    assert page.apply_preview(preview) == ()
    assert target.read_text(encoding="utf-8") == "three = 1\ntwo = 1\n"
    qtbot.waitUntil(lambda: page._replace_thread is None, timeout=5000)


def test_search_page_empty_query_does_not_start(qtbot, tmp_path: Path):
    page = SearchPage(tmp_path)
    qtbot.addWidget(page)

    page.start_search()

    assert not page.running
    assert page.status.text() == "Enter a search term."
