#!/bin/sh
# Verify bundle layout, assets, notices, and a frozen import smoke test.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
APP=${1:-"$ROOT/dist/Rama Open Terminal.app"}
EXE="$APP/Contents/MacOS/Rama Open Terminal"

fail() {
    echo "verify_bundle: $*" >&2
    exit 1
}

[ -d "$APP" ] || fail "missing app bundle: $APP"
[ -x "$EXE" ] || fail "missing executable: $EXE"

bundle_id=$(/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" "$APP/Contents/Info.plist")
[ "$bundle_id" = "com.ramaopenterminal.app" ] || fail "unexpected bundle identifier: $bundle_id"

find "$APP" -name terminal.html -path "*rot/web*" | grep -q . \
    || fail "terminal.html is missing from the bundle"
find "$APP" -name xterm.js | grep -q . || fail "xterm.js is missing from the bundle"
find "$APP" -name THIRD_PARTY_NOTICES.md | grep -q . \
    || fail "third-party notices are missing from the bundle"
find "$APP" -name LGPL-3.0.txt | grep -q . || fail "LGPL text is missing from the bundle"
find "$APP" -path "*notices/licenses*" -name "GPL-3.0.txt" | grep -q . \
    || fail "GPL text is missing from the bundle"

find "$APP" -name "QtWebEngineCore.framework" -o -name "libQt6WebEngineCore*.dylib" | grep -q . \
    || fail "QtWebEngine is not present as a dynamic library"
find "$APP" -name "QtCore.framework" -o -name "libQt6Core*.dylib" | grep -q . \
    || fail "QtCore is not present as a dynamic library"
find "$APP" -path "*QtWebEngineCore.framework/Versions/*/Helpers/QtWebEngineProcess.app/Contents/MacOS/QtWebEngineProcess" \
    | grep -q . || fail "QtWebEngineProcess helper is not at the framework path Qt expects"
find "$APP" -path "*QtWebEngineCore.framework/Versions/*/Resources/icudtl.dat" \
    | grep -q . || fail "WebEngine resources (icudtl.dat) are missing"
codesign --verify --deep --strict "$APP" || fail "bundle signature is invalid"

if otool -L "$EXE" | grep -q "Qt6Core\|QtCore.framework"; then
    fail "application executable statically embeds QtCore; LGPL relinking would be blocked"
fi

echo "Frozen import smoke test (--help)"
QT_QPA_PLATFORM=offscreen "$EXE" --help >/dev/null || fail "frozen executable failed to start"

echo "verify_bundle: OK ($APP)"
