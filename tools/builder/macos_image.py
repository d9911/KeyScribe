"""A signed macOS application, its disk image and archive, made on Windows or Linux.

The signature is local: it names no publisher, but Apple silicon starts nothing without one.
The image is a compressed disk image with the folder Applications beside the program.
"""

from __future__ import annotations

import hashlib
import io
import plistlib
import shutil
import struct
import tempfile
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .common import APP, BIN, CONFIG, NAME, PACKAGING, VERSION, public_resources

ARM64, X86_64 = 0x0100000C, 0x01000007
PROCESSORS = {"arm64": ARM64, "x86_64": X86_64}
PAGE, SECTOR = 4096, 512
SEAL = "_CodeSignature/CodeResources"
# The marks of the parts of a signature, from cs_blobs.h of macOS.
SIGNATURE, DIRECTORY, REQUIREMENTS, WRAPPER = (
    0xFADE0CC0,
    0xFADE0C02,
    0xFADE0C01,
    0xFADE0B01,
)
# The numbers that hdiutil writes for an image without a table of partitions. With the ones
# for a partitioned disk (0 and 1) macOS looks for that table and refuses the image: error -192.
WHOLE_DISK, ONE_VOLUME = 0xFFFFFFFE, 2
WINDOW = (680, 440)
# {path in Contents: content}
Files = dict[str, bytes]

# The rules that codesign writes for an application.
RULES: dict[str, Any] = {
    "^Resources/": True,
    "^Resources/.*\\.lproj/": {"optional": True, "weight": 1000.0},
    "^Resources/.*\\.lproj/locversion.plist$": {"omit": True, "weight": 1100.0},
    "^Resources/Base\\.lproj/": {"weight": 1010.0},
    "^version.plist$": True,
}
NESTED = (
    "^(Frameworks|SharedFrameworks|PlugIns|Plug-ins|XPCServices|Helpers|MacOS|"
    "Library/(Automator|Spotlight|LoginItems))/"
)
RULES2: dict[str, Any] = {
    ".*\\.dSYM($|/)": {"weight": 11.0},
    "^(.*/)?\\.DS_Store$": {"omit": True, "weight": 2000.0},
    NESTED: {"nested": True, "weight": 10.0},
    "^.*": True,
    "^Info\\.plist$": {"omit": True, "weight": 20.0},
    "^PkgInfo$": {"omit": True, "weight": 20.0},
    "^Resources/": {"weight": 20.0},
    "^Resources/.*\\.lproj/": {"optional": True, "weight": 1000.0},
    "^Resources/.*\\.lproj/locversion.plist$": {"omit": True, "weight": 1100.0},
    "^Resources/Base\\.lproj/": {"weight": 1010.0},
    "^[^/]+$": {"nested": True, "weight": 10.0},
    "^embedded\\.provisionprofile$": {"weight": 20.0},
    "^version\\.plist$": {"weight": 20.0},
}


def blob(magic: int, body: bytes) -> bytes:
    return struct.pack(">II", magic, 8 + len(body)) + body


def sign(
    program: bytes, identifier: str, info: bytes | None, seal: bytes | None
) -> tuple[bytes, bytes]:
    """Replace the signature of the linker. Returns the program and the hash that names its code."""
    data = bytearray(program)
    offset, found = 32, {}
    for _ in range(struct.unpack_from("<I", data, 16)[0]):
        command, size = struct.unpack_from("<II", data, offset)
        if command == 0x1D:
            found["signature"] = offset
        elif command == 0x19:
            name = bytes(data[offset + 8 : offset + 24]).rstrip(b"\0").decode("ascii")
            found[name] = offset
        offset += size
    if not {"signature", "__TEXT", "__LINKEDIT"} <= found.keys():
        raise ValueError("The macOS program must be linked with -adhoc_codesign")
    limit = struct.unpack_from("<I", data, found["signature"] + 8)[0]
    text = struct.unpack_from("<Q", data, found["__TEXT"] + 48)[0]
    last = struct.unpack_from("<Q", data, found["__LINKEDIT"] + 40)[0]
    if limit % 16 or not last < limit <= len(data):
        raise ValueError("Unexpected place of the signature")
    requirements = blob(REQUIREMENTS, bytes(4))
    # The numbers of these hashes go backwards: resources 3, requirements 2, Info.plist 1.
    special = [b"" if part is None else part for part in (seal, requirements, info)]
    if seal is None:
        special.pop(0)
    own = identifier.encode("ascii") + b"\0"
    pages = -(-limit // PAGE)
    hashes = 88 + len(own) + 32 * len(special)
    length = hashes + 32 * pages
    start = 12 + 8 * 3
    total = start + length + len(requirements) + 8
    room = -(-total // 16) * 16
    # The hashes cover these fields of the program, so they are written first.
    struct.pack_into("<I", data, found["signature"] + 12, room)
    segment = limit + room - last
    struct.pack_into("<Q", data, found["__LINKEDIT"] + 48, segment)
    struct.pack_into(
        "<Q", data, found["__LINKEDIT"] + 32, -(-segment // 0x4000) * 0x4000
    )
    del data[limit:]
    directory = struct.pack(
        *(
            ">9I4B2I",
            DIRECTORY,
            length,
            0x20400,
            2,
            hashes,
            88,
            len(special),
            pages,
            limit,
        ),
        *(32, 2, 0, 12, 0, 0),
    )
    # No team, no 64-bit size; the program segment of a main executable.
    directory += struct.pack(">2I4Q", 0, 0, 0, 0, text, 1) + own
    for part in special:
        directory += hashlib.sha256(part).digest() if part else bytes(32)
    for at in range(0, limit, PAGE):
        directory += hashlib.sha256(data[at : at + PAGE]).digest()
    if len(directory) != length:
        raise ValueError("Unexpected size of the signature")
    index, at = struct.pack(">3I", SIGNATURE, total, 3), start
    parts = ((0, directory), (2, requirements), (0x10000, blob(WRAPPER, b"")))
    for kind, part in parts:
        index += struct.pack(">II", kind, at)
        at += len(part)
    data += (index + b"".join(part for _, part in parts)).ljust(room, b"\0")
    return bytes(data), hashlib.sha256(directory).digest()[:20]


def join(slices: dict[int, bytes]) -> bytes:
    """One program for all given processors; for one processor its own program."""
    if len(slices) == 1:
        return next(iter(slices.values()))
    data = bytearray(
        struct.pack(">II", 0xCAFEBABE, len(slices)) + bytes(20 * len(slices))
    )
    for number, (processor, program) in enumerate(sorted(slices.items())):
        align = 14
        data += bytes(-len(data) % (1 << align))
        subtype = struct.unpack_from("<I", program, 8)[0]
        entry = (processor, subtype, len(data), len(program), align)
        struct.pack_into(">5I", data, 8 + 20 * number, *entry)
        data += program
    return bytes(data)


def check(program: bytes, processor: int) -> None:
    if struct.unpack_from("<II", program) != (0xFEEDFACF, processor):
        raise ValueError("The program is not made for this processor of a Mac")


def application(programs: dict[str, dict[int, bytes]], resources: Path) -> Files:
    """The files of the signed application. `programs` are {name: {processor: content}}."""
    plist = plistlib.loads((PACKAGING / "macos/Info.plist").read_bytes())
    plist.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION)
    files = {
        "Info.plist": plistlib.dumps(plist),
        f"Resources/{plist['CFBundleIconFile']}": (
            APP / CONFIG["mac_icon"]
        ).read_bytes(),
    }
    for path in sorted(resources.rglob("*")):
        if path.is_file():
            files["Resources/" + path.relative_to(resources).as_posix()] = (
                path.read_bytes()
            )
    listed = {name: data for name, data in files.items() if name != "Info.plist"}
    files2: dict[str, Any] = {
        name: {"hash2": hashlib.sha256(data).digest()} for name, data in listed.items()
    }
    for name, slices in programs.items():
        for processor, program in slices.items():
            check(program, processor)
        if name == BIN:
            continue
        # A second program is signed by itself, and the seal names its code.
        signed = {
            cpu: sign(program, name, None, None)
            for cpu, program in sorted(slices.items())
        }
        files[f"MacOS/{name}"] = join(
            {cpu: program for cpu, (program, _) in signed.items()}
        )
        codes = [code for _, code in signed.values()]
        files2[f"MacOS/{name}"] = {
            "cdhash": codes[0],
            "requirement": " or ".join(f'cdhash H"{code.hex()}"' for code in codes),
        }
    files[SEAL] = plistlib.dumps(
        {
            "files": {
                name: hashlib.sha1(data).digest() for name, data in listed.items()
            },
            "files2": files2,
            "rules": RULES,
            "rules2": RULES2,
        }
    )
    info, seal = files["Info.plist"], files[SEAL]
    identifier = plist["CFBundleIdentifier"]
    files[f"MacOS/{BIN}"] = join(
        {
            cpu: sign(data, identifier, info, seal)[0]
            for cpu, data in programs[BIN].items()
        }
    )
    return files


def archive(files: Files) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as output:
        for name, data in sorted(files.items()):
            item = zipfile.ZipInfo(f"{NAME}.app/Contents/{name}")
            item.date_time = datetime.now().timetuple()[:6]
            item.create_system = 3
            item.external_attr = (0o100000 | mode(name)) << 16
            output.writestr(item, data, zipfile.ZIP_DEFLATED, 9)
    return out.getvalue()


def mode(name: str) -> int:
    return 0o755 if name.startswith("MacOS/") else 0o644


def layout() -> bytes:
    """The window that Finder opens: the program, an arrow and Applications."""
    from ds_store import DSStore
    from mac_alias import Alias
    from mac_alias.alias import TargetInfo, VolumeInfo

    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    volume = VolumeInfo(NAME, now, b"H+", 5, 0, b"\0\0")
    volume.posix_path = f"/Volumes/{NAME}"
    target = TargetInfo(0, "window.png", 0, 0, now, bytes(4), bytes(4))
    target.folder_name = ".background"
    target.posix_path = "/.background/window.png"
    target.carbon_path = f"{NAME}:.background:\0window.png"
    frame = "{{180, 180}, {%d, %d}}" % WINDOW
    hidden = ("ShowStatusBar", "ShowSidebar", "ShowToolbar", "ShowTabView")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "layout"
        with DSStore.open(str(path), "w+") as store:
            store["."]["vSrn"] = ("long", 1)
            store["."]["bwsp"] = {
                **dict.fromkeys(hidden, False),
                "ContainerShowSidebar": False,
                "PreviewPaneVisibility": False,
                "SidebarWidth": 180,
                "WindowBounds": frame,
            }
            store["."]["icvp"] = {
                "viewOptionsVersion": 1,
                "backgroundType": 2,
                "backgroundImageAlias": Alias(volume=volume, target=target).to_bytes(),
                **{f"backgroundColor{name}": 1.0 for name in ("Red", "Green", "Blue")},
                **dict.fromkeys(("gridOffsetX", "gridOffsetY"), 0.0),
                "gridSpacing": 100.0,
                "arrangeBy": "none",
                "showIconPreview": False,
                "showItemInfo": False,
                "labelOnBottom": True,
                "textSize": 14.0,
                "iconSize": 112.0,
                **dict.fromkeys(("scrollPositionX", "scrollPositionY"), 0.0),
            }
            store[f"{NAME}.app"]["Iloc"] = (180, 222)
            store["Applications"]["Iloc"] = (500, 222)
        return path.read_bytes()


def volume(files: Files) -> bytes:
    """An ISO 9660 volume with the names and rights of Unix and a link to Applications."""
    import pycdlib

    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, rock_ridge="1.09", vol_ident=NAME)
    folders = {"": ""}

    def folder(path: str) -> str:
        if path not in folders:
            parent, _, name = path.rpartition("/")
            folders[path] = f"{folder(parent)}/D{len(folders)}"
            iso.add_directory(folders[path], rr_name=name, file_mode=0o040755)
        return folders[path]

    for number, (path, data) in enumerate(sorted(files.items())):
        parent, _, name = path.rpartition("/")
        rights = 0o100000 | mode(path.removeprefix(f"{NAME}.app/Contents/"))
        place = f"{folder(parent)}/F{number}.;1"
        iso.add_fp(io.BytesIO(data), len(data), place, rr_name=name, file_mode=rights)
    iso.add_symlink("/APPS.;1", rr_symlink_name="Applications", rr_path="/Applications")
    out = io.BytesIO()
    iso.write_fp(out)
    iso.close()
    return out.getvalue()


def compress(raw: bytes) -> bytes:
    """Wrap a volume in the compressed format of macOS disk images (UDZO)."""
    raw += bytes(-len(raw) % SECTOR)
    sectors, chunk = len(raw) // SECTOR, 512
    data, runs = bytearray(), []
    for first in range(0, sectors, chunk):
        part = raw[first * SECTOR : (first + chunk) * SECTOR]
        smaller = zlib.compress(part, 9)
        runs.append(
            (0x80000005, 0, first, len(part) // SECTOR, len(data), len(smaller))
        )
        data += smaller
    runs.append((0xFFFFFFFF, 0, sectors, 0, len(data), 0))

    def crc(content: bytes) -> bytes:
        return struct.pack(">3I", 2, 32, zlib.crc32(content)) + bytes(124)

    table = struct.pack(
        ">4sI3Q2I", b"mish", 1, 0, sectors, 0, chunk + 8, WHOLE_DISK
    ) + bytes(24)
    table += crc(raw) + struct.pack(">I", len(runs))
    table += b"".join(struct.pack(">2I4Q", *entry) for entry in runs)
    title = "whole disk (ISO 9660 : 0)"
    block = {
        "Attributes": "0x0050",
        "CFName": title,
        "Data": table,
        "ID": "0",
        "Name": title,
    }
    names = {"Attributes": "0x0050", "Data": bytes(1032), "ID": "0", "Name": ""}
    listing = plistlib.dumps({"resource-fork": {"blkx": [block], "plst": [names]}})
    trailer = struct.pack(
        ">4s3I5Q2I", b"koly", 4, SECTOR, 1, 0, 0, len(data), 0, 0, 1, 1
    )
    trailer += hashlib.md5(raw).digest() + crc(bytes(data))
    trailer += struct.pack(">2Q", len(data), len(listing)) + bytes(120)
    # The checksum of the image covers the checksums of its parts.
    trailer += crc(struct.pack(">I", zlib.crc32(raw)))
    trailer += struct.pack(">IQ", ONE_VOLUME, sectors) + bytes(12)
    if len(trailer) != SECTOR:
        raise ValueError("Unexpected end of the disk image")
    return bytes(data) + listing + trailer


def image(files: Files) -> bytes:
    content = {f"{NAME}.app/Contents/{name}": data for name, data in files.items()}
    content[".background/window.png"] = (PACKAGING / "macos/window.png").read_bytes()
    content[".DS_Store"] = layout()
    return compress(volume(content))


def mac_packages(
    stage: Path, artifacts: dict[str, dict[str, Path]], packages: set[str]
) -> list[Path]:
    """The files for every processor and for both. `artifacts` are {processor: {name: program}}."""
    resources = stage / "mac-resources"
    public_resources(resources, packages)
    programs = {
        name: {
            PROCESSORS[label]: paths[name].read_bytes()
            for label, paths in artifacts.items()
        }
        for name in (BIN, *CONFIG.get("cli_binaries", []))
    }
    variants = {label: [PROCESSORS[label]] for label in artifacts}
    if len(artifacts) == len(PROCESSORS):
        variants["universal"] = list(PROCESSORS.values())

    def make(label: str, processors: list[int]) -> list[Path]:
        chosen = {
            name: {cpu: s[cpu] for cpu in processors} for name, s in programs.items()
        }
        files = application(chosen, resources)
        made = []
        for suffix, data in (("dmg", image(files)), ("zip", archive(files))):
            made.append(stage / f"{NAME}-{VERSION}-macos-{label}.{suffix}")
            made[-1].write_bytes(data)
        return made

    with ThreadPoolExecutor() as pool:
        made = [
            path for paths in pool.map(make, *zip(*variants.items())) for path in paths
        ]
    shutil.rmtree(resources)
    return made
