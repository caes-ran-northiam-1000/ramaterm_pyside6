# Decision 0007: Hot-exit recovery and external-change handling

**Status:** Accepted and implemented  
**Date:** 2026-11-18

- Dirty editor buffers are snapshotted to `<app-support>/recovery/` while editing (700 ms
  debounce) and on close. Each window owns a set of snapshots that is replaced atomically, so
  saved or discarded buffers disappear from the next manifest without deleting other windows'
  work. Text lives in one file per buffer; `manifest.json` records window, project, document path,
  encoding, CRLF flag, and timestamp.
- A clean window close removes that window's snapshots. A crash or forced kill leaves them in
  place. On the next launch the app asks once whether to recover every saved buffer:
  - **Recover** reopens path-backed files, replaces their editor text with the snapshot, keeps
    the saved encoding/CRLF, and marks the buffer dirty. Snapshots whose file no longer exists
    open as dirty Untitled buffers. Repeated snapshots of the same buffer reuse its entry.
  - **No** clears the recovery directory. Both choices are explicit; the original files are never
    modified by recovery.
- Entries older than 30 days are pruned at startup. Invalid or unreadable manifests are ignored
  rather than regenerated from untrusted data; text files without a manifest entry are left on
  disk.
- Open files are watched with `QFileSystemWatcher` through `rot.core.watcher.FileWatcher`, which
  debounces bursts (350 ms) and re-arms after events:
  - Identity (mtime, size, inode) equal to the document's saved identity means the event came
    from our own save; it is ignored.
  - A clean document is reloaded without a prompt.
  - A dirty document shows a non-blocking banner naming the file with **Compare**, **Reload**,
    and **Keep Mine**. Compare opens a read-only side-by-side dialog; Reload replaces the buffer;
    Keep Mine dismisses the banner while leaving the disk identity untouched, so a later save
    still asks before overwriting.
  - A deleted file keeps the in-memory buffer and explains the state in the banner; saving asks
    before recreating the file.
- Renames and Save As move the watch to the new path. Closing a tab stops watching it.
