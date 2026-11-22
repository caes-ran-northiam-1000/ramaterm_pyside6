# Rama Open Terminal — Next-Stage Design, Refinement, and Expansion Plan

**Document:** `ramaterm_next_stage.md`  
**Baseline:** Rama Open Terminal v1.0.0 (packaged), 191 passing offscreen tests, verified arm64 app
bundle and DMG  
**Scope:** v1.0.x hardening, v1.1.0 "Continuity", v1.2.0 "Depth", and an optional v1.3.0 "Range"  
**Date:** 18 November 2026  
**Status:** Proposed execution plan. Nothing in this document is implemented until it appears in the
source tree and its acceptance checks pass.

**Revision note (18 November 2026):** The packaged product now reports version **1.0.0** with bundle
identifier `com.ramaopenterminal.app` and a custom app icon. This revision renumbers the planned
trains from `0.2.1/0.3/0.4/0.5` to `1.0.1/1.1.0/1.2.0/1.3.0`, refreshes the verified baseline, and
records the search, cloud-label, Git, and packaging work shipped since the previous baseline.
A second pass reconciles `N2` with the shipped drawer file search (one matcher and index, two
surfaces), adds the release-version decision to `N0.3`, and records the `Ctrl+D` terminal/split
conflict. Milestone IDs (`N0`–`N10`, `X1`–`X5`) are unchanged and remain the authoritative unit of
work.

**Companion documents**

- `docs/ramaterm_designplan.md` — the governing v0.2 feature plan and its open gaps.
- `docs/MILESTONE_STATUS.md` — verified progress and known limitations.
- `docs/decisions/` — accepted architectural decisions, newest last (0013 is current).
- `README.md` — current user-facing capabilities and run instructions.
- `docs/PACKAGING.md`, `docs/RELEASE_CHECKLIST.md`, `docs/LGPL-COMPLIANCE.md` — release work.

---

## 0. How this plan is organized

The v0.2 plan defined the product, then built it milestone by milestone. This plan does not restart
that process. It answers three questions in order:

1. **What must be finished before another release is trustworthy?** → Release gate `N0`.
2. **Which v0.2 promises are still missing from daily workflows?** → v1.1 "Continuity" (`N1`–`N5`).
3. **Which deeper capabilities make the product meaningfully better without turning it into an
   IDE?** → v1.2 "Depth" (`N6`–`N10`), then an evidence-gated expansion portfolio.

The ordering is deliberate:

- No new editor surface is added until workspace persistence can represent it.
- No new persistence is added without a schema migration, a backup, and a downgrade statement.
- No search or terminal feature is added while its state model is still flat.
- No accessibility audit is deferred to the end; the automated baseline starts in `N0`.
- No expansion feature starts while a release blocker is open.

Every item below ends in one of three states: **implemented and tested**, **explicitly deferred
with a reason**, or **removed from scope**. A permanent "Remaining" list is not an acceptable
outcome.

---

## 1. Executive decision

Rama Open Terminal is already a coherent terminal-first workspace. The next stage should make it a
**dependable all-day workspace** before making it wider.

### 1.1 Release trains

| Train | Theme | Primary outcome | Relative size | Gate |
| --- | --- | --- | --- | --- |
| **v1.0.1** | Trust | Release artifacts and destructive paths verified; performance and accessibility baselines recorded | S | `N0` |
| **v1.1.0** | Continuity | Two editor groups, complete navigation, search result traversal, terminal profiles, bash integration, split-layout restore, macOS integration, accessibility gate | L | `N1`–`N5` |
| **v1.2.0** | Depth | Editor-engine decision, native editing depth, Markdown preview, image controls, editor-native diff, conflict resolution, optional blame | XL | `N6`–`N10` |
| **v1.3.0** | Range | Optional, evidence-gated expansion: drawer batch operations, Git history, CLI deep links, search history, profile import/export | M–L | `X1`–`X5` |

Sizes are relative, not calendar promises. A single engineer should assume roughly 2–3 weeks for
`N0`, 10–12 weeks for v1.1, 10–12 weeks for v1.2, and 4–8 weeks for a selected v1.3 subset.

v1.0.0 itself was a packaging and workflow release, not a feature-train completion: it added a
file-name search surface, floating find/search cards, Cloud/Local folder labels, a Git
commit-and-sync action, and the icon/version/bundle identity. It did **not** advance `N0`–`N10`
exit criteria, so the gate structure below is unchanged.

### 1.2 What this stage optimizes

1. **Trust:** no lost buffers, no orphaned shells, no unverified release claims.
2. **Continuity:** the workspace a user builds survives tab splits, terminal splits, relaunches,
   display changes, and upgrades.
3. **Daily editing:** navigation completes before advanced editing is added.
4. **Depth where it compounds:** comment toggle, folding, multi-cursor, Markdown preview, and a
   readable diff are more valuable than a long list of shallow integrations.
5. **Accessibility as a product property:** names, focus, contrast, keyboard paths, and motion
   preferences are acceptance criteria, not a final audit.

### 1.3 What this stage explicitly does not become

No LSP/DAP client, extension API, multi-root workspace, remote development, notebooks, test
explorer, live collaboration, AI assistant, task runner, auto-update framework, user-authored theme
marketplace, or runtime network dependency. Interactive rebase stays out unless a future request
changes the product definition.

---

## 2. Verified baseline and evidence

### 2.1 What is verified today

| Check | Result (2026-11-18, v1.0.0) |
| --- | --- |
| Offscreen test suite | **191 passed** |
| Ruff `E,F,I` | passes |
| Wheel and sdist | build successfully |
| Frozen app smoke launch | starts offline in Qt offscreen mode |
| Bundle | `Rama Open Terminal.app`, 518 MB, arm64, version 1.0.0, bundle id `com.ramaopenterminal.app`, custom icon |
| DMG | `Rama Open Terminal 1.0.0.dmg`, 238 MB; `hdiutil verify` passed; read-only mount confirmed the app, version, bundle id, and `/Applications` link; SHA-256 in `dist/SHA256SUMS` |
| Bundle verification | assets, licenses, Qt/WebEngine linkage, helper path, bundle id, icon, ad-hoc signature, frozen `--help` |
| Developer ID signing / notarization / stapling | **not run** — credentials unavailable |
| Clean-machine install | **not run** |
| Modified-Qt relink | **not run** — same-version replacement only |

### 2.2 Code facts that constrain this plan

These are not opinions; they were read from the current source.

| Area | Current reality |
| --- | --- |
| Editor UI | `Viewer` is a ~1,730-line monolith owning one tab bar, one `QStackedWidget`, a floating find/replace card, status, documents, watcher, diagnostics, and recovery. There is no editor-group abstraction. |
| Editor tabs in shell | `MainWindow` inserts `viewer.tabs` directly into the supplied shell header. Any group design must keep the header strip authoritative. |
| Session state | `SCHEMA_VERSION = 1`; `WindowState` stores one flat `tabs` tuple, one flat `terminals` tuple, and `active_terminal` as an index. It cannot describe editor groups or terminal split trees. |
| Session validation | A single invalid window raises and the whole session file is moved aside. Valid windows are not salvaged. |
| Terminal | `TerminalWorkspace` already builds nested `QSplitter` trees, but only `session_states()` in tab order is serialized. Split structure and splitter sizes are lost on relaunch. |
| Shell integration | `PtySession` prepares a temporary `ZDOTDIR` only when the shell is zsh. Bash receives no hooks, no folder prompt, and no cwd file. |
| Session options | Global shell/environment/integration options are stored in a plain dict and applied to every new session. There is no profile model and no per-session configuration. |
| Project search | `SearchPage` now floats as a `SearchPopover` card over the workspace (it is no longer a `QStackedWidget` page). It still streams matches into a grouped `QTreeWidget` with no flat result index and no next/previous traversal; activating a result returns focus to the editor and leaves the card open with its results until dismissed. |
| Search filenames | Two filename surfaces exist: Quick Open (fuzzy, index-backed) and the drawer file search added in v1.0.0 (literal/regex/case/whole-word over relative paths, chunked `QListWidget`, 400-row cap). Project content search (`rg --json`) still matches contents only. |
| Drawer file search | `Sidebar.begin_file_search()` runs a synchronous `os.walk` of the project on the UI thread and swaps the drawer tree for an animated results list. It does not use `FileIndex` and has no project watcher, so a large repository can stall the first keystroke and go stale while open. |
| Cloud labels | Folder rows show a `Cloud`/`Local` chip from `rot/core/cloud.py`, driven by `~/Library/Mobile Documents` and `~/Library/CloudStorage`. The label is path-based only: no sync state, progress, or conflict awareness. |
| Quick Open index | `FileIndex.mark_stale()` is wired only to sidebar trash and rename. No directory watcher invalidates it. |
| File watching | `FileWatcher` watches individual open files and debounces 350 ms. It does not watch project directories. |
| Settings | Schema 2. Terminal settings are global; there is no profile list, no per-session override model, and `editor_autosave` supports only `off` and `after_delay`. |
| Accessibility | 32 `setAccessibleName`/`setAccessibleDescription` call sites across `src/rot/ui`. Menus, settings, drawer tools, and search cards are covered; many editor, tree, terminal, and dialog controls are not. |
| Theme contrast | Measured `muted` text on `window`/`card` is **3.13–4.43:1** across all twelve themes, below the 4.5:1 normal-text target. |
| Focus contrast | The `focus` token is **1.49–1.94:1** against `window` in every theme, below the 3:1 UI-component target. |
| Markdown / image | No Markdown renderer. `ImageView` fits the image to the label; there is no zoom mode, panning, or explicit fit/actual toggle. |
| Git actions | `GitAdapter` supports status, stage, discard, commit, **commit and sync** (`add -A?` → `commit` → `pull --ff-only` → `push`, stopping at the first failure with no rollback), branch create/switch, pull, push, and init. The drawer Git bar exposes these as a menu. |
| Git depth | `DiffDialog` is a read-only plain-text dialog. Conflict resolution, inline blame, and Ruff fixes do not exist. |
| Packaging identity | `pyproject.toml`, `VERSION`, and `rot.__version__` report 1.0.0. `packaging/ramaterm.spec` carries bundle id `com.ramaopenterminal.app` and a generated `packaging/icon.icns`; `scripts/make_icon.sh` rebuilds it from the 1024 px source. |

### 2.3 Watcher experiment

A direct offscreen experiment was run before writing this plan:

- A `QFileSystemWatcher` was placed on a temporary project root.
- A file was created at `root/a/b/nested.txt` and another at `root/top.txt`.
- The watcher emitted two `directoryChanged` signals for the root.

This supports a **root-only project watcher on macOS** as the first implementation, with a
bounded parent-directory fallback for platforms or filesystems where recursive root events are
incomplete. The plan still requires tests for create, delete, rename, and ignored directories
before relying on it.

### 2.4 Delivered in the v1.0.0 release

These are implemented, tested, and verified; they are recorded here so later milestones do not
re-plan them.

| Surface | What shipped | Evidence |
| --- | --- | --- |
| Drawer file search | Explorer search button opens a floating card; the drawer tree fades out and a chunked result list fades in; closing restores the exact expansion state | `tests/test_file_search.py`, `tests/test_sidebar_tools.py` |
| Floating search cards | `search_popup.SearchPopover` (fade + slide, Esc/close) hosts drawer file search and project search/replace; the editor find/replace bar is a separate child card (`findBar`) with the same visual language | Offscreen snapshots in graphite and paper; `tests/test_search_ui.py` |
| Cloud/Local labels | Delegate-drawn chips per folder with a per-path cache | `tests/test_cloud.py` |
| Git workflow | Commit, commit and sync, new/switch branch, pull (ff-only), push, initialize from the drawer bar and Git page | `tests/test_git_cli.py`, `tests/test_git_page.py` |
| Release identity | v1.0.0, bundle id `com.ramaopenterminal.app`, custom icon, DMG + SHA-256 | `tests/test_packaging.py`, `build_macos_app.sh` / `build_dmg.sh`, `verify_bundle.sh` |

**Not advanced by v1.0.0:** search result sessions/traversal, filename matching inside project
search, index freshness, editor groups, terminal profiles, accessibility gates, signing, and
clean-machine verification. The drawer file search keeps its own surface by design, but `N2` must
replace its private matcher and scan with the shared `matching_paths`/`FileIndex` so the two
filename surfaces cannot drift.

---

## 3. Priorities, invariants, and scope corrections

### 3.1 Priority order

1. **P0 — Data safety and process ownership.** Dirty buffers, settings, sessions, recovery, Git
   mutation, and PTY shutdown.
2. **P1 — Continuity.** Editor group layout, terminal split layout, sessions, and display changes.
3. **P2 — Navigation.** Search result traversal, filename matching, tab traversal, index freshness.
4. **P3 — Editor depth.** Comment toggle, folding, multi-cursor, Markdown, image controls.
5. **P4 — Git depth.** Diff rendering, conflict resolution, blame, Ruff fixes.
6. **P5 — Expansion.** Drawer batch operations, history, deep links, import/export.

A lower priority never weakens a higher one. In particular:

- Editor groups may not create a second document owner.
- Terminal profiles may not create a second PTY owner.
- Search navigation may not close or mutate the result set unexpectedly.
- Conflict resolution may not silently choose a side.
- Accessibility fixes may not increase motion or reduce information for other users.

### 3.2 Invariants carried forward

- One `DocumentService` owner per path per window.
- One PTY owner per session; views remain disposable.
- One settings writer (`rot.app.update_settings`).
- Git is always invoked with argument arrays; no shell string construction.
- The app never prompts for Git credentials; credential helpers remain Git's responsibility.
- Destructive actions list what will change and default to Cancel.
- Local links and resources resolve inside the project root; symlink escapes are rejected.
- No runtime network calls, telemetry, remote assets, or remote Markdown images.
- State migrations are write-through, backed up once, and validated before writing.
- No feature is exposed without a working action and a failure path.

### 3.3 Scope corrections recorded now

1. **Dock position remains a window-level setting.** The v0.2 gap text grouped "default dock
   position" with per-session profiles. A dock is a window surface, not a session property; two
   profiles cannot simultaneously own it. Profiles therefore control session-scoped values only.
   `terminal_dock_position` remains the workspace setting.
2. **Markdown preview is a per-tab pane, not a special editor group.** It is shown side-by-side
   inside the Markdown tab's page. This preserves the single document owner and the header tab
   model. A separate preview tab would require a second tab/document type for little benefit.
3. **The editor-engine decision may conclude "native".** The spike is a gate, not a commitment to
   Monaco or CodeMirror. The native backend remains authoritative unless a critical gate fails.
4. **Inline blame is a gutter annotation, not text injected into the buffer.** It must never
   affect document content, selection offsets, or save output.
5. **Minimap and sticky scroll are not promised.** They are only added if the chosen engine
   supplies them at no measurable cost.
6. **Interactive rebase remains a non-goal.** Conflict resolution is in scope; rebase authoring is
   not.
7. **File-name filtering and project content search remain two surfaces.** The drawer popup filters
   the tree; the floating card searches contents. This was the explicit product choice in v1.0.0.
   v1.1 shares the matcher (`rg.matching_paths`) and the `FileIndex`, not a single query state; the
   milestone is done when the two can never return different filename results, not when one UI
   absorbs the other.

---

## 4. Gap closure matrix

| ID | Capability / gap | Current evidence | Release | Milestone |
| --- | --- | --- | --- | --- |
| T1 | Signed, notarized, stapled DMG verified on a clean Mac | Scripts exist; credentials and clean hardware absent | v1.0.1 | N0 |
| T2 | Destructive-operation and partial-startup audit | M0 still partial | v1.0.1 | N0 |
| T3 | Performance baselines and repeatable harness | No benchmark scripts or recorded baselines | v1.0.1 / v1.2 | N0, N10 |
| T4 | Accessibility and contrast baseline | 32 labels; measured contrast failures | v1.0.1 | N0 |
| C1 | Two editor groups with independent tabs | Single `Viewer` strip and stack | v1.1 | N1 |
| C2 | Session schema that stores editor groups | Schema 1 flat tabs | v1.1 | N1 |
| C3 | Next/previous editor tab navigation | No command | v1.1 | N2 |
| C4 | Next/previous project-search result | No flat result index or traversal; the card stays open after activation and has no status counter | v1.1 | N2 |
| C5 | Match file names in project search | Content-only `rg --json`; **partially advanced** — the drawer filter matches names with case/word/regex, but owns a private matcher and synchronous scan | v1.1 | N2 |
| C6 | Incremental Quick Open index invalidation | Only sidebar trash/rename; the drawer search list is a second, unindexed snapshot | v1.1 | N2 |
| C7 | Terminal profiles and per-session display settings | Global options only | v1.1 | N3 |
| C8 | Bash shell integration (markers, cwd, status) | zsh only | v1.1 | N3 |
| C9 | Serialize terminal split tree and sizes | Flat session tuple | v1.1 | N3 |
| C10 | Dock menu and Finder open events | No Dock menu; no `QFileOpenEvent` route | v1.1 | N4 |
| C11 | Keyboard-only, VoiceOver, focus, contrast, motion | Partial labels; no audits | v1.1 | N4 |
| C12 | Full-screen, Spaces, display-change behavior | Unverified | v1.1 | N4 |
| C13 | Terminal key pass-through policy | Global actions can steal shell keys | v1.1 | N4 |
| D1 | Editor-engine decision with measurements | Native only; no spike | v1.2 | N6 |
| D2 | Comment toggle and bracket handling | Not implemented | v1.2 | N7 |
| D3 | Folding | Not implemented | v1.2 | N7 |
| D4 | Multi-cursor and column selection | Not implemented | v1.2 | N7 |
| D5 | Whitespace rendering and indent guides | Not implemented | v1.2 | N7 |
| D6 | Markdown preview | Not implemented | v1.2 | N8 |
| D7 | Image zoom, fit, actual size, panning | Fit-only `ImageView` | v1.2 | N8 |
| D8 | Editor-native diff rendering | Read-only plain-text dialog | v1.2 | N9 |
| D9 | Conflict resolution, inline blame, Ruff fixes | Deferred in v0.2 | v1.2 | N9 |
| X1 | Drawer multi-select, batch trash, move, inline rename, filter | Single-item operations | v1.3 (optional) | X1 |
| X2 | Read-only Git history and commit inspection | No history UI | v1.3 (optional) | X2 |
| X3 | CLI deep links (`file:line[:column]`, multiple paths) | Folder-only CLI | v1.3 (optional) | X3 |
| X4 | Search history and saved queries | Last query lives only in the page | v1.3 (optional) | X4 |
| X5 | Terminal profile import/export | No profile model | v1.3 (optional) | X5 |

**Status note (v1.0.0):** No matrix row is closed. C5 is partially advanced by the drawer file
search, but it deliberately does not count as closure because it is a separate surface with a
synchronous scan and no index. `N2` must put it on the shared `matching_paths` matcher and
`FileIndex` (keeping the drawer popup as its own surface); until then, treat the duplicate
implementation as technical debt, not a feature.

---

## 5. v1.0.1 — Trust gate (`N0`)

**Goal:** Make the current product's claims true before adding anything that makes the state model
more complex.

**Duration:** approximately 2–3 weeks. Some release checks are externally blocked and can run in
parallel with `N1`, but v1.1 must not ship while `N0` release blockers are open.

### N0.1 — One verification entry point

Add `scripts/verify_all.sh` (POSIX `sh`, executable) that runs, in order:

```sh
#!/bin/sh
set -eu
uv sync --all-groups
PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
.venv/bin/python -m ruff check --select E,F,I src tests
.venv/bin/python -m ruff format --check src tests
uv build --out-dir /tmp/rot-verify-build
```

Notes:

- Whole-repository formatting may still report historical drift. Until it is cleaned, the script
  should check **changed files** or a documented allowlist, not claim whole-repo formatting is
  clean.
- The script must not touch `~/Library/Application Support/ROT` or `~/Library/Logs`.
- Add a `--quick` mode that skips the wheel build for inner-loop use.
- Document the exact output in `docs/MILESTONE_STATUS.md` after each run.

### N0.2 — Destructive-operation audit

Create a table in `docs/decisions/0014-data-safety-audit.md` covering every mutation path. For each
row record: trigger, confirmation text, default button, backup/undo, failure behavior, and test.

Required rows:

| Path | Required audit outcome |
| --- | --- |
| Editor save | Atomic write, encoding/EOL preserved, failed write leaves original and buffer intact, external change detected first |
| Reload from disk | Dirty buffer prompts; Cancel leaves buffer; failed read leaves buffer intact |
| Close tab / close others / close right / close group | One prompt per dirty document; Cancel aborts the whole batch |
| Close window / quit | Dirty editor prompt first, then running-terminal prompt; Cancel aborts both |
| Replace All / project replace | Preview and confirmation; single undo block per buffer; skip binary/out-of-root; per-file failure report |
| Format on save | Failure leaves file and buffer unchanged; formatter output validated |
| Trash file/folder | Dirty open documents resolved first; Save failure aborts trash; `send2trash` failure leaves tree unchanged |
| Rename | Collision and symlink checks before mutation; open tabs update only after success |
| Git discard | Lists files, Cancel default, preserves staged changes, never deletes untracked files |
| Git commit and sync (v1.0.0) | Stops at the first failing step with no rollback; the dialog must name the completed and failed steps, never reset or rewrite history, and leave the repo in a described state |
| Git conflict resolution (future) | Never auto-selects a side; explicit write confirmation; dirty buffer guard; no automatic stage |
| Terminal close / pop-out close / window shutdown | Confirm only running sessions; Cancel leaves process alive; no orphan PTY on spawn failure |
| Settings / session / recovery invalid file | Move aside with unique backup name, warn, never overwrite the only copy |
| Autosave / recovery snapshot | Failure logged; no partial state treated as complete |
| Markdown preview links and images (future) | Root containment, no remote fetch, web links require confirmation |
| Profile environment (future) | Values never logged; not duplicated into session files |

Failure injection to add:

- Unwritable settings, session, and recovery directories.
- Invalid shell executable and PTY spawn failure.
- Failed intermediate window construction (no orphan PTY or WebEngine page).
- Failed document save during trash/close/format.
- App termination while the session debounce or recovery debounce is pending.
- Invalid window geometry and off-screen restore.

Tests go in `tests/test_data_safety.py` (new) and extend `tests/test_recovery.py`,
`tests/test_session.py`, `tests/test_settings_and_commands.py`, and `tests/test_terminal_sessions.py`.

**Exit criteria:** every row has a test or a documented manual check; no known silent-loss path;
partial startup leaves no orphan process; the audit record is linked from the milestone status.

### N0.3 — Release execution

Run, on the release machine and a clean supported Mac:

1. Rebuild the 1.0.0 artifacts with `scripts/build_macos_app.sh` and `scripts/build_dmg.sh`;
   confirm the icon, bundle id `com.ramaopenterminal.app`, and version survive.
2. `scripts/sign_and_notarize.sh` with a Developer ID certificate and a `notarytool` profile.
3. Verify `codesign --verify --deep --strict`, `stapler validate`, and `spctl --assess`.
4. Install from `Rama Open Terminal 1.0.0.dmg` on a clean Mac with no Python, Homebrew, or
   development tools.
5. Launch online and offline; open a folder; open an editor; run a terminal command; commit in a
   scratch repository; exercise file search and commit-and-sync.
6. Repeat the LGPL relinking test with a modified Qt build and re-sign.
7. Record packaged startup, file-open, Quick Open, terminal, CPU, and memory measurements.
8. Obtain legal review; confirm the CPython distribution used for the release build.

**Version decision before step 1:** decide whether v1.0.1 re-ships the 1.0.0 payload or is a patch
version. If it is a patch version, bump `pyproject.toml`, `VERSION`, and `rot.__version__` together
and update the hard-coded `"1.0.0"` and DMG name assertions in `tests/test_packaging.py` in the
same change, so the identity test never passes against a stale artifact.

The local ad-hoc build is already verified (`build_macos_app.sh` and `build_dmg.sh`, checksum in
`dist/SHA256SUMS`). Steps 1–8 above are the external verification that remains. If credentials or
hardware are still unavailable, mark v1.0.1 as **blocked on external verification** and do not
claim the release is signed or clean-machine verified.

### N0.4 — Baseline measurement and accessibility audit

Add `scripts/check_theme_contrast.py` with `--report` and `--strict` modes. It must:

- Parse every theme's tokens.
- Check normal text (`text`, `text2`, and any token used for prose) against `window` and `card` at
  **≥ 4.5:1**.
- Check UI boundaries and focus (`focus`, `border` where it communicates state) at **≥ 3:1**
  against adjacent surfaces.
- Print a table per theme and exit non-zero on a failure.

Initial measurements already show failures:

| Token | Measured range | Target | Consequence |
| --- | --- | --- | --- |
| `muted` on `window`/`card` | 3.13–4.43:1 | 4.5:1 | Must be retuned or restricted to non-text decoration |
| `focus` on `window` | 1.49–1.94:1 | 3:1 | Focus ring is not reliably visible |
| `faint` on `window` | 1.41–2.12:1 | 3:1 if informative | Acceptable only for separators/decoration |

Add a baseline accessible-name report (a script or a skipped diagnostic test) that walks the
widget tree and records actionable controls without an accessible name, using an explicit
allowlist for internal layout widgets. In `N0` this is a **non-blocking report** written to
`docs/accessibility-baseline.md`; the strict `tests/test_accessibility.py` gate is enabled in `N4`.
Do not add a permanently failing test to the suite.

Run `scripts/check_theme_contrast.py` in `--report` mode in `N0` so the baseline is recorded
without blocking the harness. `--strict` becomes part of `scripts/verify_all.sh` in `N4`.

Add `scripts/bench_startup.py`, `scripts/bench_editor.py`, `scripts/bench_quick_open.py`, and
`scripts/bench_terminal.py`; record results in `docs/PERFORMANCE.md`. Benchmarks must state
hardware, macOS version, fixture size, and procedure.

### N0 exit criteria

- `scripts/verify_all.sh` is the single source of truth and passes.
- The data-safety audit has no open P0/P1 gap.
- Contrast and accessible-name baselines exist and are honest about failures.
- Performance baselines exist for development and packaged builds, or are explicitly marked
  blocked.
- v1.0.1 release checks are either complete or listed as external blockers.

---

## 6. v1.1.0 — Continuity (`N1`–`N5`)

**Theme:** Finish the workspace model. A user should be able to arrange editors and terminals, move
between them, relaunch, and get the same workspace back, with every promised control reachable by
keyboard and VoiceOver where applicable.

### Dependency order

```text
N0 ──> N1 (editor groups + session v2)
         ├──> N2 (search/navigation)
         ├──> N3 (terminal profiles/bash/layout)
         └──> N4 (macOS + accessibility)
                    └──> N5 (v1.1 release)
N6 (engine spike) can run in parallel after N0.
```

`N2` and `N3` may proceed in parallel after `N1` because they touch different modules. `N4` runs
last because it audits the new UI from `N1`–`N3`.

---

### N1 — Editor groups and workspace state v2

**Goal:** Two editor groups with independent tab sets and active documents, bound to the existing
header strip, fully restoreable, without duplicating documents.

#### Current evidence

- `Viewer` owns one `_EditorTabBar`, one `QStackedWidget` (`self.stack`), one `find_bar`, one
  `status_strip`, one `_documents` dict, and all tab lifecycle methods.
- `MainWindow` inserts `viewer.tabs` into the shell header at construction.
- `WindowState` has `tabs` and `active_tab`, but no group structure.

#### Required behavior

1. The window has **one or two** editor groups. A split action creates the second group.
2. The header tab strip always shows the **active group's** tabs. It remains the only tab strip in
   the shell header.
3. A small group badge (`1/2` or `2/2`) appears in the header when two groups exist. It has an
   accessible name that includes the active group and total. Clicking it focuses the other group.
   Its context menu offers Split Right, Split Down, Move Tab to Other Group, and Close Group.
4. Splitting moves the active tab into the new group. If the original group becomes empty, it shows
   its empty state and remains available. Closing the last tab in the second group removes the
   group and restores a single pane.
5. A file path may be open in only one group. Opening it from the drawer, Quick Open, or a search
   result focuses the owning group and tab. It is never duplicated as a second document.
6. Moving a tab preserves text, dirty state, cursor, selection, scroll position, find state, and
   diagnostics. Moving a dirty tab must not prompt.
7. The find bar, replace flow, status row, diagnostics, and image/Markdown preview apply to the
   active group's active tab. Closing a group with dirty tabs prompts per document; Cancel aborts
   the group close.
8. Reopen Closed Tab restores into the group where the tab was closed, falling back to the active
   group if that group no longer exists.
9. The two groups can be horizontal or vertical; the splitter is user-resizable and the sizes are
   persisted.
10. Restoring a v1 session produces one group. Restoring a v2 session recreates groups, order,
    active group, active tab, orientation, and sizes. Invalid v2 data is backed up and defaults are
    used.

#### Architecture

Add `src/rot/ui/editor_group.py`:

```python
class EditorGroup(QWidget):
    """One editor pane: page stack, empty state, and an ordered tab model."""

    activated = Signal(object)          # self
    emptied = Signal(object)
    tabCloseRequested = Signal(str)     # key
    tabMoved = Signal(str, int)

    def __init__(self, root: Path, parent=None): ...
    def keys(self) -> tuple[str, ...]: ...
    def current_key(self) -> str: ...
    def set_current_key(self, key: str) -> None: ...
    def add_page(self, item: EditorItem, index: int = -1) -> None: ...
    def remove_page(self, key: str) -> EditorItem | None: ...
    def page_for(self, key: str) -> QWidget | None: ...
    def contains(self, key: str) -> bool: ...
    def move_within(self, key: str, index: int) -> None: ...
    def focus_page(self) -> None: ...
```

`EditorItem` is a small record:

```python
@dataclass
class EditorItem:
    key: str
    page: QWidget
    document: object | None   # _Document; None for non-file pages such as diffs
    label: str
    icon: QIcon | None
    tooltip: str
```

If the `_Document` type creates an import cycle, move the record and `_Document` into a shared
module such as `src/rot/ui/editor_document.py`, or use `TYPE_CHECKING` plus a forward reference.
Do not duplicate the document class.

`Viewer` becomes a coordinator:

- Owns `_documents: dict[str, _Document]` (unchanged identity), `_groups: list[EditorGroup]`,
  `_active_group`, and the shared `tabs`, `find_bar`, `status_strip`, `_watcher`,
  `_diagnostics`, and `_recovery` state.
- `self.tabs` remains the single `_EditorTabBar` and is **bound** to the active group by
  `_bind_tabs()`. Binding blocks signals, clears the bar, re-adds each key in group order, restores
  close buttons, and restores the current index.
- `_EditorTabBar.tabMoved` updates the active group's order and then marks the session dirty.
- `_activate_tab(index)` resolves the key from the shared strip, finds the owning group, sets the
  group's current key, and shows its page.
- All existing public methods used by `MainWindow` keep working: `open_file`, `editor`,
  `tab_states`, `active_path`, `restore_tabs`, `show_find`, `find_next`, `save`, `reload`,
  `close_others`, `close_tabs_to_right`, `reopen_closed_tab`, `any_dirty`, `apply_preferences`,
  `refresh_theme`, `apply_fonts`, and `recovery_drafts`.
- Internal methods are split into group-aware equivalents. Do not create a second document map.

New split methods:

```python
def split_active(self, orientation: Qt.Orientation) -> bool: ...
def focus_group(self, index: int) -> None: ...
def move_active_to_other_group(self) -> bool: ...
def close_active_group(self) -> bool: ...
```

The `Viewer` layout becomes a `QSplitter` containing one or two `EditorGroup` widgets. The
find/status widgets remain above/below the splitter and are not duplicated per group.

#### Commands and shortcuts

| Command | Label | Shortcut | Enablement |
| --- | --- | --- | --- |
| `view.splitRight` | Split Editor Right | `Ctrl+\` | Always when an editor exists |
| `view.splitDown` | Split Editor Down | `Ctrl+Shift+\` | Always when an editor exists |
| `view.focusGroup1` | Focus Editor Group 1 | `Ctrl+1` | Two groups |
| `view.focusGroup2` | Focus Editor Group 2 | `Ctrl+2` | Two groups |
| `view.moveTabToOtherGroup` | Move Tab to Other Group | none | Two groups and active tab |
| `view.closeGroup` | Close Editor Group | none | Two groups |
| `view.nextTab` | Next Editor Tab | `Ctrl+Tab` | Two or more tabs in active group |
| `view.previousTab` | Previous Editor Tab | `Ctrl+Shift+Tab` | Two or more tabs in active group |
| `view.revealActiveInFiles` | Reveal Active File in Files | `Ctrl+Shift+E` | Active path exists |

`Ctrl+1`/`Ctrl+2` and `Ctrl+Tab` become **reserved application shortcuts**. The terminal
pass-through policy in `N4` must not forward them to the shell.

#### Session schema 2

Bump `SCHEMA_VERSION` to 2 in `src/rot/core/session.py`.

```python
@dataclass(frozen=True)
class EditorGroupState:
    tabs: tuple[TabState, ...] = ()
    active_tab: str = ""

@dataclass(frozen=True)
class WindowState:
    # existing fields...
    editor_groups: tuple[EditorGroupState, ...] = ()
    editor_orientation: str = "horizontal"   # "horizontal" | "vertical"
    editor_split_sizes: tuple[int, int] = ()
    active_editor_group: int = 0
```

Rules:

- `SessionStore.load()` accepts schema 1 and 2.
- For schema 1, wrap `tabs` and `active_tab` into one `EditorGroupState`.
- Before the first schema-2 write, copy the original file to
  `sessions.json.v1-backup-<UTC timestamp>` exactly once. Use the same write-through migration
  pattern as settings.
- Validate each window independently. A bad window is skipped with a warning; valid windows are
  preserved. This is stricter and safer than losing the entire file.
- Clamp group count to 2; clamp active group; drop duplicate paths across groups, keeping the first
  occurrence and warning.
- Reject unknown top-level keys only if they make validation ambiguous; otherwise ignore forward
  fields so a newer version can add optional data without corrupting older readers. Document the
  policy.
- `to_json()` writes only schema-2 fields; do not dual-write the old flat fields.
- Downgrade is not supported. The backup is the recovery path.

Tests: `tests/test_session.py` and a new `tests/test_editor_groups.py`.

#### UI details

- Active group focus is visible with a border using a contrast-compliant token, plus the header
  badge text. Do not rely on color alone.
- Empty group state says "No file open" with a "Open a file from the drawer" hint and, when split,
  "Move a tab here from the other group."
- The header strip is rebuilt on group switch without destroying editors, losing undo stacks, or
  re-running syntax highlighting.
- Tab close buttons and context menus continue to operate on the active group. "Close Other Tabs"
  and "Close Tabs to the Right" are scoped to the active group; a separate "Close All Tabs" command
  may be added but must be explicit.

#### Acceptance criteria

- Open A and B, split: one tab moves; both remain editable; dirty state survives.
- Open A in group 1 and attempt to open A from the drawer: group 1 focuses; no duplicate tab.
- Switch groups: header strip updates; the previously active group's cursor and selection survive.
- Close a clean group 2: the splitter collapses to group 1.
- Close a group 2 with a dirty tab: Save/Discard/Cancel works; Cancel leaves both groups.
- Quit and relaunch: group order, active group, active tab, orientation, sizes, cursor, selection,
  and scroll restore.
- Restore a schema-1 file: one group; backup exists; no data loss.
- Restore a schema-2 file with one invalid window: valid windows restore; warning names the skipped
  window.
- Keyboard-only: split, move tab, focus groups, switch tabs, close group.

#### Risks and rollback

- **Risk:** the header strip and active group diverge. **Mitigation:** the strip is rebuilt from
  the group model on every group switch; no group owns a hidden tab bar.
- **Risk:** document identity is duplicated. **Mitigation:** `_documents` remains the only map;
  groups store page references keyed by the same identity; tests assert uniqueness.
- **Risk:** a 1,706-line refactor regresses find/diagnostics/recovery. **Mitigation:** keep
  method-by-method compatibility, add tests before moving internals, and do not change save/find
  logic in the same slice.
- **Rollback:** schema-1 files remain readable by the old app; the migration backup is preserved.
  The group UI can be disabled by code revert without touching document data.

---

### N2 — Search and navigation completion

**Goal:** Make every result and tab reachable without the mouse, keep the search set alive, match
file names, and keep the Quick Open index fresh.

#### Current evidence

- `SearchPage` stores `_groups` (tree items) and `_shown`, not a flat result list. It now lives in a
  `SearchPopover` card over the workspace instead of the shell's `QStackedWidget`.
- `resultActivated` opens a result; `MainWindow._open_search_result` returns focus to the workspace
  but does not hide the card. The results survive until the card is dismissed or a new search
  replaces them.
- `Sidebar.begin_file_search()` is a second, independent filename surface with its own
  `QListWidget` and a synchronous `os.walk`. It has no session, traversal, or index freshness, and
  it is reachable only from the drawer toolbar (no command/shortcut binding).
- `SearchPage` is hosted in a `SearchPopover`; `SearchPopover` and `FileSearchPopup` live in
  `rot/ui/search_popup.py` and already own Esc/close and option-toggle accessible names.
- `FileIndex.mark_stale()` is connected only to sidebar trash/rename.
- `FileWatcher` watches files, not directories.

#### N2.1 — Editor tab traversal

- Add `view.nextTab` / `view.previousTab` (shortcuts above). Use the active group's order and wrap.
- Alternate shortcuts `Ctrl+PageDown` / `Ctrl+PageUp` may be registered if they do not conflict
  with shell behavior; document the primary binding.
- Enablement: two or more tabs in the active group. If the terminal has focus, the keys remain
  reserved application shortcuts (see `N4`).
- Tests: wrap forward/backward, one tab no-op, switching groups changes the order, dirty state
  unchanged, focus remains in the editor.

#### N2.2 — Project-search result session

Introduce a result session in `SearchPage`:

```python
@dataclass(frozen=True)
class SearchResult:
    path: str
    line: int
    column: int
    preview: str = ""
    kind: str = "content"   # "content" | "filename"

@dataclass
class SearchSession:
    query: str
    options: SearchOptions
    results: list[SearchResult]
    current: int = -1
    complete: bool = False
```

Required behavior:

- Append every streamed match to `results` in arrival order; the tree remains a grouped view.
- `next_result(backward=False)` selects the next/previous result with wrap-around, stores
  `current`, highlights the corresponding tree item, and emits `resultActivated`.
- `activate_index(index)` opens without changing the result set.
- If a result fails to open, skip it, report a status message, and continue to the next result.
- A new query or option change creates a new generation. Late signals from a cancelled search are
  ignored by generation number.
- `MAX_VISIBLE_RESULTS` truncation is reported as "showing first N matches" rather than silently
  dropping.
- The card is **not cleared** when a result opens. `Ctrl+Shift+F` reopens the existing results and
  must not discard them. Current v1.0.0 behavior always focuses the query on open; `N2` must change
  this so focus lands on the result tree when a session already has results, and only reaches the
  query through an explicit action or typed input.
- The drawer file search keeps its own popup and query/options state — filtering the tree and
  searching contents are deliberately different intents (user choice from the v1.0.0 build). It
  must not keep a parallel *matcher*: after N2.3 both surfaces call `matching_paths` over the same
  `FileIndex`. Treat the two sessions as siblings, not one shared query.
- Add a status label in the editor status strip: `Search result 12 of 340`. Hide it when no search
  session exists. It must not replace the cursor `Ln, Col` indicator.

Commands:

| Command | Label | Shortcut | Enablement |
| --- | --- | --- | --- |
| `search.nextResult` | Next Search Result | `F4` | Search session with results |
| `search.previousResult` | Previous Search Result | `Shift+F4` | Search session with results |
| `search.backToResults` | Show Project Search Results | `Ctrl+Shift+F` | Search session exists |

`F3` remains in-file find next. `F4` is project-search navigation. This avoids overloading `F3`.

Tree keyboard behavior:

- Up/Down moves selection; Enter/Return activates; Right expands a file group; Left collapses.
- `Ctrl+C` copies the absolute path of the selected row.
- The result tree has an accessible name and its rows expose file/line/match descriptions.

#### N2.3 — Filename matching

**Starting point (v1.0.0):** the drawer already filters relative paths with literal/regex
semantics, an optional case toggle, and a whole-word toggle, sorts name hits first, and caps the
list at 400. It scans with a synchronous `os.walk` on open (`sidebar._scan_files`) and dispatches
no generation state. `N2.3` should extract this matching into `rot.core.rg.matching_paths` (below),
then drive it from the shared `FileIndex` so a filename search and Quick Open cannot disagree.

**Decision — one filename matcher, not two.** The drawer's file search is the delivered v1.0.0
surface; the new `Name` group must reuse it rather than reimplement it, and Quick Open shares the
same `FileIndex` while keeping its fuzzy ranking. Keep `FileSearchPopup` as the popup UI, keep
`sidebar.begin_file_search`/`end_file_search` for tree state, and replace the private
`_file_pattern`/`_scan_files` only after `matching_paths` passes the existing
`tests/test_file_search.py` suite unchanged. The N2.2 "siblings, not one shared query" rule is
satisfied by this sharing, not by deleting the popup.

Add to `src/rot/core/rg.py`:

```python
def matching_paths(
    files: tuple[str, ...],
    query: str,
    options: SearchOptions,
    limit: int = 400,
) -> tuple[tuple[str, int], ...]:
    """Return (relative path, rank) for paths that match; name hits rank first."""
```

Semantics (match the shipped drawer behavior, then extend it):

- Literal mode: case-insensitive substring by default; case-sensitive when the toggle is on.
- Regex mode: the compiled query is matched against the relative path.
- Whole-word applies to the relative path with ASCII identifier boundaries
  (`(?<![0-9A-Za-z_])…(?![0-9A-Za-z_])`), the same rule the v1.0.0 drawer uses; it does not change
  content matching, where ripgrep's `--word-regexp` remains authoritative. The three option
  toggles in the file search popup and the `Name` group therefore mean the same thing.
- Rank filename hits first (name contains the literal query), then alphabetically by path, matching
  `_file_pattern`/sort in `sidebar.py`. Do not switch the drawer to `fuzzy_score()` ordering in this
  milestone; Quick Open keeps fuzzy ranking.
- `limit` defaults to 400, the drawer's `SEARCH_RESULT_LIMIT`; SearchPage passes 100 for its
  **File names** group.
- Excludes hidden/ignored directories consistently with `FileIndex`.
- Register `file.searchInDrawer` ("Search Files in Drawer", `Ctrl+Alt+E`, enabled when a folder is
  open). v1.0.0 only reaches the popup through the drawer toolbar button, which fails the
  keyboard-only gate. The command expands the drawer if collapsed, then focuses the query.

SearchPage changes:

- Accept an injected `FileIndex` instance; `MainWindow` already owns one.
- Add a `Name` toggle button next to the option toggles, default on, accessible name
  "Match file names".
- When a search starts with Name enabled, call `file_index.ensure_loaded()`. When the index is
  ready, add a top-level **File names** group above content groups. Filename rows have line `—`
  and activate at line 1, column 1.
- A file can appear both as a filename match and as a content match. That is intentional: one row
  answers "the name matches", the other "the contents match".
- Do not block the search process waiting for the index. Content results stream immediately.
- A generation check prevents an old index callback from adding rows to a new search.

#### N2.4 — Incremental index invalidation

Add `ProjectWatcher` to `src/rot/core/watcher.py`:

```python
class ProjectWatcher(QObject):
    changed = Signal(tuple)   # tuple[str, ...] of absolute paths, debounced
    def __init__(self, root: Path, parent=None, debounce_ms: int = 500): ...
    def start(self) -> None: ...
    def stop(self) -> None: ...
```

Implementation:

- Watch the project root with `QFileSystemWatcher` first. The offscreen experiment in section 2.3
  showed nested creation emitted root events on this macOS environment.
- If a verification test finds root-only events incomplete for delete/rename, watch the root plus
  the parent directories of indexed files, capped at 512; when the cap is exceeded, watch the root
  and mark the index stale on root events.
- Debounce and coalesce paths. Ignore paths inside `.git`, ignored directories, and dot-directories
  unless the file is currently indexed.
- On event:
  - If the path is a file and still exists, `FileIndex` inserts it if absent.
  - If it no longer exists, remove it.
  - If the path is a directory or the event is ambiguous, `mark_stale()` and let the next Quick
    Open/search refresh asynchronously.
- Add `FileIndex.filesChanged = Signal()` and `apply_change(path: Path)`.
- Wire `ProjectWatcher` in `MainWindow`, start after construction, stop before shutdown.
- Replace sidebar trash/rename-only invalidation with `apply_change` for create/rename/trash as
  well.
- Delete `Sidebar._scan_files` as the drawer's source of truth and re-run the last drawer query
  from `FileIndex` on `filesChanged`. The `_last_search` replay added in v1.0.0 (for re-applying a
  query after `set_show_hidden`) stays until then, so a preference change never blanks results.
- Ensure `FileIndex.refresh()` never runs a synchronous `os.walk` on the UI thread for large
  projects. Move the fallback walk to a worker (`QThreadPool` or `QtConcurrent`) and emit `loaded`
  when finished. Tests should assert the UI remains responsive by controlling the worker in a
  fixture.

Verification tests:

- Create/delete/rename a top-level file and a nested file; index reflects the change within 1 s
  after debounce.
- A change inside `.git` or `node_modules` does not add ignored files.
- Rapid changes coalesce into one refresh.
- Cancelling a search does not leave a process or a watcher callback applying stale rows.
- 50,000-file cached index benchmark (fixture generated under `/tmp`) returns the first Quick Open
  result under 100 ms.

#### Acceptance criteria

- `F4`/`Shift+F4` traverse every result across files, open the exact line/column, and wrap.
- `Ctrl+Shift+F` returns to the existing result set without clearing it.
- Filename matches appear first, open line 1, and respect case/regex/whole-word semantics; the
  drawer filter and the `Name` group return the same paths for the same query and options.
- A nested file created while the app is open appears in Quick Open without a manual restart.
- Search and index work never blocks typing or terminal output.
- Keyboard-only result traversal works from the search page and from the editor.

---

### N3 — Terminal continuity

**Goal:** Make terminal configuration reusable, shell integration consistent across zsh and bash,
and the split layout part of the restored workspace.

#### Current evidence

- `PtySession` takes global `shell`, `environment`, `shell_integration` keyword options.
- `write_zsh_config` creates a temporary `ZDOTDIR`; no bash equivalent exists.
- `TerminalWorkspace.session_states()` flattens sessions in tab order; nested splitter sizes and
  active group are not serialized.
- `TerminalGroup.set_session_options()` applies one dict to every new session.

#### N3.1 — Terminal profiles and per-session display settings

Bump settings to schema 3. Add:

```python
@dataclass(frozen=True)
class TerminalProfile:
    id: str                 # ^[a-z0-9][a-z0-9-]{0,39}$
    name: str               # 1..60 characters
    shell: str = ""
    arguments: tuple[str, ...] = ()
    environment: str = ""
    scrollback: int = 10_000
    cursor_style: str = "bar"      # bar | block | underline
    shell_integration: bool = True
```

Settings additions:

```python
terminal_profiles: tuple[TerminalProfile, ...] = ()
terminal_default_profile: str = ""
editor_autosave: str = "off"   # off | after_delay | on_focus_loss
ui_zoom: float = 1.0          # persisted across launches
```

Validation rules:

- Unique IDs; case-insensitive unique names.
- `shell` may be empty (use global shell / `$SHELL`), a path, or a command found on `PATH`.
  Do not require it to exist at settings-save time; report availability in the Terminal tab.
- `arguments`: at most 32 entries, each at most 4,096 characters, no NUL, no empty command
  substitution. Pass as an argument array; never join into a shell string.
- `environment`: one `KEY=VALUE` per line; reject malformed keys with a line number. Do not log
  values.
- `scrollback`: 100–1,000,000.
- `cursor_style`: one of the three values.
- `terminal_default_profile` must reference an existing profile or be empty.
- Deleting a profile used by a saved session is allowed. Restore falls back to the global/default
  settings and labels the restored tab normally; the session file is not invalidated.
- Migration from schema 2 creates no profiles and leaves current behavior unchanged. Back up the
  original to `settings.json.v2-backup-<timestamp>` once, write schema 3, and keep the existing v1
  chain working.

UI:

- Settings → Terminal gains a **Profiles** section: list, Add, Duplicate, Rename, Delete, and a
  **Default profile** combo.
- Profile fields: name, shell, arguments, environment, scrollback, cursor style, shell integration.
  Show shell availability and argument parse errors inline.
- The New Session control becomes a split control: clicking the plus uses the default profile; its
  arrow opens a menu listing profiles and "New Session with Profile…".
- Terminal tab context menu gains **Session Settings…** for the active session: rename, choose a
  profile for the next shell, cursor style override, and scrollback override. Shell, arguments,
  and environment changes show "applies to the next shell" while the current process is running,
  with a **Restart Session** action guarded by the normal running-process confirmation.
- Per-session display overrides are stored in the session state; per-session shell/environment
  values are not duplicated into the session file. Restore resolves them from the selected profile
  (or defaults). This avoids creating a second plaintext environment store and avoids restoring a
  stale secret.
- Dock position stays in Workspace settings (scope correction 3.3.1).

Data model for sessions:

```python
@dataclass(frozen=True)
class TerminalState:
    name: str
    cwd: str
    scrollback: str = ""
    profile_id: str = ""
    cursor_style: str = ""          # empty means profile/default
    scrollback_lines: int = 0       # 0 means profile/default
```

`PtySession` gains an `arguments` keyword and builds `[shell_path, *arguments, "-l"]` only when no
custom arguments are supplied; if arguments are supplied, use `[shell_path, *arguments]` exactly
and let the profile own login semantics. Document this. Never append `-l` silently to a custom
argument list.

#### N3.2 — Bash shell integration

Refactor shell setup out of `PtySession` into `src/rot/core/shells.py` (new) with adapters:

```python
class ShellIntegration:
    name: str
    def prepare(self, shell_path: str, directory: Path, cwd_file: Path) -> dict[str, str]: ...
    def command(self, shell_path: str, generated_dir: Path) -> list[str]: ...
```

Adapters:

- **Zsh:** preserve the existing behavior. Temporary `ZDOTDIR`; source `.zshenv`, `.zprofile`,
  `.zlogin`, `.zshrc`; install `precmd`/`preexec` hooks; folder-only prompt; cwd file; OSC 133
  A/C/D.
- **Bash:** create a temporary init file and spawn
  `[shell, "--rcfile", init_file, "-i"]` (not `-l`). The init file:
  - Sources `/etc/profile` if readable.
  - Sources the first existing of `~/.bash_profile`, `~/.bash_login`, `~/.profile`.
  - Sources `~/.bashrc` if it was not already sourced by the profile and is readable.
  - Prepends a `_rot_prompt` function to `PROMPT_COMMAND` without discarding an existing string or
    array value. The prompt emits `OSC 133;D;<status>`, writes cwd, sets a folder-only `PS1`, and
    emits `OSC 133;A`.
  - Installs a guarded `DEBUG` trap (or `PS0` when available) to emit `OSC 133;C` once per
    command. Guard against recursion from `PROMPT_COMMAND`.
  - Does not write to user dotfiles.
- **Other shells:** no integration. Do not rewrite the prompt; keep the session usable and mark
  integration unavailable in the tab tooltip.

Version behavior:

- Bash 4.4+ with `PS0`: full markers and duration.
- Apple `/bin/bash` 3.2: prompt, cwd, exit status, and A/D markers; command start may be absent, so
  duration is `0`. The tab still shows failed exit codes.
- If the generated init file fails (user profile exits, syntax error, `exec`), the session remains
  usable without markers. Log the failure without blocking the shell.

Tests:

- Generate the zsh and bash configs and assert user files are sourced, hooks are installed, and
  user `PROMPT_COMMAND` is preserved.
- Spawn `/bin/bash` with `HOME` pointed at a temporary fixture; send `pwd`, `cd`, and `false`;
  assert cwd tracking and exit status. Skip if bash is unavailable.
- Spawn zsh with an empty `HOME`; assert the folder-only prompt and markers still work.
- A shell whose integration file is broken still starts and accepts input.
- A shell with custom arguments receives exactly those arguments in order.
- Profile shell fallback: an invalid shell falls back to `$SHELL` or `/bin/zsh` and reports a
  warning in settings; it never leaves a dead tab.

#### N3.3 — Terminal split-layout serialization

Add a validated tree to `session.py`. `WindowState` gains:

```python
terminal_layout: dict | None = None
active_terminal_group: int = 0
```

These fields are additive to session schema 2 during v1.1; files without them load through the
legacy flat path. The tree shape is:

```json
{
  "type": "split",
  "orientation": "vertical",
  "sizes": [600, 300],
  "children": [
    {
      "type": "group",
      "terminals": [{"name": "zsh 1", "cwd": "/project", "scrollback": "..."}],
      "active_terminal": 0
    },
    {
      "type": "split",
      "orientation": "horizontal",
      "sizes": [300, 300],
      "children": [
        {"type": "group", "terminals": [], "active_terminal": 0},
        {"type": "group", "terminals": [], "active_terminal": 0}
      ]
    }
  ]
}
```

Validation:

- Maximum depth 8, maximum groups 16, maximum sessions 64.
- `sizes` length matches children; positive integers; clamp to 1–100,000 and normalize.
- A group with no terminals is allowed only if another group exists; otherwise fall back.
- Unknown `type` invalidates the tree, not the whole window: use the legacy flat terminal list if
  present, otherwise one empty group.
- Active group is stored as a depth-first group index; clamp.
- v1 sessions with flat `terminals` restore into one group exactly as today.

TerminalWorkspace additions:

```python
def layout_state(self) -> dict: ...
def restore_layout(self, layout: dict) -> None: ...
```

- `layout_state()` walks the nested splitters and returns the tree with current sizes.
- `restore_layout()` clears the default group **without prompting** because no user process exists
  during restore, builds groups and nested splitters, restores names/cwds/scrollback/active tab,
  then restores active group. It must not leave the constructor's default shell behind.
- Splitter movement marks the session dirty in `MainWindow`.
- Per-pane split sizes persist even when the dock is hidden; store the last visible sizes.
- Save/restore tests include three nested panes, one empty secondary pane, a deleted cwd (fallback
  to root), and an invalid tree.

#### N3.4 — Terminal session settings and state

- `TerminalGroup` stores a resolved config per session: profile id, shell path, arguments,
  environment, integration, cursor, scrollback lines. New sessions use the active profile or the
  selected profile.
- `TerminalWorkspace.configure_sessions()` is replaced by profile-aware configuration; keep a
  compatibility path for callers/tests.
- Existing display settings (cursor, scrollback, line height, copy-on-select, text scale) continue
  to apply live to open sessions unless a per-session override is set.
- New sessions inherit the active session's cwd as today; the profile does not override cwd.
- Restore creates new shells at saved cwds with the saved profile/display overrides; it never
  resurrects a process.
- Restored tabs remain labeled `· restored`.

#### N3.5 — Small continuity completions in schema 3

These are small, existing-promise completions that share the schema-3 migration:

- **Autosave on focus loss.** Add `on_focus_loss` to `AUTOSAVE_MODES`. When enabled, a dirty,
  path-backed buffer is saved once when the editor or application loses focus. It does not prompt
  (the user opted in), does not save untitled buffers, and leaves the buffer dirty on failure with
  a logged/status error. Tests: focus loss, window deactivation, failure, untitled skip.
- **Zoom persistence.** Add `ui_zoom` (range 0.5–3.0). Apply it at startup to every window and
  update it through the existing Zoom In/Out/Actual Size commands. Zoom remains a window-wide UI
  scale, not a per-document font size. Persist through `rot.app.update_settings` so all windows
  stay consistent. Tests: startup apply, command update, bounds clamp.
- **Settings migration.** Schema 2 → 3 migration adds the new fields with defaults, validates
  them, and backs up the original once. The v1 → 3 chain still works. Tests: v1 and v2 fixtures,
  invalid values, backup naming.

#### Acceptance criteria

- Create two profiles with different shells/cursors; new sessions use the selected profile; a
  running session's display override changes immediately without affecting other sessions.
- A profile with invalid arguments is rejected in settings with a precise message; no session
  starts with malformed arguments.
- Bash and zsh sessions both report cwd, exit status, and failed-command labels (duration on bash
  4.4+).
- Restore a nested 3-pane layout: group structure, sizes, active group, session names, cwds, and
  scrollback restore; no extra default shell appears.
- Delete a profile used by a saved session; restore falls back cleanly and logs a warning.
- A PTY spawn failure leaves no tab with a dead process and reports the shell error.
- Autosave on focus loss saves a dirty path-backed buffer once, skips untitled buffers, and leaves
  the buffer dirty on failure.
- Zoom persists across launches and remains consistent across open windows.

---

### N4 — macOS surface and accessibility

**Goal:** Close the remaining native-integration promises and make accessibility measurable and
enforced.

#### N4.1 — Dock menu

- Build a `QMenu` with New Window, Open Recent (same filtered list), Settings…, and Reveal Logs.
- Call `menu.setAsDockMenu()`; keep a reference so it is not garbage-collected.
- Rebuild the recent submenu when settings change.
- Verify on a real Mac with the Dock icon menu. Offscreen tests can assert the menu shape and that
  the API is called.

#### N4.2 — Finder and open events

- Install an application event filter for `QEvent.Type.FileOpen` (`QFileOpenEvent`).
- Folder path → open a project window through the validated `rot.app` path.
- File path → open its parent as the project root and the file in an editor tab.
- Queue events that arrive before the application/window registry is ready; never drop them.
- Reject non-local schemes and paths that cannot be resolved.
- Add `CFBundleDocumentTypes` for folders and text files in `packaging/ramaterm.spec` so Finder
  offers the app. Keep the bundle identifier and entitlement set stable; rebuilding invalidates
  the signature, so re-sign in the build script.
- Add tests that call the event handler directly with a temp folder/file; manual Finder checks
  remain required.

#### N4.3 — Display, Spaces, and full-screen

- Connect `QGuiApplication.screenAdded`/`screenRemoved` and window `screenChanged` to a
  `ensure_window_visible()` routine that clamps restored geometry to the available screen.
- Do not rebuild widgets or restart sessions on display changes.
- Verify full-screen enter/exit and Spaces switching on hardware; the offscreen suite can only
  validate geometry clamping.
- Add a manual matrix row for Retina/non-Retina and two displays.

#### N4.4 — Accessibility acceptance

This is a release gate, not a best-effort pass.

**Labels and roles**

- Every actionable widget has an accessible name: header buttons, tab bars, tree, editor,
  terminal tabs and actions, find/replace, settings, keybindings, Git page, the floating search
  cards (query, option toggles, close, result list), the drawer file-search popup, search results,
  diff, profile editor, and all dialogs.
- Accessible descriptions include state: dirty tabs ("modified"), running/exited terminal
  sessions, result counts, conflict counts, and disabled reasons.
- Tree rows and tab names are stable and meaningful; do not expose file-system surrogate garbage.
- Emit `QAccessibleEvent` name/state changes when dirty/running/conflict state changes.

**Focus**

- Every focusable control has a visible focus ring. Add `:focus` styling for `QPushButton`,
  `QToolButton`, `QTreeView`, `QTabBar`, `QComboBox`, `QLineEdit`, and `QPlainTextEdit` where
  missing.
- `focus` must be ≥ 3:1 against the adjacent surface. Retune the token per theme; do not use the
  current 1.49–1.94:1 values.
- Set logical `setTabOrder` for the drawer, settings tabs, find bar, and dialogs.
- Focus must not disappear when a tab/group closes; move to the nearest surviving neighbor.

**Contrast and non-color state**

- Retune `muted` to ≥ 4.5:1 on `window` and `card`, or introduce a separate decorative token and
  stop using `muted` for prose. The current 3.13–4.43:1 range fails.
- Dirty, running, exited, error, conflict, and success states must have text or icon indicators in
  addition to color.
- Promote `tests/test_accessibility.py` from the `N0` baseline report to a blocking test, and run
  `scripts/check_theme_contrast.py --strict` from `scripts/verify_all.sh`; a failure blocks release.
- Review every theme with the automated table and a manual screenshot; keep the twelve themes.

**Motion, transparency, contrast preferences**

Create `src/rot/platform/macos_preferences.py` (new) with an injectable reader:

```python
@dataclass(frozen=True)
class AccessibilityPreferences:
    reduce_motion: bool = False
    reduce_transparency: bool = False
    increase_contrast: bool = False

def read_preferences() -> AccessibilityPreferences: ...
```

- Read `defaults read com.apple.universalaccess reduceMotion` (and the equivalent keys) with an
  argument array, a short timeout, and no shell. Missing keys mean false.
- Cache for a short interval and refresh on application activation; do not poll aggressively.
- `reduce_motion`: drawer animation duration becomes 0 (snap), and any other non-essential
  animation is skipped.
- `reduce_transparency`: replace translucent surfaces with opaque theme tokens; the terminal dock
  and cards remain fully opaque.
- `increase_contrast`: use stronger borders/focus and the high-contrast token set.
- Tests inject a fake reader; manual system-preference toggling is required on a real Mac.

**Keyboard-only**

- Add an automated core-workflow script using `QTest`: open folder, open file, switch tabs, split
  groups, open search, traverse results, open settings, change theme, toggle terminal, create a
  session, rename it, close it with Cancel, save, and quit.
- VoiceOver itself cannot be automated here; record a manual checklist with the exact
  announcements expected for tabs, dirty state, terminal state, results, and dialogs.

#### N4.5 — Terminal key pass-through

- Install a `ShortcutOverride` router on the application.
- When focus is inside a terminal view, forward keys to xterm **except** an explicit reserved list:
  application menu chords and workspace commands such as `Cmd/Ctrl+\``, `Cmd/Ctrl+Shift+\``,
  `Cmd/Ctrl+P`, `Cmd/Ctrl+Shift+P`, `Cmd/Ctrl+Shift+F`, `Cmd/Ctrl+Shift+G`, `Cmd/Ctrl+,`,
  `Cmd/Ctrl+W`, `Cmd/Ctrl+Shift+N`, `Cmd/Ctrl+Tab`, `Cmd/Ctrl+1`, `Cmd/Ctrl+2`,
  `Cmd/Ctrl+Alt+E` (search files in drawer), `Cmd/Ctrl+Shift+E` (reveal active file), and `F4`.
- Keep the list centralized next to the command registry so it cannot drift from the actual
  bindings.
- **Known v1.0.0 conflict:** `terminal.splitRight` is bound to `Ctrl+D`, the shell EF
  character. When a terminal has focus, `Ctrl+D` must reach xterm; splitting stays reachable from
  the menu/palette or a non-conflicting chord. Resolve this before declaring C13 closed, and do not
  let the planned `editor.selectNextOccurrence` add a third meaning to the same key.
- Test with a fake terminal panel and `QTest.keyClick`; manual audit with bash/zsh history, `Ctrl+R`,
  `Ctrl+C`, `Ctrl+D`, arrow keys, and function keys.
- Document the reserved list in the Terminal settings tab or README.

#### Acceptance criteria

- Dock menu actions open the same validated paths as the in-window commands.
- Finder open events open a folder or file in one running process; early launch events are queued.
- Display changes and full-screen preserve sessions and layout.
- The accessible-name walk passes with an explicit, reviewed allowlist.
- The contrast script passes for every theme; focus is visible on every focusable control.
- Reduce Motion/Transparency/Increase Contrast are honored in a manual check on a real Mac.
- Keyboard-only workflow passes; terminal key audit shows no stolen shell keys.
- VoiceOver announces tab names, dirty state, terminal running/exited state, result counts, and
  dialog actions.

---

### N5 — v1.1 release gate

- Bump version to `1.1.0` in `pyproject.toml`, `src/rot/__init__.py`, and `VERSION`; update the
  version/DMG assertions in `tests/test_packaging.py` in the same change.
- Update `docs/MILESTONE_STATUS.md`, `README.md`, the design plan, and decision records
  `0014`–`0018`.
- Rebuild the app and DMG; verify assets, licenses, helper path, signature, and frozen launch.
- Run the full manual checklist for groups, sessions, profiles, bash, Dock/Finder, display changes,
  keyboard-only, VoiceOver, contrast, and motion.
- Update screenshots for the settings Profiles section, split editors, split terminals, and the
  Dock menu if visible.
- No release if an accessibility or data-safety gate is open.

---

## 7. v1.2.0 — Depth (`N6`–`N10`)

**Theme:** Make the editor genuinely capable and the Git workflow readable, without changing the
product's identity.

### N6 — Editor-engine decision gate

**Goal:** Close the open Monaco/CodeMirror question with measurements instead of preference.

**Timebox:** 5 working days for the spike and report. Do not ship spike code.

Candidates in order:

1. The native `CodeEditor`.
2. CodeMirror 6 in a `QWebEngineView`.
3. Monaco in a `QWebEngineView` only if CodeMirror fails and the bundle/memory budget allows it.

Gates:

| Gate | Requirement |
| --- | --- |
| Open time | 5 MiB text under 1 s in the measured environment |
| Typing | p95 key-to-paint under 16 ms where measurement is practical |
| IME | Japanese and Chinese composition, candidate windows, no duplicate commits |
| Editing | Save, undo/redo, find/replace, go-to-line, comment toggle work |
| State | Dirty, cursor, selection, and scroll round-trip without loss |
| Offline | Fully offline from bundled assets |
| Sync | No full-document round trip per keystroke; debounced/diff/on-demand only |
| Recovery | A web view reload/crash does not lose the document model |
| Accessibility | A usable text area, caret, and VoiceOver behavior |
| Memory | Within the per-window budget with terminal WebEngine already running |
| License | Compatible and recorded in notices |

Decision rule:

- If native passes every critical gate, **keep native** and implement `N7` natively. Record the
  measured evidence in `docs/decisions/0019-editor-engine.md`.
- If native fails IME, accessibility, or 5 MiB performance, evaluate CodeMirror 6. It must be
  vendored, offline, licensed, and bridged through `EditorBackend`.
- Monaco is the last resort because of bundle size and memory.

The document model, `DocumentService`, dirty guards, save path, recovery, and external-change
handling remain unchanged regardless of engine. `EditorBackend` is the seam.

### N7 — Native editing depth

**Precondition:** `N6` concludes native. If it concludes a web engine, the equivalent capabilities
are implemented in the chosen engine and this section is rewritten before work starts.

Implement in this order; each capability is independently shippable and must have commands,
keyboard behavior, undo behavior, and tests.

#### N7.1 — Bracket matching and auto-close

- Highlight the matching bracket for `()`, `[]`, and `{}` at the cursor.
- Typing an opener inserts its closer when the selection is empty and the context is safe.
- Typing a closer over an existing closer moves over it instead of duplicating.
- Use a lexer-aware or conservative scanner that avoids pairing inside strings/comments where the
  file type is known. Do not guess in unknown file types.
- Unmatched brackets do not alter text.
- Tests: nested brackets, quotes, escaped quotes, comments, selection replacement, undo.

#### N7.2 — Comment toggle

- Add `editor.toggleComment` (`Ctrl+/`).
- Map by extension:
  - `#` for Python, Ruby, shell, YAML, TOML, Makefile.
  - `//` for C-family, JavaScript/TypeScript, Go, Rust, Swift.
  - `--` for SQL/Lua.
  - `<!-- -->` for HTML/XML/Markdown only if a block-comment implementation is reliable;
    otherwise use no line-comment command and disable with a reason.
- Operate on whole lines intersecting the selection; preserve indentation; ignore blank lines when
  deciding whether all lines are commented.
- One undo block. Do not move the selection beyond the edited lines.
- Disabled with "No comment syntax for this file type" when unsupported.
- Tests: single line, multi-line, mixed indentation, already-commented blocks, undo, disabled
  reason.

#### N7.3 — Whitespace and indent guides

- Bump settings to schema 4 and add `editor_show_whitespace` and `editor_indent_guides`, with a
  schema 3 → 4 migration and the same backup/validation rules.
- Paint spaces/tabs and indent guides over visible blocks without changing text, selection offsets,
  clipboard content, or save output.
- Cap painting to the viewport; measure scroll performance.
- Apply live to open editors and persist.
- Tests: text unchanged after toggling, guide positions with tabs/spaces, no effect on save,
  schema 3 migration.

#### N7.4 — Folding

- Indent-based folding for languages with reliable indentation (Python, YAML, JSON, shell,
  JavaScript/TypeScript, Rust, Go, C-family). Do not fold languages with ambiguous blocks without
  a brace-aware rule.
- Gutter markers show foldable blocks and fold state.
- Commands: Toggle Fold (`Ctrl+Alt+[`), Unfold (`Ctrl+Alt+]`), Fold All (`Ctrl+Alt+0`), Unfold All
  (`Ctrl+Alt+Shift+0`).
- Cursor movement skips hidden blocks; find may reveal and unfold a hidden match.
- Fold state is per tab in memory; recompute on reload. Do not persist stale line numbers in
  session state in this release.
- Tests: fold range detection, nested folds, hidden cursor movement, find reveal, undo after edits
  that invalidate folds.

#### N7.5 — Multi-cursor and column selection

- Add cursor above/below (`Ctrl+Alt+Up`/`Down`), select next occurrence (`Ctrl+D`), and clear
  secondary cursors (`Escape`).
- Secondary cursors are rendered as extra selections; primary cursor remains the anchor for
  scrolling and status.
- Support typing, Backspace/Delete, Return with per-line indentation, Tab/Shift-Tab, and paste at
  all cursors in one undo block.
- Merge overlapping cursors; cap at 100; do not create cursors in hidden folded blocks.
- Alt+drag creates a cursor and line-wise selection on each line in the rectangle; block typing
  and deletion work. Do not claim full rectangular clipboard semantics.
- Disable multi-cursor input during IME composition; commit composition at the primary cursor
  first.
- Tests: insert/delete at three cursors, undo once, dirty state, paste, tab/indent, escape, cursor
  cap, composition guard.
- Ship only if IME and undo tests pass; otherwise keep the commands disabled and record the
  limitation. Do not ship a half-working multi-cursor.

#### N7.6 — Explicitly not promised natively

- Minimap.
- Sticky scroll.
- Semantic code folding.

These are engine-dependent; add them only if the chosen engine supplies them without measurable
cost. Omit controls rather than showing dead UI.

### N8 — Markdown preview and image controls

#### N8.1 — Markdown preview

- Add `editor.toggleMarkdownPreview` (`Ctrl+Shift+V`), enabled for `.md`, `.markdown`, `.mdown`,
  `.mkd`.
- The preview is a read-only `QTextBrowser` pane inside the Markdown tab, side-by-side with the
  editor in a `QSplitter`. It is not a second document and does not change the tab model.
- Render with `QTextDocument.setMarkdown(..., MarkdownDialectGitHub)` or the best Qt-supported
  dialect. Do not add a network renderer.
- Refresh debounced (150 ms) on text changes and immediately on save/reload. Preview shows unsaved
  content.
- Disable link auto-opening (`setOpenLinks(False)`), handle `anchorClicked`:
  - In-document anchors scroll the preview.
  - Local paths resolve inside the project root, reject symlink escapes, and open in an editor tab
    at the optional line.
  - `http`/`https` links require explicit confirmation.
  - Other schemes (`file:`, `javascript:`, custom) are rejected with a status message.
- Override `loadResource`:
  - Local images only inside the project root; load through a bounded reader.
  - Remote images return an empty resource; no network request is made.
  - Missing images show alt text, not a broken external fetch.
- Toggle stores visibility in memory and in `TabState.preview_visible` (default `false`), so a
  restored Markdown tab reopens with the same preview state; split sizes default to 50/50.
- Closing the source tab destroys the preview.
- Theme and font changes apply to the preview.
- Session compatibility: `TabState` gains `preview_visible: bool = False`; schema-2 files without
  the field load with `false`. This is an additive optional field, not a schema bump.
- Tests: unsaved update, local image allowed, remote image blocked, root-escape blocked, link
  routing, preview closes with tab, no document identity duplication, restore of the visibility
  flag.

#### N8.2 — Image zoom and fit

- Replace the fit-only `ImageView` with a scrollable image view supporting:
  - Fit to window.
  - Actual size (100%).
  - Zoom in/out (10%–800%).
  - Mouse wheel zoom with a modifier; drag to pan when zoomed.
  - Double-click toggles fit/actual.
- Add image-only commands: Zoom In (`Ctrl+Alt+=`), Zoom Out (`Ctrl+Alt+-`), Fit (`Ctrl+Alt+0`),
  Actual Size (`Ctrl+Alt+Shift+0`). They are disabled for non-image tabs and do not steal the
  global UI zoom shortcuts.
- Show the current mode and pixel dimensions in the status row.
- Tests: resize behavior, zoom bounds, mode toggle, non-image enablement.

### N9 — Git depth

#### N9.1 — Editor-native diff

- Replace the plain-text `DiffDialog` with a native diff view in an editor tab.
- Use two read-only `CodeEditor` instances (old/new) with syntax highlighting, line backgrounds,
  and synchronized vertical scrolling. For narrow windows, offer a unified mode.
- Get hunks from `git diff --no-ext-diff --no-color --unified=3 -- <path>`; for staged scope use
  `--cached`.
- Handle added/deleted files, binary files, non-UTF-8 paths, and large diffs with a bounded notice.
- The diff tab is ephemeral: not persisted in sessions, never dirty, never saveable, and not part
  of recovery. It can be moved between editor groups and closed like any tab.
- Tests: hunk parsing, add/delete, binary notice, sync scroll, read-only, tab close, no session
  state.

#### N9.2 — Conflict resolution

- Show a **Resolve Conflicts…** action when `git status` contains unmerged entries.
- Read stages asynchronously with `git show :1:<path>`, `:2:<path>`, `:3:<path>`; never construct
  a shell string.
- Present:
  - A conflicted-file list with status.
  - Read-only Base/Ours/Theirs panes.
  - **Open Working File** in an editor tab.
  - **Use Ours** and **Use Theirs** actions that write the working tree only after a confirmation
    listing the file and the side chosen; Cancel is the default.
  - **Mark Resolved** stages the file with `git add -- <path>` only after explicit confirmation.
- If the working buffer is dirty, Save/Discard/Cancel is required before overwriting.
- Warn if conflict markers remain before staging, but do not silently rewrite them.
- Never auto-resolve, auto-stage, or delete conflict data.
- Tests with a fixture repository creating a real merge conflict: detection, stage reading,
  ours/theirs writes, dirty guard, mark-resolved, cancellation leaves files unchanged.

#### N9.3 — Inline blame

- Add a toggleable right-side blame gutter showing author, date, and summary for visible lines.
- Run `git blame --line-porcelain -- <path>` asynchronously; cap at 5,000 lines and a time budget.
- Cache per file + line range; invalidate on save, external change, branch switch, and commit.
- The gutter never modifies the buffer, selection, cursor offsets, or save output.
- Clicking a line shows commit details in a read-only dialog or status area.
- If blame is slow/unavailable, hide the gutter with a reason; never block editing.
- Tests: parser, cache invalidation, no text mutation, cap, toggle, non-repo enablement.

#### N9.4 — Ruff fixes

- Add **Fix Safe Ruff Problems** for Python files.
- Copy the current buffer to a temporary file, run `ruff check --fix` on that copy, and read the
  result. Do not write the original file during preview.
- Show a diff preview and require confirmation. Apply the result to the buffer in one undo block;
  the user still saves explicitly.
- Preserve cursor/scroll where possible; if the file is large, disable with a reason.
- Never run fixes automatically on save; format-on-save remains separate.
- Tests: temp copy, preview, apply, undo, no on-disk change before save, formatter failure leaves
  buffer intact, non-Python disabled reason.

#### N9.5 — Explicit deferrals

- Interactive rebase authoring.
- Automatic merge resolution.
- Blame for uncommitted changes beyond Git's own output.
- History browsing (moved to optional `X2`).

### N10 — v1.2 release gate

- Bump to `1.2.0`; update docs, decisions `0019`–`0023`, notices if dependencies change, and the
  packaging version assertions.
- Run packaged performance measurements for startup, 1 MiB/5 MiB open, Quick Open 50k, project
  search cancellation, sustained terminal output, CPU, and memory.
- Run the full accessibility matrix on a real Mac.
- Rebuild and verify the bundle/DMG; re-run signing/notarization if `N0.3` was still blocked.
- No release if the engine decision is undocumented, multi-cursor is partial, or conflict
  resolution has an unguarded write path.

---

## 8. v1.3.0 — Range (optional, evidence-gated)

These are expansion candidates, not commitments. Start one only when v1.2 is released, the
accessibility and data-safety gates are green, and the candidate has a measured user-facing
benefit. They must not violate the non-goals in section 1.3.

### X1 — File drawer operations completion

- Multi-selection with batch trash (list every path, Cancel default) and batch copy path.
- Drag/drop move inside the project root with collision, cross-volume, and symlink-escape checks.
- Inline rename in the tree, same validation as the modal prompt.
- Tree filter and `.gitignore`-aware dimming.
- Reveal Active File in Files (already proposed in `N1`; implement here if not earlier).
- Keyboard-only context menu and accessible names for every action.

This is the highest-value expansion for daily use, but it is data-safety sensitive. It requires its
own decision record and a full destructive-operation audit.

### X2 — Read-only Git history

- Branch log and per-file history with commit metadata.
- Open a commit diff using the `N9.1` diff view.
- No rebase, no history rewriting, no force operations.
- Bounded pagination and cancellation; never block the UI.

### X3 — CLI and Finder deep links

- `rot <path>` remains the base.
- Add `rot <file>[:line[:column]]` to open a parent window and the file at a position.
- Add `rot --new-window <path>` for an explicit new window.
- Multiple paths: one folder opens a window; multiple files open in one window's group or tabs
  according to a documented rule.
- Reuse the same `QFileOpenEvent` validation and path policy.

### X4 — Search history and saved queries

- Per-project search history (last 10) with clear/delete.
- Optional saved queries with name, query, options, include/exclude globs.
- Store in local app data with validation; never create a network sync surface.
- Do not record replaced text unless the user explicitly saves a query.

### X5 — Terminal profile import/export

- Export selected profiles to a local JSON file with a version and validation.
- Import with preview, conflict resolution (rename/skip/replace), and no silent overwrite.
- Never export environment values without an explicit warning; exclude them by default.
- No remote profile marketplace.

### Expansion gate scorecard

A candidate may start only if it scores **Yes** on all of:

- Fits the terminal-first workspace model.
- Has a clear owner and bounded state model.
- Does not require a network service or extension API.
- Has a testable failure path and a data-safety story.
- Does not delay an accessibility or release blocker.
- Can ship as a vertical slice, not a dead control.

---

## 9. Architecture and ownership changes

### 9.1 New modules

| Module | Responsibility |
| --- | --- |
| `src/rot/ui/search_popup.py` *(exists, v1.0.0)* | Floating search card and drawer file-search popup; owns animation, Esc, and option toggles |
| `src/rot/core/cloud.py` *(exists, v1.0.0)* | Local/Cloud folder classification and path labels; **not** a transport layer |
| `src/rot/ui/editor_group.py` | Editor pane stack, ordered item model, group focus/empty state |
| `src/rot/ui/markdown_preview.py` | Read-only Markdown renderer with resource policy |
| `src/rot/ui/diff_view.py` | Read-only native side-by-side diff page |
| `src/rot/ui/blame_margin.py` | Optional blame gutter and cache presentation |
| `src/rot/core/shells.py` | zsh/bash integration adapters and generated config |
| `src/rot/platform/__init__.py` | macOS preference and integration helpers |
| `src/rot/platform/macos_preferences.py` | Reduce Motion/Transparency/Increase Contrast reader |
| `src/rot/core/project_watcher.py` (or extend `watcher.py`) | Debounced project directory events |

### 9.2 Refactors

| File | Change |
| --- | --- |
| `src/rot/ui/viewer.py` | Split group-agnostic page logic from the `Viewer` coordinator; preserve the public API; extend the v1.0.0 floating find card, which is already decoupled from the main layout |
| `src/rot/ui/main.py` | Register group/navigation/profile/blame commands; route search results; Dock/Finder events; display checks; keep popup positioning (`_position_search_popups`, `_dismiss_search_popups`) in sync with new surfaces |
| `src/rot/ui/sidebar.py` | Delete `_scan_files`/`_file_pattern` in favor of `rg.matching_paths` over `FileIndex`; keep `begin_file_search`/`end_file_search`, chunked insertion, and result stepping |
| `src/rot/ui/search_popup.py` | Host the result session/navigation keys in the existing card; no new popup widget |
| `src/rot/ui/search_page.py` | Result session, navigation, filename group, keyboard model (content-search body inside the popup) |
| `src/rot/ui/terminal_workspace.py` | Export/import layout trees; profile-aware session config; active group path |
| `src/rot/ui/terminal_panel.py` | Per-session display overrides and profile labels |
| `src/rot/ui/settings_page.py` | Profiles section; new editor/autosave/motion-related settings |
| `src/rot/core/settings.py` | Schema 3, profile validation, autosave mode, zoom persistence |
| `src/rot/core/session.py` | Schema 2, editor groups, terminal layout tree, per-window salvage |
| `src/rot/core/pty_session.py` | Delegate shell config to adapters; arguments support |
| `src/rot/core/shell_integration.py` | Keep the OSC 133 parser; add bash fixtures if needed |
| `src/rot/core/rg.py` | `matching_paths` shared by Quick Open, drawer filter, and the `Name` group; incremental index updates; async walk fallback |
| `src/rot/core/watcher.py` | Project directory watcher |
| `src/rot/ui/git_page.py` | Conflict entry points, native diff, blame toggle, Ruff fix; v1.0.0 commit-and-sync action has no rollback — add confirmation/status before extending it |
| `src/rot/theme/__init__.py`, `tokens.py` | Contrast-compliant focus/muted tokens; focus QSS; motion/contrast policy hooks |
| `packaging/ramaterm.spec` | Document types for Finder opens; any new vendored assets |

### 9.3 Ownership rules after refactor

- `Viewer` is the only owner of `_documents`.
- `EditorGroup` owns page widgets and order, never document persistence.
- `TerminalWorkspace` is the only owner of terminal layout and session widgets.
- `PtySession` is the only owner of a PTY.
- `SettingsService` is the only settings reader/writer; all changes go through
  `rot.app.update_settings`.
- `SessionStore` validates and persists only serializable state; widgets never write JSON directly.
- `GitAdapter` is the only Git process owner; UI actions never assemble command strings.
- Markdown preview and blame read files through bounded, root-contained helpers; they do not
  become document owners.

---

## 10. Cross-cutting specifications

### 10.1 Schema and migration policy

- Settings: schema 1 → 2 → 3. Each migration backs up the original once, validates, atomically
  writes, and leaves the backup untouched. Unknown keys remain rejected unless a forward-compatible
  optional field is explicitly documented.
- Session: schema 1 → 2. Accept v1, migrate to v2, back up once. Per-window salvage for invalid
  windows. Downgrade unsupported; the backup is the recovery path.
- Recovery manifest: unchanged unless new tab types require it. Diff tabs and previews never enter
  recovery.
- Every schema bump includes: a fixture for the old version, a backup test, an invalid-input test,
  a bounds-clamping test, and a round-trip test.
- Write with a temporary file + `fsync` + `os.replace`, preserving the existing settings/session
  pattern.

### 10.2 Accessibility release gate

A release candidate fails if any of these are not true:

- Accessible-name walk passes with a reviewed allowlist.
- Contrast script passes every theme at 4.5:1 text / 3:1 UI.
- Focus ring is visible on every focusable control and ≥ 3:1.
- Keyboard-only script completes the core workflow.
- Manual VoiceOver checklist passes on a target Mac.
- Reduce Motion/Transparency and Increase Contrast checks pass.
- Status is never color-only.
- Terminal key pass-through audit passes.

### 10.3 Performance protocol

Every recorded result includes:

- Hardware and macOS version.
- Development vs frozen build.
- Fixture size and generation command.
- Procedure and number of runs (at least 3; report median and p95).
- Whether terminal/WebEngine was visible.

Budgets remain those in the v0.2 plan. Add:

| Metric | Target |
| --- | --- |
| Quick Open after a nested file create/delete | list reflects the change within 1 s |
| Restore 3-pane terminal layout | no extra shell, layout within 100 ms after window shows |
| Search result traversal | next result under 100 ms on a cached 10k-result fixture |
| Markdown preview update | under 100 ms for a 200 KiB document after debounce |
| Multi-cursor typing | 3 cursors under 16 ms p95 on a 5,000-line file |
| Blame gutter scroll | no dropped frames on a 5,000-line file after cache warm |

A regression over 20% of a recorded baseline needs an explanation in the milestone report.

### 10.4 Security and offline rules

- No runtime network calls. Markdown preview blocks remote resources; terminal links require
  confirmation for web URLs; no telemetry.
- All Git invocations use argument arrays. Never interpolate branch names, paths, or user input
  into a shell string.
- Profiles and environment values are never logged. Values are stored locally in plaintext
  settings; the UI warns not to store credentials there.
- Signing credentials are supplied through the environment only; the app and tests never write,
  print, or commit them.
- Local Markdown images/links and terminal links resolve inside the project root; symlink escapes
  are rejected.
- Conflict resolution writes only after explicit confirmation and never auto-stages.
- Destructive drawer operations in `X1` use Trash, never permanent delete.

### 10.5 Test matrix

New test files:

| Test file | Coverage |
| --- | --- |
| `tests/test_editor_groups.py` | Split/move/focus/close, header binding, dirty guards, uniqueness |
| `tests/test_session_v2.py` | v1 migration, backup, per-window salvage, editor group restore, invalid bounds |
| `tests/test_search_navigation.py` | Result session, F4 traversal, wrap, generation, status, popup focus-on-open, Esc dismissal without clearing |
| `tests/test_filename_search.py` | Literal/regex/case/whole-word filename matches, ordering, limit, drawer/`Name`-group parity via `matching_paths` |
| `tests/test_file_search.py` *(exists, v1.0.0)* | Drawer filter begin/end, tree restore, chunked insertion, result stepping, hidden-file refresh — extend, do not replace |
| `tests/test_cloud.py` *(exists, v1.0.0)* | Local/Cloud labels and per-folder paths; must stay network-free |
| `tests/test_packaging.py` *(exists, v1.0.0)* | Version 1.0.0, bundle id `com.ramaopenterminal.app`, icon assets, entitlements, license inventory, script syntax, notarization credential guard |
| `tests/test_index_invalidation.py` | Project watcher events, incremental add/remove, ignored dirs, 50k fixture |
| `tests/test_terminal_profiles.py` | Validation, migration, default profile, fallback, args |
| `tests/test_bash_integration.py` | Config generation, markers, cwd, exit status, prompt preservation |
| `tests/test_terminal_layout.py` | Tree round trip, nested sizes, empty panes, invalid tree, no extra shell |
| `tests/test_accessibility.py` | Names/descriptions, focus QSS, contrast script integration |
| `tests/test_macos_integration.py` | Dock menu shape, FileOpen routing, geometry clamping |
| `tests/test_markdown_preview.py` | Rendering, unsaved update, links, local/remote resources |
| `tests/test_editor_depth.py` | Brackets, comments, folding, whitespace/guides, multi-cursor |
| `tests/test_image_view.py` | Fit/actual/zoom bounds, panning, enablement |
| `tests/test_diff_view.py` | Hunk parsing, add/delete, binary, sync scroll, read-only |
| `tests/test_git_conflicts.py` | Stage reading, ours/theirs, dirty guard, mark resolved, cancel |
| `tests/test_git_blame.py` | Porcelain parsing, cache, invalidation, no text mutation |
| `tests/test_profiles_io.py` | Import/export validation, conflict handling, secret warning (v1.3) |

Extend existing tests for settings migration, commands, menus, terminal sessions, recovery,
packaging, and viewer tabs.

Test rules:

- Prefer real temporary files and temporary Git repositories over mocks.
- Git/bash tests skip cleanly when the executable is absent.
- Offscreen tests must not write to the user's real settings, sessions, recovery, or logs.
- A test that asserts a UI behavior must also assert the underlying state did not change
  unexpectedly.
- No test may hide a failure by catching a broad exception without re-raising or asserting.

### 10.6 Manual target-Mac checklist

- IME in native editor and terminal; multi-cursor composition if shipped.
- VoiceOver across tabs, groups, drawer, terminal, settings, search results, diff, conflicts.
- Keyboard-only core workflow, including terminal key pass-through.
- Every theme: contrast, focus, dirty/running/exited/conflict states.
- Full-screen, Spaces, two displays, Retina/non-Retina, display disconnect.
- Reduce Motion/Transparency and Increase Contrast toggled at runtime.
- Clean-machine install, Gatekeeper, stapling, offline first launch.
- Finder open of a folder and a file; Dock menu actions.
- Nested terminal layout restore, missing cwd, deleted profile.
- 5 MiB file, 50k repository, sustained terminal output, blame on a large file.
- Forced quit and recovery of dirty buffers.
- No unexpected network requests (Little Snitch or `lsof`/`nettop` observation).

### 10.7 Documentation updates

After each milestone:

- Update `README.md` capability list and limitations.
- Update `docs/MILESTONE_STATUS.md` with commands and real results.
- Update `docs/ramaterm_designplan.md` for implemented/removed capabilities.
- Add or update a decision record for every architectural choice.
- Add screenshots for new surfaces under `docs/screenshots/`.
- Update `docs/RELEASE_NOTES-v1.1.0.md` / `v1.2.0` and the release checklist.
- Keep the "unverified" list explicit; never convert a planned item to "implemented" because code
  exists without acceptance evidence.

---

## 11. Sequence, dependencies, and effort

| Milestone | Depends on | Can run in parallel with | Relative effort | Exit artifact |
| --- | --- | --- | --- | --- |
| N0.1–N0.2, N0.4 | — | N6 spike | S–M | Harness, audit, baselines |
| N0.3 | Release machine, credentials, clean Mac | N1 | External | Signed/stapled DMG and clean install report |
| N1 | N0.1 | N6 | L | Editor groups, session v2 |
| N2 | N1 | N3 | M | Search/navigation/index |
| N3 | N1 | N2 | L | Profiles, bash, layout |
| N4 | N1–N3 | Documentation | L | macOS/accessibility gate |
| N5 | N1–N4, N0.3 | — | S | v1.1.0 release |
| N6 | N0 | N1–N3 | S | Engine decision record |
| N7 | N6 (native) | N8 | L | Editing depth |
| N8 | N1 | N7 | M | Markdown/image |
| N9 | N1, N8 | N7 | L | Git depth |
| N10 | N7–N9 | — | S | v1.2.0 release |
| X1–X5 | v1.2 gates | Each other selectively | M–L | Optional v1.3 |

Critical path: `N0 → N1 → N2/N3 → N4 → v1.1`, then `N6 → N7 → N9 → v1.2`. `N8` can overlap `N7`
because it touches different widgets. `N6` should start immediately after `N0` so its result is
known before `N7` is scheduled.

If only one engineer is available, do not parallelize `N2` and `N3`; finish one vertical slice
completely, including tests and docs, before starting the other.

---

## 12. Risk register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Editor-group refactor regresses find/save/recovery | Lost edits or broken daily flow | Keep `Viewer` public API, move internals in slices, add group tests before deleting old paths |
| Session v2 migration loses windows | Workspace loss | Accept v1, backup once, validate per window, salvage valid windows, test invalid fixtures |
| Header strip and active group diverge | Wrong tab closes/saves | Single strip bound to one group; rebuild from model; no hidden per-group strips |
| Terminal split restore spawns an extra shell | Confusing/leaked process | Clear default group during restore, test no-extra-shell invariant |
| Bash integration breaks user profiles | Shell unusable | Generated rc sources user files, preserves `PROMPT_COMMAND`, fallback without integration, PTY tests |
| Profile environment treated as a secret store | Credential leakage | Do not duplicate env into sessions, never log values, UI warning, no credentials in profiles by policy |
| Project watcher misses nested events | Stale Quick Open | Root watch verified; bounded parent fallback; tests for create/delete/rename; mark stale on ambiguity |
| Markdown preview fetches remote content | Offline/security violation | Override `loadResource`, block non-local schemes, tests |
| Multi-cursor corrupts text or undo | Data loss | Limit cursors, one edit block, IME guard, extensive tests; ship disabled if gates fail |
| Folding hides cursor/find targets | Confusing editing | Skip hidden blocks, reveal on find, recompute on edit |
| Diff/conflict resolution overwrites work | Data loss | Read-only stages, explicit confirmations, dirty guards, no auto-stage |
| Blame margin destabilizes editor layout | Cursor/paint defects | Isolated margin widget, no buffer mutation, performance cap, can be hidden |
| Retuning theme tokens changes product feel | User dissatisfaction | Token-level changes, screenshot review, keep all twelve themes, document contrast rationale |
| Accessibility found late | Release blocked | Automated baseline in N0, gate in N4, no release with failures |
| Engine spike becomes an unplanned rewrite | Schedule loss | Timebox, throwaway harness, native fallback, decision record |
| Finder opens a second process | Duplicate workspace | Queue `QFileOpenEvent` early, test on target; single-instance IPC only if evidence requires it |
| Synchronous drawer `os.walk` over a large repo freezes the UI | App appears hung on file search | N2.4 moves the walk to a worker/index before the popup ships in a release; measure on the 50k fixture |
| Drawer filter and SearchPage filename group drift apart | Inconsistent results, double maintenance | One `matching_paths` + one `FileIndex`, parity test in `test_filename_search.py` |
| Commit-and-sync has no rollback after a partial step | Repo left committed but unsynced, or merge state | Report per-step status and the exact failing step; never `reset --hard`; manual recovery guidance; test the pull-conflict path |
| v1.0.0 build is ad-hoc signed, DMG unnotarized | Gatekeeper blocks the clean-Mac install | N0.3 external signing/notarization; document ad-hoc as dev-only |
| Scope creep from expansion candidates | v1.1/v1.2 slip | Scorecard, non-goals, one vertical slice at a time |

---

## 13. Immediate next actions (first 10 working days)

1. **Create `scripts/verify_all.sh`** and run it once; record the exact output in
   `docs/MILESTONE_STATUS.md`, seeded with the v1.0.0 baseline (191 tests, bundle
   `com.ramaopenterminal.app` 1.0.0, DMG SHA-256
   `8c506e59950b7abba69ad22c0c2988634f483b9c27f22b8895a8cfaa8fd02202`).
   Note that the working `.app` was moved to `/Applications`; `dist/` is reproducible from
   `scripts/build_macos_app.sh`.
2. **Write `docs/decisions/0014-data-safety-audit.md`** with the matrix from `N0.2`; mark every
   row "tested", "manual", or "open".
3. **Add `scripts/check_theme_contrast.py` and `tests/test_accessibility.py`.** Let them fail
   honestly; store the baseline in `docs/accessibility-baseline.md`.
4. **Write the `N1` refactor plan** as `docs/decisions/0015-editor-groups.md`: header binding,
   document uniqueness, group close semantics, session v2 migration, and rollback.
5. **Add session v1 fixtures and migration tests before changing `Viewer`.**
6. **Create `EditorGroup` and `EditorItem` with no behavior change**, then move one page/tab at a
   time behind the existing public API.
7. **Implement session schema 2 editor groups**, including backup and per-window salvage.
8. **Schedule the `N6` spike** in parallel; create the fixture files and measurement script now,
   but do not choose an engine before the report.
9. **Draft the profile/settings schema 3 proposal** with validation examples and the plaintext
   environment warning.
10. **Run the first Dock/Finder feasibility check** (`QMenu.setAsDockMenu` exists in the installed
    PySide6; `QFileOpenEvent` is available) and record the manual test steps.

Do not begin `N2`, `N3`, `N4`, or `N7` while `N1` has unresolved data-loss or session-restore
tests.

---

## 14. Completion definitions

### v1.1.0 is complete when

- Two editor groups and nested terminal splits restore exactly, with no duplicate documents or
  extra shells.
- Every tab and every project-search result is keyboard-navigable; filename matches work from one
  shared matcher behind both the drawer filter and the `Name` group; the Quick Open index stays
  fresh without a restart and no synchronous repository walk runs on the UI thread.
- Terminal profiles and bash integration work with clear fallbacks; invalid configuration cannot
  create a dead session.
- Dock menu, Finder opens, display changes, and full-screen behavior are verified on a target Mac.
- Accessibility gates pass: names, focus, contrast, keyboard-only, VoiceOver checklist, motion
  preferences, and terminal key pass-through.
- `scripts/verify_all.sh` passes; the bundle and DMG rebuild and verify; docs and decision records
  are current.

### v1.2.0 is complete when

- The editor-engine decision is recorded with measurements and a fallback.
- The chosen editor supports the shipped editing depth without text loss, undo defects, or IME
  regressions.
- Markdown preview and image controls work offline with root-contained resources.
- Diff, conflict resolution, blame, and Ruff fixes are safe, confirmed, and tested; no destructive
  action defaults to proceed.
- Performance budgets are measured on the packaged app and no unexplained regression remains.
- All accessibility and release gates still pass.

### v1.3.0 is complete when

A selected expansion slice ships with the same data-safety, accessibility, test, documentation,
and release evidence as the core milestones. If the value is not demonstrated, do not ship it.

---

## Appendix A — Settings schema 4 example (v1.2)

Schema 3 (v1.1) introduces terminal profiles, the default profile, `editor_autosave` modes, and
persisted `ui_zoom`. Schema 4 (v1.2) adds whitespace/indent-guide preferences. The example shows
the final v1.2 shape; each bump keeps a once-only backup and the same atomic-write rules.

```json
{
  "schema_version": 4,
  "theme": "midnight",
  "terminal_dock_position": "bottom",
  "terminal_default_profile": "work",
  "terminal_profiles": [
    {
      "id": "work",
      "name": "Work",
      "shell": "/bin/zsh",
      "arguments": [],
      "environment": "EDITOR=nvim\nPAGER=less",
      "scrollback": 10000,
      "cursor_style": "bar",
      "shell_integration": true
    },
    {
      "id": "bash",
      "name": "Bash",
      "shell": "/bin/bash",
      "arguments": [],
      "environment": "",
      "scrollback": 5000,
      "cursor_style": "block",
      "shell_integration": true
    }
  ],
  "editor_autosave": "on_focus_loss",
  "editor_show_whitespace": false,
  "editor_indent_guides": true,
  "ui_zoom": 1.0
}
```

Notes:

- `arguments` is an array in JSON. The settings UI parses a one-line string with
  `shlex.split()` and shows a validation error; it never interpolates into a shell command.
- Environment values are stored locally in plaintext. The UI warns; logs never include them.
- `ui_zoom` is applied at startup and updated by the zoom commands as described in `N3.5`.

## Appendix B — Session schema 2 example

```json
{
  "schema_version": 2,
  "windows": [
    {
      "root": "/Users/example/project",
      "window_id": "a1b2c3",
      "geometry": [100, 80, 1280, 800],
      "drawer_width": 360,
      "drawer_expanded": true,
      "terminal_visible": true,
      "editor_sizes": [560, 260],
      "editor_groups": [
        {
          "tabs": [
            {
              "path": "/Users/example/project/src/main.py",
              "line": 42,
              "column": 8,
              "scroll": 120,
              "selection_start": 0,
              "selection_end": 0,
              "preview_visible": false
            }
          ],
          "active_tab": "/Users/example/project/src/main.py"
        },
        {
          "tabs": [
            {
              "path": "/Users/example/project/README.md",
              "line": 1,
              "column": 1,
              "scroll": 0,
              "selection_start": 0,
              "selection_end": 0,
              "preview_visible": true
            }
          ],
          "active_tab": "/Users/example/project/README.md"
        }
      ],
      "editor_orientation": "horizontal",
      "editor_split_sizes": [640, 640],
      "active_editor_group": 1,
      "terminal_layout": {
        "type": "split",
        "orientation": "vertical",
        "sizes": [560, 260],
        "children": [
          {
            "type": "group",
            "terminals": [
              {
                "name": "zsh 1",
                "cwd": "/Users/example/project",
                "scrollback": "",
                "profile_id": "work",
                "cursor_style": "",
                "scrollback_lines": 0
              }
            ],
            "active_terminal": 0
          },
          {
            "type": "group",
            "terminals": [],
            "active_terminal": 0
          }
        ]
      },
      "active_terminal_group": 0
    }
  ]
}
```

If `terminal_layout` is absent (early v1.1 builds or v1 migration), the flat `terminals`
compatibility path restores one group. If both are present, `terminal_layout` wins and the flat
list is ignored.

## Appendix C — Command and shortcut additions

| Command ID | Label | Shortcut | Context |
| --- | --- | --- | --- |
| `view.splitRight` | Split Editor Right | `Ctrl+\` | Editor |
| `view.splitDown` | Split Editor Down | `Ctrl+Shift+\` | Editor |
| `view.focusGroup1` | Focus Editor Group 1 | `Ctrl+1` | Two groups |
| `view.focusGroup2` | Focus Editor Group 2 | `Ctrl+2` | Two groups |
| `view.moveTabToOtherGroup` | Move Tab to Other Group | none | Two groups |
| `view.closeGroup` | Close Editor Group | none | Two groups |
| `view.nextTab` | Next Editor Tab | `Ctrl+Tab` | Editor |
| `view.previousTab` | Previous Editor Tab | `Ctrl+Shift+Tab` | Editor |
| `view.revealActiveInFiles` | Reveal Active File in Files | `Ctrl+Shift+E` | Active file |
| `file.searchInDrawer` | Search Files in Drawer | `Ctrl+Alt+E` | Folder open |
| `search.nextResult` | Next Search Result | `F4` | Search session |
| `search.previousResult` | Previous Search Result | `Shift+F4` | Search session |
| `search.backToResults` | Show Project Search Results | `Ctrl+Shift+F` | Search session |
| `terminal.sessionSettings` | Terminal Session Settings… | none | Active session |
| `terminal.newWithProfile` | New Session with Profile… | none | Terminal |
| `editor.toggleComment` | Toggle Comment | `Ctrl+/` | Editor |
| `editor.toggleMarkdownPreview` | Toggle Markdown Preview | `Ctrl+Shift+V` | Markdown |
| `editor.foldToggle` | Toggle Fold | `Ctrl+Alt+[` | Editor |
| `editor.foldAll` | Fold All | `Ctrl+Alt+0` | Editor |
| `editor.unfoldAll` | Unfold All | `Ctrl+Alt+Shift+0` | Editor |
| `editor.addCursorAbove` | Add Cursor Above | `Ctrl+Alt+Up` | Editor |
| `editor.addCursorBelow` | Add Cursor Below | `Ctrl+Alt+Down` | Editor |
| `editor.selectNextOccurrence` | Select Next Occurrence | `Ctrl+D` | Editor |
| `view.imageZoomIn` | Image: Zoom In | `Ctrl+Alt+=` | Image tab |
| `view.imageZoomOut` | Image: Zoom Out | `Ctrl+Alt+-` | Image tab |
| `view.imageFit` | Image: Fit to Window | `Ctrl+Alt+0` | Image tab |
| `view.imageActual` | Image: Actual Size | `Ctrl+Alt+Shift+0` | Image tab |
| `git.resolveConflicts` | Resolve Conflicts… | none | Repo with conflicts |
| `git.toggleBlame` | Toggle Inline Blame | none | Git file |
| `editor.fixRuff` | Fix Safe Ruff Problems | none | Python file |

All new commands must be registered in `CommandRegistry`, appear in the command palette, expose a
disabled reason where applicable, and use the same action objects as menus and context menus.

Shortcut conflicts to resolve in the command work (v1.0.0 bindings are already registered):
`Ctrl+D` is `terminal.splitRight`, so `editor.selectNextOccurrence` must be scoped to editor focus
and not silently shadow terminal splitting; `Ctrl+Shift+V` (Markdown preview) and `Ctrl+Shift+H`
(Replace in Project) likewise need explicit conflict tests. Commands pressed while the terminal has
focus must be evaluated against the terminal key pass-through rules in `N4`.

## Appendix D — Verification fixtures and scripts

Fixtures generated under `/tmp`, never committed:

- `rot-large-5mib.txt` — 5 MiB of mixed text lines.
- `rot-large-source.py` — 5 MiB Python-like text for highlighter measurement.
- `rot-50k/` — 50,000 small files spread across nested directories, with a `.gitignore`.
- `rot-nested-terminal/` — a project with three saved cwds.
- `rot-conflict/` — a real temporary Git repository with a merge conflict.
- `rot-bash-home/` — a temporary `HOME` with `.bash_profile`/`.bashrc` for integration tests.

Scripts:

- `scripts/verify_all.sh` — pytest, Ruff, formatting policy, wheel build.
- `scripts/check_theme_contrast.py` — WCAG contrast table and failure exit.
- `scripts/bench_startup.py` — packaged/development startup measurement.
- `scripts/bench_editor.py` — 1 MiB and 5 MiB open/typing measurement.
- `scripts/bench_quick_open.py` — cached 50k index latency.
- `scripts/bench_terminal.py` — bounded output and replay measurement.

Each script prints a machine-readable summary and a human-readable table. Results go into
`docs/PERFORMANCE.md` with hardware and macOS version.

---

## Appendix E — Definition of done for every slice

A slice is complete only when all of the following are true:

- The behavior is implemented, not stubbed or hidden behind a dead control.
- The failure path (cancel, permission error, missing tool, malformed state) is implemented and
  tested.
- Dirty-state and data-safety implications are tested where relevant.
- Keyboard and accessibility behavior is defined and checked.
- Persistence is migrated, validated, and tested where relevant.
- Logs identify actionable failures without logging secrets.
- `scripts/verify_all.sh` passes.
- Documentation, screenshots, and decision records are updated.
- The completion report lists commands run, actual results, manual checks, known limitations, and
  follow-up risks.

**Guiding rule for this stage:** finish the workspace before widening it. A smaller set of
restorable, keyboard-accessible, measurable features is worth more than a longer feature list that
cannot be trusted.
