#!/bin/sh
# Builds the files for Windows, macOS and Linux into build.
exec sh "$(dirname -- "$0")/../tools/unix.sh" all "$@"
