# Decision 0011: Git adapter and Ruff diagnostics

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- Git is invoked through `GitAdapter` (`rot/core/git_cli.py`) using `QProcess` and argument arrays;
  user branch names, paths, and commit messages are never interpolated into a shell string. The
  adapter runs status refreshes and actions asynchronously, one action at a time, and kills owned
  processes on shutdown. `git` is resolved with `shutil.which("git")` and a missing executable is
  reported as an actionable failure instead of crashing.
- Status is read with `git status --porcelain=v2 -z --branch`. The parser handles headers (branch,
  upstream, ahead/behind, oid), ordinary entries, renames/copies with their extra `NUL`-separated
  original path, unmerged entries, untracked and ignored files, and decodes paths with
  `surrogateescape`. Renames retain the original path for the display label.
- `MainWindow` owns a `GitPage` in the workspace stack. A header Git chip and the drawer's
  `gitBar` show the branch, ahead/behind counts, and changed-file count; changed drawer file names
  are tone-colored by status. The chip is hidden outside repositories. Access is `⌘⇧G` or the
  drawer bar, and Back returns to the previous workspace page.
- `GitPage` provides stage, unstage, discard, commit (with an optional stage-all step), push,
  pull `--ff-only`, branch listing, switch, and create. Actions report failures in a warning
  dialog with Git's own stderr; commands inherit the user's Git config, hooks, credential helper,
  and signing setup. The app never prompts for credentials itself.
- Discard only targets tracked files with worktree changes, uses `git restore --worktree`, and
  requires an explicit Discard/Cancel confirmation that defaults to Cancel and lists the affected
  files. Staged changes are preserved and untracked files are never deleted. Unstage uses
  `git restore --staged`.
- Branch names are validated to reject empty values, option-like leading `-`, and NUL/newline
  characters before `git switch` or `git switch -c`. Switching with a changed working tree asks
  for confirmation. The current branch is preserved in the selector even when `git branch` output
  has not arrived yet.
- The per-file diff is a read-only unified diff (`git diff --no-color --unified=3`, plus
  `--cached` for a file whose changes are fully staged) shown in a monospaced dialog. Interactive
  rebase, merge-conflict resolution, inline blame, and an editor-native diff renderer remain
  deferred.
- Status refreshes every eight seconds only while the Git page is visible, and also after saves,
  project replace, trash, and rename. Actions triggered while another action is running are
  disabled. A failed Git action never closes or modifies an editor buffer.
- Ruff diagnostics are optional and lazy. `RuffRunner` (`rot/core/diagnostics.py`) starts
  `ruff check --output-format=json --no-fix -- <path>` as a subprocess only when a Python file is
  saved or the user runs `Check File with Ruff`. Availability is checked before spawning, results
  are cached per visible path, and the status row shows a problem count or "Ruff clean". The
  Problems dialog lists line/column, severity, code, message, and location navigation. Running
  diagnostics never blocks editing, saving, or terminal output and no LSP management is added.
