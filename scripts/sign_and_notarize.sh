#!/bin/sh
# Sign, notarize, and staple the app and DMG.
#
# Required environment:
#   CODESIGN_IDENTITY  Developer ID Application identity, e.g.
#                      "Developer ID Application: Example Corp (TEAMID)"
#   NOTARY_PROFILE     Keychain profile created with:
#                      xcrun notarytool store-credentials NOTARY_PROFILE \
#                        --apple-id ... --team-id ... --password ...
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
APP="$ROOT/dist/Rama Open Terminal.app"
IDENTITY=${CODESIGN_IDENTITY:-}
PROFILE=${NOTARY_PROFILE:-}

if [ -z "$IDENTITY" ] || [ -z "$PROFILE" ]; then
    echo "sign_and_notarize: set CODESIGN_IDENTITY and NOTARY_PROFILE" >&2
    exit 2
fi
[ -d "$APP" ] || {
    echo "sign_and_notarize: build the app first with scripts/build_macos_app.sh" >&2
    exit 1
}

echo "Signing app with $IDENTITY"
codesign \
    --force \
    --deep \
    --options runtime \
    --timestamp \
    --entitlements "$ROOT/packaging/entitlements.plist" \
    --sign "$IDENTITY" \
    "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"

VERSION=$("$ROOT/.venv/bin/python" -c \
    'import pathlib, tomllib; print(tomllib.loads(pathlib.Path("pyproject.toml").read_text())["project"]["version"])')
DMG="$ROOT/dist/Rama Open Terminal $VERSION.dmg"
rm -f "$DMG"
"$ROOT/scripts/build_dmg.sh" "$APP" "$DMG"

echo "Signing DMG"
codesign --force --timestamp --sign "$IDENTITY" "$DMG"
codesign --verify --verbose=2 "$DMG"

echo "Submitting for notarization (this waits for Apple)"
RESULT=$(xcrun notarytool submit "$DMG" \
    --keychain-profile "$PROFILE" \
    --wait \
    --output-format json)
printf '%s\n' "$RESULT"
STATUS=$(printf '%s' "$RESULT" | "$ROOT/.venv/bin/python" -c \
    'import json, sys; print(json.load(sys.stdin)["status"])')
if [ "$STATUS" != "Accepted" ]; then
    echo "sign_and_notarize: notarization status: $STATUS" >&2
    exit 1
fi

xcrun stapler staple "$DMG"
xcrun stapler validate "$DMG"
spctl --assess --type open --context context:primary-signature -vv "$DMG"

echo "sign_and_notarize: signed, notarized, and stapled $DMG"
