#!/bin/sh
# Formatting, Clippy and tests.
exec sh "$(dirname -- "$0")/../tools/unix.sh" check "$@"
