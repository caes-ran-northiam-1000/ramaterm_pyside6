# Decision 0012: Settings surface, keybindings, macOS menus, and logging

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- Settings moved to schema version 2 in `rot/core/settings.py`. The typed `Settings` dataclass now
  covers workspace restore/confirmation/visibility, editor indentation and save behavior, terminal
  shell/environment/display/dock options, search defaults, Git executable/refresh, font families
  and faces, keybinding overrides, and the 20 most recent project paths. Validation rejects unknown
  keys, wrong types, out-of-range integers and floats, unknown themes, autosave/cursor/dock values,
  and overlong strings before anything is written.
- Version 1 files are migrated by copying the original to
  `settings.json.v1-backup-<UTC timestamp>`, validating and mapping the legacy `appearance` field,
  then atomically writing schema 2. Migration is write-through, so the backup is created once.
  Invalid files, including a boolean `schema_version`, are moved to
  `settings.json.invalid-<timestamp>-<uuid>` and defaults are used with a warning. Saving validates
  again, writes a temporary file, fsyncs, and replaces the destination.
- `rot.app.update_settings` is the single process-wide writer. It validates and persists one
  snapshot, then applies it to every open window through `MainWindow.apply_preferences`. Theme,
  font, and recent-project updates use the same path. Tests that never configure a settings
  service keep changes in memory only; they never write the user's real settings file.
- The drawer's Settings page has six tabs: Appearance, Workspace, Editor, Terminal, Search & Git,
  and Keybindings. Appearance retains the twelve theme preview cards, per-surface font and face
  pickers, terminal size, and line height. Workspace controls restore and confirmation behavior,
  hidden files, drawer start state and width, and terminal start visibility. Editor controls tab
  size, spaces versus a literal tab, wrap, line numbers, auto-indent, format on save, autosave,
  and the large-file threshold. Terminal controls the login shell, `KEY=VALUE` environment
  additions, scrollback, cursor style, copy-on-select, zsh integration, and dock orientation.
  Search & Git shows ripgrep and Git availability, default include/exclude globs, the Git
  executable override, and manual or timed refresh. All fields apply live to existing windows and
  persist for the next launch.
- Editor preferences are enforced in `CodeEditor`: Tab inserts spaces to the next tab stop or a
  literal tab, Shift-Tab and Backtab unindent the selected block, Return repeats the current
  leading whitespace when auto-indent is enabled, and line numbers can be hidden. Optional autosave
  saves dirty path-backed buffers one second after the last edit. Format-on-save runs
  `ruff format --stdin-filename <path> -` only for Python files, writes through the document
  service, and keeps the buffer clean; the formatter is optional and failures leave the file
  untouched.
- Terminal sessions read the configured shell and environment additions when a new PTY starts.
  Invalid shell settings fall back to `$SHELL` or `/bin/zsh` instead of failing. Display options
  apply to existing xterm views immediately: cursor style, scrollback, line height, copy-on-select,
  and text scale. Disabling shell integration skips the generated zsh configuration while still
  sourcing normal dotfiles. The dock can be bottom or right and the confirmation-before-close
  setting is respected by sessions and window shutdown.
- `CommandRegistry` supports per-command enablement and reason callbacks, shortcut overrides,
  default bindings, conflict detection, and action refresh. The Keybindings tab lists every
  registered command, edits bindings in place, reports conflicts, and resolves them with an
  explicit prompt that keeps one command and clears the others. Applying bindings updates actions,
  persists only non-default overrides, and stores the new snapshot so later settings edits do not
  clobber it. Reset All to Defaults restores each command's declared binding.
- The command palette reads the same registry, shows the current shortcut or
  `Unavailable — <reason>` detail, and refuses to run disabled commands. Menus and contextual
  actions use the same `QAction` objects, so enablement and shortcuts stay consistent.
- The window builds a macOS-style menu bar from the registry: application (About, Settings,
  Services, Hide, Quit), File (New Window, Open Folder, Open Recent, Save, Reload, Ruff, Close
  Window), Edit, View, Navigate, Git, Terminal, Window, and Help. About and Settings use Qt's
  application menu roles. Open Recent lists existing recent project folders, opens them through
  the normal window path, and can be cleared. Services is exposed as `servicesMenu`; About,
  third-party notices, and Reveal Logs are reachable from the application and Help menus. All
  destructive or state-changing menu actions route to the same commands as in-window controls.
- `rot/core/logging.py` installs one rotating `rot.log` (2 MiB, three backups), a console handler,
  an uncaught-exception hook, and a Qt message handler. Logs live in
  `~/Library/Logs/Rama Open Terminal` on macOS and the platform app-data directory elsewhere.
  Startup, window opens, settings recovery, and failures are recorded. Reveal Logs creates the
  folder if needed and opens it in Finder.
- Accessibility for this surface includes accessible names on menu bars, menus, settings fields,
  checkboxes, keybinding editors, and availability labels; visible focus through field borders;
  and text plus non-color state for dirty, running, unavailable, conflict, and error states.
  A full VoiceOver, keyboard-only, contrast, and Reduce Motion audit remains open in M8.
- Verification: 175 offscreen tests pass, Ruff `E,F,I` passes, and offscreen captures of every
  Settings tab, the workspace, and the File menu were reviewed under `docs/screenshots/`.
