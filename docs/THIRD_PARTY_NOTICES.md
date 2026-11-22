# Third-Party Notices

Rama Open Terminal bundles the following components in its macOS application bundle.
License texts are in `docs/licenses/` and are copied into the bundle's `notices` directory.

| Component | Version | License | Distribution |
| --- | --- | --- | --- |
| Qt 6 (Core, Gui, Widgets, Network, Qml, WebChannel, WebEngine and their frameworks) | 6.12.0 | LGPL-3.0 (or GPL-3.0/commercial from Qt) | Bundled as dynamically linked frameworks |
| PySide6 (PySide6, PySide6_Essentials, PySide6_Addons, PySide6_WebEngine) | 6.12.0 | LGPL-3.0 (or GPL-3.0/commercial from Qt) | Bundled as dynamically linked Python extensions |
| CPython | 3.14.6 | PSF License Agreement | Bundled runtime |
| PyInstaller bootloader | 6.22.3 | GPL-2.0-or-later with the PyInstaller bootloader exception | Bundled in the launcher |
| ptyprocess | 0.7.0 | ISC | Bundled |
| Pygments | 2.21.0 | BSD-2-Clause | Bundled |
| Send2Trash | 2.2.0 | BSD-3-Clause | Bundled |
| xterm.js | 5.5.0 | MIT | Bundled |
| @xterm/addon-fit | 0.10.0 | MIT | Bundled |

Qt WebEngine embeds Chromium and its third-party components. Those components are covered by
their own licenses, included in the Qt WebEngine distribution and in the generated bundle; see
the Qt WebEngine license documentation at <https://doc.qt.io/qt-6/qtwebengine-licensing.html>.

## Optional external tools

These programs are discovered on `PATH` at runtime and are **not** bundled, copied, or modified by
Rama Open Terminal. Users install them independently under their own licenses:

| Tool | License | Use |
| --- | --- | --- |
| ripgrep (`rg`) | MIT or Unlicense (dual) | Project search and Quick Open index; directory walk fallback when absent |
| Git (`git`) | GPL-2.0 | Git status, staging, commits, branches, push/pull; invoked with argument arrays |
| Ruff (`ruff`) | MIT | Optional Python diagnostics and format-on-save |

## Development-only dependencies

pytest, pytest-qt, Ruff, PyInstaller, and the build toolchain are used to test and build the app and
are not part of the shipped user-facing application except for the PyInstaller bootloader noted
above.

## Source and relinking

Rama Open Terminal's own source is in this repository. The LGPL components are dynamically linked
so they can be replaced. See `docs/LGPL-COMPLIANCE.md` for the relinking procedure and
`docs/PACKAGING.md` for reproducing a signed release bundle.
