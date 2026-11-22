import subprocess
from pathlib import Path

import pytest

from rot.core.git_cli import (
    GitAdapter,
    GitStatus,
    parse_status,
    validate_branch,
)


def _porcelain() -> bytes:
    return (
        b"# branch.oid 0123456\0"
        b"# branch.head main\0"
        b"# branch.upstream origin/main\0"
        b"# branch.ab +2 -1\0"
        b"1 .M N... 100644 100644 100644 aaaa bbbb src/main.py\0"
        b"1 M. N... 100644 100644 100644 aaaa bbbb docs/note with space.md\0"
        b"2 R. N... 100644 100644 100644 aaaa bbbb R100 new name.py\0old name.py\0"
        b"? scratch.txt\0"
        b"u UU N... 100644 100644 100644 100644 aaaa bbbb cccc conflict.py\0"
    )


def test_parse_porcelain_v2_branch_and_files():
    status = parse_status(_porcelain())

    assert status.is_repo
    assert status.branch == "main"
    assert status.upstream == "origin/main"
    assert status.ahead == 2
    assert status.behind == 1
    assert status.changed == 5
    by_path = {file.path: file for file in status.files}
    assert by_path["src/main.py"].status == "M"
    assert by_path["src/main.py"].staged is False
    assert by_path["src/main.py"].unstaged is True
    assert by_path["docs/note with space.md"].status == "M"
    assert by_path["docs/note with space.md"].staged is True
    renamed = by_path["new name.py"]
    assert renamed.status == "R"
    assert renamed.original_path == "old name.py"
    assert renamed.label == "Renamed from old name.py"
    assert by_path["scratch.txt"].kind == "untracked"
    assert by_path["scratch.txt"].tone == "added"
    assert by_path["conflict.py"].kind == "unmerged"
    assert by_path["conflict.py"].tone == "conflict"


def test_parse_detached_head_and_empty_status():
    status = parse_status(b"# branch.oid abc\0# branch.head (detached)\0")

    assert status.is_repo
    assert status.branch == ""
    assert status.summary == "detached HEAD"


def test_discardable_requires_worktree_change():
    status = parse_status(_porcelain())
    by_path = {file.path: file for file in status.files}

    assert by_path["src/main.py"].discardable
    assert not by_path["docs/note with space.md"].discardable
    assert not by_path["scratch.txt"].discardable


def test_validate_branch_rejects_options():
    assert validate_branch(" feature/x ") == "feature/x"
    with pytest.raises(ValueError):
        validate_branch("--force")
    with pytest.raises(ValueError):
        validate_branch("")


def test_commit_and_sync_runs_steps_in_order(tmp_path: Path, monkeypatch):
    adapter = GitAdapter(tmp_path)
    seen: list[tuple[str, tuple[str, ...]]] = []

    def fake_run(label, args, on_success=None, capture=None, report=True):
        seen.append((label, tuple(args)))
        if on_success is not None:
            on_success()

    monkeypatch.setattr(adapter, "_run", fake_run)
    adapter.commit_and_sync("ship it", stage_all=True)

    assert seen == [
        ("Commit and Sync", ("add", "-A")),
        ("Commit and Sync", ("commit", "-m", "ship it")),
        ("Commit and Sync", ("pull", "--ff-only")),
        ("Commit and Sync", ("push",)),
    ]
    adapter.shutdown()


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, check=True, text=True
    )


@pytest.mark.skipif(
    subprocess.run(["git", "--version"], capture_output=True).returncode != 0,
    reason="git is not installed",
)
def test_git_adapter_status_stage_and_discard(qtbot, tmp_path: Path):
    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    tracked = tmp_path / "tracked.py"
    tracked.write_text("one = 1\n", encoding="utf-8")
    _git(tmp_path, "add", "tracked.py")
    _git(tmp_path, "commit", "-m", "initial")
    tracked.write_text("one = 2\n", encoding="utf-8")
    (tmp_path / "new file.txt").write_text("new\n", encoding="utf-8")

    adapter = GitAdapter(tmp_path)
    with qtbot.waitSignal(adapter.statusChanged, timeout=5000) as blocker:
        adapter.refresh()
    status: GitStatus = blocker.args[0]
    assert status.branch == "main"
    assert status.changed == 2
    assert {file.path for file in status.files} == {"tracked.py", "new file.txt"}

    with qtbot.waitSignal(adapter.actionFinished, timeout=5000) as staged:
        adapter.stage(("new file.txt",))
    assert staged.args[1] is True, staged.args[2]
    assert (tmp_path / ".git" / "index").exists()

    with qtbot.waitSignal(adapter.statusChanged, timeout=5000) as refreshed:
        adapter.refresh()
    files = {file.path: file for file in refreshed.args[0].files}
    assert files["new file.txt"].staged

    with qtbot.waitSignal(adapter.actionFinished, timeout=5000) as discarded:
        adapter.discard(("tracked.py",))
    assert discarded.args[1] is True, discarded.args[2]
    assert tracked.read_text(encoding="utf-8") == "one = 1\n"
    adapter.shutdown()
