#!/usr/bin/env python3
"""ramaterm.py - launch Rama Terminal.

Usage:  python ramaterm.py [folder]     (defaults to the current folder)
"""
import os
import sys
from pathlib import Path

# If this file lives OUTSIDE the pyterm folder, set this path
# (or export RAMA_HOME). Example: "/Users/you/pyterm"
RAMA_HOME = os.environ.get("RAMA_HOME", "")


def find_home() -> Path:
    for c in (RAMA_HOME, Path(__file__).resolve().parent, Path.cwd()):
        if c and (Path(c) / "src" / "pyterm").is_dir():
            return Path(c).resolve()
    sys.exit("ramaterm: can't find the pyterm folder. Set RAMA_HOME at the top of this file.")


home = find_home()

# Re-run inside pyterm's own virtualenv (created by `uv sync`) so dependencies are found.
venv = home / ".venv"
venv_py = venv / "bin" / "python"
if venv_py.exists() and Path(sys.prefix).resolve() != venv.resolve():
    os.execv(str(venv_py), [str(venv_py), os.path.abspath(__file__), *sys.argv[1:]])

sys.path.insert(0, str(home / "src"))

from pyterm.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()