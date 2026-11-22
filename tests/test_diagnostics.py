import json
from pathlib import Path

import pytest

from rot.core.diagnostics import RuffRunner, format_text, is_available, parse_ruff_json


def test_parse_ruff_json_orders_and_normalizes():
    payload = [
        {
            "code": "F401",
            "filename": "/tmp/a.py",
            "location": {"row": 4, "column": 1},
            "end_location": {"row": 4, "column": 10},
            "message": "`os` imported but unused",
        },
        {
            "code": "E501",
            "filename": "/tmp/a.py",
            "location": {"row": 1, "column": 101},
            "end_location": {"row": 1, "column": 120},
            "message": "Line too long",
        },
    ]
    diagnostics = parse_ruff_json(json.dumps(payload).encode())

    assert [item.code for item in diagnostics] == ["E501", "F401"]
    assert diagnostics[0].line == 1
    assert diagnostics[0].label.startswith("Ln 1, Col 101  E501")


def test_parse_ruff_json_tolerates_garbage():
    assert parse_ruff_json(b"not json") == ()
    assert parse_ruff_json(b"{}") == ()
    assert parse_ruff_json(b"") == ()


@pytest.mark.skipif(
    not is_available(),
    reason="ruff is not installed",
)
def test_ruff_runner_reports_findings(qtbot, tmp_path: Path):
    source = tmp_path / "unused.py"
    source.write_text("import os\n", encoding="utf-8")
    runner = RuffRunner()

    with qtbot.waitSignal(runner.checked, timeout=10000) as blocker:
        runner.check(source)

    _path, diagnostics, error = blocker.args
    assert error == ""
    assert any(item.code == "F401" for item in diagnostics)
    runner.shutdown()


def test_format_text_invokes_ruff_on_stdin(monkeypatch, tmp_path: Path):
    calls = []

    class Result:
        returncode = 0
        stdout = b"value = 1\n"

    def fake_run(arguments, **options):
        calls.append((arguments, options))
        return Result()

    monkeypatch.setattr("rot.core.diagnostics.executable", lambda: "/fake/ruff")
    monkeypatch.setattr("rot.core.diagnostics.subprocess.run", fake_run)

    text = format_text(tmp_path / "sample.py", "value=1\n")

    assert text == "value = 1\n"
    assert calls[0][0] == [
        "/fake/ruff",
        "format",
        "--stdin-filename",
        str(tmp_path / "sample.py"),
        "-",
    ]
    assert calls[0][1]["input"] == b"value=1\n"
    assert calls[0][1]["check"] is False


def test_format_text_returns_none_when_ruff_fails(monkeypatch, tmp_path: Path):
    class Result:
        returncode = 2
        stdout = b""

    monkeypatch.setattr("rot.core.diagnostics.executable", lambda: "/fake/ruff")
    monkeypatch.setattr("rot.core.diagnostics.subprocess.run", lambda *a, **k: Result())

    assert format_text(tmp_path / "sample.py", "value=1\n") is None


def test_format_text_returns_none_without_ruff(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("rot.core.diagnostics.executable", lambda: "")

    assert format_text(tmp_path / "sample.py", "value=1\n") is None
