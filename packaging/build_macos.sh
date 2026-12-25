#!/usr/bin/env bash
# Build SpectraFind.app and SpectraFind-macOS.dmg (Apple Silicon). Run from the project root in a Python 3.12 venv:
#   pip install -r requirement.txt pyinstaller && bash packaging/build_macos.sh
# Signing and notarisation (needs an Apple Developer ID; removes macOS's "Apple could not verify SpectraFind is
# free of malware" warning): set MACOS_SIGN_IDENTITY ("Developer ID Application: ..."), and for notarisation
# APPLE_ID, APPLE_TEAM_ID, APPLE_APP_PASSWORD (an app-specific password). Without them the app is ad-hoc signed
# and users must allow it once in System Settings > Privacy & Security > Open Anyway.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${SPECTRAFIND_VERSION:-3.18.0}"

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

ENTITLEMENTS=packaging/macos/entitlements.plist
notarise() {   # notarise <file>: submit to Apple, wait, and fail with Apple's log if it is not accepted
  local out id
  out=$(xcrun notarytool submit "$1" --apple-id "$APPLE_ID" --team-id "$APPLE_TEAM_ID" \
        --password "$APPLE_APP_PASSWORD" --wait --output-format json)
  echo "$out"
  id=$(echo "$out" | python -c "import json,sys; print(json.load(sys.stdin)['id'])")
  if ! echo "$out" | grep -q '"status" *: *"Accepted"'; then
    xcrun notarytool log "$id" --apple-id "$APPLE_ID" --team-id "$APPLE_TEAM_ID" --password "$APPLE_APP_PASSWORD"
    echo "Notarisation of $1 was not accepted" >&2; exit 1
  fi
}

if [[ -n "${MACOS_SIGN_IDENTITY:-}" ]]; then
  # Sign inside-out (every library and executable first, then the app), with the hardened runtime and a
  # secure timestamp, as notarisation requires. --deep is not used: Apple deprecates it for signing.
  find "$APP/Contents" -type f \( -name "*.dylib" -o -name "*.so" -o -perm -u+x \) -print0 |
    while IFS= read -r -d '' f; do
      if file -b "$f" | grep -q "Mach-O"; then
        codesign --force --options runtime --timestamp --entitlements "$ENTITLEMENTS" -s "$MACOS_SIGN_IDENTITY" "$f"
      fi
    done
  codesign --force --options runtime --timestamp --entitlements "$ENTITLEMENTS" -s "$MACOS_SIGN_IDENTITY" "$APP"
  codesign --verify --strict --deep --verbose=2 "$APP"
  if [[ -n "${APPLE_ID:-}" ]]; then
    # Notarise and staple the app itself, so it opens without a warning even offline after leaving the dmg.
    ditto -c -k --keepParent "$APP" dist/SpectraFind-notarise.zip
    notarise dist/SpectraFind-notarise.zip
    rm dist/SpectraFind-notarise.zip
    xcrun stapler staple "$APP"
  fi
else
  codesign --force --deep -s - "$APP"
fi

STAGE=$(mktemp -d); cp -R "$APP" "$STAGE/"; ln -s /Applications "$STAGE/Applications"
rm -f dist/SpectraFind-macOS.dmg
hdiutil create -volname "SpectraFind $VERSION" -srcfolder "$STAGE" -ov -format UDZO dist/SpectraFind-macOS.dmg >/dev/null

if [[ -n "${MACOS_SIGN_IDENTITY:-}" ]]; then
  codesign --force --timestamp -s "$MACOS_SIGN_IDENTITY" dist/SpectraFind-macOS.dmg
  if [[ -n "${APPLE_ID:-}" ]]; then
    notarise dist/SpectraFind-macOS.dmg
    xcrun stapler staple dist/SpectraFind-macOS.dmg
    # Gatekeeper's own verdict, as a downloaded copy would get it
    spctl --assess --type open --context context:primary-signature --verbose=2 dist/SpectraFind-macOS.dmg
    spctl --assess --type execute --verbose=2 "$APP"
  fi
fi
echo "Built dist/SpectraFind-macOS.dmg"
