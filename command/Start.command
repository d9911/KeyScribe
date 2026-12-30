#!/bin/sh
# Opens the application, compiles it first if needed.
exec sh "$(dirname -- "$0")/../tools/unix.sh" start "$@"
