# Tools for building the Linux and Windows packages on any computer with Docker.
# The build context is the tools folder.
# Linux packages work on systems with the same glibc as in this image or a newer one.
FROM ubuntu:22.04 AS linux
ENV DEBIAN_FRONTEND=noninteractive PATH=/root/.cargo/bin:$PATH
COPY linux-packages.sh /tmp/
# The packager needs Python 3.11, which Ubuntu 22.04 keeps under its own name.
RUN sh /tmp/linux-packages.sh \
  && ln -s /usr/bin/python3.11 /usr/local/bin/python3 \
  && rm -rf /var/lib/apt/lists/*
ARG RUST
RUN curl -fsSL https://sh.rustup.rs -o /tmp/rustup.sh \
  && sh /tmp/rustup.sh -y --profile minimal --default-toolchain "$RUST" \
  && rm /tmp/rustup.sh

FROM ubuntu:24.04 AS windows
ENV DEBIAN_FRONTEND=noninteractive PATH=/root/.cargo/bin:$PATH
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
  build-essential ca-certificates curl python3 \
  nsis gcc-mingw-w64-x86-64-win32 g++-mingw-w64-x86-64-win32 binutils-mingw-w64-x86-64 \
  && rm -rf /var/lib/apt/lists/*
ARG RUST
RUN curl -fsSL https://sh.rustup.rs -o /tmp/rustup.sh \
  && sh /tmp/rustup.sh -y --profile minimal --default-toolchain "$RUST" \
  && rm /tmp/rustup.sh \
  && rustup target add x86_64-pc-windows-gnu
