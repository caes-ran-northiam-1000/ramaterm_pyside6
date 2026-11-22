# Decision 0006: Workspace session persistence

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- Each window writes a serializable `WindowState` to one atomic JSON file under the app-support
  directory (`sessions.json`, `schema_version: 1`). The state covers the project root and window
  identity, window geometry, drawer width and collapsed state, editor/terminal splitter sizes,
  terminal dock visibility, open file tabs with cursor/scroll positions, the active tab, and
  terminal tab names, order, and working folders. Untitled buffers are not part of session state;
  they belong to hot-exit recovery, which is still unimplemented.
- State is captured on a 900 ms debounce after layout, tab, or terminal changes and on close.
  A window closed while it is the last one, with `quitOnLastWindowClosed` active, keeps its
  captured state so the next launch restores the workspace. During an application quit,
  `aboutToQuit` saves every live window before PTYs are torn down.
- Restore validates the whole file before touching the UI. A malformed schema or field copies the
  file to `sessions.json.invalid-<timestamp>-<random>` and starts with defaults plus a warning.
  Out-of-range numbers are clamped; a saved geometry that intersects no screen is ignored;
  missing files are skipped without dialogs.
- `rot` with no path argument restores the saved windows. `rot <path>` always opens that folder and
  never restores, so the launch argument stays authoritative.
- A restored terminal starts a new shell at the saved working folder. zsh records its cwd to a
  session-scoped temp file from its `precmd` hook; other shells report their launch folder.
  Restored sessions are labeled `· restored` in the tab and their tooltip states that this is a
  new shell. The app never claims to restore a process.
- Persistence is opt-in per process through `rot.app.configure_sessions`. Tests and embedders that
  do not configure a store never write to the user's session file.
