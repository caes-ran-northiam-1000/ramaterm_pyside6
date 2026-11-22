# LGPL Compliance and Relinking

Rama Open Terminal uses Qt 6 and PySide6 under the LGPL-3.0. The shipped macOS bundle links them
dynamically so that a recipient can replace the Qt/PySide6 libraries with modified versions and
relink or relaunch the application without rebuilding Rama Open Terminal.

## What the bundle contains

- Qt frameworks and PySide6 extension modules are separate Mach-O dynamic libraries inside
  `Rama Open Terminal.app`. They are not statically linked into the application executable.
- The application executable and Python bytecode are separate from those libraries.
- The bundle ships the LGPL-3.0 and GPL-3.0 texts, the PySide6/Qt notices, and the other license
  texts listed in `docs/THIRD_PARTY_NOTICES.md` in its `notices` directory.

## Relinking test

Perform this on a copy of the installed bundle:

1. Copy `Rama Open Terminal.app` to a scratch directory.
2. Identify a Qt library, for example:
   `find "Rama Open Terminal.app" -name "libQt6Core*.dylib" -o -name "QtCore.framework"`.
3. Replace that library with another build of the same Qt 6.12 ABI, or rebuild Qt 6.12 and
   substitute the resulting framework directory.
4. Re-sign the modified bundle ad hoc for local testing:
   `codesign --force --deep --sign - "Rama Open Terminal.app"`.
5. Launch the bundle. It must start and open a project window; terminal and editor surfaces must
   remain usable. If the replacement is ABI-incompatible, the expected result is a dynamic linker
   error naming the replaced library, not a silent use of the original.

`scripts/verify_bundle.sh` checks that Qt/PySide6 binaries are present as dynamic libraries, that
the web assets and notices ship, and that the bundle's `Info.plist` identifies the application.
Record the performed test, Qt build, and result in the release checklist.

## Verification performed

On 2026-11-18, a copy of the arm64 `Rama Open Terminal.app` was made outside `dist/`, its
`QtCore.framework/Versions/A/QtCore` binary was replaced with the same-version Qt 6.12.0 binary
from the build environment, the copy was re-signed ad hoc (`codesign --force --deep --sign -`), and
it was relaunched with the terminal visible. The app opened the project window and logged startup
complete. This confirms the bundle does not depend on a sealed, non-replaceable Qt library. A
modified Qt build and the final Developer ID-signed release still need the same check.

## Obtaining source

Qt and PySide6 source for the exact release versions is available from
<https://download.qt.io/official_releases/QtForPython/> and <https://code.qt.io/>. The versions are
pinned in `uv.lock`. Rama Open Terminal's own corresponding source is this repository at the
release tag.
