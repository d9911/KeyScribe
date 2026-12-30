"""The file system of an AppImage, written on any system, without mksquashfs.

Only what an AppImage needs: files and folders of root, compressed with zstd.
Format: https://www.kernel.org/doc/html/latest/filesystems/squashfs.html
"""

from __future__ import annotations

import struct
from typing import Any

from . import zstd

BLOCK = 128 * 1024
METADATA = 8192
FOLDER, FILE = 1, 2
NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
Place = tuple[int, int]
Child = tuple[bytes, Place, int, int]


def packed(piece: bytes) -> tuple[bytes, bool]:
    """The shorter of the two forms, and whether it is the plain one."""
    smaller = zstd.compress(piece)
    return (piece, True) if len(smaller) >= len(piece) else (smaller, False)


class Metadata:
    """A table in compressed pieces of 8 KiB. A place is (start of the piece, offset in it)."""

    def __init__(self) -> None:
        self.done, self.open = bytearray(), bytearray()

    def add(self, data: bytes) -> Place:
        place = len(self.done), len(self.open)
        self.open += data
        while len(self.open) >= METADATA:
            self.flush()
        return place

    def flush(self) -> None:
        piece, self.open = bytes(self.open[:METADATA]), self.open[METADATA:]
        data, plain = packed(piece)
        self.done += struct.pack("<H", len(data) | (0x8000 if plain else 0)) + data

    def finish(self) -> bytes:
        while self.open:
            self.flush()
        return bytes(self.done)


def listing(children: list[Child]) -> bytes:
    """Names of one folder. A group shares one piece of the inode table."""
    out = bytearray()
    group: list[Child] = []

    def close() -> None:
        if not group:
            return
        (start, _), first = group[0][1], group[0][2]
        out.extend(struct.pack("<III", len(group) - 1, start, first))
        for name, (_, offset), number, kind in group:
            head = struct.pack("<HhHH", offset, number - first, kind, len(name) - 1)
            out.extend(head + name)
        group.clear()

    for child in sorted(children):
        if group and (child[1][0] != group[0][1][0] or len(group) == 256):
            close()
        group.append(child)
    close()
    return bytes(out)


def image(files: dict[str, tuple[bytes, int]]) -> bytes:
    """The image for {path: (data, mode)}."""
    root: dict[str, Any] = {}
    for path, entry in files.items():
        *folders, leaf = path.split("/")
        folder = root
        for part in folders:
            folder = folder.setdefault(part, {})
        folder[leaf] = entry
    data, inodes, names = bytearray(96), Metadata(), Metadata()
    count = 0

    def size(folder: dict[str, Any]) -> int:
        return 1 + sum(size(c) if isinstance(c, dict) else 1 for c in folder.values())

    total = size(root)

    def add_file(content: bytes, mode: int) -> tuple[Place, int, int]:
        nonlocal count
        count += 1
        start, sizes = len(data), []
        for at in range(0, len(content), BLOCK):
            block, plain = packed(content[at : at + BLOCK])
            data.extend(block)
            sizes.append(len(block) | (1 << 24 if plain else 0))
        inode = struct.pack(
            *("<HHHHIIIIII", FILE, mode, 0, 0, 0, count),
            *(start, NONE32, 0, len(content)),
        )
        return inodes.add(inode + struct.pack(f"<{len(sizes)}I", *sizes)), count, FILE

    def add_folder(folder: dict[str, Any], parent: int) -> tuple[Place, int, int]:
        nonlocal count
        count += 1
        number, links = count, 2
        children: list[Child] = []
        for name, child in sorted(folder.items()):
            if isinstance(child, dict):
                links += 1
                children.append((name.encode(), *add_folder(child, number)))
            else:
                children.append((name.encode(), *add_file(*child)))
        text = listing(children)
        start, offset = names.add(text)
        # The stored size counts the two names "." and ".." as 3 bytes.
        inode = struct.pack(
            *("<HHHHIIIIHHI", FOLDER, 0o755, 0, 0, 0, number),
            *(start, links, len(text) + 3, offset, parent),
        )
        return inodes.add(inode), number, FOLDER

    (root_start, root_offset), _, _ = add_folder(root, total + 1)
    inode_table = len(data)
    data += inodes.finish()
    name_table = len(data)
    data += names.finish()
    owners = Metadata()
    owners.add(bytes(4))
    owner_block = len(data)
    data += owners.finish()
    owner_table = len(data)
    data += struct.pack("<Q", owner_block)
    # Flags: no fragments (0x10) and no extended attributes (0x200). Compression 6 is zstd.
    data[:96] = struct.pack(
        *("<4sIIIIHHHHHHQQQQQQQQ", b"hsqs", total, 0, BLOCK, 0, 6),
        *(BLOCK.bit_length() - 1, 0x210, 1, 4, 0, root_start << 16 | root_offset),
        *(len(data), owner_table, NONE64, inode_table, name_table, NONE64, NONE64),
    )
    return bytes(data) + bytes(-len(data) % 4096)
