"""Programs for every system, compiled on this computer. Zig is the C compiler and the linker.

Neither Docker nor Visual Studio nor a Mac is needed. Everything lies in app/target/packaging/cross.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import venv
from pathlib import Path
from typing import NamedTuple

from . import macos_sdk, report
from .common import BIN, CARGO, CONFIG, PACKAGING, WORK, run


class Target(NamedTuple):
    rust: str
    system: str
    # The processor in the names of the files.
    label: str


TARGETS = (
    Target("x86_64-pc-windows-gnu", "windows", "x86_64"),
    Target("aarch64-pc-windows-gnullvm", "windows", "arm64"),
    Target("x86_64-unknown-linux-gnu", "linux", "x86_64"),
    Target("aarch64-unknown-linux-gnu", "linux", "aarch64"),
    Target("x86_64-apple-darwin", "macos", "x86_64"),
    Target("aarch64-apple-darwin", "macos", "arm64"),
)
# Ubuntu 22.04, Debian 12 and newer systems.
GLIBC = "2.35"
CROSS = WORK / "cross"
TOOLS = CROSS / "tools"
PROGRAMS = CROSS / "bin"
TEMPORARY = CROSS / "temporary"
REQUIREMENTS = PACKAGING / "cross.txt"
WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""
RUSTC = os.environ.get("RUSTC", "rustc")


def python() -> Path:
    """Python with the tools for building. They are downloaded once."""
    program = TOOLS / ("Scripts/python.exe" if WINDOWS else "bin/python")
    ready = TOOLS / "installed.txt"
    wanted = REQUIREMENTS.read_text("utf-8")
    if not (
        program.is_file() and ready.is_file() and ready.read_text("utf-8") == wanted
    ):
        report.step("Downloading Zig and the packaging tools, about 110 MB, only once")
        venv.create(TOOLS, with_pip=True, clear=True)
        report.quiet(
            *(program, "-m", "pip", "install", "--disable-pip-version-check"),
            *("--require-hashes", "--only-binary", ":all:", "-r", REQUIREMENTS),
            status="downloading",
        )
        ready.write_text(wanted, "utf-8")
    return program


def rust(*question: str) -> str:
    return str(run(RUSTC, *question, capture_output=True, text=True).stdout).strip()


def host() -> str:
    lines = rust("-vV").splitlines()
    return next(line[6:] for line in lines if line.startswith("host: "))


def environment() -> dict[str, str]:
    """Paths of the compilers."""
    import ziglang

    own = Path(rust("--print", "sysroot")) / "lib/rustlib" / host() / "bin"
    if not (own / f"rust-lld{EXE}").is_file():
        report.quiet("rustup", "component", "add", "llvm-tools", status="downloading")
    zig = Path(ziglang.__file__).with_name("zig" + EXE)
    result = dict(
        os.environ,
        CARGO_ZIGBUILD_ZIG_PATH=str(zig),
        KEYSCRIBE_ZIG=str(zig),
        KEYSCRIBE_ZIGBUILD=str(Path(sys.executable).with_name("cargo-zigbuild" + EXE)),
        KEYSCRIBE_LLD=str(own / f"rust-lld{EXE}"),
        KEYSCRIBE_TEMP=str(TEMPORARY),
    )
    # A compiler chosen for this computer must not build for another one.
    for name in ("CC", "CFLAGS", "CXX", "CXXFLAGS", "AR", "LD", "LDFLAGS"):
        result.pop(name, None)
    return result


def programs() -> None:
    """Put cross_tool.rs under the names that Cargo asks for."""
    source = Path(__file__).with_name("cross_tool.rs")
    PROGRAMS.mkdir(parents=True, exist_ok=True)
    tool = CROSS / f"cross-tool{EXE}"
    report.quiet(RUSTC, "--edition", "2021", "-O", "-o", tool, source)
    macs = [target.rust for target in TARGETS if target.system == "macos"]
    names = [f"{name}-{part}" for name in macs for part in ("gcc", "ar")]
    for name in (*names, "macos-ld", "windows-dlltool"):
        shutil.copy2(tool, PROGRAMS / (name + EXE))


def add_rust_targets(targets: list[Target]) -> None:
    if "CARGO_UNSTABLE_BUILD_STD" in os.environ:
        return
    missing = [
        target.rust
        for target in targets
        if not Path(rust("--print", "target-libdir", "--target", target.rust)).is_dir()
    ]
    if missing:
        report.quiet("rustup", "target", "add", *missing, status="downloading")


def prepare(targets: list[Target]) -> dict[str, str]:
    """Everything that the compilation needs. Returns its environment."""
    TEMPORARY.mkdir(parents=True, exist_ok=True)
    report.step("Preparing the compilers")
    add_rust_targets(targets)
    report.quiet(CARGO, "fetch", "--locked", status="downloading")
    selected = environment()
    programs()
    return selected


def settings(target: Target) -> dict[str, str]:
    """Rust on Windows has no complete dlltool of its own; the one from Zig works everywhere."""
    if target.system != "windows":
        return {}
    tool = PROGRAMS / f"windows-dlltool{EXE}"
    return {"CARGO_ENCODED_RUSTFLAGS": f"-Cdlltool={tool}"}


def compile_for(
    target: Target, selected: dict[str, str]
) -> tuple[dict[str, Path], set[str]]:
    """Cargo build for one system. Returns the programs and the names of the packages."""
    selected = dict(selected)
    name = target.rust.replace("-", "_")
    prefix = f"CARGO_TARGET_{name.upper()}"
    if target.system == "macos":
        zig = Path(selected["KEYSCRIBE_ZIG"]).parent
        selected.update(
            {
                "SDKROOT": str(macos_sdk.write(CROSS / "MacOSX.sdk", zig)),
                "MACOSX_DEPLOYMENT_TARGET": "11.0",
                f"CC_{name}": str(PROGRAMS / f"{target.rust}-gcc{EXE}"),
                f"AR_{name}": str(PROGRAMS / f"{target.rust}-ar{EXE}"),
                f"{prefix}_LINKER": str(PROGRAMS / f"macos-ld{EXE}"),
                # Apple silicon starts only signed programs. The packager signs them again.
                f"{prefix}_RUSTFLAGS": "-Clinker-flavor=ld64.lld "
                "-Clink-arg=-adhoc_codesign -Clink-arg=--error-limit=0",
            }
        )
        return cargo([CARGO, "build"], target.rust, selected)
    if target.system == "windows":
        selected.update(settings(target))
    suffix = f".{GLIBC}" if target.system == "linux" else ""
    builder = [selected["KEYSCRIBE_ZIGBUILD"], "zigbuild"]
    return cargo(builder, target.rust + suffix, selected)


def cargo(
    builder: list[str], target: str, selected: dict[str, str]
) -> tuple[dict[str, Path], set[str]]:
    binaries = [BIN, *CONFIG.get("cli_binaries", [])]
    output = report.quiet(
        *(*builder, "--release", "--locked", "--target", target),
        "--message-format=json-render-diagnostics",
        *(word for binary in binaries for word in ("--bin", binary)),
        environment=selected,
        status="compiling",
    )
    artifacts: dict[str, Path] = {}
    packages: set[str] = set()
    for line in output.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if message.get("reason") == "compiler-artifact":
            packages.add(message["package_id"])
            if message.get("executable") and message["target"]["name"] in binaries:
                artifacts[message["target"]["name"]] = Path(message["executable"])
    if set(artifacts) != set(binaries):
        raise ValueError(
            "Cargo did not report the program; the previous files are kept"
        )
    return artifacts, packages
