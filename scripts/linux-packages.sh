#!/bin/sh
# Libraries and tools for building Keyscribe and its DEB package on Ubuntu 24.04.
set -eu
apt-get update
apt-get install -y --no-install-recommends \
    build-essential pkg-config dpkg-dev binutils xdg-utils \
    libx11-dev libxi-dev libxtst-dev libxrandr-dev libxcursor-dev libxinerama-dev \
    libxkbcommon-dev libxkbcommon-x11-dev libgl1-mesa-dev libegl1-mesa-dev \
    libwayland-dev libxcb-render0-dev libxcb-shape0-dev libxcb-xfixes0-dev libssl-dev
