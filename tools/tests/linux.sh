#!/bin/sh
# Installs the DEB, opens its window and the AppImage, then removes the DEB.
# For a disposable system: linux.sh FOLDER, run as root.
set -eu
folder=$(CDPATH='' cd -- "$1" && pwd)
export DEBIAN_FRONTEND=noninteractive
apt-get install -y --no-install-recommends xvfb xauth libgl1-mesa-dri "$folder"/keyscribe_*.deb
desktop-file-validate /usr/share/applications/keyscribe.desktop

opens() {
    code=0
    LIBGL_ALWAYS_SOFTWARE=1 timeout 10 xvfb-run -a "$@" || code=$?
    # 124 means that the window was still open when the time ran out.
    [ "$code" -eq 124 ] || { echo "The window closed with code $code: $*" >&2; exit 1; }
    echo "OK: the window of $1 opens."
}
opens keyscribe
# A container has no FUSE, so the image unpacks itself.
APPIMAGE_EXTRACT_AND_RUN=1 opens "$(echo "$folder"/*.AppImage)"

apt-get remove -y keyscribe
[ ! -e /opt/keyscribe ] || { echo "Files are left in /opt" >&2; exit 1; }
echo "OK: the package is removed."
