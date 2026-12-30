#!/bin/sh
# Tries every file for macOS, disk images and archives: the signature and the window. macos.sh FOLDER
set -eu
folder=$(CDPATH='' cd -- "$1" && pwd)
scratch=$(mktemp -d)
trap 'hdiutil detach "$scratch/disk" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT HUP INT TERM
app=$scratch/Keyscribe.app
program=$app/Contents/MacOS/keyscribe

check() {
    codesign --verify --deep --strict --verbose=2 "$app"
    # A Mac with Intel cannot start a program for Apple silicon.
    if lipo "$program" -verify_arch "$(uname -m)"; then
        "$program" &
        window=$!
        sleep 8
        kill -0 "$window" || { echo "The window closed by itself" >&2; exit 1; }
        kill "$window"
        wait "$window" 2>/dev/null || true
    fi
    rm -rf "$app"
    count=$((count + 1))
}

count=0
for image in "$folder"/*.dmg; do
    echo "== ${image##*/}"
    hdiutil verify "$image"
    mkdir -p "$scratch/disk"
    hdiutil attach "$image" -nobrowse -readonly -mountpoint "$scratch/disk"
    [ "$(readlink "$scratch/disk/Applications")" = /Applications ]
    cp -R "$scratch/disk/Keyscribe.app" "$scratch"
    hdiutil detach "$scratch/disk"
    check
done
for archive in "$folder"/*-macos-*.zip; do
    echo "== ${archive##*/}"
    ditto -x -k "$archive" "$scratch"
    check
done
[ "$count" -eq 6 ] || { echo "Expected 6 files for macOS, found $count" >&2; exit 1; }
echo "OK: $count files for macOS."
