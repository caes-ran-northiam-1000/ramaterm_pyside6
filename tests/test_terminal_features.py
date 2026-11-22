from pathlib import Path

from rot.core.shell_integration import ShellEventParser, exit_code
from rot.core.terminal_links import is_web_url, resolve_local_link
from rot.core.terminal_output import append_bounded


def test_shell_event_parser_handles_markers_split_across_reads():
    parser = ShellEventParser()
    ready = parser.feed(b"\x1b]133;A\x07")
    assert [(event.kind, event.value) for event in ready] == [("A", "")]

    started = parser.feed(b"prompt\x1b]133;C;pytest\x07\r\n\x1b]133;D;2\x07")
    assert [(event.kind, event.value) for event in started] == [("C", "pytest"), ("D", "2")]
    assert exit_code(started[-1]) == 2

    first = parser.feed(b"out\x1b]133;D;")
    assert first == ()
    second = parser.feed(b"130\x07rest")
    assert [(event.kind, event.value) for event in second] == [("D", "130")]


def test_shell_event_parser_ignores_unrelated_osc_sequences():
    parser = ShellEventParser()
    events = parser.feed(b"\x1b]0;title\x07\x1b]133;B\x1b\\ok")
    assert [(event.kind, event.value) for event in events] == [("B", "")]


def test_append_bounded_reports_and_drops_oldest_bytes():
    buffer = bytearray(b"abcdef")
    assert append_bounded(buffer, b"gh", 8) == 0
    assert bytes(buffer) == b"abcdefgh"

    assert append_bounded(buffer, b"ijkl", 8) == 4
    assert bytes(buffer) == b"efghijkl"

    assert append_bounded(buffer, b"123456789", 8) == 1
    assert bytes(buffer) == b"23456789"


def test_resolve_local_link_validates_root_and_parses_position(tmp_path: Path):
    root = tmp_path / "project"
    package = root / "pkg"
    package.mkdir(parents=True)
    source = package / "main.py"
    source.write_text("value = 1\n", encoding="utf-8")
    outside = tmp_path / "outside.py"
    outside.write_text("x\n", encoding="utf-8")

    assert resolve_local_link("main.py:3:4", package, root) == (source.resolve(), 3, 4)
    assert resolve_local_link("pkg/main.py:7", root, root) == (source.resolve(), 7, 1)
    assert resolve_local_link(str(source), root, root) == (source.resolve(), 1, 1)
    assert resolve_local_link("main.py", package, root) == (source.resolve(), 1, 1)

    assert resolve_local_link("../outside.py", package, root) is None
    assert resolve_local_link(str(outside), root, root) is None
    assert resolve_local_link("missing.py:2", package, root) is None
    assert resolve_local_link("https://example.com/x.py", package, root) is None


def test_web_url_detection():
    assert is_web_url("https://example.com/a")
    assert is_web_url("HTTP://example.com")
    assert not is_web_url("src/main.py:2")
    assert not is_web_url("example.com")
