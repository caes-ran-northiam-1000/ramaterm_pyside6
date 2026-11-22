# Decision 0009: Project search, Quick Open, and the command palette

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- `rot/core/rg.py` owns all search plumbing and keeps it out of widgets. `ProjectSearch` runs
  `rg --json --color never` as a `QProcess` and parses line-buffered stdout into `SearchMatch`
  values. `.gitignore` and ripgrep's defaults apply; case, whole-word, regex, include, and exclude
  options become argument arrays. Cancellation kills the process, so no child survives a cancelled
  search. `rg` is never invoked through a shell and user input is never interpolated into a command
  string.
- Include and exclude filters are comma/space-separated glob lists, each passed as `--glob` or
  `--glob !<pattern>`. The query is passed after `--`. When `rg` is unavailable the UI still
  opens; search reports the failure, and Quick Open falls back to an `os.walk` index so the app
  remains usable on a machine without ripgrep.
- `FileIndex` caches `rg --files --null --no-messages` output on first use and is marked stale on
  trash and rename. Fuzzy ranking gives credit for contiguous runs, word starts, and basename
  matches, and places recently opened files first among equal scores. The index is rebuilt lazily
  on the next Quick Open after a workspace change rather than watched continuously; incremental
  watcher invalidation remains future work.
- `rot/ui/palette.py` hosts both palettes on one dialog: a filtered list with keyboard handling,
  an initial fill, and a `chosen` signal. Quick Open ranks absolute paths and opens the target in
  the editor. The command palette reads the existing `CommandRegistry`, skips disabled commands,
  and invokes the registered handler directly, so menus, shortcuts, and the palette never drift.
- `rot/ui/search_page.py` is a page inside the shell's existing `QStackedWidget`, reusing the
  shell header's Back button and page title. Results stream into one tree grouped by file; each
  leaf stores the absolute path, line, and column, and activation calls `viewer.open_file` before
  moving the cursor. Header workspace widgets are hidden while the page is open and restored on
  Back, matching the Settings page. The last query and filters live for the window session.
- Project replace is a two-phase operation. `build_replace_preview` lists matching files with
  `rg --files-with-matches`, classifies each as text, reads it with the existing encoding/CRLF
  detection, counts replacements, and records the first three affected lines. Files outside the
  root, non-text files, unreadable files, and files beyond the preview cap are reported as skipped.
  `ReplacePreviewDialog` shows the changes and requires confirmation; `apply_replace_preview`
  re-reads each file, substitutes with Python `re`, and writes through `file_ops.atomic_write`, so
  encoding and line endings survive. Failure is reported per file and never aborts the others.
- Preview building and application run in a `QThread` worker with `subprocess.run`, keeping the
  UI responsive without a second async protocol. The worker owns no widgets; results arrive over
  signals and the thread is released after each run. The project replace command re-runs the
  search afterward so the page reflects the edits.
- Regex replacements accept `$1` and `${1}` captures in the project replace field. They are
  translated to Python `\g<1>` for project replace; the in-file editor keeps `QRegularExpression`
  semantics. Both surfaces document the expansion in their placeholders.
- Commands: `edit.findInProject` (`Ctrl+Shift+F`/`⌘⇧F`), `project.replace`
  (`Ctrl+Shift+H`/`⌘⇧H`), `file.quickOpen` (`Ctrl+P`/`⌘P`), and `view.commandPalette`
  (`Ctrl+Shift+P`/`⌘⇧P`). Next/previous result navigation and next/previous tab navigation remain
  unimplemented.
