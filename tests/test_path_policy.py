from pathlib import Path

import pytest

from rot.core.path_policy import PathPolicyError, child_path, ensure_within, validate_name


def test_validates_single_component_names():
    assert validate_name("  notes.md  ") == "notes.md"
    for name in ("", "  ", ".", "..", "../escape", "a/b", "a\\b", "/tmp/x"):
        with pytest.raises(PathPolicyError):
            validate_name(name)


def test_child_path_stays_inside_project(tmp_path: Path):
    child = child_path(tmp_path, tmp_path, "notes.md")
    assert child == tmp_path / "notes.md"


def test_rejects_symlink_escape(tmp_path: Path):
    root = tmp_path / "project"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "escape").symlink_to(outside, target_is_directory=True)
    with pytest.raises(PathPolicyError):
        ensure_within(root, root / "escape" / "file.txt")


def test_rejects_project_root_as_destructive_target(tmp_path: Path):
    with pytest.raises(PathPolicyError):
        ensure_within(tmp_path, tmp_path)
