# Rama Open Terminal

A terminal-first macOS development workspace built with PySide6, xterm.js and a local pseudo-terminal.

## Run

Requires Python 3.11+, PySide6 with Qt WebEngine/WebChannel, and `uv`. Project search and Quick
Open use the `rg` executable when it is on `PATH`; without it, search reports that ripgrep is
missing and Quick Open falls back to a slower directory walk. The Git page uses the installed
`git` executable, and Ruff diagnostics are available when `ruff` is on `PATH`.

```sh
./scripts/fetch_xterm.sh   # one-time: vendors the pinned xterm.js assets locally
uv sync
uv run python -m rot [path/to/project]
```

The application starts a login shell in the selected project directory. Project files and terminal
traffic remain local. The runtime terminal/editor assets are loaded from the application bundle;
there is no CDN dependency at runtime.

## Current capabilities

- The drawer shell in `src/rot/ui/shell.py` is the outer window. The file manager lives inside its
  animated drawer (360 px default, splitter-draggable up to 560 px, 54 px rail); the editor and
  resizable bottom terminal dock are inside its main panel.
- The shell uses a 56 px header with no project title. The editor tab strip sits directly in the
  header, followed by the find action; the duplicate path/size metadata label at the editor's
  right edge is removed. Dragging the drawer's right edge resizes it, and dragging it closed past
  the rail threshold collapses the file tree.
- "Settings & more" at the bottom of the drawer opens an in-shell six-tab Settings surface
  (Appearance, Workspace, Editor, Terminal, Search & Git, Keybindings). The Appearance tab shows
  preview cards. Twelve themes are available — Midnight (default), Graphite, Slate, Paper, Frost,
  Obsidian, Charcoal, Smoke, Silver, Ash, Amethyst, and Sage — and
  switching applies live across the QSS, palette, icons, syntax colors, and terminal without
  losing open tabs, edits, or sessions. The choice persists across launches. Below the theme
  cards, a Fonts section picks the terminal, file-browser, and editor typefaces from every
  installed system font. Each surface opens an in-app picker with a searchable family list, a
  face/variant list, and a live preview, so any face (Thin, Light, Medium, Semibold, Bold,
  ExtraBold, italics) is selectable; Apply commits the choice immediately and it persists.
- Settings use schema 2 with one validated snapshot applied to every window. Version 1 files are
  backed up to `settings.json.v1-backup-<timestamp>` and rewritten once; invalid files are moved
  to `settings.json.invalid-<timestamp>-<uuid>` and defaults start with a warning. The other tabs
  cover workspace restore and exit confirmation, editor indentation/wrapping/line numbers/
  auto-indent/autosave/format-on-save, terminal shell/environment/scrollback/cursor/copy-on-select/
  integration/dock, search defaults, the Git executable and refresh interval, and availability
  status for ripgrep and Git. Editor and terminal changes apply to open views immediately, and
  shell/environment changes apply to new sessions.
- The Keybindings tab edits every registered command with conflict detection and explicit
  resolution, Reset All to Defaults, and persisted overrides that update actions, menus, and the
  command palette. Commands expose disabled reasons on hover and in the palette.
- Standard macOS application, File, Edit, View, Navigate, Git, Terminal, Window, Services, and Help
  menus are built from the same command registry. File → Open Recent lists up to 20 existing
  project folders and can be cleared; About, third-party notices, and Reveal Logs are reachable
  from the application and Help menus. Rotating structured logs (2 MiB, three backups) are written
  to `~/Library/Logs/Rama Open Terminal/rot.log` with Qt messages and uncaught exceptions.
- Single-click file opening with IDE-style tabs that retain per-file edits and dirty state, with
  colored file icons and custom close buttons. Double-clicking empty space in the file drawer
  starts New File, and double-clicking the empty editor tab strip opens an untitled buffer that
  is written to disk through Save As. Repeated double-clicks reuse a blank Untitled buffer, so
  they never stack duplicate tabs.
- Editor Save/Reload toolbar buttons are removed; Save and Reload from Disk remain available through
  keyboard shortcuts and the editor-tab context menu. The empty editor shows a centered "No file
  open" state with shortcut hints.
- Project file tree with folder/file icons and create, rename, trash, reveal, and copy-path actions.
- A shared vector icon set for header navigation, editor tabs, terminal actions, and the file tree.
- Project-root path checks, including symlink-escape rejection for file operations.
- Text editor with syntax highlighting, line numbers, dirty-state tracking, atomic saves,
  encoding/line-ending preservation, reload, and in-file Find.
- Find and Replace with case, whole-word, and regular-expression toggles; Replace All applies in a
  single undo block and regex replacements expand `$1` captures. Go to Line (⌘G) is paired with a
  cursor line/column indicator.
- Editor tab actions for Close Others, Close Tabs to the Right, and Reopen Closed Tab (⌘⇧T) over a
  bounded stack. Saved windows also restore each tab's selection range.
- Quick Open (⌘P) ranks a cached `rg --files` index with fuzzy scoring and recently opened files
  first, falling back to a directory walk when ripgrep is not installed. The command palette
  (⌘⇧P) searches the same command registry that drives menus and shortcuts.
- Project search (⌘⇧F) streams `rg --json` matches grouped by file with line previews, case,
  whole-word, regex, include, and exclude options; cancelling kills the search process, and a
  result opens at its exact line and column. Project replace (⌘⇧H) previews every affected file
  and requires confirmation, preserving encoding and line endings and skipping binary files.
- Dirty-document confirmation before trashing an open file; open-document paths follow renames.
- Recoverable file-load errors and external-change confirmation before overwriting a file. Open
  files are watched: clean buffers reload after an external edit, dirty buffers show a
  Compare/Reload/Keep Mine banner, and deleted files keep their in-memory buffer.
- Hot-exit recovery: dirty buffers are snapshotted while editing, and an unexpected exit offers to
  restore them on the next launch without touching the files on disk.
- Image preview and external-app handling for unsupported/binary files.
- xterm.js terminal backed by a PTY with a minimal folder-only prompt (`ramaterm % `) that still
  sources the user's zsh configuration, bounded scrollback replay, output batching, debounced
  terminal resizing, copy/save/clear, 10.4 px terminal text, inset rounded session tabs with
  centered names and overflow scrolling, active-process close confirmation, and per-session
  pop-out/re-dock. The dock is hidden by default and toggled by the terminal button at the header's
  right edge (⌘`). Session tabs, the new-session control, and the save/copy/clear/pop-out actions
  share one compact header row, and the dock is drawn as a bordered card.
- Terminal panes split right or down from the pane header or tab context menu; the focused pane
  owns the tab strip and actions, closing a pane's last tab removes it, and new or duplicated
  sessions inherit the active working directory. The generated zsh config emits OSC 133 markers,
  so failed commands are labeled `· exit N` and tooltips show exit status, duration, and cwd.
- Terminal scrollback search (⌘F in the dock) scans the buffer with match counts and
  next/previous wrap-around. URLs and `path:line[:column]` links open on click; local links must
  exist inside the project root and web links ask before leaving the app.
- Pending output is capped at 2 MiB with a temporary truncation notice. Saved terminals keep up
  to 128 KiB of scrollback and replay it under a fresh shell with a visible
  `[restored scrollback - new shell]` marker.
- Git changes are visible without leaving the workspace: a header Git chip (⌘⇧G) and the drawer's
  Git bar show the branch, ahead/behind counts, and changed-file count, and drawer file names are
  tone-colored by status. The Git page stages and unstages selected files, commits (optionally
  staging all changes), pushes, pulls only with `--ff-only`, lists and switches branches, creates
  branches, and shows a read-only unified per-file diff. Discard requires a confirmation that
  defaults to Cancel, keeps staged changes, and never deletes untracked files. Status refreshes on
  save, replace, trash, rename, and every eight seconds while the page is visible; Git failures
  show the command's own error and never touch editor buffers. Git uses the installed executable,
  your config, hooks, and credential helper, and the app never prompts for credentials itself.
- Python files can be checked with Ruff from the editor. Diagnostics run lazily on save or through
  the Check File with Ruff command, show a problem count or "Ruff clean" in the editor status row,
  and open a Problems dialog with line/column navigation. Ruff is optional and never blocks
  editing, saving, or terminal output.
- Multiple independent project windows in one application process. Quitting saves each window's
  geometry, drawer state, splitter sizes, open tabs with cursor/selection/scroll, terminal
  visibility, and terminal names/working folders; a launch without a path argument restores them,
  and restored terminals start a fresh shell at the saved folder.
- Zoom In, Zoom Out, and Actual Size (⌘= / ⌘− / ⌘0) scale UI text together with the editor, file
  tree, and terminal fonts; zoom applies to every open window for the session.
- `rot` CLI and compatibility `pyterm` command/imports.
- Validated settings storage with recovery backups, a stable-ID command registry, and a
  token-driven theme catalog with a user-facing appearance and font/variant pickers.
- Core document ownership separated from the widget, with dirty-reload/close guards and external
  change detection before overwrite.
- `rot.ui.main.MainWindow` adds only product widgets and actions inside the supplied shell. The
  obsolete splitter-based project window implementation has been removed.

## Development

```sh
uv sync --all-groups
uv run pytest
uv run ruff check src tests
```

`xterm.js` assets are vendored by `scripts/fetch_xterm.sh` and must be present before launch.
The Qt WebChannel bootstrap script is read from Qt's bundled resource and injected into the local
terminal page, rather than being loaded through a `qrc:` URL in WebEngine.

## Release builds

```sh
./scripts/build_macos_app.sh   # dist/Rama Open Terminal.app (PyInstaller onedir)
./scripts/build_dmg.sh         # dist/Rama Open Terminal 1.0.0.dmg
```

`build_macos_app.sh` runs `scripts/verify_bundle.sh`, which checks bundled assets, notices and
license texts, dynamically linked Qt/WebEngine, the WebEngine helper path, and a frozen launch
smoke test. Signing and notarization need a Developer ID certificate and a stored `notarytool`
profile:

```sh
export CODESIGN_IDENTITY="Developer ID Application: Example Corp (TEAMID)"
export NOTARY_PROFILE="rot-notary"
./scripts/sign_and_notarize.sh
```

Third-party licenses and their full texts are in `docs/THIRD_PARTY_NOTICES.md` and
`docs/licenses/`; relinking instructions are in `docs/LGPL-COMPLIANCE.md`. Build and release steps,
manual checks, and known unverified items are in `docs/PACKAGING.md`,
`docs/RELEASE_CHECKLIST.md`, and `docs/RELEASE_NOTES-v0.2.0.md`.

## Current milestone and limitations

This project is being implemented milestone-by-milestone against `docs/ramaterm_designplan.md`.
M1 foundations are implemented; editor navigation (replace, go-to-line, tab lifecycle, selection
restore), workspace sessions, hot-exit recovery, external-change handling, Quick Open, the command
palette, project search/replace, terminal panes with shell integration, links, search, and
scrollback restore, Git status/actions with optional Ruff diagnostics, and the M7 settings,
keybinding, menu, and logging surface are implemented. M2 editor-engine evaluation remains
unfinished, and M8 integration/accessibility audits (Dock menu, Finder open events, keyboard-only,
VoiceOver, contrast, focus, and Reduce Motion checks) remain outstanding. Per-session terminal
profiles, custom user-authored themes, interactive rebase, conflict resolution, and full
accessibility work remain unfinished. Directory-mode packaging and DMG creation are implemented and
verified on arm64; a same-version Qt relinking test also passed. Developer ID signing, notarization,
clean-machine installation, a modified-Qt relinking test, and legal review still need to run on a
release machine. See `docs/MILESTONE_STATUS.md` for verified progress and limitations.
