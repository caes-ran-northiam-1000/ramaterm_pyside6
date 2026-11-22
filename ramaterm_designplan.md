# Rama Open Terminal --- Feature Plan (v0.2)

**Document:** `ramaterm_designplan.md`\
**Product:** Rama Open Terminal (ROT)\
**Target release:** v0.2.0\
**Plan revision:** 2.0 --- feature plan aligned with the implemented drawer model\
**Date:** 18 November 2026\
**Status:** Active implementation plan. The foundations, document model, drawer shell, tabbed
editor, tabbed terminal workspace, theme catalog, font pickers, and settings persistence are
implemented. v0.2 is not complete.\
**Baseline:** Current source tree (`src/rot`), 175 passing tests, `docs/MILESTONE_STATUS.md`, and
decision records `docs/decisions/0001`--`0012`.

This revision records capabilities only. Visual direction, typography guidance, icon style,
motion timing, and other cosmetic prescriptions are intentionally excluded. Appearance is treated
as a product feature with observable behavior and persisted state: the implemented theme catalog,
per-surface font selection, and session zoom are specified by what they do, not by how they look.

**Related documents**

- `docs/MILESTONE_STATUS.md` --- verified progress, test results, and open limitations.
- `docs/decisions/` --- architectural decisions, newest last.
- `README.md` --- user-facing run instructions and current capability summary.
- `docs/product-plan-v0.2.md` --- original product scope and licensing direction.

------------------------------------------------------------------------

## 1. Product definition and scope

### 1.1 What the product is

Rama Open Terminal is a terminal-first macOS development workspace. It combines:

- a project file drawer,
- a tabbed text editor with image preview,
- one or more real PTY-backed shell sessions in a dock,
- and a small set of project services (settings, commands, search, Git).

The product's identity is a tightly integrated terminal plus project navigation surface. It is
not a general-purpose IDE replacement, and it must not grow into one by accident.

### 1.2 Product promises

A user must be able to:

1. Open a folder and see its files immediately.
2. Open, edit, and save several files without losing work.
3. Create, rename, reveal, trash, and move project files from the app.
4. Run commands in one or more real shell sessions inside the app.
5. Keep terminal sessions alive while editor tabs are opened, closed, and rearranged.
6. Pop a terminal into its own window and re-dock it without killing its shell.
7. Search the current file and the project, and inspect and commit Git changes without leaving the
   app.
8. Close and reopen the app and recover the workspace, layout, and unsaved work.
9. Work fully offline after installation, with no telemetry.
10. Trust every destructive action to be explicit, confirmed, and recoverable.

### 1.3 Feature priorities

1. Data safety and process lifecycle.
2. Terminal correctness and responsiveness.
3. Document identity and workspace state.
4. Project navigation and editor capability.
5. Search and Git workflow.
6. Settings, recovery, accessibility, and release quality.

A later priority never overrides an earlier one. In particular, no editor or Git feature may
weaken terminal ownership or document safety.

### 1.4 Non-goals for v0.2

Deferred beyond v0.2; do not build hidden partial infrastructure for them:

- Full Language Server Protocol (LSP) client or multi-language server orchestration.
- Debug Adapter Protocol (DAP) debugger.
- Extension or plugin API.
- Multi-root workspaces.
- Remote SSH, remote containers, or cloud workspaces.
- Notebook interface and test explorer.
- Live collaboration.
- Interactive rebase, merge-conflict editor, and inline blame.
- Auto-update framework.
- AI assistant integration.
- Task-runner UI.
- User-authored theme packages or a theme marketplace.
- Any feature that requires network access at runtime.

### 1.5 Release stages

- **0.2.0-alpha:** complete document and file lifecycle, editor tabs, terminal tabs, workspace
  layout persistence, and crash-safe dirty buffers.
- **0.2.0-beta:** project search, Git workflow, session restore, full settings surface, and
  accessibility pass.
- **0.2.0:** performance verification, packaging, signing, notarization, licensing review, and
  clean-machine validation.

Each stage is a feature gate. A stage is complete only when its exit tests pass on the target Mac.

------------------------------------------------------------------------

## 2. The current model

This section describes what exists today. All later feature work extends this model rather than
replacing it. The previous plans described a three-pane shell and a target package layout that
were never built; both are removed from this revision.

### 2.1 Runtime and process model

- **Language and UI:** Python 3.11+ with PySide6 (Qt 6), packaged and run through `uv`.
- **Terminal rendering:** xterm.js vendored under `src/rot/web/`; no runtime CDN.
- **Terminal process:** a real PTY per session through `ptyprocess`, owned by
  `rot.core.pty_session.PtySession`.
- **Editor:** native `QPlainTextEdit`-based view behind the `EditorBackend` protocol. A web-based
  engine remains an evaluated option for later, not the current implementation.
- **Process model:** one application process hosts multiple independent project windows.
- **Offline model:** the app launches and operates from local assets. There is no telemetry and
  no background network traffic.
- **State location:** settings under `~/Library/Application Support/ROT/settings.json` on macOS;
  a platform data directory elsewhere.
- **Launch:** `rot [path]` opens a window for `path` (default: current directory). The `pyterm`
  command and imports remain as a compatibility shim.

### 2.2 Window model

The window is composed of two layers.

**Shell layer --- `rot.ui.shell.MainWindow`**

- A QMainWindow with a shell header and a horizontal `QSplitter` (`shellSplitter`).
- Splitter side 0 is the `Drawer`; side 1 is the right panel containing a stack.
- The stack holds the workspace (editor plus terminal dock) and the in-shell settings page.
- The drawer opens at 360 px, can be dragged between 54 px and 560 px, and remembers the last
  expanded width. Collapsing retracts it to the 54 px rail.
- Dragging below the collapse threshold counts as collapsing; dragging back open restores the
  remembered expanded width. A collapse does not reset the file tree's state.
- Toggling animates the splitter width and shortens the animation when the travel distance is
  short. A drag interrupts animation cleanly.
- The header remains one continuous strip across the drawer and the right panel. It hosts Back
  and the page title while the settings page is open; otherwise it hosts the workspace controls.
- The settings page is part of the shell stack. Opening it does not destroy or suspend editor
  tabs, edits, or terminal sessions.

**Product layer --- `rot.ui.main.MainWindow`**

- Hosts the real `Sidebar` file tree inside the drawer body.
- Inserts the editor tab strip and file-find action into the shell header.
- Hosts `Viewer` (editor tabs, image preview, find bar) and `TerminalWorkspace` (terminal dock)
  in a vertical `QSplitter` inside the right panel.
- The terminal dock is hidden by default; a header button and ⌘&#96; toggle it. Its previous sizes
  are restored when shown again.
- Each window owns its own `Viewer`, `DocumentService`, `TerminalWorkspace`, session set, find
  state, command registry, and splitter sizes.
- Theme, font choices, zoom factor, and settings are application-wide and applied to every open
  window.

**Structural invariants**

1. Exactly two top-level panes: drawer and right workspace. There is no inspector pane.
2. The editor sits above the terminal dock; both are user-resizable.
3. The drawer cannot be resized away entirely while expanded, and the workspace cannot be
   collapsed to zero by a normal drag.
4. Closing a window shuts down only the sessions it owns.
5. Settings open inside the shell; no separate settings window is spawned for the page.

### 2.3 Module map and ownership

| Module | Responsibility | State |
| --- | --- | --- |
| `rot/__main__.py` | `rot [path]` entry point, argument handling, startup settings/theme/fonts | Implemented |
| `src/pyterm/` | Compatibility command and import namespace | Implemented |
| `rot/app.py` | Window registry, shared theme and font application, settings persistence on change | Implemented |
| `rot/ui/shell.py` | Drawer, shell header, shell splitter, animation, settings page switching | Implemented |
| `rot/ui/main.py` | Product window composition, workspace splitter, commands, close flow | Implemented |
| `rot/ui/sidebar.py` | File tree, file operations, drawer-specific state | Implemented |
| `rot/ui/viewer.py` | Editor tab bar, per-file views, find bar, untitled flow, save/reload/close guards | Implemented |
| `rot/ui/terminal_workspace.py` | Terminal pane tree, session tabs, naming, close/shutdown confirmation, header actions | Implemented |
| `rot/ui/terminal_panel.py` | Owns one session's docked view and optional pop-out; search bar; routes PTY sizing | Implemented |
| `rot/ui/terminal_view.py` | xterm.js page, QWebChannel bridge, output batching, search and links, theme/font application | Implemented |
| `rot/ui/terminal_popup.py` | Separate terminal window that re-docks on close | Implemented |
| `rot/ui/settings_page.py` | Six-tab in-shell settings surface, theme cards, fonts, keybinding editor, availability status | Implemented |
| `rot/ui/font_picker.py` | In-app font picker dialog with family, face, and preview lists | Implemented |
| `rot/ui/fonts.py` | Font choice registry, database validation, fallback stacks | Implemented |
| `rot/ui/zoom.py` | Session-wide zoom factor applied to every window | Implemented |
| `rot/ui/icons.py` | Shared vector icon helper and theme recoloring | Implemented |
| `rot/core/documents.py` | Document identity, loading, saving, external-change detection, moves | Implemented |
| `rot/core/file_ops.py` | Classification, encoding/EOL handling, atomic writes, disk identity | Implemented |
| `rot/core/path_policy.py` | Name validation, root containment, symlink resolution | Implemented |
| `rot/core/pty_session.py` | PTY spawn, output ring, writes, resize, shutdown, zsh config, OSC 133 events | Implemented |
| `rot/core/shell_integration.py` | Incremental OSC 133 marker parser and exit-code extraction | Implemented |
| `rot/core/terminal_output.py` | Bounded pending-output buffer with overflow accounting | Implemented |
| `rot/core/terminal_links.py` | Link text classification and root-contained path/line resolution | Implemented |
| `rot/core/git_cli.py` | Async Git adapter, porcelain v2 parsing, branch validation, status/actions/diff | Implemented |
| `rot/core/diagnostics.py` | Optional Ruff subprocess runner and JSON diagnostic parsing | Implemented |
| `rot/ui/git_page.py` | Git page, branch/sync controls, file staging and diff dialogs | Implemented |
| `rot/ui/problems.py` | Ruff problem list with line/column navigation | Implemented |
| `rot/core/settings.py` | Typed schema-2 settings, JSON validation, v1 migration, backups, atomic save | Implemented |
| `rot/core/commands.py` | Commands with enablement/reasons, overrides, conflict detection, QActions | Implemented |
| `rot/core/logging.py` | Rotating structured log, console/Qt/exception capture, log location | Implemented |
| `rot/core/session.py` | Validated per-window session state, atomic store, invalid-file backup | Implemented |
| `rot/core/recovery.py` | Hot-exit snapshots, manifest, retention, clearing | Implemented |
| `rot/core/watcher.py` | Debounced filesystem notifications for open documents | Implemented |
| `rot/core/rg.py` | `rg --files` index, fuzzy ranking, streaming `rg --json` search, replace preview/apply | Implemented |
| `rot/ui/palette.py` | Quick Open and command palette dialogs | Implemented |
| `rot/ui/search_page.py` | Project search page, streamed results, replace preview dialog | Implemented |
| `rot/core/editor_backend.py` | EditorBackend protocol and EditorOptions | Implemented |
| `rot/core/highlighter.py` | Pygments syntax highlighting | Implemented |
| `rot/theme/tokens.py` | Twelve-theme catalog and active token mapping | Implemented |
| `rot/theme/__init__.py` | QSS generation, palette, syntax and xterm token application | Implemented |
| `rot/theme/service.py` | Theme token service | Implemented |
| `rot/web/` | Vendored xterm.js, fit addon, terminal page, license files | Implemented |
| `scripts/fetch_xterm.sh` | Vendors and pins xterm assets | Implemented |
| `packaging/ramaterm.spec` | PyInstaller onedir `.app` spec, WebEngine helper relocation, Info.plist | Implemented |
| `scripts/build_macos_app.sh`, `build_dmg.sh`, `verify_bundle.sh` | Bundle build, DMG creation, license/asset/dynamic-link checks | Implemented |
| `scripts/sign_and_notarize.sh` | Hardened-runtime signing, notarization, stapling, Gatekeeper assessment | Scripted, unverified |
| `docs/THIRD_PARTY_NOTICES.md`, `docs/licenses/` | License inventory and full license texts | Implemented |
| `tests/` | Path, file ops, documents, settings, theme, viewer, terminal, shell, packaging, CLI tests | Implemented |

No wholesale package relocation is planned.

### 2.4 Shared state and service boundaries

- `Viewer` owns tab widgets but delegates document identity, loading, saving, and moves to
  `DocumentService`. A document can be dirty, externally changed, moved, closed, or failed while
  the widget remains a view.
- `TerminalWorkspace` owns one authoritative `PtySession` per tab. `TerminalPanel` owns a view
  (and at most one pop-out view) of that session; it never owns the shell process.
- `Sidebar` performs user-initiated file requests through `path_policy` helpers and emits
  `fileActivated`, `pathTrashed`, and `pathRenamed`; `MainWindow` translates those into viewer
  actions.
- `rot.app` is the only window registry; it applies theme/font changes to all windows and removes
  windows when they close.
- `SettingsService` is the only settings writer; it validates, backfills defaults, and replaces
  the file atomically.
- `CommandRegistry` is per window but is the single source for each registered action's handler,
  title, and shortcut. Menus and context menus reuse the same QActions.

### 2.5 Implemented capability inventory

**Application and shell**

| Capability | Status | Notes |
| --- | --- | --- |
| `rot [path]` launch and compatibility `pyterm` command | Implemented | Resolves the project root before window creation |
| Multiple independent project windows in one process | Implemented | Registry removes windows on close |
| Drawer shell with continuous 56 px header | Implemented | Header switches to Back plus page title on settings |
| Drawer drag resize 54--560 px, collapse, width recall | Implemented | Splitter-driven; threshold collapse without state loss |
| In-shell settings page | Implemented | Workspace keeps running underneath |
| Command IDs, titles, shortcuts, QActions | Implemented | Actions reused by context menus |
| Zoom in/out/reset across windows | Implemented | 0.8x to 1.6x in 1.1x steps, session only |

**Files and documents**

| Capability | Status | Notes |
| --- | --- | --- |
| Directory-first project tree with folder/file semantics | Implemented | Lazy population by Qt's filesystem model |
| New file/folder, rename, trash, reveal, copy path | Implemented | Name prompts; invalid names and escapes rejected |
| Open file with one click from the tree | Implemented | File-focused activation opens a tab |
| Double-click empty drawer space starts New File | Implemented | New file opens automatically |
| Editor tabs with dirty markers, movable order, close buttons | Implemented | Active tab drives the editor and find state |
| Untitled buffer from empty tab strip, reused while blank | Implemented | Save runs Save As, then normal dirty tracking |
| Save, Save As, Reload from Disk | Implemented | Shortcuts and tab context menu |
| In-file find with next/previous and match status | Implemented | Case-insensitive search in current buffer |
| Image preview | Implemented | PNG, JPEG, GIF, WebP, SVG |
| Binary and over-5-MiB unsupported-file page | Implemented | Includes Open in Default App |
| Encoding and line-ending preservation | Implemented | UTF-8 or Latin-1; CRLF preserved on save |
| Atomic save with mode preservation and fsync | Implemented | Temp file in the same directory, directory fsync where supported |
| External-change detection on save | Implemented | Confirm before overwriting external edits |
| Dirty guards on close, trash, reload, and window close | Implemented | Save, Discard, Cancel paths |
| Open documents follow renames | Implemented | Paths and tab labels update |
| Trash closes affected open documents after confirmation | Implemented | Confirmation happens before `send2trash` |
| Root containment and symlink-escape rejection | Implemented | Applied to create, rename, and trash |

**Terminal**

| Capability | Status | Notes |
| --- | --- | --- |
| Bottom dock hidden by default, toggled by button or ⌘&#96; | Implemented | Prior dock size restored on show |
| Multiple named sessions with tabs | Implemented | Add, switch, rename, close, reorder by drag |
| One independent PTY per session | Implemented | Closing a tab closes only its session |
| Active-process close and window shutdown confirmation | Implemented | Cancel aborts the operation |
| Pop-out into a separate window and re-dock | Implemented | Underlying PTY survives the pop-out |
| Only the active visible view drives PTY size | Implemented | Debounced fit on the active view |
| Output batching and bounded scrollback replay | Implemented | 16 ms flush timer; 1 MiB session ring; 2 MiB pending cap with truncation notice |
| User dotfiles sourced, folder-only prompt | Implemented | Temporary `ZDOTDIR`; app-level zsh hooks; no dotfile edits |
| Copy selection, save text, clear screen | Implemented | From the pane header |
| Exited-session state in the tab title | Implemented | Session still selectable until closed |
| Horizontal and vertical splits with a pane tree | Implemented | Nested splitters; active-pane focus; empty panes prune |
| Duplicate session and cwd inheritance | Implemented | Active cwd; unique names across panes |
| Scrollback search with next/previous | Implemented | xterm buffer scan; match count; wrap-around |
| Clickable URLs and safe `path:line` links | Implemented | Root-contained local paths; web links confirmed |
| zsh shell integration | Implemented | OSC 133 lifecycle, exit status, duration; bash remains |
| Scrollback serialization | Implemented | 128 KiB base64 tail; restored notice; no process revived |

**Git and diagnostics**

| Capability | Status | Notes |
| --- | --- | --- |
| Async Git adapter and porcelain v2 status parsing | Implemented | Argument arrays; renames, unmerged, non-UTF-8 paths |
| Drawer/header Git summary and file tones | Implemented | Branch, ahead/behind, changed count; auto-refresh |
| Stage, unstage, discard, and commit | Implemented | Discard confirmed; staged changes kept; no untracked deletion |
| Push, pull, branch list, switch, and create | Implemented | Pull is `--ff-only`; dirty switch asks first |
| Per-file read-only unified diff | Implemented | Worktree or cached scope in a monospaced dialog |
| Optional Ruff diagnostics | Implemented | Lazy on save or command; Problems dialog; never blocks |

**Appearance, settings, and quality**

| Capability | Status | Notes |
| --- | --- | --- |
| Twelve persisted themes, applied live | Implemented | Switching keeps tabs, edits, and sessions |
| Legacy appearance migration | Implemented | `appearance` maps to Midnight or Paper |
| Per-surface font family and face pickers | Implemented | Terminal, file tree, editor; live preview; Apply/Cancel |
| Font choice persistence and validation | Implemented | Family and style validated against the live font database |
| Settings validation, malformed-file backup, atomic write | Implemented | Unknown keys reject the file; invalid backup retained |
| Schema 2 migration with v1 backup | Implemented | `.v1-backup-*` copy, legacy appearance mapping, write-through |
| Workspace, editor, terminal, search/Git settings groups | Implemented | Six tabs; values apply live and persist |
| Editor indentation, wrap, line numbers, autosave, format on save | Implemented | Block unindent; delayed save; optional Ruff formatter |
| Terminal shell/environment/display/dock preferences | Implemented | New sessions inherit defaults; open xterm views update |
| Search/Git availability and overrides | Implemented | ripgrep/Git status shown; filters, executable, refresh |
| Keybinding editor with conflict resolution | Implemented | Per-command overrides, defaults, explicit resolution |
| Command enablement reasons | Implemented | Menus, actions, palette, and status tips share them |
| Standard macOS menus, Open Recent, About, notices, logs | Implemented | Registry-driven actions with application roles |
| Recent project persistence and clearing | Implemented | Newest 20; missing folders skipped |
| Structured rotating logs and Reveal Logs | Implemented | 2 MiB × 3 backups; Qt and exception capture |
| Directory-mode macOS app bundle and DMG | Implemented | PyInstaller `.app` with WebEngine helper, assets, notices; verified DMG |
| Bundle verification and frozen launch smoke test | Implemented | Assets, licenses, dynamic Qt, helper, signature, `--help` launch |
| Signing, notarization, stapling, and `spctl` automation | Scripted, unverified | Requires a Developer ID certificate and notary keychain profile |
| License inventory, full texts, and LGPL relinking guide | Implemented | `docs/THIRD_PARTY_NOTICES.md`, `docs/licenses/`, `docs/LGPL-COMPLIANCE.md`; same-version QtCore replacement relaunched |
| Release checklist, notes, and performance targets | Implemented | Manual items and clean-Mac checks remain unverified |
| Path, file, document, settings, theme, viewer, terminal, shell tests | Implemented | 175 passing offscreen tests |
| Query-time UI scale for all surfaces | Implemented | QSS, editors, tree, and terminal scale together |

### 2.6 Open capability gaps

These are the remaining features; each maps to a milestone in section 7.

- **Editor:** editor groups, Markdown preview, folding, multi-cursor, comment toggle, and the
  Monaco/CodeMirror decision.
- **Terminal:** user-authored per-terminal profiles, bash shell integration, and split-layout
  serialization.
- **Project services:** next/previous search result and tab navigation, filename matching, and
  incremental Quick Open index invalidation.
- **Git:** interactive rebase, merge-conflict resolution, inline blame, and an editor-native diff
  renderer remain deferred beyond v0.2.
- **Release:** Developer ID signing, notarization, stapling, clean-machine verification, a
  modified-Qt relinking test, packaged performance measurements, and legal review; packaging,
  bundled assets, notices, license inventory, and a same-version relinking test are implemented.
- **Accessibility:** keyboard-only audit, VoiceOver labeling audit, focus order, contrast
  verification, Dock menu, Spaces/display-change checks, and Reduce Motion/Transparency/
  Increase Contrast accommodations. Settings, menus, and keybinding controls already carry
  labels; the full audit is not complete.

------------------------------------------------------------------------

## 3. Feature specifications

Each specification states current behavior, the required end-state behavior, and acceptance
criteria. "Current" means implemented and covered by the existing test suite unless stated
otherwise. Acceptance criteria are the gate for calling the feature complete.

### 3.1 Project opening and window lifecycle

**Current**

- `rot [path]` resolves the requested folder and opens one window; no path argument uses the
  current directory.
- `rot.app.open_window` creates a `MainWindow`, registers it, and unregisters it on close.
- The window title is the folder name and the file path is set for the platform proxy icon.
- New Window asks for a folder and opens another independent window.
- Closing a window asks to discard dirty documents and then to terminate running terminal
  sessions; cancelling either prompt keeps the window open.

**Required behavior**

- Validate the launch path before constructing UI: it must exist, be a directory, and be
  readable. A failure prints a clear message and exits non-zero without opening a window.
- Resolve the root once (symlinks included) and store the canonical root for every path policy
  check in that window.
- Keep windows fully independent: documents, tabs, sessions, find state, layout sizes, and
  command actions belong to one window. Only settings, theme tokens, font choices, and zoom are
  shared.
- Provide Open Folder and New Window with identical path validation. The dialog starts at a useful
  location and remembers the last browsed directory for the session.
- Preserve a deterministic close order: document guards first, terminal shutdown confirmation
  second, session termination third, registry removal last. If any step is cancelled, nothing is
  terminated and no document is discarded.
- On application quit, visit every window. Any cancellation aborts the whole quit. Windows that
  do close terminate only their own PTYs.
- If window construction fails after a session has started, terminate that session and surface the
  error rather than leaving an orphan process.

**Acceptance criteria**

- Launching with a missing path, a file path, or an unreadable directory fails cleanly without a
  window and without a traceback.
- Opening two windows on the same folder yields two independent tab sets and session sets.
- Cancelling the dirty-document prompt leaves all tabs and sessions unchanged.
- Cancelling the terminal shutdown prompt leaves every session alive and the window open.
- Closing one window leaves the other window's sessions running.
- No PTY outlives its owning window after a successful close.

### 3.2 File drawer and project navigation

**Current**

- The drawer hosts a directory-first tree backed by Qt's filesystem model and a sorting proxy.
- Activating a file opens it in the viewer; selecting a folder does not open an editor tab.
- Double-clicking empty drawer space starts New File.
- The context menu provides New File, New Folder, Rename, Reveal in Finder, Copy Path, and Move to
  Trash. New and rename use a name prompt; trash uses the platform Trash through `send2trash`.
- Name validation rejects empty names, `.`, `..`, absolute paths, separators, and control
  characters. Root containment resolves symlinks so an operation cannot escape the project root.
- Trashing an open document asks the viewer for discard approval first. After the move, affected
  tabs close. Renaming an open file updates the document path and tab label.
- Collapsing the drawer hides the tree without resetting its expanded folders or selection.
- Errors and collisions produce a warning dialog and leave the tree unchanged.

**Required behavior**

- Define one operation matrix used by the context menu, keyboard, and future drag/drop:
  create file, create folder, rename, move to Trash, reveal, copy absolute path, copy relative
  path, open in editor, open terminal here.
- Keep all mutations inside the canonical root. A symlink whose resolved target is outside the
  root may be read but may not be renamed, trashed, or used as a parent for creation.
- Reject collisions before mutation; handle case-only renames on case-insensitive volumes by
  treating the target as the same file and updating only the on-disk name.
- Destructive actions require explicit user intent. Move to Trash is the only deletion path; no
  permanent-delete command exists. Folder trash resolves affected open documents first.
- Preserve selection and scroll position across automatic refreshes and drawer collapse/expand.
- Support keyboard-only operation: arrow navigation, Enter to open, Menu key or standard context
  shortcut, and type-to-find within the tree.
- Close the drawer with the keyboard, reopen it with the same key, and keep focus on a sensible
  neighbor when the focused item disappears.
- Keep the header find action routed to the active editor as implemented; when no editor is open,
  it either opens the in-file find bar disabled or moves to project search once that feature
  exists.

**Planned additions**

- Multi-selection with batch trash confirmation and batch copy path.
- Drag/drop move with confirmation for cross-volume, overwrite, and root-escaping cases.
- Inline rename in the tree in place of the modal prompt, with the same validation.
- Hidden-file toggle, `.gitignore`-aware dimming, and a visible filter for large trees.
- Git status decorations (section 3.10).
- File watcher refresh and conflict signaling for open documents (section 3.11).
- Accessible names and roles for every tree action and tab stop.

**Acceptance criteria**

- Path traversal, absolute names, separators, and control characters are rejected in tests.
- A symlink pointing outside the root cannot be renamed, trashed, or used for file creation.
- Trashing a dirty open file prompts Save, Discard, or Cancel; Cancel performs no filesystem
  change; Save failure aborts the trash.
- Renaming a file that is open in two windows updates the tab in the owning window and reports the
  new path on disk.
- A collapsed drawer restored to expanded state shows the same selection and expanded folders.
- Keyboard-only create, rename, trash, and open flows work end to end.

### 3.3 Documents and editor tabs

**Current**

- `DocumentService` owns canonical path, document ID, kind (text, image, unsupported), encoding,
  CRLF flag, disk identity (mtime, size, inode), current text, and saved text.
- The viewer owns a tab per open path. Reopening an open path selects its existing tab instead of
  duplicating it. Tabs are movable and have per-tab close buttons and dirty markers.
- Double-clicking the empty tab strip creates an untitled buffer; repeated bursts reuse a blank
  untitled buffer instead of stacking duplicates. Save on an untitled buffer runs Save As, then
  the tab adopts the chosen name and normal path-based dirty tracking.
- Save, Reload from Disk, Find, Find and Replace, Go to Line, and Find Next are available by
  shortcut and from the editor tab context menu. Reload refuses to discard a dirty buffer without
  approval.
- In-file Replace and Replace All match with case, whole-word, and regular-expression toggles.
  Replace targets the current match or the next one; Replace All rewrites every match in one undo
  block. Regex replacement expands `$0`–`$n` and `${n}` captures in the buffer only until save.
- Go to Line clamps to the document and a footer indicator tracks the cursor's line and column.
- Close Others and Close Tabs to the Right keep the active tab and use the same discard guard.
  Closed tabs are pushed onto a ten-entry stack; Reopen Closed Tab restores the path, cursor, and
  scroll, and untitled buffers return with their text.
- Window state stores each tab's selection range with cursor, scroll, and tab order, so restored
  tabs keep the selected text when the file is unchanged.
- Image files open in an image view. Files classified as binary or larger than 5 MiB open in an
  unsupported page offering Open in Default App.
- A save compares on-disk identity. If the file changed since load or last save, the user is asked
  before overwriting; Cancel leaves the buffer dirty and the disk untouched.
- Encoding is UTF-8 when decodable, otherwise Latin-1; line endings are normalized in memory and
  restored on save. Atomic save preserves the existing file mode and syncs the file and directory.
- Closing a dirty tab, trashing a dirty file, reloading, and closing the window all use the same
  discard guard. Moving a file updates the document path, tab data, tooltip, icon, and label.
- Trash closes affected tabs only after the file operation succeeds.

**Required behavior**

- Document identity must never live in a widget. Any operation that can invalidate a path goes
  through `DocumentService` or a document coordinator built on it.
- A failed save leaves the document open, dirty, and selected with a clear error. A failed load
  leaves the previously active document intact.
- A failed rename leaves the original path and tab labels unchanged.
- If a file disappears externally, keep the in-memory document and its dirty state; the tab stays
  open, the watcher banner explains the state, and a later save offers to recreate the file.
- A folder move or trash resolves every open descendant before the filesystem operation
  completes.
- Untitled buffers are closed with the same discard guard as files. Save As validates the target
  through the path policy and refuses to overwrite without confirmation.
- Large-file and binary classification happens before text decoding; no partially loaded text is
  presented as editable.

**Planned additions**

- Two editor groups with independent tab strips, active documents, and drag-to-group.
- Optional autosave: off, after a delay, or on focus change, with conflict handling.
- Markdown preview and image zoom/fit controls.
- Editor features conditional on the engine decision in section 3.4.

**Acceptance criteria**

- Dirty state survives tab switches and matches the on-disk content after save.
- Save failure and external-change Cancel both leave the buffer dirty.
- Trash, rename, reload, and window close never silently discard text.
- Untitled Save As followed by edits, save, reload, and close behaves exactly like a file-backed
  document.
- Renaming a parent folder updates every open descendant's path and label.
- Image and unsupported tabs never offer text save and never enter the dirty state.
- Encoding and CRLF round-trip for UTF-8, CRLF, and Latin-1 fixtures.

### 3.4 Editor engine decision and editing capabilities

**Current**

- `CodeEditor` implements the `EditorBackend` protocol: get/set text, dirty query, mark clean,
  go to line/column, reveal range, and editor options.
- The native editor provides line numbers, current-line highlighting, syntax highlighting through
  Pygments, find and replace navigation, go-to-line, and font/zoom application.
- No web-based editor is shipped. Monaco remains an unevaluated option, not a hidden dependency.

**Required behavior**

- Run a time-boxed spike before committing to any web editor. The candidate order is Monaco in a
  `QWebEngineView`, then CodeMirror 6, with the native editor retained as the fallback for large or
  unsupported files.
- The spike must demonstrate, on the target Mac:
  - 5 MiB text opens in under one second in the measured environment.
  - Typing stays responsive, targeting 16 ms p95 key-to-paint where measurement is practical.
  - Save, find, undo, redo, and comment shortcuts work.
  - Japanese and Chinese IME composition works, including candidate windows.
  - Dirty state and cursor/selection state round-trip reliably between Python and the editor.
  - The editor works fully offline from bundled assets.
  - No full-document round trip occurs per keystroke; synchronization is debounced, diff-based, or
    on demand.
  - A web-view reload recovers without losing the document model.
- Record the decision and measured evidence in `docs/decisions/`. If any critical gate fails,
  evaluate the next candidate before expanding the implementation.
- Keep the native backend authoritative until the chosen engine passes every gate.

**Editing capabilities, in implementation order**

1. Replace/Replace All in the active document.
2. Go to Line.
3. Bracket matching and auto-close pairs.
4. Auto-indent and comment toggle.
5. Folding.
6. Multi-cursor and column selection.
7. Word wrap, whitespace rendering, and indent guides.
8. Minimap or an equivalent overview, if the engine supplies it without a performance cost.
9. Sticky scroll.
10. Markdown preview and image zoom/fit.
11. Format-on-save using locally installed tools, opt-in.

A capability is offered only when it works. Unimplemented controls are omitted rather than shown
disabled without explanation.

**Acceptance criteria**

- The engine decision is recorded with measurements and a fallback statement.
- Every shipped editing capability has a shortcut test and a dirty-state test.
- IME composition is exercised manually and its result recorded.
- Reloading the web view, if one is adopted, restores the current document without data loss.
- Large-file fallback still opens through the native path.

### 3.5 Terminal workspace

**Current**

- The terminal dock is hidden by default. The header button and ⌘&#96; toggle it.
- `TerminalWorkspace` holds a tree of `TerminalGroup` panes inside nested `QSplitter`s. Each pane
  owns a `QTabBar` of sessions, a New Session button, and header actions for Search, Split Right,
  Split Down, Save Text, Copy Selection, Clear Screen, and Pop Out. Clicking a tab or focusing a
  pane makes it the active group; only the active group's visible view drives PTY resize.
- Panes split horizontally or vertically from the pane header or the tab context menu. Empty
  secondary panes are removed after their last tab closes, and a splitter with one remaining child
  collapses back to that child. Split layout is not yet persisted.
- Sessions can be added, duplicated, switched, renamed by double-click or context menu, reordered
  by dragging, and closed with a confirmation when the process is running. The window close flow
  asks once for all running sessions. New and duplicated sessions inherit the active session's
  working directory when it reports one; names stay unique across panes.
- Each session is an independent `PtySession` with its own PTY. Closing a tab closes only that
  session; closing a pop-out re-docks the view without closing the shell.
- The dock header is one row: session tabs, new-session control, and the actions. The dock
  itself is a bordered card below the editor.
- `PtySession` spawns the user's login shell in the project root with `TERM=xterm-256color` and
  truecolor. For zsh it creates a temporary `ZDOTDIR` that sources the user's `.zshenv`,
  `.zprofile`, `.zlogin`, and `.zshrc`, then installs `precmd`/`preexec` hooks that reduce the
  prompt to the working folder (`ramaterm % `), clear `RPROMPT`, record the cwd, and emit OSC 133
  prompt and command markers. User dotfiles are not modified.
- An incremental parser tolerates OSC 133 markers split across PTY reads. Command start, finish,
  exit status, and elapsed duration flow to the pane; failed commands appear as `· exit N` in the
  tab title, and the tab tooltip shows the last exit status, duration, and cwd. Shells without
  integration remain fully usable.
- Output is read with a socket notifier, accumulated in a 1 MiB ring buffer, emitted in order, and
  batched to the web view on a 16 ms timer. The per-view pending buffer is capped at 2 MiB; when
  the renderer falls behind, the oldest pending bytes are dropped and the pane shows a temporary
  truncation notice. Pending output is discarded once the session ring has been replayed to a
  newly ready view.
- Scrollback search runs in the terminal page over the xterm buffer (no extra vendored addon),
  reports the match count, and cycles matches with wrap-around.
- `registerLinkProvider` reports `http(s)` URLs and `path:line[:column]` text to Qt. Local links
  resolve against the live session cwd, must be existing files inside the project root, and open
  in an editor tab at the target position; web links require an explicit confirmation.
- The xterm fit addon reports dimensions; only the active visible view of the active session
  drives PTY resize.
- An exited session remains in its tab with an exited marker until the user closes it.
- Terminal pages load local assets only and disable remote URL access from local content and
  JavaScript-opened windows.

**Required behavior**

- Maintain one authoritative PTY owner per session regardless of how many views exist during
  pop-out/re-dock. A view is disposable; the session is not.
- Session metadata: stable ID, working directory, shell executable and arguments, environment
  overrides, PTY dimensions, process state, exit code, bounded output, creation and last-activity
  times, display name, and optional shell-integration state.
- Tab operations must remain correct under failure: a session that cannot spawn reports the error
  without leaving a dead tab; closing a tab always releases the notifier, PTY, and popup.
- Output ordering and escape sequences are preserved. A slow renderer must not grow memory
  without bound; add explicit backpressure or a capped pending buffer that reports truncation.
- Resize only from the focused, visible view; ignore hidden, popped-out-elsewhere, or inactive
  views.
- New sessions inherit the focused session's working directory when shell integration is
  available; otherwise they start at the project root.
- Terminal actions operate on the active view (docked or popped out) and never on a hidden one.
- Popping out a second time raises the existing popup instead of creating another.
- Closing the window terminates every session owned by that window, after confirmation.

**Remaining**

- Per-session and per-profile settings: shell, arguments, environment additions, scrollback,
  cursor options, and default dock position.
- Bash shell integration (markers and cwd tracking); zsh is integrated today.
- Split-layout serialization. Names, order, cwds, and a bounded scrollback tail already persist
  and restore as new shells; no process is resurrected and restored tabs are labeled.
- Optional pre-warm of one hidden terminal view only if measurement shows a meaningful first-open
  improvement within the startup and memory budgets.

**Acceptance criteria**

- Multiple sessions run commands simultaneously without crossing output or dimensions.
- Resizing one session does not change another session's PTY size.
- Pop-out, close of the popped window, and re-dock keep the same process alive and its scrollback
  intact.
- Closing a session with a running process prompts; Cancel leaves it running.
- Exited sessions show status and can be closed without a prompt.
- Sustained output does not freeze the UI, reorder bytes, or grow memory without bound.
- A new view ready after output already arrived receives the bounded replay exactly once.
- Serialized scrollback is visibly distinguished from a live shell after restoration.

### 3.6 Workspace layout and pane behavior

**Current**

- The drawer opens at 360 px and is splitter-draggable from 54 px to 560 px. Dragging below the
  collapse threshold collapses it; dragging back open restores the remembered expanded width.
- The toggle animates width; interrupting the animation starts from the current width and scales
  duration to the remaining distance.
- The collapsed rail still exposes the drawer toggle and the settings control. The tree is hidden
  but retains state.
- The editor/terminal divider is user-resizable. Terminal visibility and sizes are remembered for
  the life of the window. The dock starts hidden.
- Settings replaces the workspace in the right stack while the workspace continues running.

**Required behavior**

- Persist per window: drawer expanded width, collapsed state, terminal visibility, editor/terminal
  splitter sizes, active tab, and active terminal session.
- Restore those values on relaunch only after validating them against the current screen and
  minimum sizes.
- Enforce minimum readable sizes for the drawer, editor, and terminal. A window too small should
  hide the dock or collapse the drawer rather than crushing panes.
- Keep the header functional in both navigation states: Back and page title on the settings page;
  tab strip, find, drawer toggle, and terminal toggle in the workspace.
- Provide keyboard commands for toggling the drawer, toggling the terminal, and moving focus
  between the tree, editor, and terminal.
- When the active editor tab closes, focus moves to the next tab or the empty state, never to a
  hidden widget.
- Multiple windows may show different layouts; shared appearance changes never reset layouts.

**Acceptance criteria**

- Drag, collapse, reopen, and relaunch restore the same widths within a small tolerance.
- Toggling the terminal twice restores the previous split sizes.
- Opening and closing settings leaves editor tabs, edits, and all sessions unchanged.
- Every pane resize respects its minimum size and the header remains usable.
- Focus always lands on a visible widget after tab, session, or page changes.

### 3.7 Appearance and fonts

Appearance is specified as a feature: a persisted catalog, immediate application, and state
preservation. How each theme is composed is out of scope for this document.

**Current**

- Twelve themes ship: Midnight, Graphite, Slate, Paper, Frost, Obsidian, Charcoal, Smoke, Silver,
  Ash, Amethyst, and Sage. Seven are dark and five are light.
- Theme selection applies immediately across the QSS, palette, vector icons, syntax highlighting,
  and xterm colors without recreating widgets, so tabs, edits, and terminal sessions survive.
- The active theme persists in `settings.theme`. Legacy `appearance` values migrate to Midnight
  or Paper. An unknown theme or appearance value is rejected, the settings file is backed up, and
  the app starts at Midnight with a warning.
- Three surfaces have independent font choices: terminal, file browser, and editor. Each opens an
  in-app picker with a searchable family list, a face/variant list, a live preview, and Apply and
  Cancel.
- The font list is rebuilt from the live system font database on every open, so newly installed
  fonts appear without a restart. Families and faces are validated before use; invalid choices
  fall back to a platform-appropriate default.
- Font choices and styles persist in the six font settings fields. The terminal maps the chosen
  face to an xterm font weight; the tree and editor use the exact face.
- Zoom In, Zoom Out, and Actual Size scale QSS text, editors, the tree, and terminal fonts across
  all windows. Zoom is a session value and is not persisted.
- The Appearance page scrolls when the drawer-height window cannot show all theme cards and both
  font sections.

**Required behavior**

- Theme switching must remain state-preserving and must never require reopening documents or
  terminals.
- Persist and reapply all three font choices at startup before the first window is shown, to avoid
  a visible reflow.
- Unknown or removed themes and invalid font families must degrade to defaults with a warning,
  never block startup.
- Applying a font that lacks a requested weight or italic face must fall back to the closest
  available face and report the substitution in the picker.
- Keep zoom reversible to exactly 1.0 and bound the factor to the supported range.
- Wire the validated `terminal_scrollback` setting to the xterm configuration, and remove or
  migrate the unused `sidebar_width` field in favor of persisted drawer width.
- Add explicit terminal font size and line-height settings, and an interface scale per window if
  requested later.
- Custom user-authored theme files or theme import/export remain deferred; the catalog is the
  supported surface for v0.2.

**Acceptance criteria**

- Switching every theme in sequence leaves open tabs, dirty text, and running sessions unchanged.
- Relaunch restores the selected theme and all six font fields.
- A removed font family falls back without an exception and is reported in the picker.
- Zoom in, zoom out, and reset produce identical values in every window and apply to the terminal
  font, editor font, and tree font.
- The Appearance page is fully reachable and scrollable at the minimum supported window size.

### 3.8 Settings, commands, and keybindings

**Current**

- Settings live in a typed dataclass with schema version 2. Loading validates types, ranges,
  enumerations, theme membership, string lengths, keybindings, recent projects, and unknown keys.
- Version 1 files are copied to `settings.json.v1-backup-<timestamp>`, mapped to schema 2
  (including legacy `appearance`), and written back atomically, so the backup is created once.
  Invalid files, including a boolean `schema_version`, are moved to
  `settings.json.invalid-<timestamp>-<uuid>` and defaults are used with a warning.
- Saving validates again, writes a temporary file, fsyncs it, and atomically replaces the
  destination. `rot.app.update_settings` is the only process-wide writer and applies one validated
  snapshot to every window. Tests without a configured service apply changes in memory only.
- Known fields cover workspace restore/confirmation/visibility, drawer width/state, editor
  indentation, wrapping, line numbers, auto-indent, format on save, autosave, large-file threshold,
  terminal shell/environment/scrollback/cursor/copy-on-select/integration/dock/text scale, search
  include/exclude defaults, Git executable and refresh interval, three font families and faces,
  keybinding overrides, and the 20 most recent project paths.
- The in-shell Settings page has Appearance, Workspace, Editor, Terminal, Search & Git, and
  Keybindings tabs. Ripgrep and Git availability are reported in place. Every field applies live
  to open windows; shell and environment defaults apply to new terminal sessions.
- Editor preferences are enforced in `CodeEditor`: spaces or a literal tab at the configured tab
  size, Shift-Tab/Backtab block unindent, Return auto-indent, optional line numbers, optional
  delayed autosave, and optional Ruff formatting after saving Python files. Formatting failures
  leave the file untouched.
- Terminal display options (cursor, scrollback, line height, copy-on-select, text scale) update
  open xterm views immediately. Invalid configured shells fall back to `$SHELL` or `/bin/zsh`.
  Disabling shell integration skips the generated zsh configuration without skipping user dotfiles.
- The command registry stores stable IDs, titles, handlers, shortcuts, enablement callbacks, and
  disabled reasons, and creates QActions. Menus, contextual menus, the command palette, and the
  keybinding editor all read that registry. Overrides are persisted, conflicts are resolved
  explicitly, and enabled/disabled state carries an actionable reason.
- `RotatingFileHandler` logging writes `~/Library/Logs/Rama Open Terminal/rot.log` (2 MiB, three
  backups) with console, uncaught-exception, and Qt-message capture. Reveal Logs opens that folder;
  About and third-party notices are available from the application and Help menus.

**Current keybindings**

| Command ID | Action | Default shortcut |
| --- | --- | --- |
| `file.save` | Save | `⌘S` |
| `file.reload` | Reload from Disk | `⇧⌘R` |
| `editor.checkRuff` | Check File with Ruff | none |
| `window.new` | New Window | `⇧⌘N` |
| `file.openFolder` | Open Folder… | `⌘O` |
| `file.closeWindow` | Close Window | `⌘W` |
| `edit.find` | Find in active file | `⌘F` |
| `edit.replace` | Find and Replace | `⌘H` |
| `edit.findNext` | Find next | `F3` |
| `edit.gotoLine` | Go to Line… | `⌘G` |
| `edit.findInProject` | Search in Project… | `⇧⌘F` |
| `project.replace` | Replace in Project… | `⇧⌘H` |
| `file.quickOpen` | Quick Open… | `⌘P` |
| `git.show` | Git Changes | `⇧⌘G` |
| `view.commandPalette` | Command Palette… | `⇧⌘P` |
| `edit.reopenClosed` | Reopen Closed Tab | `⇧⌘T` |
| `file.closeOthers` | Close Other Tabs | none |
| `file.closeRight` | Close Tabs to the Right | none |
| `view.toggleSidebar` | Toggle File Drawer | `⌘B` |
| `view.toggleTerminal` | Toggle Terminal | ⌘&#96; |
| `terminal.newSession` | New Terminal Session | ⇧⌘&#96; |
| `terminal.copy` | Copy Terminal Selection | none |
| `terminal.save` | Save Terminal Text… | none |
| `terminal.clear` | Clear Terminal | none |
| `terminal.popOut` | Pop Out Terminal | none |
| `view.zoomIn` | Zoom in | `⌘+` / `⌘=` |
| `view.zoomOut` | Zoom out | `⌘-` |
| `view.zoomReset` | Actual size | `⌘0` |
| `window.minimize` | Minimize | `⌘M` |
| `window.zoom` | Zoom window | none |
| `window.fullScreen` | Toggle Full Screen | `⌃⌘F` |
| `window.bringAllToFront` | Bring All to Front | none |
| `app.settings` | Settings… | `⌘,` |
| `app.about` | About Rama Open Terminal | none |
| `help.notices` | Third-Party Notices | none |
| `help.revealLogs` | Reveal Logs | none |
| `file.clearRecent` | Clear Recent Projects | none |

The Edit menu also provides standard Undo, Redo, Cut, Copy, Paste, and Select All actions routed to
the focused control.

**Required behavior**

- Settings remain a single validated source of truth shared by the UI and the file. No feature
  writes settings directly outside `SettingsService`.
- Support schema migration with explicit version handling. A migration must never discard
  unknown-to-the-old-version data silently; back up before rewriting.
- Add functional settings groups:
  - **Workspace:** restore previous workspace, confirm active-process termination, hidden files,
    drawer start state, terminal start visibility.
  - **Editor:** tab size, insert spaces, word wrap, line numbers, auto-indent, format on save,
    autosave mode, large-file threshold.
  - **Terminal:** default shell/profile, scrollback limit, cursor style, copy-on-select, shell
    integration toggle, default dock position, per-profile environment additions.
  - **Search and Git:** ripgrep availability and default filters, Git executable override, refresh
    behavior.
  - **Appearance:** theme, three font families and faces, terminal font size, zoom behavior.
- Add a keybinding editor backed by the command registry. Detect conflicts and require explicit
  resolution. Terminal-focused control combinations pass through to the shell unless deliberately
  overridden.
- Add a command palette that searches the same registry and supports enablement conditions.
- Every command declares whether it needs an active editor, an active terminal, a running search,
  or a Git repository. Disabled commands explain why on hover or in the palette.
- Menus, context menus, shortcuts, and the palette invoke the same command objects; no duplicate
  handlers.

**Acceptance criteria**

- Every settings field round-trips, validates, and applies after relaunch.
- Invalid JSON, wrong types, out-of-range numbers, unknown themes, and unknown keys produce a
  backup plus defaults, with no crash.
- Legacy `appearance` and `inspector_width` files load without error.
- A shortcut conflict is either prevented or resolved explicitly, and the resolved binding is
  persisted.
- Every registered command is reachable from its intended surface and disabled with a reason when
  its precondition is missing.

### 3.9 Find, project search, and navigation

**Current**

- In-file find opens a bar above the editor with next/previous, a match status, and a close
  control. `⌘F` opens it and `F3` finds the next match.
- The same bar hosts Replace and Replace All with case, whole-word, and regex toggles; `⌘H` focuses
  the replacement field. Replacement edits the buffer only until save.
- Go to Line (`⌘G`) and the cursor line/column footer indicator are implemented. Close Others,
  Close to the Right, and a bounded Reopen Closed Tab stack are available from the tab context
  menu.
- Project search (`⌘⇧F`) runs `rg --json` as an asynchronous subprocess and streams matches
  grouped by file with line numbers and previews. Case, whole-word, regex, include, and exclude
  options are available; cancellation kills the active search; result activation opens the file
  at the matching line and column. The last query and filters stay per page for the session.
- Project replace (`⌘⇧H`) builds a preview of every affected file and sample line, requires
  confirmation, preserves encoding and CRLF, skips binary files, and reports failures per file.
- Quick Open (`⌘P`) searches a cached `rg --files` index with fuzzy scoring and recent files
  first, falling back to a directory walk when `rg` is missing. The command palette (`⌘⇧P`)
  searches the existing registry.
- The drawer header search action still opens the in-file find bar; project search is reached
  from the menu, shortcuts, and the palette.
- There is no next/previous result or next/previous tab navigation, and the Quick Open index is
  invalidated only on trash/rename, not incrementally from the file watcher.

**Required behavior**

- **In-file:** Replace and Replace All provide case, whole-word, and regex options. Replacement
  changes the buffer, not the disk, until save.
- **Project search:** invoke `rg --json` as an asynchronous subprocess.
  - Respect `.gitignore` by default; allow include and exclude globs.
  - Search file contents and file names.
  - Stream results incrementally, grouped by file with line numbers and previews.
  - Allow cancelling an active search without blocking the UI.
  - Open a result at the matching line and column.
  - Project replace requires a preview listing every affected file and a confirmation step before
    applying. Never modify binary files or files outside the root.
  - Keep the last query and filters per window for the session.
- **Quick Open:** use a cached `rg --files` index and a fuzzy scorer. Show recently opened files
  first among equally scored matches. Invalidate incrementally from the file watcher and
  workspace changes.
- **Navigation:** Go to Line; next/previous result; next/previous editor tab; reopen closed tab.
- All search work stays off the UI thread; only rendering happens on it.

**Acceptance criteria**

- Project search can be cancelled and leaves no running child process.
- Result ordering is stable for identical queries and fixtures.
- Opening a result focuses the exact line in the correct document.
- Replace preview lists every change; applying it is all-or-nothing per file.
- Quick Open returns a first result under 100 ms on a cached 50,000-file fixture.
- Search and navigation never block typing or terminal output.

### 3.10 Git and diagnostics

**Current**

- `rot/core/git_cli.py` parses `git status --porcelain=v2 -z --branch` into branch, upstream,
  ahead/behind, and file entries, including renames with their original path, unmerged entries,
  untracked/ignored entries, and surrogateescaped paths. `GitAdapter` runs status and all actions
  asynchronously with argument arrays and owned `QProcess` instances.
- The header Git chip and the drawer's Git bar show the branch and change summary; drawer file
  names are tone-colored by status. The chip is hidden outside repositories. The Git page is
  reachable with `⌘⇧G` and refreshes every eight seconds while visible, plus after saves, project
  replace, trash, and rename.
- The Git page supports stage, unstage, discard, commit with optional stage-all, push, pull with
  `--ff-only`, branch listing, switch, create, and a read-only unified per-file diff (worktree or
  cached scope). Actions are serialized and disabled while another action runs.
- Discard targets only tracked unstaged changes, uses `git restore --worktree`, lists the affected
  files, defaults to Cancel, and keeps staged changes. Untracked files are never deleted. Branch
  names reject empty, option-like, and control-character values; switching with a dirty working
  tree asks first. Git inherits the user's config, hooks, credential helper, and signing; the app
  never prompts for credentials itself. Failures show Git's stderr and never touch editor buffers.
- Ruff diagnostics are optional and lazy: `rot/core/diagnostics.py` runs
  `ruff check --output-format=json --no-fix -- <path>` only on save or an explicit
  `Check File with Ruff` command, and `rot/ui/problems.py` lists diagnostics with line/column
  navigation. The editor status row shows the count or "Ruff clean". No LSP management is added.
- Interactive rebase, merge-conflict resolution, inline blame, and an editor-native diff renderer
  remain deferred.

**Required behavior**

- Use the installed `git` executable through an asynchronous adapter. Never reimplement Git and
  never build shell strings from user input; pass argument arrays.
- Read status with `git status --porcelain=v2 -z --branch`, including unusual filenames, renames,
  and untracked directories.
- Show branch, ahead/behind counts, and per-file state in the drawer and window status area.
- Provide stage, unstage, discard, commit, push, pull, branch list, and branch switch.
- Discard is destructive: confirm it, never silently throw away staged or unstaged changes, and
  keep the confirmation result explicit for each file or batch.
- Respect the user's Git configuration, hooks, credential helper, and signing settings. Do not
  prompt for credentials inside the app unless the Git process handles it.
- Surface command output and failures with enough context to act. A failed Git action never closes
  or modifies an editor buffer.
- Provide a per-file diff view using the editor's diff capability when available; otherwise show a
  read-only unified diff.
- Defer interactive rebase, merge-conflict resolution, and inline blame.
- Python diagnostics: run Ruff as an optional subprocess when installed, parse machine-readable
  output, and display diagnostics per file. Diagnostics never block editing, saving, or terminal
  output. No LSP server management in v0.2.

**Acceptance criteria**

- A fixture repository with added, modified, deleted, renamed, and untracked files is parsed
  correctly.
- Stage, unstage, discard, commit, and branch operations are covered by integration tests.
- Destructive actions require confirmation and can be cancelled without filesystem changes.
- Git failures produce actionable errors and leave buffers untouched.
- Diagnostics results are cleared and refreshed without UI stalls.

### 3.11 Persistence, recovery, and external changes

**Current**

- Settings persist safely in one validated file. Each window's geometry, drawer width/state,
  splitter sizes, dock visibility, open file tabs with cursor/selection/scroll, active tab, and
  terminal names/order/cwds plus a bounded scrollback tail persist to a validated session file and
  restore on a launch without a path argument; restored terminals run a fresh shell at the saved
  folder and mark replayed output. Dirty buffers are snapshotted for hot-exit recovery and offered
  after an unclean exit; clean files reload after external edits, dirty files show a
  Compare/Reload/Keep Mine banner, and deleted files keep their buffer. Split layout and terminal
  profiles are not yet persisted.

**Required behavior**

- Persist per window, on change or on close:
  - project root and window identity,
  - open document paths and tab order,
  - active tab and active editor group,
  - cursor, selection, and scroll position,
  - drawer width and collapsed state,
  - terminal visibility and splitter sizes,
  - terminal tab names, order, layout, cwd, and profile,
  - serialized scrollback where supported.
- Never serialize live widgets, file handles, or PTY handles.
- Hot-exit backups:
  - Write dirty document text to a recovery directory with atomic writes.
  - Maintain a manifest linking project, document ID, path, encoding, CRLF flag, and timestamp.
  - On an unclean exit, offer recovery for every manifest entry before the corresponding file is
    overwritten.
  - Keep the original file untouched until the user explicitly saves.
  - Retain backups for a bounded period and never delete the only copy of unsaved work.
- Autosave is separate from recovery: off, after a delay, or on focus change. Autosave obeys the
  same external-change checks as manual save.
- File watcher:
  - Debounce notifications from the filesystem.
  - Clean open document changed externally: offer or perform a safe reload according to settings.
  - Dirty open document changed externally: show a non-destructive Compare, Reload, and Keep Mine
    choice.
  - Deleted or moved file: keep the in-memory document and explain its state.
  - Ignore the app's own save events where possible.
- On restore, open a new shell at the saved cwd. Label restored scrollback as historical; never
  claim a process was resurrected.

**Acceptance criteria**

- Quit and relaunch restores windows, paths, tab order, active tabs, layout, and saved scrollback
  metadata.
- A forced quit with dirty buffers offers recovery and restores the text exactly.
- Declining recovery leaves the original files untouched and cleans up stale entries according to
  the retention policy.
- External clean change, dirty change, deletion, and rename each produce the specified prompt.
- Restored sessions are clearly marked as restored and run a fresh shell.

### 3.12 Application integration and accessibility

**Current**

- One process, multiple windows. New Window opens the current project folder; Open Folder and
  Open Recent open another folder through the same validated window path.
- The menu bar contains application, File, Edit, View, Navigate, Git, Terminal, Window, and Help
  menus built from registry commands and standard focused-control actions. About and Settings use
  application menu roles; Services is present; About, third-party notices, and Reveal Logs are
  reachable. Disabled menu items show their reason in the status text and are styled as disabled.
- Recent projects persist in settings (newest first, capped at 20), appear under File → Open
  Recent, skip folders that no longer exist, and can be cleared.
- Structured logging captures startup, window opens, settings recovery, Git failures, and
  uncaught exceptions to a rotating file; Reveal Logs opens the log folder.
- Header controls, menus, settings fields, checkboxes, keybinding editors, and availability
  labels have accessible names and tooltips. Settings dialogs and status text do not rely on color
  alone. A full VoiceOver, focus-order, keyboard-only, contrast, Dock-menu, Spaces/display-change,
  and Reduce Motion/Transparency/Increase Contrast audit remains open.

**Required behavior**

- Standard macOS menus for application, File, Edit, View, Window, Services, and Help, built from
  the command registry where applicable.
- Recent projects persisted and available from File and the Dock menu.
- Opening a folder through Finder, Dock, or `rot <path>` reaches the same validated window path.
- Full-screen, Spaces, and multiple-display behavior must not lose sessions or reset layout.
- Terminal-focused key combinations pass to the shell unless explicitly reserved by a command.
- Accessibility:
  - Every actionable control has a VoiceOver label and role.
  - Every core workflow is keyboard-only: open folder, navigate and open files, switch tabs,
    create/rename/trash, start/switch/close terminals, change theme and fonts, save and reload.
  - Focus order is logical and focus is always visible.
  - Status is never communicated by color alone: dirty, running, exited, modified, and error
    states need text, icon, or accessible description.
  - Text contrast meets at least 4.5:1 for normal text in every shipped theme.
  - Reduce Motion, Reduce Transparency, and Increase Contrast are respected by animated drawer
    behavior and any transparency usage.
- About, third-party notices, and Reveal Logs are reachable from the app menu.

**Acceptance criteria**

- A keyboard-only script completes the core workflow without a mouse.
- VoiceOver announces tab names, dirty state, terminal running/exited state, and all tree actions.
- Every theme is checked for contrast and non-color status duplication.
- Full-screen enter/exit and display change keep every session alive and layout usable.
- Menus and Dock actions invoke the same commands as in-window controls.

### 3.13 Security and offline operation

**Current**

- Web content is local, the WebChannel bridge is injected from Qt resources, remote URL access
  from local content is disabled, and JavaScript-opened windows are disabled.
- The bridge exposes terminal input, resize, output, and readiness only.
- The app has no telemetry and no background network requests.

**Required behavior**

- Bundle every runtime asset (xterm, addons, fonts used by the app, notices). No CDN or remote
  stylesheet, script, or font at runtime.
- Use one shared `QWebEngineProfile` where practical and a restrictive content security policy.
- Keep `LocalContentCanAccessRemoteUrls` false. Restrict navigation to approved local resources;
  external URLs open only through an explicit external-browser action.
- Expose the minimum bridge surface. Validate every bridge input (type, length, allowed range) and
  cap payload sizes.
- Never evaluate strings as JavaScript. Treat terminal output and filenames as untrusted data.
- Do not expose filesystem APIs to web content; the Python side performs all file access.
- Local `path:line` links are validated against the project root before opening.
- Add tests for navigation restrictions, bridge limits, and asset locality.

**Acceptance criteria**

- Launching and working offline produces zero network requests.
- Remote navigation from the terminal page is blocked; external links require an explicit action.
- Oversized or malformed bridge input is rejected without affecting the session.
- A local path link cannot open a file outside the project root.

### 3.14 Packaging and release

**Current**

- `packaging/ramaterm.spec` builds a PyInstaller directory-mode `.app` for arm64 macOS with the
  Python runtime, Qt/PySide6 frameworks, Qt WebEngine helper and resources, vendored xterm assets,
  notices, and license texts. The bundle identifier is `com.rama.ramaterm`, the version comes from
  `pyproject.toml`, and the minimum is macOS 13.0.
- `scripts/build_macos_app.sh` builds and ad-hoc signs the bundle, then runs
  `scripts/verify_bundle.sh`, which checks assets, notices, dynamic Qt/WebEngine libraries, the
  helper path, WebEngine resources, the bundle identifier, and a frozen import smoke test.
  `scripts/build_dmg.sh` creates a compressed DMG with an Applications shortcut and verifies it.
- The tested arm64 build is 518 MB as an app and 227 MB as a DMG. The frozen app starts offline in
  Qt offscreen mode, opens a project window, logs startup, and starts the WebEngine helper when the
  terminal is visible. Chromium prints GPU/Skia errors under the offscreen platform only.
- `docs/THIRD_PARTY_NOTICES.md` inventories Qt/PySide6 (LGPLv3), CPython (PSF), the PyInstaller
  bootloader (GPLv2 with exception), ptyprocess, Pygments, send2trash, xterm.js/addon-fit, and
  optional ripgrep/Git/Ruff, with full texts under `docs/licenses/` copied into the bundle.
  `docs/LGPL-COMPLIANCE.md` documents the relinking test. Replacing `QtCore` with the
  same-version binary in a bundle copy, re-signing ad hoc, and relaunching succeeded; the final
  signed release still needs a modified-Qt replacement check.
- `scripts/sign_and_notarize.sh` signs the app with hardened runtime, rebuilds and signs the DMG,
  submits it with `notarytool`, requires `Accepted`, staples it, and runs `spctl`. Developer ID
  signing, notarization, stapling, clean-machine installation, and the relinking test have not been
  run because no certificate or notary profile is available in this environment.
- `docs/PACKAGING.md`, `docs/RELEASE_CHECKLIST.md`, and `docs/RELEASE_NOTES-v0.2.0.md` define the
  repeatable build, manual audits, and known limitations.

**Required behavior**

- Package as a directory-mode application (`--onedir` or a verified equivalent); never one-file
  packaging. Qt libraries must remain replaceable for license compliance.
- Bundle xterm assets, Python runtime, Qt WebEngine resources, application fonts, notices, and
  licenses.
- Run an early packaging spike on the target macOS version, then repeat it at release.
- Code sign, notarize, and staple the DMG. Verify a clean machine install and first launch.
- Verify the minimum supported macOS version against the exact Qt/PySide6 release and the target
  hardware. Record any change of minimum as a decision.
- Maintain a third-party inventory with versions and licenses: Qt/PySide6 (LGPLv3, dynamic,
  unmodified), Chromium/QtWebEngine, xterm.js and addons, Pygments, ptyprocess, send2trash,
  vendored fonts, and the Python runtime.
- Provide a notices viewer and a repeatable relinking test with a same-version replacement
  library. Obtain legal review of the final distribution.
- Publish known limitations with the release.

**Acceptance criteria**

- The DMG installs and launches on a clean supported Mac with no development tools installed.
- No runtime asset is fetched remotely; the app works offline.
- The signature, notarization, and staple verify with standard tools.
- The relinking test passes and is documented.
- The notices viewer lists every bundled third-party component.

------------------------------------------------------------------------

## 4. Cross-cutting invariants

These apply to every feature, including future ones.

### 4.1 Data safety

- Never discard dirty text without an explicit Save, Discard, or Cancel decision.
- A failed save leaves the document dirty and open.
- Do not overwrite a file changed since load or last save without confirmation.
- Delete only through the platform Trash. No permanent-delete action exists in the UI.
- Resolve every affected open document before trashing or moving a containing folder.
- Preserve encoding and line endings; surface a conversion or encoding failure instead of
  silently corrupting bytes.

### 4.2 Path safety

- Validate every user-supplied name with `path_policy`.
- Resolve symlinks and reject operations whose resolved target escapes the project root.
- Never follow symlinks during a recursive destructive operation without an explicit, tested
  policy.
- Distinguish intentionally opened project files from unsupported or external content.
- Pass all Git and search arguments as arrays, never interpolated shell strings.

### 4.3 Process ownership

- One authoritative PTY owner per terminal session.
- Views attach and detach; they never own the process.
- Closing a view, tab, pop-out, or window does not terminate a session without confirmation or an
  explicit shutdown path.
- Application shutdown is deterministic and covers every window and session.
- Only a focused, visible view may resize its session's PTY.

### 4.4 State boundaries

- Documents, tabs, sessions, find state, and layout belong to one window.
- Settings, theme, fonts, and zoom are application-wide.
- Session persistence serializes state only; it never restores process handles or live widgets.
- Widgets communicate through commands and signals, not by reading sibling widget internals.

### 4.5 Offline and security

- Bundle all runtime assets; no remote scripts, styles, or fonts.
- No telemetry and no background network traffic.
- Expose the minimum web bridge and validate every input.
- Treat filenames and terminal output as untrusted data.

### 4.6 Honest UI

- Do not ship a control that has no working action.
- Do not claim a process was restored, a file was saved, or a test passed unless it was.
- Unimplemented features are absent from the interface rather than silently stubbed.

------------------------------------------------------------------------

## 5. Performance requirements

Targets are measured, not marketed. Every recorded result includes hardware, macOS version,
project size, fixture, and procedure. A regression beyond 20% of a recorded baseline requires an
explanation in the milestone report.

| Metric | Target |
| --- | --- |
| Cold start to interactive window, development | < 1.5 s |
| Cold start to interactive window, packaged | < 2.0 s |
| New terminal tab after warm-up | < 150 ms |
| Editor and terminal key-to-paint | < 16 ms p95 where measurable |
| Open 1 MiB text file | < 150 ms |
| Open 5 MiB text file | < 1 s (larger files use the unsupported page) |
| Quick Open first result, cached 50k-file repository | < 100 ms |
| Project search cancellation response | < 100 ms to stop UI updates; child process terminates promptly |
| Sustained terminal output | UI remains responsive; output ordering preserved; memory bounded |
| Idle CPU | < 1% on a defined test setup |
| Memory per project window | < 350 MiB target, accounting for WebEngine baseline |

Performance practices:

- Lazy-load any web editor on first file open; keep terminal startup independent of editor load.
- Cache the Quick Open file list and invalidate incrementally.
- Populate tree nodes lazily and avoid recursive scans on the UI thread.
- Run Git, ripgrep, diagnostics, and large file I/O outside the UI thread.
- Batch terminal output and never perform a full-document bridge round trip per keystroke.
- Apply the large-file guard before reading or decoding content.
- Profile before optimizing, and record the profile alongside each change.

------------------------------------------------------------------------

## 6. Testing and verification

### 6.1 Current coverage

The suite runs offscreen with `PYTHONPATH=src QT_QPA_PLATFORM=offscreen pytest -q` and currently
reports 175 passing tests. It covers:

- CLI argument handling and compatibility entry points.
- Path policy: name validation, containment, symlink escape.
- File operations: classification, encoding, EOL, atomic write, identity.
- Documents: load, save, dirty guards, external-change error, move.
- Settings: defaults, schema 2 validation, v1 migration backup/write-through, invalid-file
  backup, keybinding overrides, conflict detection, disabled reasons, and live preference apply.
- Editor preferences: spaces/tabs, block unindent, auto-indent, line numbers, autosave, and
  format-on-save (Python only; formatter failures leave data untouched).
- Terminal preferences: environment parsing, shell resolution, session option propagation, and
  display/text-scale application to existing panels.
- Menus and commands: standard roles, registered shortcuts, Open Recent filtering, enablement
  reasons, application-wide binding updates, and command-palette refusal of disabled commands.
- Logging: rotating file creation, structured message format, handler limits, and Reveal Logs
  availability.
- Theme catalog, token completeness, QSS generation, font picker persistence.
- Viewer: tabs, reopen, untitled flow, rename/trash behavior, dirty guards.
- Terminal sessions: tabs, split panes, rename, close confirmation, shutdown, pop-out/re-dock,
  zsh prompt, cwd inheritance, OSC 133 status, scrollback search and restore, links.
- Git porcelain v2 parsing, branch validation, staging/commit integration, discard confirmation,
  status refresh, and Git page enablement.
- Ruff JSON parsing, optional availability checks, and diagnostics enablement.
- Shell integration: drawer width, splitter drag/collapse, header widgets, settings page, zoom.

### 6.2 Required unit tests

Add or extend tests for:

- Path policy applied to every new mutation (move, drag/drop, batch trash).
- Atomic save failure cleanup, permission preservation, encoding failure.
- Dirty-state transitions across tab switch, reload, rename, and external change.
- Document moves with multiple descendants and multi-window references.
- Settings migrations at every schema version, plus unknown-key rejection.
- Command registration, shortcut conflicts, and enablement conditions.
- Git porcelain v2 parser, including spaces, quotes, renames, and non-UTF-8 paths.
- Ripgrep JSON parser and result grouping.
- Session manifest serialization, scrollback serialization, and recovery manifest validation.
- Terminal output buffering, replay-once behavior, and backpressure truncation.
- Window layout serialization and bounds validation.

### 6.3 Required Qt tests

- Window open/close, close cancellation, and multi-window independence.
- Editor tab open, close, reorder, reopen, and group moves.
- Dirty close prompt with Save, Discard, and Cancel.
- Save failure and external-change Cancel.
- Rename and trash of open documents, including descendants.
- Terminal create, switch, rename, close, pop-out, re-dock, and shutdown.
- Drawer drag, collapse, restore, and settings page round trip.
- Terminal and drawer size persistence across relaunch.
- Theme and font changes without widget recreation.
- Zoom applied uniformly to every window.

### 6.4 Integration tests

Use temporary fixture repositories:

- Open, edit, save, reload, and close a file.
- Rename an open file and save it.
- Attempt path traversal, symlink escape, and collision; verify rejection.
- Modify a file externally; verify conflict UI and both decisions.
- Run a command in a PTY and capture output and exit state.
- Kill a view or pop-out and verify the session survives.
- Search a repository, cancel, and open a result at the matching line.
- Stage, commit, and inspect Git status.
- Quit and relaunch; restore layout, sessions at their cwd, and dirty buffers.

### 6.5 Manual release checklist

- IME composition in the editor and terminal.
- Retina and non-Retina displays; multiple monitors and display changes.
- Full-screen and Spaces.
- Every shipped theme with contrast and non-color status checks.
- VoiceOver and keyboard-only core workflows.
- Large repository, large file, and sustained terminal output.
- Shell startup with and without integration; fallback behavior.
- Forced quit and recovery.
- Clean macOS user account install and first launch.
- Offline launch and the complete edit/search/run/commit workflow.
- No unexpected network requests.

### 6.6 Definition of Done

A feature is complete only when it includes:

- Error, cancel, and retry behavior.
- Keyboard and accessibility behavior.
- Persistence behavior where relevant.
- Unit or integration tests for the main path and failure paths.
- Logging for actionable failures.
- No regression in document, file, or terminal workflows.
- User-facing documentation for settings and limitations.
- A completion report with commands run and real results.

------------------------------------------------------------------------

## 7. Milestones

Milestones are ordered by risk. Current status is stated for each. A milestone is complete only
when its exit criteria pass.

| Milestone | Scope | Status |
| --- | --- | --- |
| M0 | Stabilization and safety audit | Partial |
| M1 | Package identity, commands, settings, themes, assets | Implemented |
| M2 | Document ownership and editor-engine decision | Partial |
| M3 | Editor completion and recovery | Partial |
| M4 | Search, Quick Open, and navigation | Partial |
| M5 | Terminal v2 | Partial |
| M6 | Git and diagnostics | Implemented |
| M7 | Workspace and session persistence, settings surface | Implemented |
| M8 | macOS integration and accessibility | Partial |
| M9 | Release engineering | Partial |

### M0 --- Stabilization and safety audit

**Goal:** No silent data loss and no orphaned sessions.

Implemented: dirty guards on close/trash/reload/window close, rename tracking, path policy,
atomic saves, external-change detection, PTY/view lifecycle separation, resize gating, output
batching, local WebChannel injection, vendored assets, core tests.

Remaining:

- Audit every destructive operation against the invariants in section 4.
- Verify shutdown when window construction, PTY spawn, or page load fails partway.
- Add regression tests for any gap found in the audit.
- Record current performance baselines for startup, file open, and terminal output.

**Exit criteria:** No known silent loss of dirty content; no PTY outlives its window; traversal and
symlink tests pass; app works offline; logging is actionable; all tests green.

### M1 --- Foundations

**Goal:** Stable identity and shared infrastructure.

Implemented: `rot` package and CLI with `pyterm` compatibility, command registry, typed validated
settings with atomic persistence and backup, theme catalog (now twelve themes), in-app appearance
and font pickers, vendored and pinned xterm assets, wheel-level asset inclusion, and a
wheel-extracted offscreen smoke test.

Remaining:

- Header/notice policy and final legal approval.
- Re-run the packaging spike on the supported macOS version at release.

**Exit criteria:** `rot` opens a folder; settings validate and persist; themes apply without state
loss; commands drive shortcuts and context menus; a minimal packaged WebEngine app launches.

### M2 --- Document ownership and editor engine

**Goal:** Decide the editor engine and finish document ownership.

Implemented: `DocumentService` with identity, encoding/EOL, disk identity, external-change
detection, and move handling; `EditorBackend` protocol; native `CodeEditor` with syntax
highlighting, gutter, current-line highlight, goto/reveal, and options; dirty guards throughout.

Remaining:

- Complete the Monaco/CodeMirror spike on the target Mac.
- Measure 5 MiB open time, typing latency, IME, offline behavior, memory, and web-view recovery.
- Record the engine decision and fallback in `docs/decisions/`.
- Add document tests for every mutation once moves and batch operations are extended.

**Exit criteria:** Engine decision recorded with measurements; open/edit/save/find/undo work;
dirty and cursor state are reliable; IME and offline behavior verified; document tests pass.

### M3 --- Editor completion and recovery

**Goal:** Make multi-file work complete and crash-safe.

Implemented: tabs, dirty markers, movable order, close buttons, untitled Save As flow, find,
replace and replace-all with case/word/regex options, regex capture expansion, go-to-line with a
line/column indicator, close others/right, a bounded reopen-closed-tab stack, reload,
external-change guard on save, rename/trash coordination, restored cursor, selection, scroll, and
tab order per window, hot-exit recovery with an unclean-exit prompt, and the debounced
external-change watcher with Compare/Reload/Keep Mine.

Remaining:

- Two editor groups with independent tabs and active documents.
- Optional autosave modes.
- Markdown preview and image zoom/fit.

**Exit criteria:** Multi-file workflows are complete; dirty close and recovery tests pass; a
forced quit never loses the only copy of dirty work; rename/move updates all references.

### M4 --- Search, Quick Open, and navigation

**Goal:** Fast navigation across the project.

Implemented: Quick Open (`⌘P`) over a cached `rg --files` index with fuzzy scoring and recent
files first; project search (`⌘⇧F`) with streamed `rg --json` output, cancel, filters, and
result opening at line/column; project replace (`⌘⇧H`) with a per-file preview, confirmation,
encoding/CRLF preservation, and binary skipping; and a command palette (`⌘⇧P`) over the existing
registry.

Remaining:

- Next/previous result and next/previous tab navigation.
- Incremental Quick Open index invalidation from the file watcher.
- Match file names during project search.
- Keyboard-only navigation verification for results and palette; a cached-index latency
  benchmark on the 50,000-file fixture.
- Keep the last query and filters across window restarts if the settings surface gains a home for
  them.

**Exit criteria:** Quick Open meets its latency target; search cancels promptly; replace is
reviewable; the UI stays responsive; keyboard-only navigation covers results and palette.

### M5 --- Terminal v2

**Goal:** Dependable multi-session terminal with splits.

Implemented: tabs, add/switch/rename/reorder/close, per-session PTY, pop-out/re-dock, close and
shutdown confirmation, output batching with a bounded pending buffer and truncation notice,
bounded replay, resize gating, folder-only zsh prompt with user dotfiles, save/copy/clear,
exited-state tabs, zsh cwd tracking, persisted tab order/names/cwds, horizontal and vertical
splits with a pane tree and active-pane focus, session duplication, cwd inheritance, scrollback
search, clickable URLs and root-contained `path:line` links, OSC 133 zsh shell integration with
exit status and duration, and persisted scrollback replay under a new shell.

Remaining:

- Per-terminal and per-profile settings.
- Bash shell integration with cwd tracking and OSC 133 markers.
- Split-layout serialization.

**Exit criteria:** Several sessions run simultaneously; resize isolation holds; views can detach
without killing sessions; restored scrollback is distinct from a live shell; sustained output
never freezes the UI or grows memory without bound.

### M6 --- Git and diagnostics

**Goal:** Complete the edit/search/run/commit loop.

Implemented: asynchronous Git adapter with porcelain v2 parsing (renames, unmerged entries,
non-UTF-8 paths), header and drawer branch/change summaries with tone-colored file names, stage,
unstage, confirmed discard that preserves staged changes and never deletes untracked files,
commit with optional stage-all, push, pull `--ff-only`, branch listing/switch/create, read-only
unified per-file diffs, serialized actions with actionable errors, and visibility/save/replace/
trash/rename-driven refresh. Optional Ruff diagnostics run lazily on save or command, parse JSON,
and open a Problems dialog with line/column navigation.

Remaining:

- Interactive rebase, merge-conflict resolution, and inline blame are deferred beyond v0.2.
- Render diffs inside the editor instead of a read-only dialog when the editor backend supports it.
- Optionally apply Ruff fixes after an explicit preview.

**Exit criteria:** A user can inspect, stage, commit, and push without leaving the app; destructive
actions are confirmed; errors are actionable; nothing blocks the UI.

### M7 --- Workspace persistence and settings surface

**Goal:** Make the app comfortable across launches.

Implemented:

- Theme and font persistence, a six-tab in-shell Settings surface, and application-wide live
  apply for workspace, editor, terminal, search/Git, and appearance preferences.
- Schema 2 settings with validated v1 migration backups, invalid-file recovery, atomic saves, and
  single-writer persistence through `rot.app.update_settings`.
- Per-window drawer width/state, terminal visibility/sizes, window/tab/terminal session restore
  with cursor, selection, scroll, and serialized scrollback.
- Recent projects (newest 20), File → Open Recent filtering and clearing, and project-window
  opening through the same validated path.
- Keybinding editor overrides, conflict detection with explicit resolution, reset to defaults,
  and persisted overrides that update actions and the command palette.
- Command enablement reasons, a command palette that refuses disabled commands, and shared menu,
  context-menu, and keyboard actions.
- About, third-party notices, rotating structured logs, and Reveal Logs.
- Command palette and Quick Open navigation backed by the same registry as menus and shortcuts.

**Exit criteria:** Quit and relaunch restores workspace state; settings and keybindings survive
upgrades; invalid settings recover safely; logs and notices are reachable. These pass in the
offscreen suite and the reviewed captures under `docs/screenshots/`.

### M8 --- macOS integration and accessibility

**Goal:** Native-quality operation and complete keyboard/VoiceOver access.

Implemented: registry-driven application, File, Edit, View, Navigate, Git, Terminal, Window, and
Help menus; application menu roles for About and Settings; Services, Hide, and Quit; Open Recent
with persisted recent projects; About and third-party notices; rotating structured logging with
Reveal Logs; accessible names on menus, settings fields, checkboxes, keybinding editors, and
availability labels; and a `rot <path>` CLI path that shares the validated window entry point.

Remaining:

- Dock menu and Finder/Dock open events.
- Full-screen, Spaces, and display-change verification on real hardware.
- Terminal key pass-through audit for focused shells.
- VoiceOver labels and roles audit for every remaining control.
- Keyboard-only core workflow audit.
- Contrast and non-color status audit per theme.
- Focus-order and focus-visibility audit.
- Reduce Motion/Transparency and Increase Contrast accommodations.

**Exit criteria:** Keyboard-only core workflow passes; VoiceOver announces states correctly;
display changes preserve sessions and layout; all themes pass contrast checks.

### M9 --- Release engineering

**Goal:** Ship a verified DMG.

Implemented: locked dependency versions in `uv.lock` and pinned dev tools; a PyInstaller
directory-mode `.app` built from `packaging/ramaterm.spec` with bundled runtime, Qt/PySide6,
WebEngine helper/resources, xterm assets, notices, and licenses; a verified 227 MB compressed DMG;
ad-hoc bundle verification including a frozen import and launch smoke test; Developer ID signing,
notarization, stapling, and `spctl` automation; the third-party license inventory with full texts;
LGPL relinking instructions; a manual release checklist; and v0.2.0 release notes with known
limitations.

Remaining:

- Run signing, notarization, stapling, and `spctl` with a Developer ID certificate and notary
  profile on the release machine.
- Repeat the relinking test on the signed artifacts with a modified Qt build.
- Install and launch on a clean supported Mac with no development tools, both online and offline.
- Record packaged startup, file-open, Quick Open, terminal, CPU, and memory measurements against
  section 6.
- Obtain legal review of the final distribution and confirm the CPython distribution used for the
  release build.

**Exit criteria:** The app installs and launches on a clean supported Mac; offline operation is
verified; the DMG is signed, notarized, and stapled; the license checklist is complete; the full
workflow passes.

------------------------------------------------------------------------

## 8. Risk register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Web editor bridge latency or IME defects | Editor responsiveness or input correctness suffers | Spike before committing; keep the native backend; evaluate CodeMirror as fallback |
| QtWebEngine startup and memory cost | Slow launch or high baseline memory | Shared profile, lazy editor load, measured terminal pre-warm only if justified |
| Document lifecycle regression | Lost edits | DocumentService ownership, dirty guards, and regression tests for every destructive path |
| Session/view ownership confusion | Lost shells or duplicate PTYs | One PTY owner per session; views disposable; explicit close and shutdown tests |
| Workspace restore corruption | Broken layout on launch | Validate persisted values, clamp to bounds, fall back to defaults, keep a backup |
| Shell integration differences | Wrong cwd or status | Optional integration, zsh/bash first, full fallback without it |
| Packaging or signing discovered late | Release blocked | Early packaging spike; repeatable signing and notarization script |
| LGPL relinking and code signing | Legal or compliance risk | Counsel review, directory-mode bundle, repeatable relink test |
| Large repositories | UI stalls and memory growth | ripgrep, lazy tree, cached index, async subprocesses, cancellation |
| Scope creep | v0.2 never ships | Enforce the non-goals list and milestone exit criteria |
| Unpinned frontend assets | Offline or reproducibility failures | Pin versions, checksums, vendor assets, license inventory |
| Accessibility found late | Core workflows inaccessible | Audit during M3-M7, keyboard-only tests in CI where practical |
| Minimum macOS and Qt drift | App does not run on target machines | Verify the exact Qt/PySide6 pair early; record any change as a decision |

------------------------------------------------------------------------

## 9. Engineering workflow

1. Inspect the current repository before editing. The plan describes capabilities, not a promise
   that code exists.
2. Identify the exact files and responsibilities involved.
3. Preserve working behavior unless the task explicitly replaces it.
4. Do not rewrite the application wholesale or replace the UI framework.
5. Work in small vertical slices; keep the app runnable after each slice.
6. Add regression tests for bugs and lifecycle changes.
7. Never silently remove, stub, or fake a requested feature.
8. Do not add a control without a working action.
9. Do not introduce a dependency without checking license, packaging impact, and maintenance cost.
10. Do not add remote runtime assets, telemetry, or background network calls.
11. Do not block the Qt UI thread with file scans, Git, ripgrep, diagnostics, or process waits.
12. Do not interpolate user input into shell command strings; pass argument arrays.
13. Do not bypass `DocumentService` or the session owner from widgets.
14. Do not discard dirty documents or terminate active processes outside the defined confirmation
    policy.
15. Do not claim a test, build, launch, packaging, or macOS behavior was verified unless it was
    run.
16. Report changed files, behavior, tests run, tests not run, known limitations, and follow-up
    risks.
17. Update a decision record when an architectural decision changes; update this plan when a
    capability is added or removed.

Default verification commands:

```sh
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
.venv/bin/ruff check src tests
```

### Completion report

Each milestone report includes:

- Implemented behavior.
- Files added, changed, and removed.
- Architecture decisions and their records.
- Tests added and executed, with real results.
- Manual checks performed and their environment.
- Known limitations.
- Data-safety and compatibility implications.
- Remaining work mapped to the next milestone.

------------------------------------------------------------------------

## 10. Immediate next actions

1. Record the current baseline: 175 passing tests, Ruff status, and any known failures.
2. Close M0: audit every destructive path against section 4 and test partial startup failure.
3. Finish M2: run the Monaco/CodeMirror spike on the target Mac and record the decision.
4. Finish M4: add next/previous result and tab navigation, wire incremental Quick Open index
   invalidation, and add filename matching to project search.
5. Finish M5: add per-terminal profiles, bash integration, and split-layout persistence.
6. Finish M8: run the accessibility, contrast, keyboard-only, Dock-menu, full-screen/display, and
   Reduce Motion audits on the target Mac.
7. Finish M9: sign, notarize, staple, run the LGPL relinking test, and verify on a clean Mac.

Do not start packaging or accessibility work while document recovery and session ownership still
have unverified failure paths.

------------------------------------------------------------------------

## 11. Feature completion definition

Rama Open Terminal v0.2 is complete when a developer can spend a full working day inside it with
no data loss and no orphaned process:

- Open any project folder from the CLI, Finder, or the app.
- Navigate the project, create, rename, trash, and reveal files safely.
- Edit multiple files in tabs, split editor groups, replace text, and navigate quickly.
- Search the current file, the project, and open results at the correct location.
- Run tests and commands in multiple named terminal sessions, with splits and pop-outs.
- Inspect, stage, commit, and push Git changes without leaving the app.
- Choose any shipped theme, set fonts per surface, and zoom the entire UI.
- Close and reopen the app with windows, tabs, sessions, and layout restored.
- Recover unsaved buffers after an unexpected exit.
- Work offline with no remote frontend dependencies or telemetry.
- Trust every save, trash, rename, overwrite, and process shutdown to follow the confirmation
  policy.

The goal is not the longest feature list. The goal is a small, coherent, dependable development
workspace whose features are real, tested, and safe enough to become part of a daily workflow.

**Guiding rule:** data safety first, terminal correctness second, editor capability third,
project services and release quality last.


