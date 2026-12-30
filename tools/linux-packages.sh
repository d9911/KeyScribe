#!/bin/sh
# Compilers, libraries and packaging tools for Ubuntu 22.04 and later. Run with sudo.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends \
    build-essential pkg-config curl ca-certificates git \
    libx11-dev libxi-dev libxtst-dev libxrandr-dev libxcursor-dev libxinerama-dev \
    libxkbcommon-dev libxkbcommon-x11-dev libxcb-xkb1 \
    libgl1-mesa-dev libegl1-mesa-dev libwayland-dev \
    libxcb-render0-dev libxcb-shape0-dev libxcb-xfixes0-dev \
    dpkg-dev rpm libarchive-tools zstd squashfs-tools xdg-utils desktop-file-utils
# The packager needs Python 3.11; Ubuntu 22.04 has it under its own name.
python3 -c 'import tomllib' 2>/dev/null || apt-get install -y --no-install-recommends python3.11
