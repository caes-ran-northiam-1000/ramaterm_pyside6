Rama Open Terminal (ROT): v0.2 Plan
Status: decisions locked (rev 2) · Licence: proprietary, see §14 · Date: 2026-11-17 · Builds on: v0.1 prototype (PySide6 + xterm.js, single file, single terminal)
Goal of v0.2: turn the v0.1 prototype into a credible daily-driver: a terminal-first, elegant, macOS-native-feeling code workspace with the features people expect from a basic modern IDE (tabs, search, git, command palette, settings, session restore), without becoming a VS Code clone that does everything badly.

1. Where we are (v0.1 recap)
Area
v0.1 state
Gap
Editor
QPlainTextEdit + per-line Pygments
No find/replace, multi-cursor, folding, bracket matching, auto-indent, minimap; multi-line strings mis-highlight
Files
One file at a time
No tabs, no quick open, no search
Terminal
One xterm.js session, pop-out/re-dock
No tabs/splits, no search, no clickable paths, no shell integration
Project
Tree + context menu
No git status, no file watching feedback, no drag/drop
Chrome
Dark only, Qt default icons, QSS on Fusion
Looks "good prototype", not "designed product"
App
Alias/launcher script
No settings, no session restore, no packaging
Known v0.1 tech debt to clear first (Milestone 0)
qwebchannel.js loaded from qrc:///: inline-read it from Qt resources and inject it so the terminal never depends on URL-scheme access.
Resize storms: both docked and popup views fire resizeTerm; keep the "active view only" gate but debounce (~50 ms).
Sidebar pill is painted in drawRow over a transparent Highlight; move to a proper item-view style (see §5.5) so keyboard focus, multi-select and inactive-window states are correct.
Highlighter has no cross-line state. This is replaced wholesale by the editor decision in §3.
No tests. Add pytest-qt smoke tests for file ops, PTY session lifecycle, and window open/close before adding features.
Hard-coded SF Mono (not redistributable). See typography in §5.3.

2. Principles
Terminal-first. The terminal is the product's identity; the editor supports it, not the other way round. Terminal startup and input latency are never traded for editor features.
Boring where it matters. Use proven engines (Monaco, git, ripgrep, xterm.js) instead of reimplementing them.
Everything is a command. Every action has an id, title, optional keybinding and appears in the command palette. This one decision gives menus, shortcuts, palette and settings a single source of truth.
Windows stay independent. No shared mutable state between ProjectWindows (as in v0.1). Shared things (settings, command registry, theme) are read-only services.
Keyboard-first, mouse-friendly, native-feeling. macOS conventions win over cross-platform purity.
Ship small vertical slices. Each milestone leaves the app usable.

3. Key decisions & recommendations
3.1 Editor engine (the biggest decision)
Option
Pros
Cons
A. Keep QPlainTextEdit, add features by hand
Native, no new runtime, simple
Multi-cursor, minimap, folding, find UI, bracket pairs, IME edge cases are all weeks of work each; will never reach parity
B. QScintilla
Mature, native widget, folding/lexers/margins
Weak modern UX (no minimap/multi-cursor polish), awkward theming, thinner PySide6 story
C. Monaco in QWebEngineView
VS Code's editor: multi-cursor, minimap, folding, find/replace, bracket matching, diff editor, sticky scroll, command hooks, language-service hooks; huge community
~MBs bundle, bridge latency for large buffers, must theme to match Qt chrome, two rendering stacks
D. CodeMirror 6 in QWebEngineView
Lighter and more modular than Monaco, excellent theming
You assemble many features yourself (minimap, diff, LSP glue)
Recommendation: C, Monaco, behind an EditorBackend interface. We already pay the QtWebEngine cost for xterm.js, so a second web view costs little extra, and Monaco delivers most "basic modern IDE" editor features on day one. Do a 1-week spike with these go/no-go criteria:
Open a 5 MB file in < 1 s; typing latency imperceptible (< 16 ms p95 key→paint).
⌘S / ⌘F / ⌘Z / ⌘/ behave natively; IME (Japanese/Chinese) composition works.
Theme tokens from tokens.py fully drive Monaco colors (no visible seam against Qt chrome).
Works 100 % offline from bundled files; no remote requests.
Dirty-state, cursor position, selection and setValue/getValue round-trip reliably over QWebChannel (send diffs/models, not per-keystroke payloads).
If any criterion fails, fall back to D (same interface, same web-view plumbing). Keep the native QPlainTextEdit as a degraded fallback for huge/odd files (> ~20 MB) so the app never blocks on Monaco.

EditorBackend (Protocol)
  open(path, text, language) · get_text() · set_text() · is_dirty() · mark_clean()
  goto(line, col) · reveal_range() · find(query) · set_theme(tokens) · set_options(opts)
  signals: dirtyChanged · cursorMoved · contentChanged(debounced) · saveRequested
3.2 Terminal stack
Keep xterm.js + ptyprocess and extend it with official addons (bundled locally):
@xterm/addon-search (⌘F in terminal), addon-web-links (clickable URLs), addon-unicode11, addon-serialize(session restore), and addon-webgl (GPU rendering, fall back to canvas).
Recommendation: keep one shared QWebEngineProfile and pre-warm one hidden terminal view at app start so "New Terminal" is instant.
3.3 Git
Shell out to git (git status --porcelain=v2 -z --branch, git diff, git add/restore/commit) through QProcess, rather than pygit2. Reasons: zero native-dependency packaging pain, always matches the user's git config/hooks/credentials, easy to debug. Revisit libgit2 only if status polling becomes a bottleneck.
3.4 Search
Bundle/require ripgrep (rg --json) for find-in-files (fast, respects .gitignore). Quick Open (⌘P) uses an in-process fuzzy matcher over a cached file list from rg --files (use rapidfuzz or a small custom scorer).
3.5 Language intelligence
v0.2: syntax highlighting (Monaco/TextMate-grade), bracket matching, and diagnostics for Python via ruff(subprocess, JSON output) as a cheap first win.
v0.3: a small LSP client (stdio JSON-RPC in Python, e.g. pygls/own minimal client) bridged to the editor for completion, hover, go-to-definition, rename, diagnostics. Start with pyright/pylsp, typescript-language-server, rust-analyzer, gopls as optional, user-installed servers. Do not bundle language servers.
3.6 Process model
Stay one process, many windows for v0.2. Push risky/slow work into subprocesses (git, ripgrep, ruff, LSP servers, PTYs) so a hang never freezes the UI. Keep windows independent so process-per-window remains an easy later switch.
3.7 Persistence & settings
Location: ~/Library/Application Support/ROT/ (use platformdirs).
settings.json (user-editable, schema-validated, hot-reloaded) + a Settings UI that edits the same file.
session.json per window: root, open tabs (path, cursor, scroll, dirty-buffer backup), tab order, splitter sizes, terminal tabs (cwd, serialized scrollback), sidebar state.
Hot-exit: dirty buffers are written to ~/Library/Application Support/ROT/backups/ so a crash or quit never loses work.

4. Target v0.2 window

┌──────────────┬───────────────────────────────────────────────────────┐
│ ◧  my-project│ ▣ main.py ●  ▣ utils.py  ▣ README.md        [⊞][⋯]    │ ← tab bar
│ ──────────── │ src › rot › main.py     › main()                       │ ← breadcrumbs
│ ▾ src        │ ┌───────────────────────────────────────────┬─────┐   │
│   ▾ rot      │ │  1  import sys                            │ ░░░ │   │
│     main.py M│ │  2  from pathlib import Path              │ ░░  │   │ ← minimap
│     app.py   │ │  …                                        │     │   │
│ ▸ tests      │ └───────────────────────────────────────────┴─────┘   │
│   README.md  ├──────────────── ═══ grip ─────────────────────────────┤
│ ──────────── │ [ zsh ] [ npm run dev ● ] [ + ]       [⌕][⊟][⇱][⌄]    │ ← terminal tabs
│ ⎇ main  ±3   │ ~/my-project $ _                                      │
├──────────────┴───────────────────────────────────────────────────────┤
│ ⎇ main · ✓ 0 ⚠ 2 │ Ln 12, Col 8 │ Spaces: 4 │ UTF-8 │ LF │ Python   │ ← status bar
└──────────────────────────────────────────────────────────────────────┘
New surfaces in v0.2: tab bar, breadcrumbs, minimap, status bar, activity switcher in the sidebar (Files · Search · Git), terminal tabs, command palette, quick open, Settings.

5. Design: "stronger, more elegant"
5.1 Visual direction
Calm, dense, warm-dark. Amber accent stays as the brand color (it's distinctive in a sea of blue IDEs), used sparingly: selection pills, active-tab underline, focus rings, running indicators. Everything else is neutral layers separated by tone, not lines.
5.2 Design tokens (extend tokens.py)
Move from a flat dict to a semantic token system, so a light theme is just another table.
Surfaces (elevation): bg.base → bg.sidebar → bg.card → bg.raised → bg.overlay (palette/menus), each ~+3–4 % lightness.
Borders: border.subtle, border.default, border.focus (amber @ 60 %).
Text: text.primary / secondary / tertiary / disabled / on-accent.
Status: ok, warn, error, info, plus git colors (added, modified, deleted, untracked, conflict).
Spacing scale: 4 · 8 · 12 · 16 · 24 · 32. Radii: 6 (controls) · 10 (buttons/pills) · 14 (cards). Row height: 28 (compact) / 34 (comfortable), user setting.
Motion: 120 ms (hover), 180 ms (panels), ease-out; respect macOS Reduce Motion.
Generate three artifacts from one source: QSS, Monaco theme JSON, xterm theme object. This guarantees the editor, terminal and chrome never drift apart.
5.3 Typography
UI: system font (SF Pro) by default, 13 px base, 11 px meta, 15 px titles, weight 500/600 only.
Code/terminal: JetBrains Mono bundled (OFL 1.1) as the default. SF Mono/Menlo remain selectable because they are installed system-wide (SF Mono is not redistributable, so it is never bundled). Ligatures toggle. Line height 1.45.
Font choice is the user's: Settings has two independent pickers, Interface font and Code & terminal font, each listing every installed family (QFontDatabase.families()) with live preview. The code picker defaults to monospace-only with a "Show all fonts" switch (proportional fonts are allowed but show a small "alignment may break in the terminal" hint). Changes apply live, with no restart: QApplication.setFont + the font.ui token for Qt chrome, fontFamily for Monaco, options.fontFamily + refit for xterm.js. Every choice gets a fallback chain ending in JetBrains Mono / system monospace so a missing font never breaks layout.
5.4 Icons
Replace Qt defaults with Lucide SVGs, recolored at runtime via a tiny icon(name, color, size) helper that renders SVG → QIcon with currentColor replaced from tokens (handles hover/disabled/selected states and Retina @2x). File-type icons: a small curated set (code, config, markdown, image, folder open/closed, lock, git) rather than hundreds.
5.5 Components to build or rebuild
Component
Notes
Tab bar
Rounded top corners, amber 2 px active underline, dirty dot replaces close "×" until hover, middle-click close, drag-reorder, drag-out to new window, overflow chevron menu, preview-tab (italic) on single-click
Sidebar tree
Proper QStyledItemDelegate + custom QProxyStyle for branch arrows (chevron SVG), git-status colored names + badge letters (M/A/U), inline rename, drag & drop move, multi-select, hover state, keyboard type-to-find
Status bar
Left: branch, sync, problems. Right: Ln/Col, indent, encoding, EOL, language (each clickable → picker)
Command palette(⌘⇧P) & Quick Open (⌘P)
Frameless overlay at top-center, 560 px, blur/shadow, fuzzy match highlight, recent first, >commands, : goto line, @ symbols (v0.3)
Breadcrumbs
Path segments clickable → sibling dropdown
Toasts & banners
Reuse the info-banner style for "file changed on disk → Reload / Keep mine"
Dialogs
Sheet-style (attached to window) for confirm/rename on macOS
Splitter grips
1 px visible line, 8 px hit-area, subtle hover highlight, double-click to reset
Scrollbars
Overlay-style, fade when idle, themed in editor, terminal and trees
5.6 macOS-native polish
Title bar: keep unified toolbar look (ExpandedClientAreaHint, Qt 6.9+), compute the traffic-light inset from the real window button geometry via pyobjc instead of a hard-coded 38 px.
Sidebar vibrancy: NSVisualEffectView (material: sidebar) behind the sidebar via pyobjc for authentic translucency; make it a setting ("Reduce transparency" respected).
Native menus with full standard items (Edit ▸ Undo/Redo/Cut/Copy/Paste/Select All/Find ▸ …), Window menu, Services, Help.
Full-screen, Stage Manager, Spaces behave; Dock menu lists recent projects; Open Recent, drag a folder onto the Dock icon, open -a "Rama Open Terminal" <folder> and the rot CLI (rot ., rot ~/project).
Appearance: follow system Light/Dark/Auto (Light theme ships in v0.2).
Accessibility: VoiceOver labels on all controls, visible focus ring, ≥ 4.5:1 contrast for text, full keyboard navigation, honors Increase Contrast & Reduce Motion.

6. Feature scope
6.1 In scope for v0.2
Editing
Tabs (preview tab, pin, reorder, close others/right, reopen closed ⌘⇧T), split editor (2 columns), recent files
Monaco editor: multi-cursor, folding, minimap, bracket matching/colorization, auto-indent, auto-close pairs, comment toggle (⌘/), move/duplicate line, indent guides, word wrap toggle, whitespace render, sticky scroll, code actions menu stubs
Find/Replace in file (regex, case, whole word), Go to Line (⌃G), Go to Symbol (basic, via Monaco)
Format on save (optional): ruff format/prettier if present
Detect file change on disk → non-destructive reload banner; line-ending & encoding detection with status-bar switchers
Undo history preserved per tab; hot-exit backups; autosave option (off | afterDelay | onFocusChange)
Markdown preview (side-by-side), image viewer with zoom/fit, hex-less "binary" banner (kept)
Workspace
Sidebar modes: Files · Search · Git
File operations: new/rename/duplicate/delete(trash)/move via drag-drop, reveal in Finder, copy relative/absolute path, open in terminal here
.gitignore-aware tree, "show hidden" toggle, file nesting setting
Find in Files (⌘⇧F) with replace-all preview, include/exclude globs
Quick Open (⌘P), Command Palette (⌘⇧P), Recent Projects (⌘⌃R), Open Folder (⌘O), multi-root not in v0.2
Terminal
Multiple terminal tabs + horizontal/vertical splits, rename, kill, reorder, duplicate; per-project default shell/profile & env
⌘F search in scrollback, clickable URLs and path:line:col links that open in the editor, bracketed paste, OSC 52 clipboard, OSC 8 hyperlinks, copy-on-select option, scrollback size setting
Shell integration (OSC 133) via injected zsh/bash snippets: show running command + exit status in the tab chip, "jump to previous/next prompt", command duration, cwd tracking (new tab inherits cwd)
Run-selection/run-file helper: send current selection or line to the active terminal (⌘⏎)
Pop-out (kept) plus pop-out of any tab; docked terminal can move to bottom or right
Session restore with scrollback (addon-serialize); processes are not resurrected, but cwd and history are
Git (lightweight, not a full client)
Branch + ahead/behind in status bar, branch switcher/create
File decorations in tree/tabs, gutter diff markers (added/modified/deleted) in editor
Source Control view: changed files, stage/unstage/discard, commit message box, commit, push/pull, per-file diff (Monaco diff editor)
Out of scope: interactive rebase, merge conflict UI (v0.3), blame (inline) → v0.3
Settings & customization
Settings UI (searchable) + settings.json: theme (Auto/Dark/Light), interface font and code/terminal font (any installed family), sizes, tab size/insert spaces, word wrap, minimap, autosave, format-on-save, terminal shell/font/scrollback/cursor, density, keybindings
Keybinding editor (keybindings.json), with VS Code-style defaults and Emacs-ish terminal-safe overrides (⌃ keys pass through to the shell)
Theme files: themes/*.json for user themes (same token schema)
Reliability
Session restore, hot-exit, crash-safe atomic saves (kept), watcher debounce, large-file guard, global error toast + Help ▸ Reveal Logs
6.2 Deliberately deferred to v0.3+
LSP completion/hover/rename · debugger (DAP) · extensions/plugins API · multi-root workspaces · remote/SSH · AI assistant integration · task runner UI · test explorer · interactive rebase / conflict resolver · notebook support · live share · auto-update (Sparkle).

7. Architecture changes
7.1 Layering

UI (Qt widgets / web views)
   │  talks only to ↓ via commands & signals
Services:  CommandRegistry · SettingsService · ThemeService · SessionService
           WorkspaceService (file tree, watcher) · GitService · SearchService
           TerminalService (sessions) · DiagnosticsService
   │  subprocess / OS boundary ↓
Adapters:  PtySession · GitCli · RipgrepRunner · RuffRunner · FileWatcher
UI never calls subprocess/os directly; everything async goes through services with Qt signals.
Long jobs run in QProcess or a QThreadPool worker; no blocking calls on the UI thread (lint rule + code-review checklist).
7.2 Core abstractions
Command(id, title, handler, keybinding, when) in CommandRegistry; menus, palette, shortcuts and context menus are generated from it.
Workspace (per window): root, EditorGroups[] → Tabs[] → Document (path, text/backup state, language, encoding, EOL, dirty). Editor widgets are views on Documents, mirroring the PtySession/TerminalView split from v0.1.
TerminalService: owns PtySessions keyed by id; TerminalTab ↔ session; popup/dock/splits are just views.
Settings: typed dataclasses + JSON schema, change signals; every UI reads from it (no magic constants).
7.3 Proposed layout

src/rot/                        # package renamed pyterm → rot in M0 (product: Rama Open Terminal)
├─ __main__.py · app.py · cli.py
├─ core/        commands.py settings.py session.py documents.py
│               pty_session.py git_cli.py search.py diagnostics.py watcher.py
├─ services/    workspace.py terminals.py theme.py
├─ ui/
│  ├─ window/   project_window.py statusbar.py titlebar_mac.py
│  ├─ editor/   tabs.py editor_view.py breadcrumbs.py backends/{monaco.py,native.py}
│  ├─ sidebar/  files.py search.py git.py activity.py
│  ├─ terminal/ tabs.py view.py split.py popup.py
│  ├─ overlays/ palette.py quick_open.py toasts.py
│  ├─ settings/ settings_dialog.py keybindings_editor.py
│  └─ widgets/  icons.py buttons.py splitter.py
├─ theme/       tokens.py themes/{rama_dark,rama_light}.json qss.py monaco.py xterm.py
└─ web/         terminal/ (xterm + addons) · editor/ (monaco, vs/) · preview/
tests/          unit · qt (pytest-qt) · e2e (smoke)
7.4 Web-view security & performance
One shared QWebEngineProfile; disable remote URL access, restrict LocalContentCanAccessRemoteUrls, add a strict CSP to bundled pages; never load network scripts.
Throttle bridge traffic: terminal output batches (e.g. ≤ 60 Hz), editor content sync via debounced change events or on-demand getText().
Lazy-load Monaco only when the first file opens; pre-warm one terminal view at start.

8. Milestones & build order
Sizes: S ≈ 1–3 days · M ≈ 3–7 days · L ≈ 1–2 weeks (solo, part-time scale roughly ×2).
#
Milestone
Size
Outcome / exit criteria
M0
Stabilize v0.1 (tech debt §1), tests scaffold, CI (ruff + pytest-qt), rename package pyterm → rot + rot CLI entry point, add LICENSE / headers / header-check (§14), logging
M
App unchanged visually; tests green; terminal robust
M1
Foundations: CommandRegistry, SettingsService (+JSON), ThemeService with semantic tokens, icon helper (Lucide), native menus generated from commands
M
Light/Dark switch works; every action is a command
M2
Editor spike → Monaco backend behind EditorBackend; theme sync; Document model; native fallback
L
Spike criteria (§3.1) met; open/edit/save with find/replace, multi-cursor, minimap
M3
Tabs + split editor + status bar + breadcrumbs; preview tabs; dirty/hot-exit backups; external-change banner
L
Multi-file workflow comfortable; no data loss in crash test
M4
Command palette + Quick Open + Go to line; rg integration; Find in Files sidebar
M
⌘P < 100 ms on 50k-file repo; search results stream
M5
Terminal v2: tabs, splits, search, links, shell integration (OSC 133), cwd inheritance, session serialize
L
Daily terminal use without missing features; links open at file:line
M6
Git: status service, tree decorations, gutter diff, Source Control view, diff editor, branch switcher
L
Stage → commit → push loop works without leaving app
M7
Design pass: tab/tree/status components polished, vibrancy, traffic-light geometry, motion, bundled fonts, Light theme, accessibility audit
M
Screenshot-diff review against mockups; VoiceOver pass
M8
Settings UI + keybinding editor + session restore + Open Recent/Dock menu/CLI shim
M
Quit/relaunch restores workspace exactly
M9
Packaging (DMG only): one-directory .app (PyInstaller --onedir --windowed or pyside6-deploy in standalone mode, never one-file), LSMinimumSystemVersion 27.0, code-sign + notarize, DMG, local crash log + Reveal Logs, licence checklist (§14.6)
M
Installable on a clean Mac, launches < 2 s cold
Suggested release rhythm: ship 0.2.0-alpha after M3, beta after M6, 0.2.0 after M9. Each alpha is daily-drivable for the author ("dogfood from M3 onward").

9. Quality bar
9.1 Performance budget
Metric
Target
Cold start to interactive window (with terminal prompt)
< 1.5 s (dev), < 2 s (packaged)
New terminal tab
< 150 ms (pre-warmed view)
Keystroke → paint (editor and terminal)
< 16 ms p95
Open 1 MB file / 5 MB file
< 150 ms / < 1 s
Quick Open open-to-first-result
< 100 ms (cached index)
Idle CPU
< 1 %; memory baseline per window < 350 MB (WebEngine is the floor)
9.2 Testing
Unit: file ops (atomic save, encoding/EOL), fuzzy scorer, settings schema, git porcelain parser, command registry.
pytest-qt: window open/close, tab lifecycle (dirty prompts), terminal spawn/resize/pop-out/re-dock, session restore round-trip.
Smoke/e2e (scripted launch with a fixture repo): open, edit, save, commit, split terminal, quit/relaunch.
Manual checklist per release: IME input, Retina/non-Retina, full-screen, multiple displays, Light/Dark switch, VoiceOver.
9.3 Definition of Done for v0.2
Can develop Rama inside Rama for a full day: edit, search, run tests in a split terminal, commit.
No data loss in forced-quit tests (dirty buffers recovered).
All actions reachable from the command palette; all shortcuts rebindable.
Passes the performance budget on an M-series MacBook Air (the primary target).
Signed, notarized .app, delivered as a DMG, installs and launches on a clean macOS account and passes the licence checklist (§14.6).

10. Risks & mitigations
Risk
Impact
Mitigation
Monaco ↔ Qt theming/seams, bridge latency
Visual mismatch, sluggish typing
Spike first with explicit criteria; generate Monaco theme from tokens; fall back to CodeMirror 6 / native editor via EditorBackend
QtWebEngine weight (RAM, startup, bundle size)
Heavy feel
Single profile, lazy-load Monaco, pre-warm terminal only, measure budgets in CI
Scope creep toward "full VS Code"
Never ships
Hard "deferred" list (§6.2); every milestone has exit criteria
macOS-specific APIs via pyobjc (vibrancy, traffic lights)
Fragile across OS updates
Isolate in titlebar_mac.py; feature-detect; graceful fallback to flat colors
Packaging/signing for PySide6 + WebEngine
Late-stage surprises
Do a throwaway packaging spike in M1, not M9
Single-process crash takes down all windows
Lost work
Hot-exit backups + session restore; subprocess isolation for everything risky
Shell integration quirks (zsh/bash/fish variations)
Broken prompts
Opt-out setting, inject via ZDOTDIR/PROMPT_COMMANDwrappers, never edit user dotfiles
Font licensing (SF Mono)
Legal
Bundle only OFL fonts (JetBrains Mono); SF Mono only if user-installed
LGPL relinking vs. macOS signing (hardened runtime + library validation reject a user-replaced PySide6 dylib)
Compliance
Ship the library-validation entitlement, document re-signing in RELINKING.md, test the replace-and-relaunch flow before each release (§14.3)
macOS 27 minimum shrinks the audience; Qt may lag the newest macOS
Reach / stability
Accepted by decision; pin the newest Qt/PySide6 that lists the OS, track Qt point releases
Python performance on big trees
Jank
rg --files + incremental watcher; lazy-load tree nodes; do heavy work in subprocess/threads
11. Recommended default keybindings (macOS)
Action
Keys
Action
Keys
Command Palette
⌘⇧P
Quick Open
⌘P
Find in file / Replace
⌘F / ⌥⌘F
Find in files
⌘⇧F
Go to line
⌃G
Toggle sidebar
⌘B
Toggle terminal
⌃`
New terminal
⌃⇧`
Split editor
⌘\
Split terminal
⌘D (when terminal focused)
Next / prev tab
⌃Tab / ⌃⇧Tab
Close tab / Reopen
⌘W / ⌘⇧T
Toggle comment
⌘/
Move line up/down
⌥↑ / ⌥↓
Multi-cursor (next match)
⌘D
Settings
⌘,
New window
⌘⇧N
Open folder
⌘O
Source Control view
⌃⇧G
Run selection in terminal
⌘⏎
Terminal-focused rule: ⌃ combinations go to the shell unless explicitly bound with a when: terminalFocus override, so readline/vim/tmux keep working.

12. First two weeks, concretely
Day 1–2: M0 cleanup (qwebchannel inline, resize debounce, tests, CI, rename to rot).
Day 3–4: M1: CommandRegistry + SettingsService; menus generated from commands.
Day 5: Packaging spike (build a signed, notarized hello-world .app with WebEngine to de-risk M9).
Day 6–10: M2 Monaco spike → decision write-up (docs/decisions/0001-editor-engine.md), then Document model and tabs skeleton.

13. Decisions (resolved)
#
Question
Decision
1
Name / bundle id
Product Rama Open Terminal, short name ROT. Python package pyterm → rot (renamed in M0). CLI command rot (rot ., rot ~/project). App bundle Rama Open Terminal.app. Bundle id com.ramapvtltd.rot (placeholder; confirm the reverse-DNS domain before signing). Assumption: ".rot" meant the rot command; a .rot workspace-file extension is not in 0.2.
2
Minimum macOS
macOS 27 (LSMinimumSystemVersion 27.0). Consequences: only the newest OS can run it, and Qt/PySide6 must officially support it; verify on Qt's supported-platforms page for the pinned release at M0. We may use any macOS 27 API without availability checks.
3
Fonts
JetBrains Mono bundled (OFL) as default code font. Settings lets the user pick any installed fontseparately for the whole app UI and for code/terminal (§5.3).
4
Telemetry / crash reporting
None. No analytics, no network calls except ones the user triggers. Crash logs stay local (Help ▸ Reveal Logs).
5
Distribution
DMG only: signed + notarized. No Mac App Store (its sandbox and DRM rules conflict with the terminal's file/process access and with LGPL relinking). No Homebrew cask. Auto-update deferred; if added later it is opt-in.
6
Licence
Proprietary, All Rights Reserved, © 2026 Rama Pvt Ltd, with PySide6/Qt used under LGPLv3 as unmodified, dynamically linked libraries. Governing document: SDD-LEG-001; see §14.
14. Licensing & compliance (SDD-LEG-001)
14.1 How the plan implements the SDD
SDD requirement
ROT implementation
When
Proprietary header in every .py
scripts/check_headers.py as pre-commit hook and CI step over src/rot, tests, scripts; fails the build if a header is missing
M0
LICENSE + THIRD-PARTY-NOTICES.txt in repo root
Added in M0; notices file generated from the inventory in §14.4
M0
Same files in the distribution
Copied into Contents/Resources/ of the .app and the DMG root by the build script
M9
--onedir, never one-file
macOS .app bundle with PySide6/Qt libraries visible in Contents/Frameworks
M9
Qt module allowlist
A test scans imports and fails on any module outside the allowlist (§14.3 item 1)
M1
Python dependency governance
pip-licenses in CI with a fail-on list (GPL, AGPL); weak-copyleft allowed
M0
Help ▸ About with notices viewer
About dialog with a "Third-party notices" tab
M8
Relinking capability
RELINKING.md + a release test that swaps in a same-version PySide6 build
M9
14.2 Source header

python
# Copyright (c) 2026 Rama Pvt Ltd. All Rights Reserved.
# Unauthorized copying, modification, distribution, or use of this file,
# via any medium, is strictly prohibited. Proprietary and confidential.
14.3 Corrections and additions to SDD-LEG-001 (fix before sign-off)
Qt module allowlist. The SDD lists QtCharts as LGPL-safe. Qt Charts has historically been offered under GPLv3/commercial only, not LGPL, so remove it unless Qt's current docs for the pinned version say otherwise. The SDD also omits modules ROT actually needs: QtWebEngineCore/Widgets, QtWebChannel, QtSvg. Add them after confirming each module's licence on the Qt docs page for the exact release. ROT uses no Qt Charts.
Source URL. https://qt.io is a marketing site, not a source location. Point to the Qt for Python source archive for the exact bundled version (download.qt.io / code.qt.io) and add a written offer for the source. Pin the PySide6 version in pyproject.toml and record it in the notices.
LGPL relinking vs. macOS code signing. A notarized app uses the hardened runtime with library validation, which rejects a PySide6 dylib the user substituted (and replacing it breaks the bundle signature). Mitigate: add the com.apple.security.cs.disable-library-validation entitlement, and document in RELINKING.md how to replace the libraries and re-sign (codesign --force --deep --sign -). Have counsel confirm this satisfies the LGPLv3 "user can modify and relink" requirement.
Non-Qt components need notices too (§14.4). The SDD covers only PySide6; the bundle also ships Chromium (via QtWebEngine), xterm.js, Monaco, fonts, icons and Python packages, each with its own attribution terms.
Where the files go. "Root of the distribution folder alongside the executable" does not map cleanly to a .app; use Contents/Resources/ plus the DMG root (§14.1).
Bundler mode. If pyside6-deploy is used, explicitly select standalone/directory mode; verify the output has no one-file packing.
Mac App Store is excluded by decision 5; keep it excluded (sandbox and DRM requirements conflict with LGPL relinking).
EULA wording. The reverse-engineering carve-out must be limited to what LGPLv3 requires (modify the libraries, debug those modifications) and must not prohibit modifying the LGPL libraries for the user's own use.
This plan is an engineering view, not legal advice; Rama Pvt Ltd's counsel should review LICENSE, the EULA text and the notices before the first external release.
14.4 Third-party notice inventory (to be generated into THIRD-PARTY-NOTICES.txt)
Component
Licence
Obligation
PySide6 / Qt (Core, Gui, Widgets, WebEngine, WebChannel, Svg)
LGPLv3 (+ GPLv3 text)
Full texts, version, source offer, relinking instructions
Chromium / QtWebEngine third-party code
Mixed (BSD, MIT, others)
Include Qt's WebEngine third-party licence list
xterm.js + addons
MIT
Copyright + licence text
Monaco Editor
MIT
Copyright + licence text
JetBrains Mono
SIL OFL 1.1
Include OFL text; do not sell the font alone; keep reserved names if modified
Lucide icons
ISC
Copyright + licence text
Pygments, send2trash
BSD
Copyright + licence text
ptyprocess
ISC
Copyright + licence text
ripgrep (if bundled)
MIT / Unlicense
Copyright + licence text
Python runtime
PSF
Licence text
14.5 Dependency policy in CI
Python packages: allow MIT, BSD, Apache-2.0, ISC, PSF, LGPL, MPL-2.0; block GPL and AGPL.
Qt imports: allowlist test (§14.1).
Every new dependency PR must update the §14.4 inventory.
14.6 Release checklist (macOS DMG)
[ ] 100 % of authored .py files carry the header (check_headers.py green)
[ ] LICENSE and THIRD-PARTY-NOTICES.txt present in repo root, Contents/Resources/, and the DMG root
[ ] pip-licenses reports no GPL/AGPL; Qt import allowlist test green
[ ] .app is directory-mode; PySide6 .dylib/.so files are visible and unmodified
[ ] Relink test passed: replaced PySide6 libraries with a same-version build, re-signed, app launches
[ ] About dialog shows copyright and the notices tab
[ ] DMG signed, notarized, stapled; LSMinimumSystemVersion = 27.0
