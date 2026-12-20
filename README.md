# Rama Open Terminal

A terminal-first macOS development workspace built with PySide6, xterm.js, and a local pseudo-terminal.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [User Interface](#user-interface)
- [Editor](#editor)
- [Terminal](#terminal)
- [Git Integration](#git-integration)
- [Settings](#settings)
- [Keybindings](#keybindings)
- [Development](#development)
- [Building](#building)
- [Release](#release)
- [Milestones](#milestones)
- [Architecture](#architecture)

## Overview

Rama Open Terminal is a modern macOS development workspace that combines a file manager, text editor, and terminal in a single application. It's designed for developers who want a focused, local-first environment with project search, Git integration, and keyboard-driven workflows.

### Key Characteristics

- **Terminal-first**: The terminal is the primary workspace with editor support
- **Local-only**: All project files and terminal traffic remain local
- **Keyboard-driven**: Extensive keyboard shortcuts and command palette
- **Fast search**: Ripgrep-powered project search with fuzzy matching
- **Git integrated**: Full Git status, staging, committing, and diff viewing
- **Customizable**: Themes, fonts, keybindings, and extensive settings

## Features

### Window and Layout

- **Drawer shell**: Animated drawer (360px default, up to 560px, 54px rail)
- **Splitter-draggable**: Resize drawer by dragging right edge
- **Collapse to rail**: Drag closed past threshold to collapse file tree
- **56px header**: Clean header without project title
- **Editor tab strip**: Directly in header with find action
- **Bottom terminal dock**: Resizable, hidden by default

### Appearance and Themes

- **12 themes**: Midnight (default), Graphite, Slate, Paper, Frost, Obsidian, Charcoal, Smoke, Silver, Ash, Amethyst, Sage
- **Live theme switching**: Applies immediately across QSS, palette, icons, syntax colors, and terminal
- **Persistent choice**: Theme selection persists across launches
- **Font selection**: Terminal, file-browser, and editor typefaces from every installed system font
- **Font variants**: Any face (Thin, Light, Medium, Semibold, Bold, ExtraBold, italics) selectable
- **Live preview**: In-app picker with searchable family list, face/variant list, and live preview
- **Zoom**: Zoom In, Zoom Out, Actual Size (⌘= / ⌘− / ⌘0) scales UI text, editor, file tree, and terminal

### Settings

- **Schema 2**: Validated settings with one snapshot per window
- **Version migration**: V1 files backed up to `settings.json.v1-backup-<timestamp>`
- **Invalid recovery**: Invalid files moved to `settings.json.invalid-<timestamp>-<uuid>`
- **Six tabs**:
  - **Appearance**: Theme cards and font pickers
  - **Workspace**: Restore and exit confirmation
  - **Editor**: Indentation, wrapping, line numbers, auto-indent, autosave, format-on-save
  - **Terminal**: Shell, environment, scrollback, cursor, copy-on-select, integration, dock
  - **Search & Git**: Search defaults, Git executable, refresh interval
  - **Keybindings**: Edit every registered command with conflict detection
- **Immediate apply**: Editor and terminal changes apply to open views immediately
- **Shell/environment**: Apply to new sessions

### Keybindings

- **Command registry**: Stable-ID command registry drives menus, shortcuts, and palette
- **Conflict detection**: Detects keybinding conflicts with explicit resolution
- **Reset to defaults**: Reset All to Defaults command
- **Persisted overrides**: Updates actions, menus, and command palette
- **Disabled reasons**: Commands expose disabled reasons on hover and in palette

### Menus

Standard macOS menus built from command registry:
- **Application**: About, third-party notices, Reveal Logs
- **File**: Open, Open Recent (up to 20 projects, clearable)
- **Edit**: Standard edit commands
- **View**: Zoom, appearance
- **Navigate**: Navigation commands
- **Git**: Git operations
- **Terminal**: Terminal commands
- **Window**: Window management
- **Services**: macOS services
- **Help**: Help menu

### File Manager

- **File tree**: Folder/file icons with create, rename, trash, reveal, copy-path actions
- **Icons**: Shared vector icon set for header, tabs, terminal, file tree
- **Symlink escape**: Project-root path checks including symlink-escape rejection
- **Single-click opening**: IDE-style tabs retaining per-file edits and dirty state
- **Colored file icons**: Custom close buttons
- **New file**: Double-click empty space starts New File
- **Untitled buffer**: Double-click empty tab strip opens untitled buffer
- **Reuse blank**: Repeated double-clicks reuse blank Untitled buffer (no duplicates)

### Editor

- **Syntax highlighting**: Language-aware syntax highlighting
- **Line numbers**: Toggleable line numbers
- **Dirty-state tracking**: Visual indication of unsaved changes
- **Atomic saves**: Safe file saving
- **Encoding preservation**: Preserves file encoding
- **Line-ending preservation**: Preserves line endings
- **Reload**: Reload from disk
- **In-file Find**: Find within current file
- **Find and Replace**: Case, whole-word, regex toggles; Replace All in single undo block; regex expands `$1` captures
- **Go to Line**: ⌘G paired with cursor line/column indicator
- **Tab actions**: Close Others, Close Tabs to the Right, Reopen Closed Tab (⌘⇧T) over bounded stack
- **Window restore**: Saved windows restore each tab's selection range
- **Empty state**: Centered "No file open" with shortcut hints
- **Toolbar removed**: Save/Reload toolbar buttons removed (available via shortcuts and context menu)

### Search

- **Quick Open (⌘P)**: Ranks cached `rg --files` index with fuzzy scoring and recently opened files first
- **Fallback**: Falls back to directory walk when ripgrep not installed
- **Command palette (⌘⇧P)**: Searches same command registry that drives menus and shortcuts
- **Project search (⌘⇧F)**: Streams `rg --json` matches grouped by file with line previews
- **Search options**: Case, whole-word, regex, include, exclude
- **Cancel**: Cancelling kills search process
- **Navigation**: Result opens at exact line and column
- **Project replace (⌘⇧H)**: Previews every affected file, requires confirmation, preserves encoding and line endings, skips binary files

### File Operations

- **Dirty confirmation**: Dirty-document confirmation before trashing open file
- **Rename tracking**: Open-document paths follow renames
- **Load errors**: Recoverable file-load errors
- **External change**: External-change confirmation before overwriting file
- **File watching**: Open files watched
  - Clean buffers: Reload after external edit
  - Dirty buffers: Show Compare/Reload/Keep Mine banner
  - Deleted files: Keep in-memory buffer
- **Hot-exit recovery**: Dirty buffers snapshotted while editing; unexpected exit offers to restore on next launch

### Binary/Unsupported Files

- **Image preview**: Image preview for image files
- **External app**: Opens unsupported/binary files in external application

### Terminal

- **xterm.js**: Terminal backed by PTY
- **Minimal prompt**: Folder-only prompt (`ramaterm % `) that sources user's zsh configuration
- **Bounded scrollback**: Bounded scrollback replay
- **Output batching**: Output batching for performance
- **Debounced resize**: Debounced terminal resizing
- **Actions**: Copy, save, clear
- **Text size**: 10.4 px terminal text
- **Session tabs**: Inset rounded session tabs with centered names and overflow scrolling
- **Active-process close**: Active-process close confirmation
- **Per-session pop-out/re-dock**: Pop-out and re-dock per session
- **Dock**: Hidden by default, toggled by terminal button at header's right edge (⌘`)
- **Dock header**: Session tabs, new-session control, save/copy/clear/pop-out actions share compact header row
- **Dock appearance**: Drawn as bordered card
- **Terminal panes**: Split right or down from pane header or tab context menu
  - Focused pane owns tab strip and actions
  - Closing pane's last tab removes it
  - New/duplicated sessions inherit active working directory
- **Shell integration**: Generated zsh config emits OSC 133 markers
  - Failed commands labeled `· exit N`
  - Tooltips show exit status, duration, cwd
- **Scrollback search**: ⌘F in dock scans buffer with match counts and next/previous wrap-around
- **Links**: URLs and `path:line[:column]` links open on click
  - Local links must exist inside project root
  - Web links ask before leaving app
- **Pending output**: Capped at 2 MiB with temporary truncation notice
- **Saved terminals**: Keep up to 128 KiB of scrollback, replay under fresh shell with visible `[restored scrollback - new shell]` marker

### Git Integration

- **Status visibility**: Git changes visible without leaving workspace
- **Header chip**: Header Git chip (⌘⇧G) shows branch, ahead/behind counts, changed-file count
- **Drawer bar**: Drawer's Git bar shows same information
- **File status**: Drawer file names tone-colored by status
- **Git page**: Dedicated Git page for operations
  - Stage/unstage selected files
  - Commit (optionally staging all changes)
  - Push
  - Pull (only with `--ff-only`)
  - List and switch branches
  - Create branches
  - Show read-only unified per-file diff
- **Discard**: Requires confirmation defaulting to Cancel, keeps staged changes, never deletes untracked files
- **Status refresh**: On save, replace, trash, rename, and every eight seconds while page visible
- **Git failures**: Show command's own error, never touch editor buffers
- **Git integration**: Uses installed executable, your config, hooks, credential helper
- **No credential prompts**: App never prompts for credentials itself

### Python Diagnostics

- **Ruff checking**: Python files can be checked with Ruff from editor
- **Lazy diagnostics**: Run lazily on save or through Check File with Ruff command
- **Status row**: Shows problem count or "Ruff clean" in editor status row
- **Problems dialog**: Opens Problems dialog with line/column navigation
- **Optional**: Ruff is optional, never blocks editing, saving, or terminal output

### Multiple Windows

- **Independent projects**: Multiple independent project windows in one application process
- **Save state**: Quitting saves each window's:
  - Geometry
  - Drawer state
  - Splitter sizes
  - Open tabs with cursor/selection/scroll
  - Terminal visibility
  - Terminal names/working folders
- **Restore**: Launch without path argument restores saved state
- **Terminal restore**: Restored terminals start fresh shell at saved folder

### Logging

- **Structured logs**: Rotating structured logs (2 MiB, three backups)
- **Location**: `~/Library/Logs/Rama Open Terminal/rot.log`
- **Content**: Qt messages and uncaught exceptions

## Prerequisites

- **Python**: 3.11+
- **PySide6**: With Qt WebEngine/WebChannel
- **uv**: Package manager
- **ripgrep (rg)**: Optional but recommended for project search and Quick Open
- **git**: Required for Git integration
- **ruff**: Optional for Python diagnostics

## Installation

### Step 1: Clone Repository

```bash
git clone <repository-url>
cd ramaterm_pyside6
```

### Step 2: Vendor xterm.js Assets

```bash
./scripts/fetch_xterm.sh
```

This vendors the pinned xterm.js assets locally (one-time setup).

### Step 3: Install Dependencies

```bash
uv sync
```

### Step 4: Run Application

```bash
uv run python -m rot [path/to/project]
```

## Quick Start

### Open a Project

```bash
uv run python -m rot /path/to/your/project
```

### Basic Navigation

- **Open file**: Click file in drawer or use Quick Open (⌘P)
- **New file**: Double-click empty space in drawer
- **Command palette**: ⌘⇧P
- **Terminal**: Toggle with ⌘` or click terminal button
- **Git status**: Click Git chip or use ⌘⇧G

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| ⌘P | Quick Open |
| ⌘⇧P | Command Palette |
| ⌘⇧F | Project Search |
| ⌘⇧H | Project Replace |
| ⌘G | Go to Line |
| ⌘S | Save |
| ⌘O | Open File |
| ⌘W | Close Tab |
| ⌘⇧T | Reopen Closed Tab |
| ⌘` | Toggle Terminal |
| ⌘= | Zoom In |
| ⌘− | Zoom Out |
| ⌘0 | Actual Size |

## User Interface

### Window Structure

```
┌─────────────────────────────────────────────────────┐
│ [Menu]   [Editor Tabs...]          [Git] [Term] [ ] │ Header
├──────────┬──────────────────────────────────────────┤
│          │                                          │
│  Drawer  │           Main Panel                     │
│          │  ┌────────────────────────────────────┐ │
│  File    │  │                                    │ │
│  Tree    │  │         Editor/Content             │ │
│          │  │                                    │ │
│          │  └────────────────────────────────────┘ │
│          │  ┌────────────────────────────────────┐ │
│          │  │      Terminal Dock (hidden)        │ │
│          │  └────────────────────────────────────┘ │
└──────────┴──────────────────────────────────────────┘
```

### Drawer

- **Default width**: 360px
- **Maximum width**: 560px
- **Rail width**: 54px
- **Resize**: Drag right edge
- **Collapse**: Drag past rail threshold

### Header

- **Height**: 56px
- **No project title**: Clean header
- **Editor tabs**: Directly in header
- **Find action**: Next to tabs
- **Git chip**: Shows branch, ahead/behind, changed files
- **Terminal button**: Toggle terminal dock

## Editor

### Features

- Syntax highlighting
- Line numbers
- Dirty-state tracking
- Atomic saves
- Encoding/line-ending preservation
- Reload from disk
- In-file Find
- Find and Replace (with regex support)
- Go to Line (⌘G)
- Tab management (Close Others, Close to Right, Reopen Closed)
- Empty state with shortcuts

### Editor Settings

Located in Settings → Editor tab:
- Indentation (spaces/tabs, size)
- Line wrapping
- Line numbers
- Auto-indent
- Autosave
- Format on save

## Terminal

### Features

- xterm.js with PTY backend
- Sources user's zsh configuration
- Bounded scrollback replay
- Output batching
- Debounced resizing
- Copy, save, clear actions
- Session tabs with pop-out/re-dock
- Terminal panes (split right/down)
- Shell integration (OSC 133 markers)
- Scrollback search (⌘F)
- URL and file link support
- Pending output cap (2 MiB)
- Saved terminal scrollback (128 KiB)

### Terminal Settings

Located in Settings → Terminal tab:
- Shell program
- Environment variables
- Scrollback size
- Cursor style
- Copy on select
- Integration with editor
- Dock behavior

## Git Integration

### Status Display

- **Header chip**: Branch, ahead/behind, changed files
- **Drawer bar**: Same information
- **File icons**: Tone-colored by status

### Git Page

Access via header chip or ⌘⇧G:
- Stage/unstage files
- Commit (with optional stage all)
- Push
- Pull (--ff-only only)
- Branch management (list, switch, create)
- Diff viewing (read-only unified per-file)
- Discard changes (with confirmation)

### Git Settings

Located in Settings → Search & Git tab:
- Git executable path
- Refresh interval
- Status for ripgrep and Git

## Settings

### Access

Open via "Settings & more" at bottom of drawer or from application menu.

### Tabs

1. **Appearance**: Theme cards, font pickers
2. **Workspace**: Restore behavior, exit confirmation
3. **Editor**: Indentation, wrapping, line numbers, auto-indent, autosave, format-on-save
4. **Terminal**: Shell, environment, scrollback, cursor, copy-on-select, integration, dock
5. **Search & Git**: Search defaults, Git executable, refresh interval, tool status
6. **Keybindings**: Edit all registered commands

### Storage

Settings stored with schema 2 validation:
- Version 1 files backed up
- Invalid files moved with UUID
- One snapshot per window

## Keybindings

### Editing Keybindings

Access via Settings → Keybindings tab:
- View all registered commands
- Edit keybindings
- Conflict detection
- Explicit resolution
- Reset All to Defaults
- Persisted overrides

### Keybinding Conflicts

- Detected when editing
- Explicit resolution required
- Shows conflicting commands
- Applies to actions, menus, and palette

## Development

### Setup

```bash
uv sync --all-groups
```

### Run Tests

```bash
uv run pytest
```

### Lint

```bash
uv run ruff check src tests
```

### xterm.js Assets

xterm.js assets are vendored by `scripts/fetch_xterm.sh` and must be present before launch.

### Qt WebChannel

The Qt WebChannel bootstrap script is read from Qt's bundled resource and injected into the local terminal page, rather than being loaded through a `qrc:` URL in WebEngine.

## Building

### Build macOS App

```bash
./scripts/build_macos_app.sh
```

Output: `dist/Rama Open Terminal.app` (PyInstaller onedir)

### Build DMG

```bash
./scripts/build_dmg.sh
```

Output: `dist/Rama Open Terminal 1.0.0.dmg`

### Build Verification

`build_macos_app.sh` runs `scripts/verify_bundle.sh`, which checks:
- Bundled assets
- Notices and license texts
- Dynamically linked Qt/WebEngine
- WebEngine helper path
- Frozen launch smoke test

## Release

### Signing and Notarization

Requires Developer ID certificate and stored `notarytool` profile:

```bash
export CODESIGN_IDENTITY="Developer ID Application: Example Corp (TEAMID)"
export NOTARY_PROFILE="rot-notary"
./scripts/sign_and_notarize.sh
```

### Documentation

- **Third-party licenses**: `docs/THIRD_PARTY_NOTICES.md` and `docs/licenses/`
- **LGPL compliance**: `docs/LGPL-COMPLIANCE.md`
- **Packaging**: `docs/PACKAGING.md`
- **Release checklist**: `docs/RELEASE_CHECKLIST.md`
- **Release notes**: `docs/RELEASE_NOTES-v0.2.0.md`

## Milestones

This project is implemented milestone-by-milestone against `docs/ramaterm_designplan.md`.

### M1 - Foundations (Implemented)

- Basic window and layout
- File manager
- Text editor
- Terminal integration
- Project file tree

### M1 Extended (Implemented)

- Editor navigation (replace, go-to-line, tab lifecycle, selection restore)
- Workspace sessions
- Hot-exit recovery
- External-change handling
- Quick Open
- Command palette
- Project search/replace
- Terminal panes with shell integration
- Links, search, scrollback restore
- Git status/actions with optional Ruff diagnostics
- M7 settings, keybinding, menu, and logging surface

### M2 - Editor Engine Evaluation (Unfinished)

- Editor engine evaluation

### M8 - Integration/Accessibility (Outstanding)

- Dock menu
- Finder open events
- Keyboard-only navigation
- VoiceOver support
- Contrast checks
- Focus management
- Reduce Motion checks

### Unfinished Features

- Per-session terminal profiles
- Custom user-authored themes
- Interactive rebase
- Conflict resolution
- Full accessibility work

### Build Status

- Directory-mode packaging: Implemented and verified on arm64
- DMG creation: Implemented and verified on arm64
- Same-version Qt relinking test: Passed
- Developer ID signing: Outstanding
- Notarization: Outstanding
- Clean-machine installation: Outstanding
- Modified-Qt relinking test: Outstanding
- Legal review: Outstanding

See `docs/MILESTONE_STATUS.md` for verified progress and limitations.

## Architecture

### Core Ownership

- Core document ownership separated from widget
- Dirty-reload/close guards
- External change detection before overwrite

### Main Window

`rot.ui.main.MainWindow` adds only product widgets and actions inside the supplied shell.

### Removed Components

- Splitter-based project window implementation: Removed

### CLI

- `rot` CLI: Main entry point
- `pyterm` command/imports: Compatibility layer

### Settings

- Validated settings storage
- Recovery backups
- Stable-ID command registry
- Token-driven theme catalog
- User-facing appearance picker
- Font/variant pickers

## License

[Add license information here]

## Contributing

[Add contributing guidelines here]
