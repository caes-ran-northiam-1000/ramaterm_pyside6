# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir + macOS .app bundle specification."""

import shutil
import tomllib
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
APP_NAME = "Rama Open Terminal"
BUNDLE_ID = "com.ramaopenterminal.app"

project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
VERSION = project["project"]["version"]

datas = [
    (str(ROOT / "src" / "rot" / "web"), "rot/web"),
    (str(ROOT / "docs" / "THIRD_PARTY_NOTICES.md"), "notices"),
    (str(ROOT / "docs" / "LGPL-COMPLIANCE.md"), "notices"),
    (str(ROOT / "docs" / "licenses"), "notices/licenses"),
]

a = Analysis(
    [str(ROOT / "packaging" / "rot_entry.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=["rot", "pyterm"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)
app = BUNDLE(
    coll,
    name=f"{APP_NAME}.app",
    icon=str(ROOT / "packaging" / "icon.icns"),
    bundle_identifier=BUNDLE_ID,
    info_plist={
        "CFBundleDisplayName": APP_NAME,
        "CFBundleName": APP_NAME,
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleDevelopmentRegion": "en",
        "CFBundlePackageType": "APPL",
        "LSApplicationCategoryType": "public.app-category.developer-tools",
        "LSMinimumSystemVersion": "13.0",
        "NSHighResolutionCapable": True,
    },
)

# PyInstaller places this PySide6 wheel's WebEngine helper and resources under
# Versions/Resources instead of Versions/A, but Qt resolves them through
# Versions/Current. Move them into the canonical version directory.
framework = (
    ROOT
    / "dist"
    / f"{APP_NAME}.app"
    / "Contents"
    / "Frameworks"
    / "PySide6"
    / "Qt"
    / "lib"
    / "QtWebEngineCore.framework"
)
misplaced = framework / "Versions" / "Resources"
current = framework / "Versions" / "A"
if misplaced.is_dir():
    helpers = misplaced / "Helpers"
    if helpers.is_dir() and not (current / "Helpers").exists():
        shutil.move(str(helpers), str(current / "Helpers"))
    resources = misplaced / "Resources"
    if resources.is_dir():
        shutil.copytree(resources, current / "Resources", dirs_exist_ok=True)
        shutil.rmtree(resources)
    if not any(misplaced.iterdir()):
        misplaced.rmdir()

