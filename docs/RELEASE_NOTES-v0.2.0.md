# Rama Open Terminal v0.2.0 Release Notes

## Highlights

- Drawer-shell workspace with a resizable file tree, tabbed editor, and tabbed terminal dock.
- Twelve themes and independent terminal, file-browser, and editor font selection, applied live.
- Editor with syntax highlighting, find/replace, Go to Line, tab lifecycle commands, external-change
  handling, hot-exit recovery, and optional Ruff diagnostics and format-on-save.
- Multi-pane terminals with shell integration, restored scrollback, links, search, pop-out, and a
  folder-only prompt that still loads the user's zsh configuration.
- Quick Open, a registry-driven command palette, streaming project search, and project replace.
- Git status chip and page with staging, commits, push/pull, branches, diffs, and a discard flow
  that defaults to Cancel and never deletes untracked files.
- Six-tab Settings surface with schema-2 migration backups, live application of workspace, editor,
  terminal, search/Git, and appearance preferences, and ripgrep/Git availability reporting.
- Keybinding editor with conflict detection and explicit resolution, disabled-command reasons, and
  standard macOS menus with Open Recent, About, notices, and Reveal Logs.
- Rotating structured logs and validated session/settings recovery with data-preserving backups.
- macOS directory-mode app bundle and DMG build scripts, signing/notarization automation, third-party
  license inventory, LGPL relinking instructions, and a release checklist.

## Known limitations

- Code signing, notarization, stapling, and clean-machine installation are not yet performed for
  this build; signing scripts and instructions are included. A same-version Qt relinking test
  passed; repeating it against a modified Qt build and the signed release remains pending, as does
  legal review of the distribution.
- The Monaco/CodeMirror editor-engine spike, editor groups, Markdown preview, next/previous search
  result and tab navigation, filename matching in project search, incremental index invalidation,
  and the 50k-file performance benchmark remain unfinished.
- Per-session terminal profiles, bash integration, and split-layout persistence remain unfinished.
- Interactive rebase, merge-conflict resolution, inline blame, and an editor-native diff renderer
  remain deferred.
- Dock menu, Finder open events, full-screen/Spaces/display verification, terminal key
  pass-through, and VoiceOver, keyboard-only, contrast, focus-order, and Reduce Motion audits still
  require a real Mac.
- Signing scripts have not been run in this environment. Verify them on the release machine.

## Upgrade notes

Settings migrate from schema 1 to 2 once, with a backup at
`settings.json.v1-backup-<timestamp>`. Legacy `appearance` values map to Midnight or Paper. Invalid
settings are moved aside and defaults are used with a warning; no settings are silently discarded.

## Verification

- 175 offscreen tests pass.
- `ruff check --select E,F,I src tests` passes.
- App bundle and DMG build and verify on macOS arm64 with the frozen app starting successfully.
- A same-version QtCore replacement in a re-signed bundle copy relaunched successfully.
- See `docs/MILESTONE_STATUS.md` for the verified baseline and remaining work.
