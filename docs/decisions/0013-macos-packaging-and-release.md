# Decision 0013: macOS packaging and release engineering

**Status:** Accepted; build verified, signing/notarization pending credentials  
**Date:** 2026-11-18

- Packaging uses PyInstaller 6.22.3 in directory mode (`onedir`) with a macOS `.app` bundle, not a
  onefile executable. Directory mode keeps Qt and PySide6 as separate dynamically linked binaries so
  LGPL relinking remains possible, keeps the WebEngine helper inspectable, and starts faster than a
  self-extracting onefile build. The pinned versions come from `pyproject.toml`/`uv.lock`; the
  project version and bundle version both read `0.2.0` from `pyproject.toml`.
- `packaging/ramaterm.spec` bundles `src/rot/web` at `rot/web`, `docs/THIRD_PARTY_NOTICES.md`,
  `docs/LGPL-COMPLIANCE.md`, and `docs/licenses/` under a `notices` directory. The entry point is
  `packaging/rot_entry.py`, which calls the same `rot.__main__.main` used by the source launcher.
  The Info.plist sets the display name, bundle identifier `com.rama.ramaterm`, version, developer
  tools category, minimum macOS 13, and high-resolution support.
- The PySide6 6.12 wheel places `QtWebEngineProcess.app` under
  `QtWebEngineCore.framework/Versions/Resources/Helpers` instead of the canonical `Versions/A`
  location that Qt resolves through `Versions/Current`. PyInstaller preserves that layout, so the
  first frozen launch failed with "could not find QtWebEngineProcess". The spec moves the helper
  and resources into `Versions/A` after `BUNDLE`, and the build script refreshes the ad-hoc
  signature. This workaround is tied to the tested PySide6 wheel and must be re-checked when the
  Qt/PySide6 versions change.
- `scripts/build_macos_app.sh` builds the app, re-signs ad hoc, and runs
  `scripts/verify_bundle.sh`. Verification checks the bundle identifier, executable, web assets,
  notices and license texts, dynamically linked QtWebEngine/QtCore, the helper path, WebEngine
  resources, and a frozen `--help` import smoke test. It rejects a main executable that statically
  embeds QtCore because that would block relinking.
- `scripts/build_dmg.sh` creates a compressed UDZO image with an `/Applications` shortcut and runs
  `hdiutil verify`. `scripts/sign_and_notarize.sh` requires a Developer ID identity and a stored
  `notarytool` keychain profile; it signs the app with hardened runtime and the three WebEngine-
  compatible entitlements (JIT, unsigned executable memory, library validation disabled), signs the
  DMG, submits it, requires an `Accepted` status, staples and validates the ticket, and runs
  `spctl`. It does not store credentials.
- Offline operation is preserved: no runtime network calls, telemetry, or remote assets were added.
  xterm.js and its addon are vendored in `src/rot/web`. Optional ripgrep, Git, and Ruff remain
  external tools discovered on `PATH` and are not bundled.
- `docs/THIRD_PARTY_NOTICES.md` is the license inventory for bundled Qt/PySide6 (LGPLv3),
  CPython (PSF), the PyInstaller bootloader (GPLv2 with exception), ptyprocess (ISC), Pygments
  (BSD-2), send2trash (BSD-3), and xterm.js/addon-fit (MIT), plus the optional external tools.
  Full license texts are committed under `docs/licenses/` and copied into the bundle.
  `docs/LGPL-COMPLIANCE.md` documents the relinking test.
- `docs/PACKAGING.md`, `docs/RELEASE_NOTES-v0.2.0.md`, and `docs/RELEASE_CHECKLIST.md` define the
  repeatable release process, manual audits, performance budgets, and known limitations.
- Verification: the arm64 bundle is 518 MB and the DMG is 227 MB; `verify_bundle.sh` and
  `hdiutil verify` pass; the frozen app starts offline in Qt offscreen mode, opens a project
  window, reports startup complete, and starts the WebEngine helper when the terminal is visible.
  Replacing `QtCore` with the same-version binary in a bundle copy, re-signing ad hoc, and
  relaunching also succeeded. Developer ID signing, notarization, stapling, clean-machine
  installation, and a modified-Qt relinking test were not run because no certificate, notary
  profile, or second Qt build is available in this environment.
