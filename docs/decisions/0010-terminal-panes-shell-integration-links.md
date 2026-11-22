# Decision 0010: Terminal panes, shell integration, links, and scrollback

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- Splits are a tree of `TerminalGroup` panes inside nested `QSplitter` widgets. Each group owns
  its tab strip, session stack, and header actions; `TerminalWorkspace` delegates tab and action
  calls to the focused group and exposes its tabs, header, and body for compatibility with the
  single-pane layout. Splitting replaces a group with a splitter containing the original group and
  a new group, so horizontal and vertical splits can nest. Closing the last tab in a secondary
  pane removes that pane and collapses a single-child splitter. Clicking a tab, focusing a pane,
  or using a pane action makes it the active group; only the active group's visible view drives
  PTY resize.
- New sessions inherit the active session's working directory when it reports one (zsh does
  through its `precmd` cwd file) and otherwise start at the project root. Duplicate Terminal in
  the tab context menu starts a session at the copied session's cwd and derives a unique name
  across all panes.
- zsh integration emits OSC 133 prompt/command markers from its generated `.zshrc`:
  `133;D;<exit>` and `133;A` from `precmd`, `133;C;<command>` from `preexec`. A small incremental
  parser in `rot/core/shell_integration.py` accepts markers split across PTY reads and ignores
  unrelated OSC sequences. The session exposes command start/finish signals with exit status and
  elapsed time; failed commands appear in the tab title and the last result and cwd appear in the
  tab tooltip. User dotfiles are still sourced and the app-owned prompt is unchanged.
- Scrollback search is implemented in the terminal page rather than adding a new vendored addon:
  it scans the xterm buffer case-insensitively, selects and scrolls to the active hit, and cycles
  with wrap-around. The panel search bar reports the match count, supports case-insensitive
  next/previous, and closes back to the active view. Using the buffer API avoids another
  dependency and keeps the offline asset set unchanged.
- `registerLinkProvider` recognizes `http(s)` URLs and local file paths with optional
  `:line[:column]`. Link text goes to Qt; `rot/core/terminal_links.py` resolves relative paths
  against the live session cwd, rejects anything outside the project root, and requires an
  existing file. Local links open in an editor tab at the target position. Web links require an
  explicit confirmation before `QDesktopServices.openUrl`.
- Per-view pending output is capped at 2 MiB (`rot/core/terminal_output.py`). When output
  outpaces the renderer the oldest pending bytes are dropped and the panel shows a temporary
  "Output truncated" notice. The session ring stays at 1 MiB. Bytes are never reordered.
- Session serialization now includes up to 128 KiB of raw scrollback per terminal, base64-encoded
  in `TerminalState.scrollback`. Restore starts a new shell, replays the saved bytes, and appends
  a visible `[restored scrollback - new shell]` line so restored output is never mistaken for the
  live session. Split layout and shell profile are not yet serialized; restored sessions use one
  pane.
