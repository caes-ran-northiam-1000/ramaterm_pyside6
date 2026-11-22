import os
from pathlib import Path

from rot.core.pty_session import (
    MINIMAL_PROMPT,
    parse_environment,
    resolve_shell,
    write_zsh_config,
)


def test_zsh_config_sources_user_dotfiles_and_sets_folder_prompt(tmp_path: Path):
    write_zsh_config(tmp_path)

    for name in (".zshenv", ".zprofile", ".zlogin"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert f'$HOME/{name}"' in text

    rc = (tmp_path / ".zshrc").read_text(encoding="utf-8")
    assert '"$HOME/.zshrc"' in rc
    assert "add-zsh-hook precmd _rot_prompt" in rc
    assert f"PROMPT='{MINIMAL_PROMPT}'" in rc
    assert "RPROMPT=''" in rc
    assert "133;D" in rc
    assert "133;A" in rc
    assert "133;C" in rc
    assert "add-zsh-hook preexec _rot_preexec" in rc
    assert MINIMAL_PROMPT == "%1~ %# "


def test_zsh_config_records_the_working_directory(tmp_path: Path):
    cwd_file = tmp_path / "cwd"
    write_zsh_config(tmp_path, cwd_file)

    rc = (tmp_path / ".zshrc").read_text(encoding="utf-8")

    assert '"$PWD"' in rc
    assert f'"{cwd_file}"' in rc


def test_parse_environment_accepts_comments_quotes_and_equals():
    text = (
        "# comment\n"
        "\n"
        "PLAIN=value\n"
        'QUOTED="two words"\n'
        "SINGLE='literal'\n"
        "WITH_EQUALS=a=b=c\n"
        "NO_EQUALS\n"
        "=missing-key\n"
        "1BAD KEY=x\n"
    )

    assert parse_environment(text) == {
        "PLAIN": "value",
        "QUOTED": "two words",
        "SINGLE": "literal",
        "WITH_EQUALS": "a=b=c",
    }


def test_resolve_shell_uses_configured_file_path(tmp_path: Path):
    shell = tmp_path / "custom-shell"
    shell.write_text("#!/bin/sh\n", encoding="utf-8")
    shell.chmod(0o755)

    assert resolve_shell(str(shell)) == str(shell)
    assert resolve_shell("") == (os.environ.get("SHELL") or "/bin/zsh")
    assert resolve_shell(str(tmp_path / "missing")) == (
        os.environ.get("SHELL") or "/bin/zsh"
    )


def test_resolve_shell_finds_named_program_on_path(tmp_path: Path, monkeypatch):
    binary = tmp_path / "fakeshell"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    binary.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))

    assert resolve_shell("fakeshell") == str(binary)
