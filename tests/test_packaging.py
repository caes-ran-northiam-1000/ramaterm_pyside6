import plistlib
import subprocess
import tomllib
from pathlib import Path

from rot import __version__

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_consistent_across_packaging_inputs():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == "1.0.0"
    assert __version__ == project["project"]["version"]
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == __version__


def test_spec_bundles_assets_notices_and_versions():
    spec = (ROOT / "packaging" / "ramaterm.spec").read_text(encoding="utf-8")
    assert '"rot/web"' in spec
    assert '"notices"' in spec
    assert '"notices/licenses"' in spec
    assert "com.ramaopenterminal.app" in spec
    assert "packaging" in spec and "icon.icns" in spec
    assert (ROOT / "packaging" / "icon.icns").is_file()
    assert (ROOT / "packaging" / "icon.png").is_file()
    assert "QtWebEngineCore.framework" in spec
    assert "Versions" in spec


def test_entitlements_cover_hardened_webengine():
    with (ROOT / "packaging" / "entitlements.plist").open("rb") as handle:
        entitlements = plistlib.load(handle)
    assert entitlements["com.apple.security.cs.allow-jit"] is True
    assert entitlements["com.apple.security.cs.allow-unsigned-executable-memory"] is True
    assert entitlements["com.apple.security.cs.disable-library-validation"] is True


def test_license_inventory_has_full_texts_for_bundled_components():
    notices = (ROOT / "docs" / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    expected = {
        "LGPL-3.0.txt",
        "GPL-3.0.txt",
        "CPython-PSF.txt",
        "PyInstaller-bootloader-GPL-exception.txt",
        "Pygments-BSD-2-Clause.txt",
        "send2trash-BSD-3-Clause.txt",
        "ptyprocess-ISC.txt",
        "xterm-MIT.txt",
        "addon-fit-MIT.txt",
    }
    licenses = ROOT / "docs" / "licenses"
    assert expected == {path.name for path in licenses.iterdir() if path.is_file()}
    for component in ("Qt", "PySide6", "CPython", "PyInstaller", "xterm.js", "ripgrep"):
        assert component in notices
    assert "docs/licenses/" in notices


def test_release_scripts_parse_and_signing_requires_credentials():
    scripts = [
        ROOT / "scripts" / "build_macos_app.sh",
        ROOT / "scripts" / "build_dmg.sh",
        ROOT / "scripts" / "make_icon.sh",
        ROOT / "scripts" / "sign_and_notarize.sh",
        ROOT / "scripts" / "verify_bundle.sh",
    ]
    for script in scripts:
        assert script.stat().st_mode & 0o111
        subprocess.run(["sh", "-n", str(script)], check=True)

    result = subprocess.run(
        ["sh", str(ROOT / "scripts" / "sign_and_notarize.sh")],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 2
    assert "CODESIGN_IDENTITY" in result.stderr
    assert "NOTARY_PROFILE" in result.stderr
