#!/bin/sh
# Builds the files for this system and opens the installer.
exec sh "$(dirname -- "$0")/../tools/unix.sh" local "$@"
