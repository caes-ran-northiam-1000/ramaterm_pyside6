#!/bin/sh
# Build the unsigned, directory-mode macOS app bundle.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

if [ ! -x "$ROOT/.venv/bin/python" ]; then
    echo "No .venv found; creating it with uv sync --all-groups" >&2
    uv sync --all-groups
fi

rm -rf "$ROOT/build/pyinstaller" "$ROOT/dist"
"$ROOT/scripts/make_icon.sh"
"$ROOT/.venv/bin/python" -m PyInstaller \
    --noconfirm \
    --clean \
    --distpath "$ROOT/dist" \
    --workpath "$ROOT/build/pyinstaller" \
    "$ROOT/packaging/ramaterm.spec"

# The spec relocates WebEngine helpers after BUNDLE signs; refresh the ad-hoc signature.
codesign --force --deep --sign - "$ROOT/dist/Rama Open Terminal.app"

"$ROOT/scripts/verify_bundle.sh" "$ROOT/dist/Rama Open Terminal.app"
