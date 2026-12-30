#!/bin/sh
# Builds the application and opens it.
exec sh "$(dirname -- "$0")/../tools/unix.sh" start "$@"
