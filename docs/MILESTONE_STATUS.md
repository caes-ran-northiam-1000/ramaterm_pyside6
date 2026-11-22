# Rama Open Terminal — implementation status

**Plan:** `ramaterm_designplan.md`  
**Snapshot:** Editor navigation, workspace session restore, hot-exit recovery, external-change handling, project search/replace, Quick Open, the command palette, terminal panes with shell integration and links, Git status/actions, optional Ruff diagnostics, the settings/keybinding/menu/logging surface, and directory-mode packaging with DMG and release automation are implemented; v0.2 signing/notarization and manual audits remain in progress  
**Verification date:** 2026-11-18

## Verified baseline

- `PYTHONPATH=src QT_QPA_PLATFORM=offscreen pytest -q`: **175 passed**.
- `ruff check --select E,F,I src tests` passes.
- Changed-file Ruff formatting checks pass; whole-repository formatting still reports older
  pre-existing formatting drift.
- `uv build --out-dir /tmp/rot-untouched-shell-build`: wheel and source distribution build.
- The wheel-extracted `rot.ui.main.MainWindow` smoke test passed in Qt offscreen mode, including
  local xterm WebEngine initialization; the package no longer contains the old project-window or
  expanded-titlebar adapter modules.

The current tests do not verify native macOS titlebar appearance, IME behavior, performance budgets,
signing, notarization, accessibility, or behavior on a clean installed Mac. The product window no
longer applies the old expanded-titlebar adapter; it uses the supplied shell's standard window
configuration.

## User-directed shell and terminal work

Implemented and tested:

- The supplied shell is the actual app window without changes to its `Drawer`/main structure or to
  `shell.py`. The product window adds the real file manager inside the drawer and the
  editor/terminal workspace inside the shell's main panel.
- The shell's own header remains at its supplied 56 px height. Its project title label is removed;
  the editor tab strip now lives in the header, followed by the file find action.
  Editor tabs use colored file icons, custom close buttons, and an active-pill state. The duplicate
  relative-path/size/encoding label at the editor's right edge is removed. The file tree starts
  directly below the header and shows folder/file icons under a small "Files" label. The empty
  editor shows a centered state with shortcut hints. The terminal action bar is compact with vector
  icons. Editor Save remains available by keyboard shortcut and the editor-tab context menu;
  Reload from Disk is available by shortcut and the same context menu.
- Terminal text is 10.4 px (20% below its 13 px baseline). The terminal dock is hidden by default
  and toggled from the header's right-edge terminal button or ⌘`. Its session tabs, new-session
  control, and save/copy/clear/pop-out actions share one compact 36 px header row, and the dock is
  drawn as a bordered rounded card. Session tabs keep their rounded inset active state, close
  buttons, rename, add-session, and overflow scrolling. Pop-out windows use a compact single-line
  header. zsh sessions load the user's own dotfiles but replace the prompt with the working
  folder only (for example `ramaterm % `), dropping user@host and environment prefixes.
- The supplied shell was replaced with a refined version of the same drawer layout. The drawer
  opens at 360 px, is splitter-draggable from the 54 px rail up to 560 px, and retracts to the rail
  with an `OutCubic` animation whose duration scales with the interrupted distance; a drag past the
  rail threshold collapses it without losing state. In the collapsed rail the tree is tucked away
  while the toggle and the settings control stay visible. The editor/terminal divider remains
  user-resizable.
- The drawer footer opens an in-shell Appearance page (Back/`Appearance` header, live preview
  cards). Twelve themes ship: Midnight (default), Graphite, Slate, Paper, Frost, Obsidian,
  Charcoal, Smoke, Silver, Ash, Amethyst, and Sage. Switching is
  live across QSS, palette, vector icons, syntax highlighting, and xterm colors, and does not
  recreate widgets, so tabs, edits, and terminal sessions survive. The chosen theme persists in
  `settings.theme`; legacy `appearance` values migrate to Midnight or Paper.
- Below the theme cards, a Fonts section selects the terminal, file-browser, and editor typefaces
  from every installed system font. Each surface opens an in-app `FontPickerDialog`: searchable
  family list, face/variant list (Thin through ExtraBold, upright and italic), live preview, and
  an Apply button. The list is built from the live font database each time it opens, so newly
  installed fonts appear without a restart. Choices apply to the xterm view (family and weight),
  file tree, and open editors, and persist in `terminal_font`, `browser_font`, `editor_font` plus
  their `_font_style` companions.
- The right workspace keeps the edge-to-edge editor above the resizable bottom terminal dock.
- Double-clicking blank space in the file drawer starts the New File flow. Double-clicking the
  empty editor tab strip opens an untitled editor buffer; Save runs Save As, then the tab adopts
  the chosen file name and keeps normal dirty tracking, reload, rename, and close behavior.
  Click bursts are debounced and a blank untouched Untitled buffer is reused instead of stacking
  duplicate tabs.
- Zoom In / Zoom Out / Actual Size commands (⌘=, ⌘−, ⌘0) scale the QSS text, editor, file-tree,
  and terminal fonts across all windows for the session.
- Removed the former Overview/inspector pane and its controls/styles. Legacy `inspector_width`
  settings are ignored during settings migration.
- The terminal dock supports multiple named tabs, automatic names, rename, switching, and close.
- Closing a running session or project window asks before terminating its PTY.
- Each session has an independent `PtySession`; popping a view out does not close its shell, and
  closing the popup re-docks it. Only the active session view drives PTY resize.
- Workspace session persistence is implemented. Each window saves geometry, drawer width and
  collapsed state, editor/terminal splitter sizes, terminal dock visibility, open file tabs with
  cursor/scroll positions, the active tab, and terminal tab names/order/cwds. State is written on a
  debounce and on close. `rot` with no path restores the saved windows; `rot <path>` opens that
  folder. Restore validates and clamps the file, backs up invalid state, skips missing files, and
  starts a fresh shell at each saved folder (zsh records its cwd from its `precmd` hook). Restored
  terminal tabs are labeled `· restored`.
- Hot-exit recovery and external-change handling are implemented. Dirty buffers are snapshotted
  while editing and offered after an unclean exit; recovery reopens path-backed buffers as dirty,
  moves missing files to Untitled buffers, and never touches the originals. Declining clears the
  snapshots. Open files are watched: clean buffers reload after external edits, dirty buffers get
  a Compare/Reload/Keep Mine banner, and deleted files keep their in-memory buffer. Own saves are
  ignored via disk identity.
- Editor navigation is implemented. The find bar now hosts Replace and Replace All with
  independent case, whole-word, and regex toggles; Replace works on the selected match or the next
  one, and Replace All applies every match in one undo block and reports the count. Regex
  replacements expand `$0`–`$n` and `${n}` captures. Invalid patterns are reported without editing.
  Go to Line (⌘G) clamps to the document and a footer shows `Ln, Col` for the active tab. Close
  Others, Close Tabs to the Right, and Reopen Closed Tab (⌘⇧T) use the existing discard guard; the
  reopen stack holds ten entries and restores paths, cursor, scroll, and untitled text. Saved
  window state now includes each tab's selection range.
- Project search, Quick Open, and the command palette are implemented. `rot/core/rg.py` streams
  `rg --json` results on a `QProcess` and caches an `rg --files` index with fuzzy ranking and a
  directory-walk fallback when ripgrep is unavailable. The search page groups results by file,
  applies case/word/regex/include/exclude options, cancels by killing the child, and opens a
  result at its line and column. Project replace builds a per-file preview, requires confirmation,
  preserves encoding/CRLF, skips binary and out-of-root files, and reports failures per file.
  Quick Open (⌘P) ranks recent files first; the command palette (⌘⇧P) searches the existing
  registry. Next/previous result and tab navigation, filename matching in project search, and
  watcher-driven index invalidation remain unimplemented.
- Terminal panes, shell integration, links, and scrollback persistence are implemented. The dock
  is a tree of `TerminalGroup` panes inside nested splitters; Split Right / Split Down and the tab
  context menu create panes, the focused pane owns the shared header and tab strip, and closing a
  pane's last tab removes it and collapses a single-child splitter. New and duplicated sessions
  inherit the active session's working directory; names are unique across all panes. The generated
  zsh config emits OSC 133 prompt/command markers (still sourcing user dotfiles and keeping the
  folder-only prompt), so tabs show `· exit N` for failed commands and tooltips show the last exit
  status, duration, and cwd. Scrollback search scans the xterm buffer with case-insensitive match
  counts and next/previous wrap-around. URLs and `path:line[:column]` links are clickable: local
  paths must resolve to existing files inside the project root and open in editor tabs, while web
  URLs require confirmation. Pending output is capped at 2 MiB with a visible truncation notice;
  each saved terminal keeps up to 128 KiB of base64 scrollback, replayed under a new shell with a
  `[restored scrollback - new shell]` marker.
- Git status and actions are implemented through `rot/core/git_cli.py`. A `QProcess` adapter runs
  `git status --porcelain=v2 -z --branch` and all mutations as argument arrays, parsing branch,
  upstream, ahead/behind, renames, unmerged entries, and non-UTF-8 paths. The header Git chip
  (⌘⇧G) and drawer Git bar show the branch and change summary, and drawer file names are
  tone-colored. The Git page stages and unstages selections, opens a read-only unified diff,
  commits with optional stage-all, pushes, pulls only with `--ff-only`, lists/switches branches,
  and creates branches. Discard is limited to unstaged tracked changes, lists the files, defaults
  to Cancel, and keeps staged changes; untracked files are never deleted. The page refreshes every
  eight seconds while visible and after save, replace, trash, and rename. Failures show Git's own
  error and never alter editor buffers; Git config, hooks, credential helpers, and signing are
  inherited from the user's environment.
- Optional Ruff diagnostics are implemented. Python files are checked on save or through Check
  File with Ruff, using `ruff check --output-format=json --no-fix` as a subprocess. The editor
  status row reports the problem count or "Ruff clean", and the Problems dialog lists severity,
  code, message, and line/column navigation. Diagnostics run lazily and never block editing,
  saving, or terminal output.
- Settings, keybindings, menus, and logging are implemented. Settings use schema 2 with one
  validated snapshot applied app-wide through `rot.app.update_settings`. Version 1 files are backed
  up to `settings.json.v1-backup-<timestamp>` and rewritten once with legacy `appearance` mapped;
  invalid files (including a boolean `schema_version`) move to
  `settings.json.invalid-<timestamp>-<uuid>` and defaults start with a warning. The in-shell
  Settings surface has Appearance, Workspace, Editor, Terminal, Search & Git, and Keybindings tabs
  and reports ripgrep/Git availability in place. Editor preferences drive tab size and spaces,
  literal-tab mode, Shift-Tab block unindent, Return auto-indent, line numbers, wrapping, delayed
  autosave, and Python-only Ruff format-on-save. Terminal cursor, scrollback, line height,
  copy-on-select, text scale, shell, and environment options apply to open or new sessions, and
  invalid shells fall back to `$SHELL` or `/bin/zsh`. The Keybindings tab edits every registry
  command with conflict detection, explicit resolution, reset to defaults, and persisted overrides
  that refresh actions, menus, and the palette. Standard macOS App/File/Edit/View/Navigate/Git/
  Terminal/Window/Services/Help menus come from the same command registry; File → Open Recent
  lists up to 20 existing folders, and About, third-party notices, and Reveal Logs are available.
  Rotating structured logs (2 MiB, three backups) capture Qt messages and uncaught exceptions at
  `~/Library/Logs/Rama Open Terminal/rot.log`.
- Directory-mode packaging and release automation are implemented. `packaging/ramaterm.spec` builds
  an arm64 `Rama Open Terminal.app` with the Python runtime, Qt/PySide6, Qt WebEngine helper and
  resources, vendored xterm assets, notices, and license texts. `scripts/build_macos_app.sh`
  builds, ad-hoc signs, and verifies the bundle; `scripts/build_dmg.sh` creates and verifies a
  227 MB compressed DMG from the 518 MB app. `scripts/verify_bundle.sh` checks assets, licenses,
  dynamically linked Qt/WebEngine, the helper path, the bundle identifier, the signature, and a
  frozen `--help` launch. The frozen app starts offline in Qt offscreen mode and reports startup
  complete. `scripts/sign_and_notarize.sh` signs with hardened runtime, notarizes, staples, and runs
  `spctl`; it requires credentials not available here. The license inventory, full texts, LGPL
  relinking guide, release checklist, and v0.2.0 release notes are in `docs/`.
- Updated the design plan, README, and decision records 0004–0013 to match the current shell,
  theme catalog, session, recovery, watcher, editor-navigation, search, terminal, Git,
  diagnostics, settings/menu/logging, and packaging behavior. The former splitter-based
  project-window module and expanded-titlebar adapter were removed; app window creation uses
  `rot.ui.main.MainWindow`.

Per-session and per-profile terminal settings, bash shell integration, and split-layout
serialization remain unimplemented. Interactive rebase, merge-conflict resolution, inline blame,
and an editor-native diff renderer remain deferred.

## Other plan progress

- M1 foundations: `rot` CLI/package with `pyterm` compatibility, command registry, settings
  validation/persistence, a twelve-theme token catalog with an in-app appearance picker, and
  wheel-level WebEngine assets are implemented.
- M2 groundwork: document identity/persistence is separated from the widget and the native editor
  implements an initial backend contract. The Monaco/CodeMirror spike and its target-Mac
  performance/IME/offline/recovery gates are not complete.
- M0 release-level terminal shutdown and destructive-operation audits remain incomplete.
- M3: editor groups, Markdown preview, and full terminal profile support remain unfinished. M4:
  next/previous result and tab navigation, filename matching, watcher-driven index invalidation,
  and the cached 50k-file latency benchmark remain unfinished. M6 is implemented except for
  deferred interactive rebase, conflict resolution, inline blame, and editor-native diff rendering.
- M7 is implemented: schema-2 settings with migration backups, the six-tab settings surface,
  keybinding overrides and conflict resolution, enablement reasons, menus, Open Recent, About,
  notices, and rotating logs. Decision record
  `docs/decisions/0012-settings-keybindings-menus-and-logging.md` covers the design.
- M8 is partial: registry-driven menus, Services/Hide/Quit roles, Open Recent, and accessible names
  are implemented; the Dock menu, Finder open events, full-screen/Spaces/display checks, terminal
  key pass-through audit, and the VoiceOver, keyboard-only, contrast, focus-order, and Reduce
  Motion audits still require a target Mac.
- M9 is partial: the directory-mode bundle, DMG, notices/license inventory, relinking guide,
  release checklist, and release notes are implemented and the unsigned bundle was built and
  smoke-launched. A same-version QtCore replacement was re-signed and relaunched successfully, so
  the bundle is replaceable. Developer ID signing, notarization, stapling, clean-machine
  installation, a modified-Qt relinking test, and packaged performance measurements remain
  unverified.

See `docs/ramaterm_designplan.md` and `docs/decisions/` for the governing scope and decisions.
