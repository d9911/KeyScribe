"""Desktop packages for macOS, Windows and Linux. Local builds only; no Git or uploads."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from builder import cross, everything, output, report
from builder.common import (
    APP,
    BIN,
    CARGO,
    CONFIG,
    DIST,
    NAME,
    PACKAGING,
    TOOL_PYTHON,
    TOOLS,
    VERSION,
    WORK,
    public_resources,
    quietly,
    run,
)
from builder.linux import linux_package
from builder.windows import makensis, windows_package

HOST = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
MINGW = "x86_64-w64-mingw32-"
LOCAL_SIGNER = f"{NAME} Local"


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
    print(
        "If macOS asks about the key, enter the Mac password and choose Always Allow.",
        flush=True,
    )
    try:
        sign(identity)
        return
    except subprocess.CalledProcessError as error:
        print(f"macOS did not let codesign use the key: {(error.stderr or '').strip()}")
    if sys.stdin.isatty():
        print(
            "Allow it here: type the Mac login password, it stays invisible.",
            flush=True,
        )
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
    print(
        "Signed for this build only: macOS will ask for access again after an update."
    )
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
        print(
            "To keep the access between builds run once: sh command/Build.command sign"
        )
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


def build(system: str = HOST, arch: str = "x86_64") -> Path:
    """The files for one system with its own tools; GitHub makes the releases this way."""
    step(1, "Checking the tools")
    if doctor(system, arch):
        raise ValueError("Resolve doctor diagnostics before building.")
    output.require_closed()
    targets = package_targets(system, arch)
    step(2, "Compiling, the first time takes several minutes")
    if system == "macos" or arch == "arm64":
        run("rustup", "target", "add", *targets)
    builds = [compile_release(target) for target in targets]
    packages = set().union(*(used for _, used in builds))
    packager = {
        "macos": mac_package,
        "windows": windows_package,
        "linux": linux_package,
    }[system]
    step(3, "Packing the application and the installer")

    def create(stage: Path) -> tuple[Path, list[Path]]:
        # The label in the file names and the programs for it; the last one stays open for a start.
        variants = [
            (package_label(system, target), files)
            for target, (files, _) in zip(targets, builds)
        ]
        if len(builds) > 1:
            universal = {}
            (stage / "joined").mkdir()
            for name in builds[0][0]:
                universal[name] = stage / "joined" / name
                sources = [files[name] for files, _ in builds]
                run("lipo", "-create", *sources, "-output", universal[name])
            variants.append(("universal", universal))
        made: list[Path] = []
        for label, artifacts in variants:
            folder = stage / label
            folder.mkdir()
            application, files = packager(folder, artifacts, packages, label)
            # The files of the last variant come first: local opens the universal DMG.
            made = [*files, *made]
        return application, made

    with output.exclusive():
        files = output.package(create, " + ".join(targets))
    output.archive_previous()
    step(4, "The files are in build")
    for path in files:
        print("Package:", path)
    return files[0]


def build_all() -> int:
    """Files for every system. A Mac makes its own files with the tools of Apple."""
    report.begin()
    python = cross.python()
    if Path(sys.prefix) != cross.TOOLS:
        # Zig and the packaging libraries belong to that Python.
        try:
            return subprocess.call([str(python), str(Path(__file__).resolve()), "all"])
        except KeyboardInterrupt:
            # The other Python has already said that it stopped.
            return 130
    systems = ["windows", "linux", "macos"]
    code = 0
    if HOST == "macos":
        systems.remove("macos")
        base = [str(getattr(sys, "_base_executable", sys.executable))]
        code = subprocess.call([*base, str(Path(__file__).resolve()), "build"])
    return everything.build(systems) or code


def with_zig(action: str) -> int:
    """Start, check or run the program on Windows with the compilers that build uses."""
    report.begin()
    python = cross.python()
    if Path(sys.prefix) != cross.TOOLS:
        return subprocess.call([str(python), str(Path(__file__).resolve()), action])
    target = next(target for target in cross.TARGETS if everything.own(target))
    environment = cross.prepare([target])
    if action == "start":
        report.step("Compiling, the first time takes several minutes")
        programs, _ = cross.compile_for(target, environment)
        # A copy, so that an open window does not stop the next build. Closed ones are deleted.
        for old in WORK.glob("start-*"):
            shutil.rmtree(old, ignore_errors=True)
        folder = Path(tempfile.mkdtemp(prefix="start-", dir=WORK))
        program = Path(shutil.copy2(programs[BIN], folder))
        subprocess.Popen([str(program)], cwd=folder, start_new_session=True)
        return 0
    commands = {
        "dev": [("run", "--locked", "--bin", BIN)],
        "check": [
            ("clippy", "--locked", "--all-targets", "--all-features"),
            ("test", "--locked"),
        ],
    }[action]
    environment.update(cross.settings(target))
    if action == "check":
        run(CARGO, "fmt", "--check")
        environment["CARGO_ENCODED_RUSTFLAGS"] += "\x1f-Dwarnings"
    for command in commands:
        run(
            *(environment["KEYSCRIBE_ZIGBUILD"], *command, "--target", target.rust),
            env=environment,
        )
    return 0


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
            ("all", "Files for every system, on any computer"),
            ("build", "Files for the current system with its own tools"),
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
    if HOST == "windows" and args.action in ("start", "check", "dev"):
        return with_zig(args.action)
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
        return build_all()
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
    except KeyboardInterrupt:
        print("\nStopped. The finished files of the previous build are kept.")
        raise SystemExit(130)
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
