# Packaging Rama Open Terminal

## Prerequisites

- macOS 13 or later on Apple silicon (the tested build is arm64).
- Xcode Command Line Tools (`xcode-select --install`) for `codesign`, `hdiutil`, and `spctl`.
- `uv` and the project virtualenv: `uv sync --all-groups`.
- A CPython 3.11+ interpreter. Release builds should use a standard PSF CPython distribution. The
  local build used an Anaconda-packaged CPython 3.14.6; its redistribution terms must be reviewed
  before publishing that specific binary.
- For signing: a **Developer ID Application** certificate in the login keychain.
- For notarization: an Apple ID, team ID, and an app-specific password stored once with
  `xcrun notarytool store-credentials <profile> --apple-id ... --team-id ... --password ...`.

## Build the app

```sh
./scripts/build_macos_app.sh
```

Output: `dist/Rama Open Terminal.app` (PyInstaller onedir bundle). The script builds from
`packaging/ramaterm.spec`, relocates the Qt WebEngine helper into the framework path Qt expects,
refreshes the ad-hoc signature, and runs `scripts/verify_bundle.sh`.

Verified on 2026-11-18: the bundle is 518 MB, `verify_bundle.sh` passes, and the frozen binary
starts offline in Qt offscreen mode, opens the project window, and logs
`Startup complete`. With the terminal visible, the web engine and helper process start; Chromium
prints GPU/Skia errors under the offscreen platform, which is expected without a display.

## Build the DMG

```sh
./scripts/build_dmg.sh
```

Output: `dist/Rama Open Terminal 1.0.0.dmg`, compressed UDZO, verified by `hdiutil verify`. The
image contains the app and an `/Applications` shortcut. Verified build size: 227 MB. The final
image was mounted read-only, its bundle reported version 1.0.0, and its SHA-256 is written to
`dist/SHA256SUMS`.

## Sign and notarize

```sh
export CODESIGN_IDENTITY="Developer ID Application: Example Corp (TEAMID)"
export NOTARY_PROFILE="rot-notary"
./scripts/sign_and_notarize.sh
```

The script signs the app with hardened runtime and `packaging/entitlements.plist`, rebuilds and
signs the DMG, submits it with `notarytool --wait`, checks for `Accepted`, staples and validates the
ticket, and runs `spctl --assess`. It does not store or echo credentials. Without the two
environment variables it exits with status 2.

These steps have **not** been executed for this build because no Developer ID certificate or
notarization profile is available in this environment. They must be completed and recorded on the
release machine.

## Verify a release

1. `./scripts/verify_bundle.sh` must pass.
2. Mount the DMG, drag the app to `/Applications`, and eject.
3. On a clean supported Mac with no developer tools, launch from `/Applications` with the network
   disconnected. A project window must open; editor, terminal, search, Git, settings, and menus must
   work. Ripgrep, Git, and Ruff may be absent; the app must report that and keep working.
4. Run the tests in `docs/RELEASE_CHECKLIST.md` and record results.
5. Perform the LGPL relinking test in `docs/LGPL-COMPLIANCE.md` against a copy of the bundle. The
   same-version QtCore replacement test passed locally on 2026-11-18; repeat it on the signed
   release artifacts with a modified Qt build.

## Notes and troubleshooting

- The PySide6 6.12 wheel places `QtWebEngineProcess` and WebEngine resources under
  `QtWebEngineCore.framework/Versions/Resources`. Qt resolves them through `Versions/Current`, so
  the spec moves them into `Versions/A` after `BUNDLE`. Removing that step breaks terminal startup
  with "could not find QtWebEngineProcess".
- PyInstaller signs the `.app` before the spec's relocation. `build_macos_app.sh` re-signs ad hoc;
  `sign_and_notarize.sh` applies the Developer ID signature afterwards.
- Do not add runtime network calls or remote assets for packaging. xterm.js is vendored in
  `src/rot/web` and copied into `rot/web` inside the bundle.
- The app writes settings, sessions, and recovery files under `~/Library/Application Support/ROT`
  and logs under `~/Library/Logs/Rama Open Terminal`.
