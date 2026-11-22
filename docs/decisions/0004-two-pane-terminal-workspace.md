# Decision 0004: Two-pane workspace and terminal sessions

**Status:** Accepted and implemented for the current shell  
**Date:** 2026-11-17

- The user-directed main window has exactly two top-level panes: an animated file/folder drawer
  and a right workspace. The right workspace keeps the editor above the bottom terminal dock.
- `rot.ui.shell.MainWindow` is the outer application shell. Its `Drawer` contains the file manager,
  its header hosts the editor tab strip and file actions, and its main panel contains the editor and
  terminal workspace. A horizontal splitter between the drawer and workspace makes the drawer width
  user-draggable (54–560 px).
- The collapsed drawer hides the file tree without resetting its state; the workspace toggle
  remains available. The editor/terminal divider remains user-resizable.
- The previous right-side Overview/inspector pane and its controls are removed. Legacy
  `inspector_width` settings are ignored during settings migration.
- The terminal dock owns multiple named PTY sessions. Sessions can be added, renamed, switched,
  and closed; closing a running session or project window requires confirmation.
- Each session retains one authoritative `PtySession`. Popping its view into a separate window
  does not close the PTY; closing the pop-out re-docks its view. Only the active dock session (or
  its active pop-out) may resize that session's PTY.
- Terminal splits, shell integration, working-directory tracking/inheritance, and session
  serialization remain unimplemented M5 work.
- Native window chrome is left to the unmodified supplied shell; macOS titlebar appearance needs
  verification on a native Mac.
- `rot.ui.main.MainWindow` subclasses the supplied shell to host project features. The obsolete
  splitter-based project-window module and expanded-titlebar adapter were removed.
- Inner editor, terminal, and pop-out controls are compact. The shell's 56 px header contains the
  editor tab strip and file search control; its former title label is removed. The file
  tree starts directly below. Editor Save/Reload remain available from shortcuts and the
  editor-tab context menu. The terminal uses a centered, inset rounded session-tab strip and a
  10.4 px xterm font.

