# Decision 0003: M2 document ownership and editor-engine status

**Status:** Document ownership accepted; editor engine undecided  
**Date:** 2026-11-17

- `DocumentService` owns canonical path, text, encoding, EOL convention, and last-known disk
  identity. The Qt view remains responsible for cursor/undo presentation and reflects edits into the
  model.
- Reload and close are guarded against dirty-document loss unless the caller supplies explicit
  discard approval. Saves detect external file changes and require the UI's overwrite decision.
- The native `CodeEditor` currently conforms to a small `EditorBackend` protocol. It remains a
  usable fallback, not a selected v0.2 engine.
- Monaco/CodeMirror selection is intentionally blocked on the required target-Mac spike. The
  current environment has not measured 5 MiB open time, key-to-paint latency, IME composition,
  offline behavior, memory, or web-view recovery.

