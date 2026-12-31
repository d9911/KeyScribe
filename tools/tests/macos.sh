#!/bin/sh
# Tries every file for macOS, disk images and archives: the signature and the window. macos.sh FOLDER
set -eu
folder=$(CDPATH='' cd -- "$1" && pwd)
scratch=$(mktemp -d)
trap 'hdiutil detach "$scratch/disk" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT HUP INT TERM
app=$scratch/Keyscribe.app
program=$app/Contents/MacOS/keyscribe

# Every file is tried, so one start shows everything that is wrong.
tried=0
failed=
attempt() {
    tried=$((tried + 1))
    echo "== ${2##*/}"
    # "set -e" does not work inside a condition, so each try is a shell of its own.
    set +e
    (set -e; "$1" "$2")
    code=$?
    set -e
    [ "$code" -eq 0 ] || { echo "FAILED: ${2##*/}" >&2; failed="$failed ${2##*/}"; }
    hdiutil detach "$scratch/disk" >/dev/null 2>&1 || true
    rm -rf "$app"
}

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
}

disk_image() {
    hdiutil verify "$1"
    mkdir -p "$scratch/disk"
    hdiutil attach "$1" -nobrowse -readonly -mountpoint "$scratch/disk"
    [ "$(readlink "$scratch/disk/Applications")" = /Applications ]
    cp -R "$scratch/disk/Keyscribe.app" "$scratch"
    hdiutil detach "$scratch/disk"
    check
}

archive() {
    ditto -x -k "$1" "$scratch"
    check
}

for file in "$folder"/*.dmg; do attempt disk_image "$file"; done
for file in "$folder"/*-macos-*.zip; do attempt archive "$file"; done
[ -z "$failed" ] || { echo "Failed:$failed" >&2; exit 1; }
[ "$tried" -eq 6 ] || { echo "Expected 6 files for macOS, found $tried" >&2; exit 1; }
echo "OK: $tried files for macOS."
