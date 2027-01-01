#!/bin/sh
set -eu
cd "$(dirname "$0")"
root="$PWD"
mkdir -p build
stage="$(mktemp -d "${TMPDIR:-/tmp}/TokenTracker.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
app="$stage/Token Tracker.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
(cd "$stage" && swift "$root/icon.swift")
iconutil -c icns "$stage/Tracker.iconset" -o "$app/Contents/Resources/Tracker.icns"
cp "$stage/Tracker.iconset/icon_128x128.png" "$app/Contents/Resources/Tracker.png"
cp Info.plist "$app/Contents/"
cp pulse.py demo.py view.html LICENSE "$app/Contents/Resources/"
compile() {
    swiftc -target "$1-apple-macosx13.0" main.swift -o "$stage/$1"
}
if [ "${1:-}" = "--universal" ]; then
    compile arm64
    compile x86_64
    lipo -create "$stage/arm64" "$stage/x86_64" -output "$app/Contents/MacOS/TokenTracker"
else
    compile "$(uname -m)"
    cp "$stage/$(uname -m)" "$app/Contents/MacOS/TokenTracker"
fi
# Strip extended attributes, including Finder metadata, before signing.
ditto --norsrc --noextattr "$app" "$stage/clean.app"
app="$stage/clean.app"
xattr -cr "$app"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
if [ -e "build/Token Tracker.app" ]; then mv "build/Token Tracker.app" "$stage/previous.app"; fi
ditto --norsrc --noextattr "$app" "build/Token Tracker.app"
codesign --verify --strict "build/Token Tracker.app"
