#!/bin/sh
# Build a compressed DMG containing the app and an Applications shortcut.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
APP=${1:-"$ROOT/dist/Rama Open Terminal.app"}
[ -d "$APP" ] || {
    echo "build_dmg: build the app first with scripts/build_macos_app.sh" >&2
    exit 1
}

VERSION=$("$ROOT/.venv/bin/python" -c \
    'import pathlib, tomllib; print(tomllib.loads(pathlib.Path("pyproject.toml").read_text())["project"]["version"])')
DMG=${2:-"$ROOT/dist/Rama Open Terminal $VERSION.dmg"}
STAGE=$(mktemp -d "${TMPDIR:-/tmp}/rot-dmg.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT HUP INT TERM

ditto "$APP" "$STAGE/Rama Open Terminal.app"
ln -s /Applications "$STAGE/Applications"

rm -f "$DMG"
hdiutil create \
    -volname "Rama Open Terminal" \
    -srcfolder "$STAGE" \
    -ov \
    -format UDZO \
    "$DMG"
hdiutil verify "$DMG"

echo "build_dmg: $DMG"
