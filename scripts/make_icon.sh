#!/bin/sh
# Regenerate packaging/icon.icns from the 1024px source PNG.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
SOURCE="$ROOT/packaging/icon.png"
TARGET="$ROOT/packaging/icon.icns"
STAGE=$(mktemp -d "${TMPDIR:-/tmp}/rot-icon.XXXXXX")
ICONSET="$STAGE/AppIcon.iconset"
trap 'rm -rf "$STAGE"' EXIT HUP INT TERM

[ -f "$SOURCE" ] || {
    echo "make_icon: missing $SOURCE" >&2
    exit 1
}

mkdir -p "$ICONSET"
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" "$SOURCE" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
    sips -z $((size * 2)) $((size * 2)) "$SOURCE" \
        --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done

iconutil -c icns "$ICONSET" -o "$TARGET"
echo "make_icon: $TARGET"
