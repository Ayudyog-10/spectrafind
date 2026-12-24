#!/usr/bin/env bash
# Build SpectraFind.app and SpectraFind-macOS.dmg (Apple Silicon). Run from the project root in a Python 3.12 venv:
#   pip install -r requirement.txt pyinstaller && bash packaging/build_macos.sh
# Optional signing/notarisation (needs an Apple Developer ID): set MACOS_SIGN_IDENTITY, and for notarisation
# APPLE_ID, APPLE_TEAM_ID, APPLE_APP_PASSWORD. Without them the app is ad-hoc signed and macOS asks users to
# confirm it the first time (right-click > Open).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${SPECTRAFIND_VERSION:-3.16.0}"

# icon: LOGO.png -> SpectraFind.icns
ICONSET=$(mktemp -d)/SpectraFind.iconset; mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s LOGO.png --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) LOGO.png --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o packaging/macos/SpectraFind.icns

SPECTRAFIND_VERSION="$VERSION" pyinstaller --noconfirm --clean packaging/spectrafind.spec
APP=dist/SpectraFind.app

if [[ -n "${MACOS_SIGN_IDENTITY:-}" ]]; then
  codesign --force --deep --options runtime --timestamp -s "$MACOS_SIGN_IDENTITY" "$APP"
else
  codesign --force --deep -s - "$APP"
fi

STAGE=$(mktemp -d); cp -R "$APP" "$STAGE/"; ln -s /Applications "$STAGE/Applications"
rm -f dist/SpectraFind-macOS.dmg
hdiutil create -volname "SpectraFind $VERSION" -srcfolder "$STAGE" -ov -format UDZO dist/SpectraFind-macOS.dmg >/dev/null

if [[ -n "${MACOS_SIGN_IDENTITY:-}" && -n "${APPLE_ID:-}" ]]; then
  codesign -s "$MACOS_SIGN_IDENTITY" --timestamp dist/SpectraFind-macOS.dmg
  xcrun notarytool submit dist/SpectraFind-macOS.dmg --apple-id "$APPLE_ID" --team-id "$APPLE_TEAM_ID" \
    --password "$APPLE_APP_PASSWORD" --wait
  xcrun stapler staple dist/SpectraFind-macOS.dmg
fi
echo "Built dist/SpectraFind-macOS.dmg"
