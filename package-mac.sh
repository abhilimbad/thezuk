#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
arch=$(uname -m)
case "$arch" in
  arm64) model=Apple-Silicon ;;
  x86_64) model=Intel ;;
  *) exit 1 ;;
esac

bash "Build thezuk.command"
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -v
app=dist/thezuk.app
lipo "$app/Contents/MacOS/thezuk" -verify_arch "$arch"
stage=$(mktemp -d)
ditto "$app" "$stage/thezuk.app"
ln -s /Applications "$stage/Applications"
dmg="dist/thezuk-$model.dmg"
hdiutil create -ov -fs HFS+ -volname thezuk -srcfolder "$stage" -format UDZO "$dmg"
hdiutil verify "$dmg"
mount=$(mktemp -d)
hdiutil attach "$dmg" -readonly -nobrowse -mountpoint "$mount"
trap 'hdiutil detach "$mount"' EXIT
test -L "$mount/Applications"
test -s "$mount/thezuk.app/Contents/Resources/Licenses/thezuk.txt"
codesign --verify --deep --strict "$mount/thezuk.app"
"$mount/thezuk.app/Contents/MacOS/thezuk" --smoke-test
shasum -a 256 "$dmg"
