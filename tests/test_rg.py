from pathlib import Path

import pytest

from rot.core import rg
from rot.core.rg import (
    FileIndex,
    ProjectSearch,
    SearchOptions,
    apply_replace_preview,
    build_file_list_args,
    build_replace_preview,
    build_search_args,
    fuzzy_score,
    normalize_replacement,
    parse_search_line,
    rank_paths,
)

requires_rg = pytest.mark.skipif(not rg.is_available(), reason="ripgrep is not installed")


def test_fuzzy_score_matches_subsequences_and_prefers_contiguity():
    assert fuzzy_score("", "anything.py") == 0
    assert fuzzy_score("zz", "anything.py") is None
    assert fuzzy_score("nt", "notes.txt") is not None
    contiguous = fuzzy_score("app", "src/app.py")
    scattered = fuzzy_score("app", "a/b/c/p.py")
    assert contiguous is not None and scattered is not None
    assert contiguous > scattered


def test_rank_paths_keeps_recent_files_first_on_ties():
    paths = ["b.py", "a.py", "c.py"]
    assert rank_paths("", paths, recent=("c.py",))[:1] == ["c.py"]
    assert rank_paths("", paths, recent=("c.py",))[1:] == ["a.py", "b.py"]


def test_parse_search_line_reads_path_line_and_column():
    line = (
        '{"type":"match","data":{"path":{"text":"src/app.py"},'
        '"lines":{"text":"hello = 1\\n"},"line_number":7,'
        '"submatches":[{"start":6,"end":11}]}}'
    )

    match = parse_search_line(line)

    assert match is not None
    assert match.path == Path("src/app.py")
    assert match.line == 7
    assert match.column == 7
    assert match.text == "hello = 1"


def test_parse_search_line_ignores_other_event_types():
    assert parse_search_line('{"type":"begin","data":{}}') is None
    assert parse_search_line("not json") is None


def test_search_arguments_honor_options_and_filters(tmp_path: Path):
    options = SearchOptions(
        case_sensitive=True,
        whole_word=True,
        regex=False,
        includes=("*.py",),
        excludes=("vendor/**",),
    )

    args = build_search_args("needle", tmp_path, options)

    assert "--json" in args
    assert "--ignore-case" not in args
    assert "--word-regexp" in args
    assert "--fixed-strings" in args
    assert "-g" in args
    assert "*.py" in args
    assert "!vendor/**" in args


def test_regex_search_drops_fixed_strings_flag(tmp_path: Path):
    args = build_search_args("n.+", tmp_path, SearchOptions(regex=True))
    assert "--fixed-strings" not in args


def test_file_list_arguments_request_null_separated_paths(tmp_path: Path):
    args = build_file_list_args("needle", tmp_path, SearchOptions())
    assert "--files-with-matches" in args
    assert "--null" in args


def test_normalize_replacement_translates_capture_references():
    assert normalize_replacement(r"user=$1") == r"user=\g<1>"
    assert normalize_replacement(r"${2}-x") == r"\g<2>-x"
    assert normalize_replacement("plain") == "plain"


@requires_rg
def test_file_index_lists_project_files(qtbot, tmp_path: Path):
    (tmp_path / "a.py").write_text("a = 1\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "b.py").write_text("b = 1\n", encoding="utf-8")
    index = FileIndex(tmp_path)

    with qtbot.waitSignal(index.loaded, timeout=5000):
        index.refresh()

    assert "a.py" in index.files()
    assert "src/b.py" in index.files()


@requires_rg
def test_project_search_streams_matches(qtbot, tmp_path: Path):
    (tmp_path / "one.py").write_text("needle = 1\nother\nneedle = 2\n", encoding="utf-8")
    (tmp_path / "two.txt").write_text("needle\n", encoding="utf-8")
    matches = []
    search = ProjectSearch()
    search.matchFound.connect(matches.append)

    with qtbot.waitSignal(search.finished, timeout=5000) as blocker:
        search.start(tmp_path, "needle", SearchOptions())

    summary = blocker.args[0]
    assert summary.matches == 3
    assert summary.files == 2
    assert not summary.cancelled
    assert sorted((match.path.name, match.line) for match in matches) == [
        ("one.py", 1),
        ("one.py", 3),
        ("two.txt", 1),
    ]


@requires_rg
def test_project_search_respects_include_globs(qtbot, tmp_path: Path):
    (tmp_path / "one.py").write_text("needle\n", encoding="utf-8")
    (tmp_path / "two.txt").write_text("needle\n", encoding="utf-8")
    search = ProjectSearch()

    with qtbot.waitSignal(search.finished, timeout=5000) as blocker:
        search.start(tmp_path, "needle", SearchOptions(includes=("*.py",)))

    assert blocker.args[0].files == 1


@requires_rg
def test_project_search_cancel_leaves_no_process(qtbot, tmp_path: Path):
    target = tmp_path / "big.txt"
    target.write_text("needle\n" * 50_000, encoding="utf-8")
    search = ProjectSearch()
    search.start(tmp_path, "needle", SearchOptions())

    search.cancel()

    qtbot.waitUntil(lambda: search._process is None, timeout=10000)
    assert search._process is None


@requires_rg
def test_replace_preview_counts_and_apply_preserves_crlf(tmp_path: Path):
    target = tmp_path / "values.py"
    target.write_bytes(b"value = 1\r\nother = 1\r\n")
    options = SearchOptions()

    preview = build_replace_preview(tmp_path, "1", "2", options)

    assert preview.total_replacements == 2
    assert len(preview.changes) == 1
    assert preview.changes[0].crlf
    assert preview.changes[0].samples == (1, 2)
    assert apply_replace_preview(tmp_path, preview, "1", "2", options) == ()
    assert target.read_bytes() == b"value = 2\r\nother = 2\r\n"


@requires_rg
def test_replace_preview_expands_regex_captures(tmp_path: Path):
    target = tmp_path / "names.txt"
    target.write_text("name: alice\nname: bob\n", encoding="utf-8")
    options = SearchOptions(regex=True)

    preview = build_replace_preview(tmp_path, r"name: (\w+)", "user=$1", options)
    assert apply_replace_preview(
        tmp_path, preview, r"name: (\w+)", "user=$1", options
    ) == ()

    assert target.read_text(encoding="utf-8") == "user=alice\nuser=bob\n"


@requires_rg
def test_replace_preview_skips_binary_files(tmp_path: Path):
    (tmp_path / "blob.bin").write_bytes(b"needle\0needle")
    (tmp_path / "note.txt").write_text("needle\n", encoding="utf-8")

    preview = build_replace_preview(tmp_path, "needle", "other", SearchOptions())

    assert [Path(change.path).name for change in preview.changes] == ["note.txt"]
