# Decision 0005: Redesigned drawer shell and theme catalog

**Status:** Accepted and implemented  
**Date:** 2026-11-17

- The supplied drawer shell was replaced with a refined version of the same structure. The drawer
  animates between its expanded width (360 px default) and a 54 px rail using a `QVariantAnimation`
  over the shell splitter; interrupted animations shorten their duration proportionally. Dragging
  the splitter edge resizes the drawer from 54 to 560 px and remembers the expanded width for the
  next toggle. The toggle button stays pinned to the drawer's top-right corner and the former
  supplied title label stays removed.
- The drawer's footer is a "Settings & more" button. It opens an in-shell settings page (the header
  switches to a Back control and an "Appearance" title), so theme choice does not open a separate
  window or dialog.
- The appearance page shows preview cards for every theme. Cards are painted from the theme's own
  tokens (window, sidebar, card, border) and the active card gets a text-colored border.
- The catalog has twelve themes: seven dark (Midnight, Graphite, Slate, Obsidian, Charcoal, Smoke,
  Amethyst) and five light (Paper, Frost, Silver, Ash, Sage). The appearance page scrolls so all
  cards and the Fonts section fit in the drawer-height window.
  `rot.theme.tokens.THEMES` is the single source of truth; `T` remains the mutable token mapping the
  widgets read at paint time.
- Switching themes mutates `T` in place and updates the QSS, palette, color scheme, cached vector
  icons, syntax-highlight palette, and any widget exposing `refresh_theme()`. Widgets are not
  recreated, so open tabs, edits, and terminal sessions survive a theme switch.
- The chosen theme persists in settings (`theme`); legacy `appearance` values (`auto`, `dark`,
  `light`) migrate to Midnight or Paper, and unknown keys fall back to Midnight.
- The appearance page also hosts per-surface font pickers (terminal, file browser, editor). Each
  picker opens an in-app, shell-styled `FontPickerDialog` instead of the macOS native font panel:
  a searchable family list, a face/variant list, a live preview, and explicit Cancel/Apply
  buttons. The lists are rebuilt from `QFontDatabase` on every open, so all installed families and
  faces (weights, italics) are available and newly installed fonts need no restart. `rot.ui.fonts`
  is the single registry: it stores a `FontChoice(family, style)`, validates both against the font
  database, and falls back to a platform mono stack (or the Qt general font for the tree). Choices
  apply live and persist in `terminal_font`, `browser_font`, `editor_font` and the matching
  `_font_style` fields. The terminal maps the variant to an xterm font weight; tree and editors
  use the exact face.
- The settings page remains hosted by the shell stack so the workspace (editor and terminal) keeps
  running while the page is open.
