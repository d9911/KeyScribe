"""An RPM written on any system, without rpmbuild.

Format: https://rpm-software-management.github.io/rpm/manual/format_v4.html
"""

from __future__ import annotations

import gzip
import hashlib
import stat
import struct
import time
from typing import Any, NamedTuple

INT16, INT32, STRING, BINARY, STRINGS, TRANSLATED = 3, 4, 6, 7, 8, 9
ALIGN = {INT16: 2, INT32: 4}
LESS, EQUAL = 2, 8
RPMLIB = 1 << 24
VERIFY_ALL = 0xFFFFFFFF
ARCHITECTURES = {"x86_64": (1, "x86-64"), "aarch64": (19, "aarch-64")}
# What the format itself asks of the program rpm.
FORMAT = (
    ("CompressedFileNames", "3.0.4-1"),
    ("FileDigests", "4.6.0-1"),
    ("PayloadFilesHavePrefix", "4.0-1"),
)


class About(NamedTuple):
    name: str
    version: str
    summary: str
    license: str
    site: str
    requires: list[str]


def header(region: int, tags: dict[int, tuple[int, Any]]) -> bytes:
    """Tags with a region around them, as rpm signs and checks them."""
    index, store = [], bytearray()
    for tag, (kind, value) in sorted(tags.items()):
        store += bytes(-len(store) % ALIGN.get(kind, 1))
        at = len(store)
        if kind in ALIGN:
            letter = "H" if kind == INT16 else "I"
            store += struct.pack(f">{len(value)}{letter}", *value)
        elif kind == BINARY:
            store += value
        else:
            value = [value] if isinstance(value, str) else value
            store += b"".join(text.encode() + b"\0" for text in value)
        index.append(struct.pack(">IIII", tag, kind, at, len(value)))
    size = (len(index) + 1) * 16
    index.insert(0, struct.pack(">IIII", region, BINARY, len(store), 16))
    store += struct.pack(">IIiI", region, BINARY, -size, 16)
    start = b"\x8e\xad\xe8\x01" + bytes(4) + struct.pack(">II", len(index), len(store))
    return start + b"".join(index) + store


def cpio(entries: list[tuple[str, int, bytes]], now: int) -> bytes:
    out = bytearray()
    for number, (name, mode, data) in enumerate([*entries, ("TRAILER!!!", 0, b"")], 1):
        text = name.encode() + b"\0"
        links = 2 if stat.S_ISDIR(mode) else 1
        inode = number if mode else 0
        fields = (inode, mode, 0, 0, links, now, len(data), 0, 0, 0, 0, len(text), 0)
        out += b"070701" + b"".join(b"%08x" % field for field in fields) + text
        out += bytes(-len(out) % 4) + data
        out += bytes(-len(out) % 4)
    return bytes(out)


def package(
    about: About, architecture: str, files: dict[str, tuple[bytes, int]], own: list[str]
) -> bytes:
    """The package with {path: (data, mode)}. `own` are the folders that belong to it."""
    number, bits = ARCHITECTURES[architecture]
    entries = sorted(
        [(name, stat.S_IFDIR | 0o755, b"") for name in own]
        + [(name, stat.S_IFREG | mode, data) for name, (data, mode) in files.items()]
    )
    now = int(time.time())
    plain = cpio([("./" + name, mode, data) for name, mode, data in entries], now)
    payload = gzip.compress(plain, 9, mtime=0)
    requires = sorted(
        [(name, 0, "") for name in about.requires]
        + [(f"rpmlib({name})", RPMLIB | LESS | EQUAL, since) for name, since in FORMAT]
    )
    provides = [about.name, f"{about.name}({bits})"]
    parents = sorted({"/" + name.rpartition("/")[0] + "/" for name, _, _ in entries})
    amount = len(entries)

    def every(value: Any) -> list[Any]:
        return [value] * amount

    # The numbers are the tags of rpmtag.h.
    tags: dict[int, tuple[int, Any]] = {
        100: (STRINGS, ["C"]),
        1000: (STRING, about.name),
        1001: (STRING, about.version),
        1002: (STRING, "1"),
        1004: (TRANSLATED, about.summary),
        1005: (TRANSLATED, about.summary + "."),
        1006: (INT32, [now]),
        1007: (STRING, about.name),
        1009: (INT32, [sum(len(data) for _, _, data in entries)]),
        1014: (STRING, about.license),
        1016: (TRANSLATED, "Unspecified"),
        1020: (STRING, about.site),
        1021: (STRING, "linux"),
        1022: (STRING, architecture),
        1028: (INT32, [len(data) for _, _, data in entries]),
        1030: (INT16, [mode for _, mode, _ in entries]),
        1033: (INT16, every(0)),
        1034: (INT32, every(now)),
        1035: (
            STRINGS,
            [
                "" if stat.S_ISDIR(mode) else hashlib.sha256(data).hexdigest()
                for _, mode, data in entries
            ],
        ),
        1036: (STRINGS, every("")),
        1037: (INT32, every(0)),
        1039: (STRINGS, every("root")),
        1040: (STRINGS, every("root")),
        1044: (STRING, f"{about.name}-{about.version}-1.src.rpm"),
        1045: (INT32, every(VERIFY_ALL)),
        1047: (STRINGS, provides),
        1048: (INT32, [flags for _, flags, _ in requires]),
        1049: (STRINGS, [name for name, _, _ in requires]),
        1050: (STRINGS, [since for _, _, since in requires]),
        1064: (STRING, "4.18.0"),
        1095: (INT32, every(1)),
        1096: (INT32, list(range(1, amount + 1))),
        1097: (STRINGS, every("")),
        1112: (INT32, [EQUAL] * len(provides)),
        1113: (STRINGS, [f"{about.version}-1"] * len(provides)),
        1116: (
            INT32,
            [parents.index("/" + n.rpartition("/")[0] + "/") for n, _, _ in entries],
        ),
        1117: (STRINGS, [name.rpartition("/")[2] for name, _, _ in entries]),
        1118: (STRINGS, parents),
        1124: (STRING, "cpio"),
        1125: (STRING, "gzip"),
        1126: (STRING, "9"),
        1132: (STRING, f"{architecture}-linux"),
        5011: (INT32, [8]),
        5062: (STRING, "utf-8"),
        5092: (STRINGS, [hashlib.sha256(payload).hexdigest()]),
        5093: (INT32, [8]),
        5097: (STRINGS, [hashlib.sha256(plain).hexdigest()]),
    }
    main = header(63, tags)
    # Checksums only: the package has no signature of a publisher.
    checksums = header(
        62,
        {
            269: (STRING, hashlib.sha1(main).hexdigest()),
            273: (STRING, hashlib.sha256(main).hexdigest()),
            1000: (INT32, [len(main) + len(payload)]),
            1004: (BINARY, hashlib.md5(main + payload).digest()),
        },
    )
    title = f"{about.name}-{about.version}-1".encode()
    lead = struct.pack(
        ">4sBBHH66sHH16x", b"\xed\xab\xee\xdb", 3, 0, 0, number, title, 1, 5
    )
    return lead + checksums + bytes(-len(checksums) % 8) + main + payload
