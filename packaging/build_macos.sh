#!/usr/bin/env bash
# Build SpectraFind.app and SpectraFind-macOS.dmg (Apple Silicon). Run from the project root in a Python 3.12 venv:
#   pip install -r requirement.txt pyinstaller && bash packaging/build_macos.sh
# Optional signing/notarisation (needs an Apple Developer ID): set MACOS_SIGN_IDENTITY, and for notarisation
# APPLE_ID, APPLE_TEAM_ID, APPLE_APP_PASSWORD. Without them the app is ad-hoc signed and macOS asks users to
# confirm it the first time (right-click > Open).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${SPECTRAFIND_VERSION:-3.16.0}"

# icon: LOGO.png -> SpectraFind.icns, with Pillow (iconutil on newer macOS rejects some icon sets)
mkdir -p packaging/macos
python - <<'PY' || echo "warning: icon not generated; the app will use the default icon"
from PIL import Image
img = Image.open("LOGO.png").convert("RGBA")
side = max(img.size)
square = Image.new("RGBA", (side, side), (255, 255, 255, 0))
square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
square.resize((1024, 1024), Image.LANCZOS).save(
    "packaging/macos/SpectraFind.icns", sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
print("icon: packaging/macos/SpectraFind.icns")
PY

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
