# Decision 0008: In-file replace, go-to-line, and tab lifecycle

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- The find bar has a second row for Replace and Replace All. Three independent toggles select
  case-sensitive matching, whole-word matching, and regular expressions; the query is escaped
  unless regex mode is on. All matching uses `QRegularExpression`, so the same options apply to
  find-next, replace, and replace-all.
- Replace works on the current selection when it already matches; otherwise it selects the next
  match and wraps to the top of the document. Regex replacement expands `$0`–`$n` and `${n}`
  against the match captured inside one block. Replace All collects non-overlapping block-local
  matches and rewrites them in reverse order inside one undo block, then reports the count. A
  pattern that spans lines is not matched; the buffer is the only target until the user saves.
- Invalid regex patterns show `Invalid pattern` and leave the buffer untouched. Replacement of an
  empty match advances one character per iteration so Replace All always terminates.
- Go to Line clamps to the document's block count and focuses the editor. A footer strip shows
  `Ln <line>, Col <column>` for the active tab and updates on every cursor move.
- Close Others and Close Tabs to the Right reuse the existing per-document discard guard and keep
  the active tab active. Closing a tab records its path, untitled text, cursor, and scroll in a
  ten-entry stack. Reopen Closed Tab pops entries until one opens: file paths open at the saved
  cursor, untitled buffers return as dirty buffers with their text, and paths that disappeared are
  skipped.
- Tab state now records the selection range. Restore applies the selection after the cursor and
  clamps both offsets to the current document length, so stale sessions never select outside the
  text. Missing selection fields default to an empty range, keeping the session schema backward
  compatible.
- Commands: `edit.replace` (`Ctrl+H`/`⌘H`), `edit.gotoLine` (`Ctrl+G`/`⌘G`),
  `edit.reopenClosed` (`Ctrl+Shift+T`/`⌘⇧T`), plus `file.closeOthers` and `file.closeRight` in
  the editor-tab context menu.
