#!/bin/sh
# Builds the files for every system into build. Windows and Linux are built in Docker.
exec sh "$(dirname -- "$0")/../tools/unix.sh" all "$@"
