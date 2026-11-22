# Decision 0002: M1 foundations and expanded titlebar

**Status:** Accepted for implementation; native appearance verification pending  
**Date:** 2026-11-17

- The public package and CLI are `rot`. A thin `pyterm` package/module and command compatibility
  alias remain so existing launch scripts can transition without breaking.
- Settings use a small typed Python model and JSON persistence. Invalid settings are backed up and
  defaults are used with a user-visible warning; settings are stored under the platform data path
  (macOS: `~/Library/Application Support/ROT/settings.json`).
- Existing menus are backed by stable command IDs in a registry. More actions will migrate as their
  owning features are implemented.
- `ThemeTokens` is the semantic source for the current dark palette. The existing Qt/xterm token
  mapping remains compatible. Light theme generation is not claimed complete.
- The user's latest explicit titlebar choice supersedes the earlier request for a generic native
  titlebar: use Qt's expanded client area and transparent titlebar background on supported macOS
  Qt, with actual standard-button geometry for the sidebar inset when PyObjC exposes it.
- Qt offscreen tests intentionally skip native titlebar configuration. Traffic-light positioning
  and real-window appearance must be checked on macOS with the production window manager.
- The wheel build proves package/resource inclusion only; it is not the plan's packaged WebEngine
  app launch spike.

The editor engine remains undecided pending the measurements in M2.
