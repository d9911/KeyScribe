"""Linux packages: deb, rpm, Arch, AppImage and a plain archive with the same files."""

from __future__ import annotations

import hashlib
import re
import shutil
import time
import urllib.request
from pathlib import Path

from common import APP, BIN, CONFIG, NAME, ROOT, VERSION, WORK, public_resources, run

SLUG = CONFIG["linux_name"]
SITE = "https://github.com/d9911/KeyScribe"
SUMMARY = "Types text into another window with real key presses"
COMMENTS = {
    "es": "Escribe texto en otra ventana con pulsaciones reales",
    "ru": "Набирает текст в другом окне настоящими нажатиями клавиш",
}
MAINTAINER = "d9911"
# The official loader that is placed before the file system of an AppImage.
RUNTIME = (
    "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-"
)
RUNTIME_SHA256 = {
    "x86_64": "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d",
    "aarch64": "00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444",
}
# Many desktops miss these, and the window does not open on X11 without them.
APPIMAGE_LIBRARIES = {
    "libxkbcommon.so.0": "libxkbcommon0",
    "libxkbcommon-x11.so.0": "libxkbcommon-x11-0",
    "libxcb-xkb.so.1": "libxcb-xkb1",
}
APP_RUN = f"""#!/bin/sh
here=$(dirname -- "$(readlink -f -- "$0")")
# The libraries of the system come first, the bundled ones only replace missing files.
if ! PATH="$PATH:/sbin:/usr/sbin" ldconfig -p 2>/dev/null | grep -q 'libxkbcommon-x11\\.so\\.0 (.*64'; then
    export LD_LIBRARY_PATH="$here/usr/lib${{LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}}"
fi
exec "$here/usr/bin/{BIN}" "$@"
"""


def linux_package(
    stage: Path, artifacts: dict[str, Path], packages: set[str], label: str
) -> tuple[Path, list[Path]]:
    bundle = stage / SLUG
    bundle.mkdir()
    for name, source in artifacts.items():
        shutil.copy2(source, bundle / name)
    public_resources(bundle, packages)
    installers = [
        appimage(stage, bundle, label),
        deb(stage, bundle, list(artifacts), label),
        rpm(stage, bundle, list(artifacts), label),
        arch(stage, bundle, list(artifacts), label),
        archive(stage, bundle, label),
    ]
    return bundle, installers


def package_name(label: str, suffix: str) -> str:
    return f"{NAME}-{VERSION}-linux-{label}.{suffix}"


def desktop_entry(command: str) -> str:
    translated = "".join(f"Comment[{code}]={text}\n" for code, text in COMMENTS.items())
    return (
        f"[Desktop Entry]\nType=Application\nName={NAME}\nComment={SUMMARY}\n"
        f"{translated}"
        f"Exec={command}\nIcon={SLUG}\nTerminal=false\nCategories=Utility;\n"
    )


def copy_bundle(bundle: Path, folder: Path, kind: str) -> None:
    """The updates button reads package-kind to offer the same kind of file, see update.rs."""
    shutil.copytree(bundle, folder)
    (folder / "package-kind").write_text(kind + "\n", "utf-8")


def installed_tree(root: Path, bundle: Path, programs: list[str], kind: str) -> None:
    """The files as they lie in the system after installation."""
    copy_bundle(bundle, root / "opt" / SLUG, kind)
    for name in programs:
        launcher = root / "usr/bin" / (SLUG if name == BIN else name)
        launcher.parent.mkdir(parents=True, exist_ok=True)
        launcher.write_text(f'#!/bin/sh\nexec "/opt/{SLUG}/{name}" "$@"\n', "utf-8")
        launcher.chmod(0o755)
    desktop = root / f"usr/share/applications/{SLUG}.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text(desktop_entry(f"/usr/bin/{SLUG}"), "utf-8")
    icon = root / f"usr/share/icons/hicolor/128x128/apps/{SLUG}.png"
    icon.parent.mkdir(parents=True)
    shutil.copyfile(APP / CONFIG["linux_icon"], icon)
    public_modes(root)


def public_modes(root: Path) -> None:
    """The umask of a container must not reach the packages."""
    for entry in [root, *root.rglob("*")]:
        if entry.is_dir():
            entry.chmod(0o755)
        elif entry.is_file():
            entry.chmod(0o755 if entry.stat().st_mode & 0o111 else 0o644)


def deb(stage: Path, bundle: Path, programs: list[str], label: str) -> Path:
    root = stage / "deb"
    installed_tree(root, bundle, programs, "deb")
    control = stage / "debian/control"
    control.parent.mkdir()
    control.write_text(
        f"Source: {SLUG}\nSection: utils\nPriority: optional\nMaintainer: {MAINTAINER}\n\n"
        f"Package: {SLUG}\nArchitecture: any\nDescription: {SUMMARY}\n"
    )
    result = run(
        "dpkg-shlibdeps",
        "-O",
        *(f"-e{bundle / name}" for name in programs),
        cwd=stage,
        capture_output=True,
        text=True,
    )
    found = re.search(r"^shlibs:Depends=(.+)$", result.stdout, re.M)
    dependencies = ", ".join([*([found[1]] if found else []), *CONFIG["linux_runtime"]])
    architecture = run(
        "dpkg", "--print-architecture", capture_output=True, text=True
    ).stdout.strip()
    if {"aarch64": "arm64", "x86_64": "amd64"}.get(label) != architecture:
        raise ValueError("Target architecture differs from the native Debian host")
    size = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    info = root / "DEBIAN/control"
    info.parent.mkdir()
    info.write_text(
        f"Package: {SLUG}\nVersion: {VERSION}\nArchitecture: {architecture}\n"
        f"Maintainer: {MAINTAINER}\nInstalled-Size: {size // 1024}\nHomepage: {SITE}\n"
        f"Section: utils\nPriority: optional\nDepends: {dependencies}\nDescription: {SUMMARY}\n"
    )
    guard = f"""#!/bin/sh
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
    for name in ("preinst", "prerm"):
        script = root / "DEBIAN" / name
        script.write_text(guard)
        script.chmod(0o755)
    notice = root / f"usr/share/doc/{SLUG}/copyright"
    notice.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "LICENSE", notice)
    public_modes(root)
    output = stage / f"{SLUG}_{VERSION}_{architecture}.deb"
    run("dpkg-deb", "--root-owner-group", "--build", root, output)
    return output


def rpm(stage: Path, bundle: Path, programs: list[str], label: str) -> Path:
    root = stage / "rpm-root"
    installed_tree(root, bundle, programs, "rpm")
    top = stage / "rpm"
    spec = top / f"{SLUG}.spec"
    top.mkdir()
    requires = "".join(
        f"Requires: {name}()(64bit)\n" for name in CONFIG["linux_libraries"]
    )
    spec.write_text(
        f"Name: {SLUG}\nVersion: {VERSION}\nRelease: 1\nSummary: {SUMMARY}\n"
        f"License: GPL-3.0-only\nURL: {SITE}\n{requires}"
        f"\n%description\n{SUMMARY}.\n\n"
        f"%files\n/opt/{SLUG}\n/usr/bin/*\n/usr/share/applications/{SLUG}.desktop\n"
        f"/usr/share/icons/hicolor/128x128/apps/{SLUG}.png\n",
        "utf-8",
    )
    run(
        "rpmbuild",
        "-bb",
        spec,
        "--target",
        f"{label}-linux",
        "--buildroot",
        root,
        *("--define", f"_topdir {top}"),
        # The files are ready: no stripping, no debug package, no traces of the build system.
        *("--define", "__os_install_post %{nil}"),
        *("--define", "debug_package %{nil}"),
        *("--define", "_build_id_links none"),
        *("--define", "_binary_payload w9.gzdio"),
        cwd=stage,
        capture_output=True,
    )
    built = top / f"RPMS/{label}/{SLUG}-{VERSION}-1.{label}.rpm"
    return built.rename(stage / package_name(label, "rpm"))


def arch(stage: Path, bundle: Path, programs: list[str], label: str) -> Path:
    root = stage / "arch"
    installed_tree(root, bundle, programs, "arch")
    notice = root / f"usr/share/licenses/{SLUG}/LICENSE"
    notice.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "LICENSE", notice)
    public_modes(root)
    size = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    fields = [
        ("pkgname", SLUG),
        ("pkgbase", SLUG),
        ("xdata", "pkgtype=pkg"),
        ("pkgver", f"{VERSION}-1"),
        ("pkgdesc", SUMMARY),
        ("url", SITE),
        ("builddate", int(time.time())),
        ("packager", MAINTAINER),
        ("size", size),
        ("arch", label),
        ("license", "GPL-3.0-only"),
        *(("depend", name) for name in CONFIG["arch_runtime"]),
    ]
    (root / ".PKGINFO").write_text(
        "".join(f"{key} = {value}\n" for key, value in fields), "utf-8"
    )
    owner = ("--uid", "0", "--gid", "0", "--uname", "root", "--gname", "root")
    # The list of files that `pacman -Qkk` compares, made the way makepkg does it.
    options = "!all,use-set,type,uid,gid,mode,time,size,sha256,link"
    run(
        *("bsdtar", *owner, "-czf", ".MTREE", "--format=mtree", "--options", options),
        *(".PKGINFO", "opt", "usr"),
        cwd=root,
    )
    plain = stage / "arch.tar"
    run(
        *("bsdtar", *owner, "-cf", plain, ".PKGINFO", ".MTREE", "opt", "usr"),
        cwd=root,
    )
    output = stage / package_name(label, "pkg.tar.zst")
    run("zstd", "--quiet", "-19", plain, "-o", output)
    return output


def archive(stage: Path, bundle: Path, label: str) -> Path:
    folder = stage / "archive"
    copy_bundle(bundle, folder / SLUG, "archive")
    public_modes(folder)
    output = stage / package_name(label, "tar.gz")
    run("tar", "--owner=0", "--group=0", "-czf", output, "-C", folder, SLUG)
    return output


def appimage(stage: Path, bundle: Path, label: str) -> Path:
    root = stage / "appimage"
    copy_bundle(bundle, root / "usr/bin", "appimage")
    listing = run("/sbin/ldconfig", "-p", capture_output=True, text=True).stdout
    for library, package in APPIMAGE_LIBRARIES.items():
        found = re.search(
            rf"^\s+{re.escape(library)} \(.*64.*\) => (\S+)$", listing, re.M
        )
        terms = Path(f"/usr/share/doc/{package}/copyright")
        if not found or not terms.is_file():
            raise ValueError(f"The AppImage needs the package {package}")
        for source, target in (
            (Path(found[1]), root / "usr/lib" / library),
            (terms, root / "usr/share/doc" / package / "copyright"),
        ):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    (root / f"{SLUG}.desktop").write_text(desktop_entry(BIN), "utf-8")
    for name in (f"{SLUG}.png", ".DirIcon"):
        shutil.copyfile(APP / CONFIG["linux_icon"], root / name)
    run_file = root / "AppRun"
    run_file.write_text(APP_RUN, "utf-8")
    run_file.chmod(0o755)
    public_modes(root)
    image = stage / "appimage.squashfs"
    run(
        *("mksquashfs", root, image, "-root-owned", "-noappend", "-quiet"),
        *("-no-progress", "-comp", "zstd", "-Xcompression-level", "19"),
    )
    output = stage / package_name(label, "AppImage")
    with output.open("wb") as file:
        file.write(appimage_runtime(label))
        with image.open("rb") as source:
            shutil.copyfileobj(source, file)
    output.chmod(0o755)
    return output


def appimage_runtime(label: str) -> bytes:
    """Downloaded once; only the known file is accepted."""
    expected = RUNTIME_SHA256[label]
    saved = WORK / f"appimage-runtime-{label}"
    if saved.is_file():
        data = saved.read_bytes()
    else:
        with urllib.request.urlopen(RUNTIME + label, timeout=60) as response:
            data = response.read(8 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected AppImage runtime for {label}: {saved}")
    saved.write_bytes(data)
    return data
