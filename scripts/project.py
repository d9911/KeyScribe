"""Desktop packages for macOS, Windows and Ubuntu. Local builds only; no Git or uploads."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import tomllib

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "packaging/app.json").read_text())
PACKAGE = tomllib.loads((ROOT / "Cargo.toml").read_text())["package"]
NAME, BIN, VERSION = CONFIG["name"], CONFIG["binary"], PACKAGE["version"]
# A container mounts the sources read-only and collects its result in another folder.
OUTPUT = Path(os.environ.get("KEYSCRIBE_OUTPUT", ROOT))
DIST, BUILD = OUTPUT / "dist", OUTPUT / "build"
HOST = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
MINGW = "x86_64-w64-mingw32-"
LOCAL_SIGNER = f"{NAME} Local"
TOOLS = BUILD / "package-tools"
TOOL_PYTHON = TOOLS / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
CARGO = os.environ.get("CARGO", "cargo")


def run(*args: str | Path, **options: Any) -> subprocess.CompletedProcess[Any]:
    return subprocess.run([str(a) for a in args], cwd=ROOT, check=True, **options)


def quietly(*args: str | Path) -> None:
    """Hide the output of a successful tool; a failure prints all of it in main()."""
    run(*args, capture_output=True, text=True)


@contextlib.contextmanager
def without_hdiutil_notice() -> Iterator[None]:
    """dmgbuild still calls hdiutil, and macOS 26 reports every call as deprecated.

    Only these notices are dropped, any other message is printed.
    """
    sys.stderr.flush()
    saved = os.dup(2)
    with tempfile.TemporaryFile() as captured:
        os.dup2(captured.fileno(), 2)
        try:
            yield
        finally:
            sys.stderr.flush()
            os.dup2(saved, 2)
            os.close(saved)
            captured.seek(0)
            for line in captured.read().decode(errors="replace").splitlines():
                if not ("hdiutil: WARNING:" in line and "is deprecated" in line):
                    print(line, file=sys.stderr)


def step(number: int, title: str) -> None:
    print(f"\n[{number}/4] {title}", flush=True)


def host_target() -> str:
    output = run("rustc", "-vV", capture_output=True, text=True).stdout
    host = next(
        line.removeprefix("host: ")
        for line in output.splitlines()
        if line.startswith("host: ")
    )
    if sys.platform == "win32":
        return str(CONFIG["windows_target"])
    if (sys.platform == "darwin" and "apple-darwin" not in host) or (
        sys.platform.startswith("linux") and "linux-gnu" not in host
    ):
        raise ValueError("Use a native Rust toolchain for the current OS.")
    return str(host)


def package_targets(system: str) -> list[str]:
    if system == "macos":
        # One application for Apple silicon and Intel.
        return ["aarch64-apple-darwin", "x86_64-apple-darwin"]
    if system == "windows" and HOST != "windows":
        return [str(CONFIG["windows_cross_target"])]
    return [host_target()]


def makensis() -> str | None:
    result = shutil.which("makensis")
    if result or HOST != "windows":
        return result
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        candidate = Path(os.environ.get(variable, "")) / "NSIS/makensis.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def inspector() -> str | None:
    names = ("dumpbin.exe", "llvm-objdump.exe", "objdump.exe", MINGW + "objdump")
    return next(filter(None, map(shutil.which, names)), None)


def mac_tools_ready() -> bool:
    return (
        TOOL_PYTHON.is_file()
        and not subprocess.run(
            [str(TOOL_PYTHON), "-c", "import dmgbuild; from PIL import Image"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        ).returncode
    )


def doctor(system: str = HOST) -> int:
    print(f"{NAME} {VERSION} | {platform.system()} / {platform.machine()}", flush=True)
    missing = [name for name in (CARGO, "rustc", "rustup") if not shutil.which(name)]
    if not missing:
        print(run("rustc", "--version", capture_output=True, text=True).stdout.strip())
        print("Target:", " + ".join(package_targets(system)))
    if system == "macos":
        missing.extend(
            name
            for name in (
                "codesign",
                "hdiutil",
                "otool",
                "install_name_tool",
                "ditto",
                "lipo",
            )
            if not shutil.which(name)
        )
        if not mac_tools_ready():
            missing.append("project DMG tools: run setup")
    elif system == "windows":
        if not makensis():
            missing.append("NSIS (makensis)")
        if not inspector():
            missing.append("dumpbin.exe or objdump for runtime DLL inspection")
        required = (
            ("cl.exe", "rc.exe")
            if HOST == "windows"
            else (MINGW + "gcc", MINGW + "windres")
        )
        missing.extend(name for name in required if not shutil.which(name))
    elif sys.platform.startswith("linux"):
        missing.extend(
            name
            for name in (
                "pkg-config",
                "dpkg-deb",
                "dpkg-shlibdeps",
                "dpkg",
                "cc",
                "xdg-open",
                *CONFIG.get("extra_build_tools", []),
            )
            if not shutil.which(name)
        )
        for package in CONFIG.get("linux_pkgconfig", ["xkbcommon"]):
            if (
                shutil.which("pkg-config")
                and subprocess.run(
                    ["pkg-config", "--exists", package], check=False
                ).returncode
            ):
                missing.append(f"pkg-config dependency: {package}")
    else:
        missing.append("native macOS, Windows or Ubuntu host")
    for item in missing:
        print("MISSING:", item)
    return int(bool(missing))


def setup(system: str = HOST) -> None:
    if sys.platform == "darwin":
        if BUILD.is_symlink():
            raise ValueError("build must not be a symlink")
        BUILD.mkdir(exist_ok=True)
        if not TOOL_PYTHON.exists():
            run(sys.executable, "-m", "venv", TOOLS)
        run(
            TOOL_PYTHON,
            "-m",
            "pip",
            "install",
            "-r",
            ROOT / "scripts/requirements-package.txt",
        )
    run("rustup", "target", "add", *package_targets(system))
    run("rustup", "component", "add", "rustfmt", "clippy")
    print(
        "Project tools prepared. Native compiler/system packages are diagnosed by doctor."
    )


def require_closed() -> None:
    if sys.platform == "darwin":
        processes = run(
            "/bin/ps", "-axo", "comm=", capture_output=True, text=True
        ).stdout.splitlines()
        if any(line.strip().startswith(str(DIST) + "/") for line in processes):
            raise ValueError(
                f"Close the generated {NAME} application before rebuilding. No process was stopped."
            )
    elif sys.platform == "win32":
        run(
            "powershell.exe",
            "-NoProfile",
            "-Command",
            f"if (Get-Process -Name '{BIN}' -ErrorAction SilentlyContinue) {{ Write-Error 'Close {NAME} before rebuilding'; exit 1 }}",
        )
    else:
        for entry in Path("/proc").glob("[0-9]*/exe"):
            try:
                if entry.resolve().is_relative_to(DIST):
                    raise ValueError(
                        f"Close {NAME} before rebuilding. No process was stopped."
                    )
            except (OSError, RuntimeError):
                continue


def compile_release(target: str) -> tuple[dict[str, Path], set[str]]:
    environment = dict(os.environ)
    if sys.platform == "darwin":
        environment.setdefault("MACOSX_DEPLOYMENT_TARGET", "11.0")
    args = [
        CARGO,
        "build",
        "--release",
        "--locked",
        "--target",
        target,
        "--message-format=json-render-diagnostics",
    ]
    binaries = [BIN, *CONFIG.get("cli_binaries", [])]
    for binary in binaries:
        args.extend(["--bin", binary])
    # Cargo writes its progress to stderr, which goes straight to the terminal.
    environment.setdefault("CARGO_TERM_PROGRESS_WHEN", "always")
    environment.setdefault("CARGO_TERM_PROGRESS_WIDTH", "80")
    result = run(*args, env=environment, stdout=subprocess.PIPE, text=True)
    artifacts: dict[str, Path] = {}
    packages: set[str] = set()
    for line in result.stdout.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if message.get("reason") == "compiler-message":
            print(
                message.get("message", {}).get("rendered", ""), file=sys.stderr, end=""
            )
        if message.get("reason") == "compiler-artifact":
            packages.add(message["package_id"])
            if message.get("executable") and message["target"]["name"] in binaries:
                artifacts[message["target"]["name"]] = Path(message["executable"])
    if set(artifacts) != set(binaries):
        raise ValueError(
            "Cargo did not report all requested executables. Previous packages were preserved."
        )
    return artifacts, packages


def public_resources(destination: Path, packages: set[str]) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for source in [
        ROOT / "README.md",
        *(ROOT / "docs").glob("README.*.md"),
        ROOT / "LICENSE",
        *(ROOT / name for name in CONFIG.get("resources", [])),
    ]:
        resource = destination / source.relative_to(ROOT)
        resource.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(
                source,
                resource,
                ignore=shutil.ignore_patterns(".DS_Store", "Icon", "Icon\r"),
            )
        elif source.is_file():
            shutil.copy2(source, resource)
    notices = destination / "third-party-licenses"
    notices.mkdir()
    cargo_home = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
    for package in sorted(packages):
        match = re.search(r"#([^#@]+)@([^@]+)$", package)
        if not match or not package.startswith("registry+"):
            continue
        crate = "-".join(match.groups())
        for folder in (cargo_home / "registry/src").glob(f"*/{crate}"):
            for source in folder.rglob("*"):
                if source.is_file() and any(
                    source.name.upper().startswith(word)
                    for word in ("LICENSE", "COPYING", "NOTICE")
                ):
                    output = notices / crate / source.relative_to(folder)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, output)
    (notices / "cargo-packages.json").write_text(
        json.dumps(sorted(packages), indent=2) + "\n"
    )


def mac_libraries(app: Path, binaries: list[Path]) -> None:
    frameworks = app / "Contents/Frameworks"
    frameworks.mkdir()
    pending = list(binaries)
    seen: set[Path] = set()
    while pending:
        binary = pending.pop()
        if binary in seen:
            continue
        seen.add(binary)
        dependencies = run(
            "otool", "-L", binary, capture_output=True, text=True
        ).stdout.splitlines()
        for line in dependencies:
            # Headers name the file itself, once for each processor.
            if not line.startswith("\t"):
                continue
            dependency = line.strip().split(" (", 1)[0]
            if dependency.startswith(
                (
                    "/System/Library/",
                    "/usr/lib/",
                    "@rpath/",
                    "@loader_path/",
                    "@executable_path/",
                )
            ):
                if (
                    dependency.startswith("@")
                    and not (frameworks / Path(dependency).name).exists()
                ):
                    raise ValueError(
                        f"Unresolved application library: {dependency}; use a self-contained release toolchain."
                    )
                continue
            source = Path(dependency)
            if not source.is_file():
                raise ValueError(f"Missing linked library: {source}")
            output = frameworks / source.name
            if not output.exists():
                shutil.copyfile(source, output)
                output.chmod(0o755)
                run("install_name_tool", "-id", "@rpath/" + source.name, output)
                pending.append(output)
            run(
                "install_name_tool",
                "-change",
                dependency,
                "@rpath/" + source.name,
                binary,
            )
    for binary in binaries:
        if any(frameworks.iterdir()):
            run(
                "install_name_tool",
                "-add_rpath",
                "@executable_path/../Frameworks",
                binary,
            )


def signing_identity() -> str:
    """A chosen certificate, the local one from the sign action, or a one-time signature."""
    chosen = os.environ.get(CONFIG["signing_variable"])
    if chosen:
        return chosen
    known = run(
        *("security", "find-identity", "-p", "codesigning"),
        capture_output=True,
        text=True,
    ).stdout
    return LOCAL_SIGNER if f'"{LOCAL_SIGNER}"' in known else "-"


def sign_app(app: Path, identity: str) -> None:
    """Sign the bundle; a refused local certificate must not leave the build without a DMG.

    macOS asks whether codesign may use the new key. After Deny or a missed dialog codesign
    fails with errSecInternalComponent, so the same permission is requested in the terminal.
    """

    def sign(chosen: str) -> None:
        quietly("codesign", "--force", "--deep", "--sign", chosen, app)

    if identity != LOCAL_SIGNER:
        sign(identity)
        return
    print("If macOS asks about the key, enter the Mac password and choose Always Allow.", flush=True)
    try:
        sign(identity)
        return
    except subprocess.CalledProcessError as error:
        print(f"macOS did not let codesign use the key: {(error.stderr or '').strip()}")
    if sys.stdin.isatty():
        print("Allow it here: type the Mac login password, it stays invisible.", flush=True)
        keychain = Path.home() / "Library/Keychains/login.keychain-db"
        try:
            run(
                *("security", "set-key-partition-list", "-s", "-l", LOCAL_SIGNER),
                *("-S", "apple-tool:,apple:,codesign:", keychain),
                stdout=subprocess.DEVNULL,
            )
            sign(identity)
            return
        except subprocess.CalledProcessError:
            print("The key is still closed.")
    print("Signed for this build only: macOS will ask for access again after an update.")
    sign("-")


def create_signer() -> None:
    """Create a certificate in the login keychain, so macOS recognises every next build.

    macOS binds the permission to press keys to the signature. The certificate works only
    on this Mac and does not replace a paid Developer ID.
    """
    if HOST != "macos":
        raise ValueError("The local certificate is needed only on macOS")
    if signing_identity() == LOCAL_SIGNER:
        print(f'The certificate "{LOCAL_SIGNER}" already exists.')
        return
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        config, key = folder / "config", folder / "key.pem"
        certificate, bundle = folder / "certificate.pem", folder / "bundle.p12"
        config.write_text(
            "[req]\ndistinguished_name = name\nprompt = no\nx509_extensions = usage\n"
            f"[name]\nCN = {LOCAL_SIGNER}\n"
            "[usage]\nbasicConstraints = critical,CA:false\n"
            "keyUsage = critical,digitalSignature\nextendedKeyUsage = critical,codeSigning\n"
        )
        openssl = "/usr/bin/openssl"
        # The password protects only this temporary file between two commands.
        password = os.urandom(16).hex()
        quietly(
            *(openssl, "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes"),
            *("-days", "3650", "-config", config, "-keyout", key, "-out", certificate),
        )
        quietly(
            *(openssl, "pkcs12", "-export", "-keypbe", "PBE-SHA1-3DES"),
            *("-certpbe", "PBE-SHA1-3DES", "-macalg", "sha1", "-name", LOCAL_SIGNER),
            *("-inkey", key, "-in", certificate, "-out", bundle),
            *("-passout", f"pass:{password}"),
        )
        keychain = Path.home() / "Library/Keychains/login.keychain-db"
        quietly(
            *("security", "import", bundle, "-k", keychain, "-P", password),
            *("-T", "/usr/bin/codesign"),
        )
    print(f'Created the certificate "{LOCAL_SIGNER}" in the login keychain.')
    print(
        "At the next build macOS asks for the keychain password: choose Always Allow."
    )


def dmg_background(folder: Path) -> Path:
    """Draw the disk image window for normal and Retina screens; dmgbuild joins the pair."""
    from PIL import Image, ImageDraw, ImageFont

    fonts = ROOT / "assets/fonts"
    top, bottom, ink, muted, lime = (
        (214, 238, 227),
        (243, 248, 245),
        "#143027",
        "#52695f",
        "#d6f56a",
    )
    for scale in (1, 2):
        # Everything is drawn four times larger and reduced, so curves stay smooth.
        zoom = scale * 4
        width, height = 680 * zoom, 440 * zoom
        gradient = Image.new("RGB", (1, 256))
        for row in range(256):
            gradient.putpixel(
                (0, row),
                tuple(round(a + (b - a) * row / 255) for a, b in zip(top, bottom)),
            )
        image = gradient.resize((width, height), Image.Resampling.BICUBIC)
        draw = ImageDraw.Draw(image)

        def text(y: int, line: str, size: int, font: str, color: str) -> None:
            face = ImageFont.truetype(str(fonts / font), size * zoom)
            draw.text((width / 2, y * zoom), line, font=face, fill=color, anchor="mm")

        text(52, f"{NAME} {VERSION}", 30, "Onest-SemiBold.ttf", ink)
        text(88, "Drag Keyscribe to Applications", 15, "Onest-Regular.ttf", muted)
        # A lime key with an arrow points from the application to the folder.
        box = (300, 192, 380, 252)
        draw.rounded_rectangle(
            [value * zoom for value in (box[0], box[1] + 5, box[2], box[3] + 5)],
            16 * zoom,
            fill="#a9c94a",
        )
        draw.rounded_rectangle([value * zoom for value in box], 16 * zoom, fill=lime)
        points = [(322, 222), (357, 222), (345, 210), (357, 222), (345, 234)]
        draw.line(
            [(x * zoom, y * zoom) for x, y in points],
            fill="#182e10",
            width=4 * zoom,
            joint="curve",
        )
        text(
            392,
            "Перетащи Keyscribe в Applications и открой оттуда",
            13,
            "Onest-Regular.ttf",
            muted,
        )
        image = image.resize((680 * scale, 440 * scale), Image.Resampling.LANCZOS)
        name = "background.png" if scale == 1 else "background@2x.png"
        image.save(folder / name, dpi=(72 * scale, 72 * scale))
    return folder / "background.png"


def mac_package(
    stage: Path, artifacts: dict[str, Path], packages: set[str], label: str
) -> tuple[Path, list[Path]]:
    from dmgbuild import build_dmg

    app = stage / f"{NAME}.app"
    executables = app / "Contents/MacOS"
    resources = app / "Contents/Resources"
    executables.mkdir(parents=True)
    for name, source in artifacts.items():
        shutil.copy2(source, executables / name)
    public_resources(resources, packages)
    plist = plistlib.loads((ROOT / "packaging/macos/Info.plist").read_bytes())
    plist.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION)
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(plist))
    shutil.copyfile(ROOT / CONFIG["mac_icon"], resources / plist["CFBundleIconFile"])
    mac_libraries(app, [executables / name for name in artifacts])
    identity = signing_identity()
    if identity == "-":
        print(
            "Signed for this build only: macOS will ask for access again after an update."
        )
        print("To keep the access between builds run once: ./build.command sign")
    sign_app(app, identity)
    quietly("codesign", "--verify", "--deep", "--strict", app)
    background = dmg_background(stage)
    dmg = stage / f"{NAME}-{VERSION}-macos-{label}.dmg"

    def verify_copy(mount_point: str, _options: Any) -> None:
        quietly(
            "codesign", "--verify", "--deep", "--strict", Path(mount_point) / app.name
        )

    with without_hdiutil_notice():
        build_dmg(
            str(dmg),
            # Finder may take the picture of another open disk with the same name.
            f"{NAME} {VERSION}",
            settings={
                "files": [str(app)],
                "symlinks": {"Applications": "/Applications"},
                "icon": str(ROOT / CONFIG["mac_icon"]),
                "background": str(background),
                "window_rect": ((180, 180), (680, 440)),
                "icon_locations": {app.name: (180, 222), "Applications": (500, 222)},
                "icon_size": 112,
                "text_size": 14,
                "default_view": "icon-view",
                "format": "UDZO",
                "show_toolbar": False,
                "show_status_bar": False,
                "show_sidebar": False,
                "include_icon_view_settings": True,
                "create_hook": verify_copy,
            },
        )
    quietly("hdiutil", "verify", dmg)
    print("Signature and disk image verified")
    archive = stage / f"{NAME}-macos-{label}.zip"
    run("ditto", "-c", "-k", "--norsrc", "--keepParent", app, archive)
    return app, [dmg, archive]


def windows_libraries(bundle: Path) -> None:
    """Every DLL must belong to Windows; compiler runtimes travel with the application."""
    tool = inspector()
    if not tool:
        raise ValueError("A DLL dependency inspector is required, see doctor.")
    runtimes = ("vcruntime", "msvcp", "libgcc", "libstdc", "libwinpthread")
    search = [Path(part) for part in os.environ.get("PATH", "").split(os.pathsep)]
    if HOST == "windows":
        search.append(Path(os.environ["SystemRoot"]) / "System32")
    else:
        search.extend(Path("/usr/lib/gcc/x86_64-w64-mingw32").glob("*"))
        search.append(Path("/usr/x86_64-w64-mingw32/lib"))
    pending = list(bundle.glob("*.exe"))
    seen: set[str] = set()
    while pending:
        binary = pending.pop()
        if binary.name.lower() in seen:
            continue
        seen.add(binary.name.lower())
        flag = "/DEPENDENTS" if "dumpbin" in Path(tool).name.lower() else "-p"
        output = run(tool, flag, binary, capture_output=True, text=True).stdout
        dependencies = re.findall(
            r"(?im)^\s*(?:DLL Name:\s*)?([\w.+-]+\.dll)\s*$", output
        )
        if not dependencies:
            raise ValueError(
                f"No DLL import table reported for {binary.name}; verify the inspector."
            )
        for dependency in dependencies:
            if not dependency.lower().startswith(runtimes):
                continue
            source = next(
                (
                    folder / dependency
                    for folder in search
                    if (folder / dependency).is_file()
                ),
                None,
            )
            if source is None:
                raise ValueError(
                    f"Missing runtime DLL: {dependency}. No incomplete installer was promoted."
                )
            target = bundle / dependency
            if not target.exists():
                shutil.copy2(source, target)
                pending.append(target)


def nsis_files(bundle: Path) -> str:
    """List every file, so the uninstaller never deletes a folder with foreign files."""

    def quoted(path: Path) -> str:
        return str(path).replace("/", "\\").replace("$", "$$")

    install, remove = [], []
    for folder in [bundle, *sorted(p for p in bundle.rglob("*") if p.is_dir())]:
        inside = "$INSTDIR"
        if folder != bundle:
            inside += "\\" + quoted(folder.relative_to(bundle))
        files = sorted(path for path in folder.iterdir() if path.is_file())
        if files:
            install.append(f'  SetOutPath "{inside}"')
        for path in files:
            source = quoted(path) if HOST == "windows" else str(path)
            install.append(f'  File "{source}"')
            remove.append(f'  Delete "{inside}\\{quoted(Path(path.name))}"')
    folders = sorted((p for p in bundle.rglob("*") if p.is_dir()), reverse=True)
    remove.extend(
        f'  RMDir "$INSTDIR\\{quoted(folder.relative_to(bundle))}"'
        for folder in folders
    )
    return "\n".join(
        ["!macro INSTALL_FILES", *install, "!macroend"]
        + ["!macro REMOVE_FILES", *remove, "!macroend", ""]
    )


def windows_package(
    stage: Path, artifacts: dict[str, Path], packages: set[str], label: str
) -> tuple[Path, list[Path]]:
    bundle = stage / CONFIG["windows_directory"]
    bundle.mkdir()
    for name, source in artifacts.items():
        filename = CONFIG["windows_executable"] if name == BIN else name + ".exe"
        shutil.copy2(source, bundle / filename)
    public_resources(bundle, packages)
    windows_libraries(bundle)
    compiler = makensis()
    if not compiler:
        raise ValueError("NSIS is required")
    installer = stage / f"{NAME}-{VERSION}-windows-{label}-setup.exe"
    # The byte order mark tells NSIS that the text is UTF-8.
    script = stage / "installer.nsi"
    script.write_text(
        f'!include "{stage / "files.nsh"}"\n'
        + (ROOT / "packaging/installer.nsi").read_text(encoding="utf-8"),
        encoding="utf-8-sig",
    )
    (stage / "files.nsh").write_text(nsis_files(bundle), encoding="utf-8-sig")
    values = {
        "APP_NAME": NAME,
        "APP_ID": CONFIG["identifier"],
        "VERSION": VERSION,
        "EXE": CONFIG["windows_executable"],
        "ICON": ROOT / CONFIG["windows_icon"],
        "LICENSE": ROOT / "LICENSE",
        "OUTPUT": installer,
    }
    quietly(
        compiler,
        "-V2",
        "-WX",
        *(f"-D{key}={value}" for key, value in values.items()),
        script,
    )
    archive = Path(
        shutil.make_archive(str(stage / f"{NAME}-windows-x64"), "zip", bundle)
    )
    return bundle, [installer, archive]


def linux_package(
    stage: Path, artifacts: dict[str, Path], packages: set[str], label: str
) -> tuple[Path, list[Path]]:
    slug = CONFIG["linux_name"]
    bundle = stage / slug
    bundle.mkdir()
    for name, source in artifacts.items():
        shutil.copy2(source, bundle / name)
    public_resources(bundle, packages)
    deb = stage / "deb"
    prefix = deb / "opt" / slug
    shutil.copytree(bundle, prefix)
    for name in artifacts:
        launcher = deb / "usr/bin" / (slug if name == BIN else name)
        launcher.parent.mkdir(parents=True, exist_ok=True)
        launcher.write_text(f'#!/bin/sh\nexec "/opt/{slug}/{name}" "$@"\n')
        launcher.chmod(0o755)
    desktop = deb / f"usr/share/applications/{slug}.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text(
        f"[Desktop Entry]\nType=Application\nName={NAME}\nExec=/usr/bin/{slug}\nIcon={slug}\nTerminal=false\nCategories=Utility;\n"
    )
    icon = deb / f"usr/share/icons/hicolor/128x128/apps/{slug}.png"
    icon.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / CONFIG["linux_icon"], icon)
    control = stage / "debian/control"
    control.parent.mkdir()
    control.write_text(
        f"Source: {slug}\nSection: utils\nPriority: optional\nMaintainer: d9911\n\nPackage: {slug}\nArchitecture: any\nDescription: {NAME} desktop application\n"
    )
    command = ["dpkg-shlibdeps", "-O", *(f"-e{bundle / name}" for name in artifacts)]
    result = subprocess.run(
        command, cwd=stage, check=True, capture_output=True, text=True
    )
    dependencies = next(
        (
            line.removeprefix("shlibs:Depends=")
            for line in result.stdout.splitlines()
            if line.startswith("shlibs:Depends=")
        ),
        "",
    )
    dependencies = ", ".join(filter(None, [dependencies, *CONFIG["linux_runtime"]]))
    architecture = run(
        "dpkg", "--print-architecture", capture_output=True, text=True
    ).stdout.strip()
    if {"aarch64": "arm64", "x86_64": "amd64"}.get(label) != architecture:
        raise ValueError("Target architecture differs from the native Debian host")
    info = deb / "DEBIAN/control"
    info.parent.mkdir()
    info.write_text(
        f"Package: {slug}\nVersion: {VERSION}\nArchitecture: {architecture}\nMaintainer: d9911\nSection: utils\nPriority: optional\nDepends: {dependencies}\nDescription: {NAME} desktop application\n"
    )
    guard = f"""#!/bin/sh
set -eu
for process in /proc/[0-9]*/cmdline; do
    [ -r "$process" ] || continue
    command=$(tr '\\000' '\\n' < "$process" 2>/dev/null | head -n 1)
    case "$command" in
        /opt/{slug}/*|/usr/bin/{slug}) echo "Close {NAME} before updating or removing it." >&2; exit 1 ;;
    esac
done
exit 0
"""
    for name in ("preinst", "prerm"):
        script = deb / "DEBIAN" / name
        script.write_text(guard)
        script.chmod(0o755)
    notice = deb / f"usr/share/doc/{slug}/copyright"
    notice.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "LICENSE", notice)
    installer = stage / f"{slug}_{VERSION}_{architecture}.deb"
    # Container/CI umasks may be 000; Debian control directories must not be world-writable.
    for entry in deb.rglob("*"):
        if entry.is_dir():
            entry.chmod(0o755)
        elif entry.is_file():
            entry.chmod(0o755 if entry.stat().st_mode & 0o111 else 0o644)
    quietly("dpkg-deb", "--root-owner-group", "--build", deb, installer)
    quietly("dpkg-deb", "--info", installer)
    return bundle, [installer]


def promote(
    stage: Path, application: Path, installers: list[Path], target: str
) -> None:
    manifest = stage / "package.json"
    manifest.write_text(
        json.dumps(
            {
                "name": NAME,
                "version": VERSION,
                "target": target,
                "host": platform.platform(),
                "application": application.name,
                "installers": [path.name for path in installers],
            },
            indent=2,
        )
        + "\n"
    )
    outputs = [application, *installers, manifest]
    # Validate every destination before replacing even the first output.
    for source in outputs:
        if (DIST / source.name).is_symlink():
            raise ValueError(
                "Refusing to replace an output symlink; previous packages preserved"
            )
    require_closed()
    backup = stage / "previous-release"
    backup.mkdir()
    saved: list[tuple[Path, Path]] = []
    moved: list[Path] = []
    try:
        for source in outputs:
            destination = DIST / source.name
            if destination.exists():
                previous = backup / source.name
                destination.rename(previous)
                saved.append((previous, destination))
            source.rename(destination)
            moved.append(destination)
    except BaseException:
        for destination in reversed(moved):
            destination.rename(stage / ("incomplete-" + destination.name))
        for previous, destination in reversed(saved):
            previous.rename(destination)
        raise


def archive_previous(current: list[str]) -> None:
    """Outdated packages leave dist, so an old installer is not opened by mistake."""
    previous = DIST / "previous"
    for package in list(DIST.iterdir()):
        match = re.search(r"[-_](\d+\.\d+\.\d+)[-_].*\.(?:dmg|deb|exe)$", package.name)
        outdated = match and match[1] != VERSION
        if "macos" in "".join(current):
            outdated = outdated or (
                "macos" in package.name and package.name not in current
            )
        if outdated and package.is_file():
            previous.mkdir(exist_ok=True)
            package.replace(previous / package.name)
            print("Older package moved:", previous / package.name)


def build(system: str = HOST) -> Path:
    step(1, "Checking the tools")
    if doctor(system):
        raise ValueError("Resolve doctor diagnostics before building.")
    if BUILD.is_symlink() or DIST.is_symlink():
        raise ValueError("build/dist must be ordinary project directories")
    require_closed()
    BUILD.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)
    targets = package_targets(system)
    label = "universal" if len(targets) > 1 else targets[0].split("-", 1)[0]
    with (BUILD / "package.lock").open("a+b") as lock:
        if os.name == "nt":
            msvcrt: Any = __import__("msvcrt")
            lock.write(b"0")
            lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        step(2, "Compiling, the first time takes several minutes")
        if system == "macos":
            run("rustup", "target", "add", *targets)
        builds = [compile_release(target) for target in targets]
        artifacts, packages = builds[0][0], set().union(*(used for _, used in builds))
        step(3, "Packing the application and the installer")
        with tempfile.TemporaryDirectory(prefix="package-", dir=BUILD) as directory:
            stage = Path(directory)
            if len(builds) > 1:
                (stage / "universal").mkdir()
                for name in artifacts:
                    joined = stage / "universal" / name
                    sources = [files[name] for files, _ in builds]
                    run("lipo", "-create", *sources, "-output", joined)
                    artifacts[name] = joined
            packager = (
                mac_package
                if system == "macos"
                else windows_package if system == "windows" else linux_package
            )
            application, installers = packager(stage, artifacts, packages, label)
            if not installers or not all(path.is_file() for path in installers):
                raise ValueError("Installer missing; previous output preserved")
            step(4, "Moving the files to dist")
            promote(stage, application, installers, " + ".join(targets))
            archive_previous([installer.name for installer in installers])
            final = DIST / application.name
            print("Application:", final)
            for installer in installers:
                print("Package:", DIST / installer.name)
            return DIST / installers[0].name


def docker() -> str:
    """Find Docker and, on macOS, start OrbStack when it is installed but closed."""
    program = shutil.which("docker")
    bundled = Path.home() / ".orbstack/bin/docker"
    if not program and bundled.exists():
        program = str(bundled)
    if not program:
        raise ValueError(
            "Docker is needed for the other systems. On a Mac install OrbStack: https://orbstack.dev"
        )

    def ready() -> bool:
        return not subprocess.run(
            [program, "info"], capture_output=True, check=False
        ).returncode

    if not ready() and HOST == "macos" and Path("/Applications/OrbStack.app").exists():
        print("Starting OrbStack...")
        run("open", "-ga", "OrbStack")
        for _ in range(60):
            if ready():
                break
            time.sleep(1)
    if not ready():
        raise ValueError("Docker does not answer. Open OrbStack or Docker and repeat.")
    return program


def container_build(program: str, system: str, processor: str) -> list[Path]:
    """Build one package in a container and copy the finished files to dist."""
    image = f"keyscribe-build:{system}-{processor}"
    name = f"{system}-{processor}"
    output = BUILD / "containers" / name
    output.mkdir(parents=True, exist_ok=True)
    print("Preparing the tools, the first time takes several minutes", flush=True)
    run(
        *(program, "build", "--platform", f"linux/{processor}", "--target", system),
        *("--build-arg", f"RUST={CONFIG['container_rust']}", "--tag", image),
        *("--file", ROOT / "packaging/container/Dockerfile", ROOT / "scripts"),
    )
    run(
        *(program, "run", "--rm", "--platform", f"linux/{processor}"),
        *("--volume", f"{ROOT}:/src:ro", "--volume", f"{output}:/out"),
        # Volumes keep compiled dependencies between the runs.
        *("--volume", f"keyscribe-target-{name}:/target"),
        *("--volume", f"keyscribe-crates-{processor}:/root/.cargo/registry"),
        *("--env", "KEYSCRIBE_OUTPUT=/out", "--env", "CARGO_TARGET_DIR=/target"),
        *("--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONUTF8=1"),
        *("--workdir", "/out", image),
        *("python3", "/src/scripts/project.py", "build", "--platform", system),
    )
    manifest = json.loads((output / "dist/package.json").read_text())
    DIST.mkdir(exist_ok=True)
    files = [DIST / file for file in manifest["installers"]]
    if system == "linux" and not any(processor in file.name for file in files):
        raise ValueError(f"Docker used another processor instead of {processor}")
    for file in files:
        shutil.copyfile(output / "dist" / file.name, file)
    return files


def build_everything() -> int:
    """One start, packages for every system. A failure does not stop the others."""
    DIST.mkdir(exist_ok=True)
    results: list[tuple[str, str]] = []
    failed = False

    def attempt(title: str, work: Callable[[], list[str]]) -> None:
        nonlocal failed
        print(f"\n======== {title} ========", flush=True)
        try:
            results.append((title, ", ".join(work())))
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            failed = True
            print(f"ERROR: {error}", file=sys.stderr)
            results.append((title, "FAILED, the reason is above"))

    def native() -> list[str]:
        run(sys.executable, Path(__file__).resolve(), "build")
        return list(json.loads((DIST / "package.json").read_text())["installers"])

    if HOST == "macos":
        attempt("macOS, Apple silicon and Intel", native)
    else:
        results.append(("macOS", "skipped: Apple tools exist only on a Mac"))
    processors = ["arm64", "amd64"]
    if platform.machine().lower() in ("x86_64", "amd64"):
        processors.reverse()
    jobs = [
        ("Ubuntu, " + processors[0], "linux", processors[0]),
        # The Windows compiler runs on any processor, the native one is faster.
        ("Windows, x64", "windows", processors[0]),
        ("Ubuntu, " + processors[1], "linux", processors[1]),
    ]
    try:
        program = docker()
    except ValueError as error:
        failed = True
        results.extend((title, str(error)) for title, _, _ in jobs)
    else:
        for title, system, processor in jobs:
            attempt(
                title,
                lambda system=system, processor=processor: [
                    file.name for file in container_build(program, system, processor)
                ],
            )
    archive_previous([])
    packages = sorted(
        path
        for path in DIST.iterdir()
        if path.suffix in (".dmg", ".deb", ".exe", ".zip") and path.is_file()
    )
    (DIST / "SHA256SUMS.txt").write_text(
        "".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            for path in packages
        )
    )
    print("\n======== Result ========")
    for title, result in results:
        print(f"{title}: {result}")
    print("Folder:", DIST)
    return int(failed)


def open_path(path: Path) -> None:
    if sys.platform == "darwin":
        run("open", path)
    elif sys.platform == "win32":
        os.startfile(str(path))
    else:
        run("xdg-open", path)


def run_release() -> None:
    manifest = json.loads((DIST / "package.json").read_text())
    path = DIST / manifest["application"]
    if sys.platform == "darwin":
        open_path(path)
    else:
        executable = path / (CONFIG["windows_executable"] if os.name == "nt" else BIN)
        if not executable.is_file():
            raise ValueError("Release missing; run build first")
        subprocess.Popen(
            [str(executable)], cwd=executable.parent, start_new_session=True
        )


def main() -> int:
    # Behind a pipe Python would keep the text until the end; show every line at once.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        nargs="?",
        default="help",
        choices=[
            "help",
            "doctor",
            "setup",
            "sign",
            "dev",
            "all",
            "build",
            "local",
            "run",
            "start",
            "cli",
        ],
    )
    parser.add_argument(
        "--platform", choices=["macos", "windows", "linux"], default=HOST
    )
    args = parser.parse_args()
    cross = (HOST, args.platform) == ("linux", "windows")
    if args.platform != HOST and not cross:
        raise ValueError(
            f"Use the all action to build {args.platform} packages on {HOST}"
        )
    if args.action == "help":
        print(
            f"{NAME}: ./build.command <action> / build.cmd <action> / make <action>\nVersion from Cargo.toml: {VERSION}\n"
        )
        for action, meaning in (
            ("doctor", "Read-only native tool diagnosis"),
            ("setup", "Prepare project packaging tools"),
            ("sign", "macOS: keep the permission between builds"),
            ("dev", "Existing Cargo development GUI"),
            ("all", "Installers for macOS, Windows and Ubuntu"),
            ("build", "Installer for the current system"),
            ("local", "Build and open installer for manual installation"),
            ("run", "Open existing release without rebuilding"),
            ("start", "Build and run release"),
            ("cli", "Existing headless CLI, where provided"),
        ):
            print(f"  {action:8} {meaning}")
        print("Output:", DIST)
        return 0
    if args.action == "setup":
        setup(args.platform)
        return 0
    if args.action == "sign":
        create_signer()
        return 0
    if args.action == "doctor":
        code = doctor(args.platform)
        print("Read-only check: nothing was installed or changed.")
        return code
    if args.action in ("dev", "cli"):
        binary = (
            BIN
            if args.action == "dev"
            else next(iter(CONFIG.get("cli_binaries", [])), None)
        )
        if not binary:
            raise ValueError("This application has no separate CLI")
        return subprocess.call([CARGO, "run", "--locked", "--bin", binary], cwd=ROOT)
    if args.action == "all":
        return build_everything()
    if args.action in ("build", "local", "start"):
        if sys.platform == "darwin" and Path(sys.prefix) != TOOLS:
            if not mac_tools_ready():
                print("Preparing the project DMG tools once...", flush=True)
                setup()
            return subprocess.call(
                [str(TOOL_PYTHON), str(Path(__file__).resolve()), args.action], cwd=ROOT
            )
        installer = build(args.platform)
        if args.action == "local":
            open_path(installer)
        elif args.action == "start":
            run_release()
        return 0
    run_release()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        if error.stderr:
            print(error.stderr, file=sys.stderr)
        if error.stdout:
            for line in error.stdout.splitlines():
                try:
                    message = json.loads(line)
                    if message.get("reason") == "compiler-message":
                        print(message["message"].get("rendered", ""), file=sys.stderr)
                except ValueError:
                    print(line, file=sys.stderr)
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
