"""Linux packages: deb, rpm, Arch, AppImage and a plain archive with the same files.

Written in Python only, so that every system can make them for every processor.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import posixpath
import re
import shutil
import tarfile
import time
import urllib.request
from collections.abc import Iterable
from pathlib import Path

from . import rpm as rpm_format
from . import squashfs, zstd
from .common import (
    APP,
    BIN,
    CONFIG,
    NAME,
    ROOT,
    VERSION,
    WORK,
    public_resources,
)

# {path: (content, mode)}
Tree = dict[str, tuple[bytes, int]]

SLUG = CONFIG["linux_name"]
SITE = "https://github.com/d9911/KeyScribe"
# How the build introduces itself when it downloads, and how often it tries.
AGENT = f"KeyScribe-build/{VERSION} (+{SITE})"
ATTEMPTS = 3
SUMMARY = "Types text into another window with real key presses"
COMMENTS = {
    "es": "Escribe texto en otra ventana con pulsaciones reales",
    "ru": "Набирает текст в другом окне настоящими нажатиями клавиш",
}
MAINTAINER = "d9911"
# The updates button reads this file next to the program and offers the same kind of package.
KIND = "package-kind"
# The official loader that is placed before the file system of an AppImage.
RUNTIME = (
    "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-"
)
RUNTIME_SHA256 = {
    "x86_64": "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d",
    "aarch64": "00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444",
}
# Many desktops miss these libraries, and the window does not open on X11 without them.
LIBRARIES = {
    "libxkbcommon.so.0": "libxkbcommon0",
    "libxkbcommon-x11.so.0": "libxkbcommon-x11-0",
    "libxcb-xkb.so.1": "libxcb-xkb1",
}
# Their builds from Ubuntu 22.04: newer ones would need a newer glibc than the program.
UBUNTU = {
    "x86_64": (
        "http://archive.ubuntu.com/ubuntu/pool/main/libx/",
        "amd64",
        {
            "libxkbcommon/libxkbcommon0_1.4.0-1": "a0470edb237d52b71ad41f755c043164abed01423585ed5ea19525b3baaf84f7",
            "libxkbcommon/libxkbcommon-x11-0_1.4.0-1": "e29c40fab6e0f055218aee4c7e60cd61ea82283229d7ac7ac02e226e92a5b0d5",
            "libxcb/libxcb-xkb1_1.14-3ubuntu3": "4cf69af3ff6a60b63f9f6ea6e7d27471114c6bcbcf3f981f7b88f361029e5eb8",
        },
    ),
    "aarch64": (
        "http://ports.ubuntu.com/ubuntu-ports/pool/main/libx/",
        "arm64",
        {
            "libxkbcommon/libxkbcommon0_1.4.0-1": "451be798e301077cde9d34afe00886e6c77699b1734985c2191a7a4ba783911d",
            "libxkbcommon/libxkbcommon-x11-0_1.4.0-1": "a11f15cd8ecaf166f545acc2dccb0026378e467f841f1dd19248ead79f237162",
            "libxcb/libxcb-xkb1_1.14-3ubuntu3": "2ab72c0e6ca4ace102f330a83055a7655d2ef9b00ff8abc2c217c0aed2980628",
        },
    ),
}
APP_RUN = f"""#!/bin/sh
here=$(dirname -- "$(readlink -f -- "$0")")
# The libraries of the system come first, the bundled ones only replace missing files.
if ! PATH="$PATH:/sbin:/usr/sbin" ldconfig -p 2>/dev/null | grep -q 'libxkbcommon-x11\\.so\\.0 (.*64'; then
    export LD_LIBRARY_PATH="$here/usr/lib${{LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}}"
fi
exec "$here/usr/bin/{BIN}" "$@"
"""


GUARD = f"""#!/bin/sh
set -eu
for process in /proc/[0-9]*/cmdline; do
    [ -r "$process" ] || continue
    command=$(tr '\\000' '\\n' < "$process" 2>/dev/null | head -n 1)
    case "$command" in
        /opt/{SLUG}/*|/usr/bin/{SLUG}) echo "Close {NAME} before updating or removing it." >&2; exit 1 ;;
    esac
done
exit 0
"""


def linux_package(
    stage: Path, artifacts: dict[str, Path], packages: set[str], label: str
) -> tuple[Path, list[Path]]:
    bundle = stage / SLUG
    bundle.mkdir()
    for name, source in artifacts.items():
        shutil.copy2(source, bundle / name)
    public_resources(bundle, packages)
    files = {
        path.relative_to(bundle).as_posix(): (
            path.read_bytes(),
            0o755 if path.name in artifacts and path.parent == bundle else 0o644,
        )
        for path in sorted(bundle.rglob("*"))
        if path.is_file()
    }
    programs = list(artifacts)
    glibc = needed_glibc(files[name][0] for name in programs)
    made = {
        package_name(label, "AppImage"): appimage(files, label, glibc),
        f"{SLUG}_{VERSION}_{UBUNTU[label][1]}.deb": deb(files, programs, label, glibc),
        package_name(label, "rpm"): rpm(files, programs, label, glibc),
        package_name(label, "pkg.tar.zst"): arch(files, programs, label),
        package_name(label, "tar.gz"): archive(files),
    }
    for name, data in made.items():
        (stage / name).write_bytes(data)
    (stage / package_name(label, "AppImage")).chmod(0o755)
    return bundle, [stage / name for name in made]


def needed_glibc(programs: Iterable[bytes]) -> tuple[int, int]:
    """The oldest glibc that has everything the programs ask for."""
    found = {
        (int(version[1]), int(version[2]))
        for program in programs
        for version in re.finditer(rb"\0GLIBC_(\d+)\.(\d+)", program)
    }
    if not found:
        raise ValueError("The programs are not made for Linux with glibc")
    return max(found)


def package_name(label: str, suffix: str) -> str:
    return f"{NAME}-{VERSION}-linux-{label}.{suffix}"


def desktop_entry(command: str) -> str:
    translated = "".join(f"Comment[{code}]={text}\n" for code, text in COMMENTS.items())
    return (
        f"[Desktop Entry]\nType=Application\nName={NAME}\nComment={SUMMARY}\n"
        f"{translated}"
        f"Exec={command}\nIcon={SLUG}\nTerminal=false\nCategories=Utility;\n"
    )


def installed_tree(files: Tree, programs: list[str], kind: str) -> Tree:
    """The files as they lie in the system after installation."""
    tree = {f"opt/{SLUG}/{name}": entry for name, entry in files.items()}
    tree[f"opt/{SLUG}/{KIND}"] = (f"{kind}\n".encode(), 0o644)
    for name in programs:
        launcher = f'#!/bin/sh\nexec "/opt/{SLUG}/{name}" "$@"\n'
        tree[f"usr/bin/{SLUG if name == BIN else name}"] = (launcher.encode(), 0o755)
    desktop = desktop_entry(f"/usr/bin/{SLUG}").encode()
    tree[f"usr/share/applications/{SLUG}.desktop"] = (desktop, 0o644)
    tree[f"usr/share/icons/hicolor/128x128/apps/{SLUG}.png"] = (icon(), 0o644)
    return tree


def icon() -> bytes:
    return (APP / CONFIG["linux_icon"]).read_bytes()


def license_text() -> tuple[bytes, int]:
    return (ROOT / "LICENSE").read_bytes(), 0o644


def folders(tree: Iterable[str]) -> list[str]:
    found = set()
    for name in tree:
        while name := posixpath.dirname(name):
            found.add(name)
    return sorted(found)


def tar(tree: Tree, prefix: str = "", first: tuple[str, ...] = ()) -> bytes:
    """Files of root in the order that package managers expect: `first`, then by name."""
    out = io.BytesIO()
    now = int(time.time())
    names = [*first, *sorted({*tree, *folders(tree)} - set(first))]
    with tarfile.open(fileobj=out, mode="w", format=tarfile.GNU_FORMAT) as output:
        for name in names:
            item = tarfile.TarInfo(prefix + name)
            item.uname = item.gname = "root"
            item.mtime = now
            if name in tree:
                data, item.mode = tree[name]
                item.size = len(data)
                output.addfile(item, io.BytesIO(data))
            else:
                item.type, item.mode = tarfile.DIRTYPE, 0o755
                output.addfile(item)
    return out.getvalue()


def installed_size(tree: Tree) -> int:
    return sum(len(data) for data, _ in tree.values())


def deb(files: Tree, programs: list[str], label: str, glibc: tuple[int, int]) -> bytes:
    tree = installed_tree(files, programs, "deb")
    tree[f"usr/share/doc/{SLUG}/copyright"] = license_text()
    needed = "libc6 (>= {}.{})".format(*glibc)
    dependencies = ", ".join([needed, "libgcc-s1", *CONFIG["linux_runtime"]])
    control = (
        f"Package: {SLUG}\nVersion: {VERSION}\nArchitecture: {UBUNTU[label][1]}\n"
        f"Maintainer: {MAINTAINER}\nInstalled-Size: {installed_size(tree) // 1024}\n"
        f"Homepage: {SITE}\nSection: utils\nPriority: optional\n"
        f"Depends: {dependencies}\nDescription: {SUMMARY}\n"
    )
    sums = "".join(
        f"{hashlib.md5(data).hexdigest()}  {name}\n"
        for name, (data, _) in sorted(tree.items())
    )
    about: Tree = {
        "control": (control.encode(), 0o644),
        "md5sums": (sums.encode(), 0o644),
        "preinst": (GUARD.encode(), 0o755),
        "prerm": (GUARD.encode(), 0o755),
    }
    out = b"!<arch>\n"
    for name, data in (
        ("debian-binary", b"2.0\n"),
        ("control.tar.gz", gzip.compress(tar(about, "./"), 9)),
        ("data.tar.gz", gzip.compress(tar(tree, "./"), 9)),
    ):
        out += f"{name:<16}{int(time.time()):<12}{0:<6}{0:<6}{100644:<8}{len(data):<10}`\n".encode()
        out += data + b"\n" * (len(data) % 2)
    return out


def rpm(files: Tree, programs: list[str], label: str, glibc: tuple[int, int]) -> bytes:
    tree = installed_tree(files, programs, "rpm")
    about = rpm_format.About(
        SLUG,
        VERSION,
        SUMMARY,
        "GPL-3.0-only",
        SITE,
        [
            "libc.so.6(GLIBC_{}.{})(64bit)".format(*glibc),
            *(f"{name}()(64bit)" for name in CONFIG["linux_libraries"]),
        ],
    )
    own = [name for name in folders(tree) if name.startswith(f"opt/{SLUG}")]
    return rpm_format.package(about, label, tree, own)


def arch(files: Tree, programs: list[str], label: str) -> bytes:
    tree = installed_tree(files, programs, "arch")
    tree[f"usr/share/licenses/{SLUG}/LICENSE"] = license_text()
    now = int(time.time())
    fields = [
        ("pkgname", SLUG),
        ("pkgbase", SLUG),
        ("xdata", "pkgtype=pkg"),
        ("pkgver", f"{VERSION}-1"),
        ("pkgdesc", SUMMARY),
        ("url", SITE),
        ("builddate", now),
        ("packager", MAINTAINER),
        ("size", installed_size(tree)),
        ("arch", label),
        ("license", "GPL-3.0-only"),
        *(("depend", name) for name in CONFIG["arch_runtime"]),
    ]
    about = "".join(f"{key} = {value}\n" for key, value in fields)
    tree[".PKGINFO"] = (about.encode(), 0o644)
    # The list of files that `pacman -Qkk` compares.
    lines = ["#mtree", "/set type=file uid=0 gid=0 mode=644"]
    for name in sorted({*tree, *folders(tree)}):
        if name in tree:
            data, mode = tree[name]
            digest = hashlib.sha256(data).hexdigest()
            about = f"mode={mode:o} size={len(data)} sha256digest={digest}"
        else:
            about = "mode=755 type=dir"
        lines.append(f"./{name} time={now}.0 {about}")
    listing = gzip.compress("\n".join([*lines, ""]).encode(), 9)
    tree[".MTREE"] = (listing, 0o644)
    return zstd.compress(tar(tree, first=(".PKGINFO", ".MTREE")))


def archive(files: Tree) -> bytes:
    tree = {f"{SLUG}/{name}": entry for name, entry in files.items()}
    tree[f"{SLUG}/{KIND}"] = (b"archive\n", 0o644)
    return gzip.compress(tar(tree), 9)


def appimage(files: Tree, label: str, glibc: tuple[int, int]) -> bytes:
    bundled = libraries(label)
    if needed_glibc(data for data, _ in bundled.values()) > max(glibc, (2, 35)):
        raise ValueError(
            "The libraries of the AppImage need a newer system than the program"
        )
    tree: Tree = {
        **{f"usr/bin/{name}": entry for name, entry in files.items()},
        f"usr/bin/{KIND}": (b"appimage\n", 0o644),
        **bundled,
        f"{SLUG}.desktop": (desktop_entry(BIN).encode(), 0o644),
        f"{SLUG}.png": (icon(), 0o644),
        ".DirIcon": (icon(), 0o644),
        "AppRun": (APP_RUN.encode(), 0o755),
    }
    runtime = download(RUNTIME + label, RUNTIME_SHA256[label])
    return runtime + squashfs.image(tree)


def libraries(label: str) -> Tree:
    """The bundled libraries and their licenses from the packages of Ubuntu."""
    site, architecture, packages = UBUNTU[label]
    found: dict[str, bytes | str] = {}
    for name, sha256 in packages.items():
        found.update(unpack(download(f"{site}{name}_{architecture}.deb", sha256)))

    def read(path: str) -> tuple[bytes, int]:
        data = found[path]
        # A library is a link to the file with its full version.
        data = found[data] if isinstance(data, str) else data
        if isinstance(data, str):
            raise ValueError(f"Unexpected link: {path}")
        return data, 0o644

    tree = {}
    for library, package in LIBRARIES.items():
        terms = f"usr/share/doc/{package}/copyright"
        tree[f"usr/lib/{library}"] = read(f"usr/lib/{label}-linux-gnu/{library}")
        tree[terms] = read(terms)
    return tree


def unpack(package: bytes) -> dict[str, bytes | str]:
    """Files of a Debian package and the targets of its links."""
    at = 8
    files: dict[str, bytes | str] = {}
    while at < len(package):
        name = package[at : at + 16].decode().strip()
        size = int(package[at + 48 : at + 58])
        content = package[at + 60 : at + 60 + size]
        at += 60 + size + size % 2
        if not name.startswith("data.tar"):
            continue
        if ".zst" in name:
            content = zstd.decompress(content)
        with tarfile.open(fileobj=io.BytesIO(content)) as source:
            for member in source:
                path = member.name.removeprefix("./")
                if member.issym():
                    folder = posixpath.dirname(path)
                    files[path] = posixpath.normpath(
                        posixpath.join(folder, member.linkname)
                    )
                elif file := source.extractfile(member):
                    files[path] = file.read()
    return files


def download(address: str, sha256: str) -> bytes:
    """Downloaded once; only the known file is accepted."""
    saved = WORK / "downloads" / sha256
    if saved.is_file():
        return saved.read_bytes()
    # The servers of Ubuntu refuse programs with the usual name of Python, so this one has its own.
    request = urllib.request.Request(address, headers={"User-Agent": AGENT})
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(8 * 1024 * 1024)
            break
        except OSError as error:
            if attempt == ATTEMPTS:
                raise ValueError(f"Cannot download {address}: {error}") from error
            time.sleep(5 * attempt)
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"Unexpected content: {address}")
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(data)
    return bytes(data)
