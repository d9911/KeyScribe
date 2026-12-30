"""Desktop packages for macOS, Windows and Linux. Local builds only; no Git or uploads."""

from __future__ import annotations

import argparse
import contextlib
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

import release
from common import (
    APP,
    BIN,
    CARGO,
    CONFIG,
    DIST,
    NAME,
    PACKAGING,
    ROOT,
    TOOL_PYTHON,
    TOOLS,
    VERSION,
    WORK,
    public_resources,
    run,
)
from linux import linux_package

HOST = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
MINGW = "x86_64-w64-mingw32-"
LOCAL_SIGNER = f"{NAME} Local"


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


def package_targets(system: str, arch: str = "x86_64") -> list[str]:
    if system == "macos":
        # One application for Apple silicon and Intel.
        return ["aarch64-apple-darwin", "x86_64-apple-darwin"]
    if system == "windows" and arch == "arm64":
        return [str(CONFIG["windows_arm64_target"])]
    if system == "windows" and HOST != "windows":
        return [str(CONFIG["windows_cross_target"])]
    return [host_target()]


def package_label(system: str, target: str) -> str:
    """The processor in a file name: Linux packages say aarch64, the others arm64."""
    processor = target.split("-", 1)[0]
    return "arm64" if processor == "aarch64" and system != "linux" else processor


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
            cwd=APP,
            capture_output=True,
            check=False,
        ).returncode
    )


def doctor(system: str = HOST, arch: str = "x86_64") -> int:
    print(f"{NAME} {VERSION} | {platform.system()} / {platform.machine()}", flush=True)
    missing = [name for name in (CARGO, "rustc", "rustup") if not shutil.which(name)]
    if not missing:
        print(run("rustc", "--version", capture_output=True, text=True).stdout.strip())
        print("Target:", " + ".join(package_targets(system, arch)))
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
        if arch == "arm64":
            # The C code of the TLS library is compiled by clang-cl for this processor.
            required += ("clang-cl.exe",)
        missing.extend(name for name in required if not shutil.which(name))
    elif sys.platform.startswith("linux"):
        missing.extend(
            name
            for name in (
                *CONFIG["linux_build_tools"],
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


def setup(system: str = HOST, arch: str = "x86_64") -> None:
    if sys.platform == "darwin":
        if WORK.is_symlink():
            raise ValueError("app/target/packaging must not be a symlink")
        WORK.mkdir(parents=True, exist_ok=True)
        if not TOOL_PYTHON.exists():
            run(sys.executable, "-m", "venv", TOOLS)
        run(
            TOOL_PYTHON,
            "-m",
            "pip",
            "install",
            "-r",
            PACKAGING / "macos/requirements.txt",
        )
    run("rustup", "target", "add", *package_targets(system, arch))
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
    if target.endswith("-windows-msvc"):
        # The C++ runtime goes inside, so one EXE works without installation.
        name = target.upper().replace("-", "_")
        environment.setdefault(
            f"CARGO_TARGET_{name}_RUSTFLAGS", "-Ctarget-feature=+crt-static"
        )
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

    fonts = APP / "assets/fonts"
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
    plist = plistlib.loads((PACKAGING / "macos/Info.plist").read_bytes())
    plist.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION)
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(plist))
    shutil.copyfile(APP / CONFIG["mac_icon"], resources / plist["CFBundleIconFile"])
    mac_libraries(app, [executables / name for name in artifacts])
    identity = signing_identity()
    if identity == "-":
        print(
            "Signed for this build only: macOS will ask for access again after an update."
        )
        print("To keep the access between builds run once: sh command/Build.command sign")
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
                "icon": str(APP / CONFIG["mac_icon"]),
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
    archive = stage / f"{NAME}-{VERSION}-macos-{label}.zip"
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
    bundle = stage / (
        CONFIG["windows_directory"] if label == "x86_64" else f"windows-{label}"
    )
    bundle.mkdir()
    for name, source in artifacts.items():
        filename = CONFIG["windows_executable"] if name == BIN else name + ".exe"
        shutil.copy2(source, bundle / filename)
    public_resources(bundle, packages)
    windows_libraries(bundle)
    if any(bundle.glob("*.dll")):
        raise ValueError("The EXE needs DLL files, so it would not work as one file")
    compiler = makensis()
    if not compiler:
        raise ValueError("NSIS is required")
    installer = stage / f"{NAME}-{VERSION}-windows-{label}-setup.exe"
    # The byte order mark tells NSIS that the text is UTF-8.
    script = stage / "installer.nsi"
    script.write_text(
        f'!include "{stage / "files.nsh"}"\n'
        + (PACKAGING / "installer.nsi").read_text(encoding="utf-8"),
        encoding="utf-8-sig",
    )
    (stage / "files.nsh").write_text(nsis_files(bundle), encoding="utf-8-sig")
    values = {
        "APP_NAME": NAME,
        "APP_ID": CONFIG["identifier"],
        "VERSION": VERSION,
        "EXE": CONFIG["windows_executable"],
        "ICON": APP / CONFIG["windows_icon"],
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
    program = stage / f"{NAME}-{VERSION}-windows-{label}.exe"
    shutil.copy2(bundle / CONFIG["windows_executable"], program)
    portable = str(stage / f"{NAME}-{VERSION}-windows-{label}-portable")
    archive = Path(shutil.make_archive(portable, "zip", bundle))
    return bundle, [installer, program, archive]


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
    """Outdated packages leave build, so an old installer is not opened by mistake."""
    previous = DIST / "previous"
    for package in list(DIST.iterdir()):
        match = re.search(r"[-_](\d+\.\d+\.\d+)[-_].*\.(?:dmg|deb|exe|zip|rpm|AppImage|zst|gz)$", package.name)
        outdated = match and match[1] != VERSION
        if "macos" in "".join(current):
            outdated = outdated or (
                "macos" in package.name and package.name not in current
            )
        if outdated and package.is_file():
            previous.mkdir(exist_ok=True)
            package.replace(previous / package.name)
            print("Older package moved:", previous / package.name)


def build(system: str = HOST, arch: str = "x86_64") -> Path:
    step(1, "Checking the tools")
    if doctor(system, arch):
        raise ValueError("Resolve doctor diagnostics before building.")
    if WORK.is_symlink() or DIST.is_symlink():
        raise ValueError("The build folders must be ordinary project directories")
    require_closed()
    WORK.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)
    targets = package_targets(system, arch)
    with (WORK / "package.lock").open("a+b") as lock:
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
        if system == "macos" or arch == "arm64":
            run("rustup", "target", "add", *targets)
        builds = [compile_release(target) for target in targets]
        packages = set().union(*(used for _, used in builds))
        # The label in the file names and the programs for it; the last one stays open for a start.
        variants = [
            (package_label(system, target), files)
            for target, (files, _) in zip(targets, builds)
        ]
        step(3, "Packing the application and the installer")
        with tempfile.TemporaryDirectory(prefix="package-", dir=WORK) as directory:
            stage = Path(directory)
            if len(builds) > 1:
                universal = {}
                (stage / "joined").mkdir()
                for name in builds[0][0]:
                    universal[name] = stage / "joined" / name
                    sources = [files[name] for files, _ in builds]
                    run("lipo", "-create", *sources, "-output", universal[name])
                variants.append(("universal", universal))
            packager = (
                mac_package
                if system == "macos"
                else windows_package if system == "windows" else linux_package
            )
            installers: list[Path] = []
            for label, artifacts in variants:
                folder = stage / label
                folder.mkdir()
                application, files = packager(folder, artifacts, packages, label)
                # The files of the last variant come first: local opens the universal DMG.
                installers = [*files, *installers]
            if not installers or not all(path.is_file() for path in installers):
                raise ValueError("Installer missing; previous output preserved")
            step(4, "Moving the files to build")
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
    """Build one package in a container and copy the finished files to build."""
    image = f"keyscribe-build:{system}-{processor}"
    name = f"{system}-{processor}"
    output = WORK / "containers" / name
    output.mkdir(parents=True, exist_ok=True)
    print("Preparing the tools, the first time takes several minutes", flush=True)
    run(
        *(program, "build", "--platform", f"linux/{processor}", "--target", system),
        *("--build-arg", f"RUST={CONFIG['container_rust']}", "--tag", image),
        *("--file", PACKAGING / "container/Dockerfile", ROOT / "tools"),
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
        *("python3", "/src/tools/project.py", "build", "--platform", system),
    )
    manifest = json.loads((output / "build/package.json").read_text())
    DIST.mkdir(exist_ok=True)
    files = [DIST / file for file in manifest["installers"]]
    if system == "linux" and not any(processor in file.name for file in files):
        raise ValueError(f"Docker used another processor instead of {processor}")
    for file in files:
        # With the permissions: an AppImage must stay executable.
        shutil.copy2(output / "build" / file.name, file)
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

    def native(*options: str) -> list[str]:
        run(sys.executable, Path(__file__).resolve(), "build", *options)
        return list(json.loads((DIST / "package.json").read_text())["installers"])

    if HOST == "macos":
        attempt("macOS, Apple silicon and Intel", native)
    else:
        results.append(("macOS", "skipped: Apple tools exist only on a Mac"))
    processors = ["arm64", "amd64"]
    if platform.machine().lower() in ("x86_64", "amd64"):
        processors.reverse()
    jobs = [
        ("Linux, " + processors[0], "linux", processors[0]),
        # The Windows compiler runs on any processor, the native one is faster.
        ("Windows, x64", "windows", processors[0]),
        ("Linux, " + processors[1], "linux", processors[1]),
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
    if HOST == "windows":
        attempt("Windows, ARM64", lambda: native("--arch", "arm64"))
    else:
        results.append(("Windows, ARM64", "skipped: it needs Visual Studio on Windows"))
    archive_previous([])
    release.describe(DIST)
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
            "check",
        ],
    )
    parser.add_argument(
        "--platform", choices=["macos", "windows", "linux"], default=HOST
    )
    parser.add_argument(
        "--arch",
        choices=["x86_64", "arm64"],
        default="x86_64",
        help="Windows only; ARM64 is built on Windows",
    )
    args = parser.parse_args()
    if args.arch == "arm64" and (HOST, args.platform) != ("windows", "windows"):
        raise ValueError("--arch arm64 is only for Windows packages built on Windows")
    cross = (HOST, args.platform) == ("linux", "windows")
    if args.platform != HOST and not cross:
        raise ValueError(
            f"Use the all action to build {args.platform} packages on {HOST}"
        )
    if args.action == "help":
        print(
            f"{NAME}: sh command/Build.command <action> / command\\Build.cmd <action> / make <action>\nVersion from Cargo.toml: {VERSION}\n"
        )
        for action, meaning in (
            ("doctor", "Read-only native tool diagnosis"),
            ("setup", "Prepare project packaging tools"),
            ("sign", "macOS: keep the permission between builds"),
            ("dev", "Existing Cargo development GUI"),
            ("all", "Files for every system; Windows and Linux are built in Docker"),
            ("build", "Installer for the current system"),
            ("local", "Build and open installer for manual installation"),
            ("run", "Open existing release without rebuilding"),
            ("start", "Build and run release"),
            ("cli", "Existing headless CLI, where provided"),
            ("check", "Formatting, Clippy and tests"),
        ):
            print(f"  {action:8} {meaning}")
        print("Output:", DIST)
        return 0
    if args.action == "setup":
        setup(args.platform, args.arch)
        return 0
    if args.action == "sign":
        create_signer()
        return 0
    if args.action == "doctor":
        code = doctor(args.platform, args.arch)
        print("Read-only check: nothing was installed or changed.")
        return code
    if args.action == "check":
        run(CARGO, "fmt", "--check")
        run(
            CARGO,
            *("clippy", "--locked", "--all-targets", "--all-features"),
            *("--", "-D", "warnings"),
        )
        run(CARGO, "test", "--locked")
        return 0
    if args.action in ("dev", "cli"):
        binary = (
            BIN
            if args.action == "dev"
            else next(iter(CONFIG.get("cli_binaries", [])), None)
        )
        if not binary:
            raise ValueError("This application has no separate CLI")
        return subprocess.call([CARGO, "run", "--locked", "--bin", binary], cwd=APP)
    if args.action == "all":
        return build_everything()
    if args.action in ("build", "local", "start"):
        if sys.platform == "darwin" and Path(sys.prefix) != TOOLS:
            if not mac_tools_ready():
                print("Preparing the project DMG tools once...", flush=True)
                setup()
            return subprocess.call(
                [str(TOOL_PYTHON), str(Path(__file__).resolve()), args.action], cwd=APP
            )
        installer = build(args.platform, args.arch)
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
