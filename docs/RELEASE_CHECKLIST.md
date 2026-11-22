# Release Checklist — v0.2.0

Record the environment and result for every item. Do not mark a step complete without the observed
result. Status as of 2026-11-18 is noted where it was actually performed.

## Automated gates

- [x] `PYTHONPATH=src QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` — 175 passed.
- [x] `.venv/bin/python -m ruff check --select E,F,I src tests` — clean.
- [x] `./scripts/build_macos_app.sh` — bundle built; `verify_bundle.sh` passed.
- [x] `./scripts/build_dmg.sh` — DMG built; `hdiutil verify` valid.
- [x] DMG mounted read-only; contains `Rama Open Terminal.app` and an `/Applications` link; bundle
      version reads 0.2.0.
- [x] `SHA256SUMS` generated in `dist/` for the DMG.
- [x] Frozen app launch in offscreen mode with terminal visible — project window opened, startup
      logged, WebEngine helper started.
- [ ] `./scripts/sign_and_notarize.sh` with a Developer ID certificate and notary profile.
- [ ] `codesign --verify --deep --strict` and `spctl --assess` on the final signed artifacts.
- [x] LGPL relinking test: same-version `QtCore` replacement in a bundle copy, re-signed ad hoc,
      relaunched, and logged startup complete.
- [ ] Repeat the relinking test against the final Developer ID-signed artifacts with a modified
      Qt build.

## Install and offline

- [ ] Install on a clean supported Mac with no Python, developer tools, ripgrep, Git, or Ruff.
- [ ] Launch from `/Applications` with the network disconnected.
- [ ] Confirm first-run window, terminal prompt, editor save, search fallback message, Git disabled
      reason, and Settings availability rows.
- [ ] Confirm Reopen and Open Recent after a relaunch.
- [ ] Confirm logs, About, and notices are reachable and notices contain the license texts.
- [ ] Uninstall by moving the app to Trash; confirm no privileged files were installed.

## Data safety

- [ ] Trash an open clean file, an open dirty file, and a folder; Cancel must be the default where
      discarding is possible.
- [ ] Close a window with a running command; confirm cancellation keeps the window open.
- [ ] Quit with unsaved edits; relaunch and confirm hot-exit recovery.
- [ ] Corrupt `settings.json`, `session.json`, and recovery data; confirm backups and defaults.
- [ ] Make a path outside the project reachable by symlink and confirm it is rejected.
- [ ] Force-quit while a Git operation and a project search are running; confirm no editor content is
      lost and no orphan processes remain.

## Core workflows

- [ ] Open, edit, save, reload, rename, and trash files with encoding/CRLF preserved.
- [ ] Run every command through its menu item, shortcut, palette entry, and context menu.
- [ ] Resolve a keybinding conflict, restart, and confirm the override persisted.
- [ ] Switch every theme with edits and terminals open; confirm nothing reloads or loses state.
- [ ] Split terminals right and down, pop out and re-dock, search scrollback, and open links.
- [ ] Run project search and replace; cancel a long search.
- [ ] Stage, unstage, commit, push, pull `--ff-only`, switch/create branches, and discard changes.

## Accessibility and macOS integration

- [ ] Keyboard-only pass through every core workflow.
- [ ] VoiceOver pass over menus, settings, editor, terminal, palette, and dialogs.
- [ ] Contrast check in every theme for text, disabled states, Git tones, and focus rings.
- [ ] Focus order and focus visibility in the drawer, editor, terminal, and settings.
- [ ] Reduce Motion, Reduce Transparency, and Increase Contrast settings.
- [ ] Full-screen, Spaces, multiple displays, display reconnect, and Dock menu behavior.
- [ ] Terminal key pass-through for `Ctrl` combinations while a shell is focused.

## Performance

Record the machine, macOS version, and measurement method.

- [ ] Cold start to interactive window, packaged: target < 2.0 s.
- [ ] New terminal tab after warm-up: target < 150 ms.
- [ ] Open 1 MiB file: target < 150 ms. Open 5 MiB file: target < 1 s.
- [ ] Quick Open first result with a cached 50k-file repository: target < 100 ms.
- [ ] Project search cancellation updates within 100 ms and kills the child.
- [ ] Sustained terminal output keeps the UI responsive with bounded memory.
- [ ] Idle CPU target < 1%.
- [ ] Memory per project window target < 350 MiB.

## Release artifacts

- [ ] `docs/RELEASE_NOTES-v0.2.0.md` reviewed and dated.
- [ ] `docs/THIRD_PARTY_NOTICES.md` and `docs/licenses/` match the actual bundle.
- [ ] `uv.lock` committed; dependency versions recorded.
- [ ] DMG signed, notarized, stapled, and verified on a clean Mac.
- [ ] SHA-256 checksums published with the DMG.
- [ ] Known limitations published with the release notes.
