# Tools for building the Ubuntu and Windows packages on any computer with Docker.
# The build context is the scripts folder.
FROM ubuntu:24.04 AS linux
ENV DEBIAN_FRONTEND=noninteractive PATH=/root/.cargo/bin:$PATH
COPY linux-packages.sh /tmp/
RUN sh /tmp/linux-packages.sh \
    && apt-get install -y --no-install-recommends ca-certificates curl python3 \
    && rm -rf /var/lib/apt/lists/*
ARG RUST
RUN curl -fsSL https://sh.rustup.rs -o /tmp/rustup.sh \
    && sh /tmp/rustup.sh -y --profile minimal --default-toolchain "$RUST" \
    && rm /tmp/rustup.sh

FROM linux AS windows
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        nsis gcc-mingw-w64-x86-64-win32 g++-mingw-w64-x86-64-win32 binutils-mingw-w64-x86-64 \
    && rm -rf /var/lib/apt/lists/*
RUN rustup target add x86_64-pc-windows-gnu
