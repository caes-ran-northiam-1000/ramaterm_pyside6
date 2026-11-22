# Decision 0001: M0 editor and terminal sequencing

**Status:** Historical sequencing decision; M0 work is present, release audit remains open  
**Date:** 2026-11-17

The original M0 implementation kept the native editor and one PTY session while stabilizing the
file and PTY/view lifecycles. Subsequent user-directed work added editor tabs and resizable panes,
but did not replace the native editor or implement terminal tabs/splits. Those features remain
separate plan milestones.

This decision does not select an editor engine. The Monaco/CodeMirror spike must still record
startup, editing latency, IME, offline operation, memory, and recovery results on the target Mac.
