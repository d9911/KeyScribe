"""zstd from Python 3.14, from the `zstandard` library or from the program `zstd`."""

from __future__ import annotations

import shutil
import subprocess

LEVEL = 19


def compress(data: bytes) -> bytes:
    try:
        from compression import zstd

        return zstd.compress(data, level=LEVEL)
    except ImportError:
        pass
    try:
        import zstandard

        return zstandard.ZstdCompressor(level=LEVEL).compress(data)
    except ImportError:
        return _program(data, f"-{LEVEL}")


def decompress(data: bytes) -> bytes:
    try:
        from compression import zstd

        return zstd.decompress(data)
    except ImportError:
        pass
    try:
        import zstandard

        return zstandard.ZstdDecompressor().decompressobj().decompress(data)
    except ImportError:
        return _program(data, "--decompress")


def _program(data: bytes, option: str) -> bytes:
    tool = shutil.which("zstd")
    if not tool:
        raise ValueError("zstd is missing. Run: python -m pip install zstandard")
    return subprocess.run(
        [tool, "--quiet", "--stdout", option],
        input=data,
        check=True,
        capture_output=True,
    ).stdout
