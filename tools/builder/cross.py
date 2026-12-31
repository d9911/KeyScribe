"""Programs for every system, compiled on this computer. Zig is the C compiler and the linker.

Neither Docker nor Visual Studio nor a Mac is needed. Everything lies in app/target/packaging/cross.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import struct
import subprocess
import sys
import venv
from pathlib import Path
from typing import NamedTuple

from . import macos_sdk, report
from .common import APP, BIN, CARGO, CONFIG, PACKAGING, WORK, run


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
CACHE = APP / "target/zig"
TOOLS = CROSS / "tools"
PROGRAMS = CROSS / "bin"
# Only what the compilers have to find by its usual name.
BY_NAME = CROSS / "path"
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
    version = run(zig, "version", capture_output=True, text=True, timeout=120).stdout
    result = dict(
        os.environ,
        CARGO_ZIGBUILD_ZIG_PATH=str(zig),
        # Without these two cargo-zigbuild first asks "python3" for Zig. On Windows this can be
        # the alias of the Microsoft Store, which may never answer.
        CARGO_ZIGBUILD_ZIG_COMMAND=str(zig),
        CARGO_ZIGBUILD_ZIG_VERSION=str(version).strip(),
        KEYSCRIBE_ZIG=str(zig),
        KEYSCRIBE_ZIGBUILD=str(Path(sys.executable).with_name("cargo-zigbuild" + EXE)),
        KEYSCRIBE_LLD=str(own / f"rust-lld{EXE}"),
        KEYSCRIBE_TEMP=str(TEMPORARY),
    )
    # A compiler chosen for this computer must not build for another one.
    for name in ("CC", "CFLAGS", "CXX", "CXXFLAGS", "AR", "LD", "LDFLAGS"):
        result.pop(name, None)
    if WINDOWS:
        # Some libraries are compiled for this computer too, whatever system the program is for,
        # and settings() does not reach them: Rust looks for dlltool.exe in PATH.
        result["PATH"] = str(BY_NAME) + os.pathsep + result.get("PATH", "")
    return result


def programs() -> None:
    """Put cross_tool.rs under the names of the two tools that it replaces."""
    source = Path(__file__).with_name("cross_tool.rs")
    PROGRAMS.mkdir(parents=True, exist_ok=True)
    tool = CROSS / f"cross-tool{EXE}"
    report.quiet(RUSTC, "--edition", "2021", "-O", "-o", tool, source)
    for name in ("macos-ld", "windows-dlltool"):
        shutil.copy2(tool, PROGRAMS / (name + EXE))
    if WINDOWS:
        BY_NAME.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tool, BY_NAME / "dlltool.exe")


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


def stop_leftovers() -> None:
    """Compilers of a build that was closed on Windows can stay and hold files. Only ours are stopped."""
    if not WINDOWS:
        return
    question = (
        "Get-Process zig, cargo-zigbuild, macos-ld, windows-dlltool, dlltool -ErrorAction SilentlyContinue"
        " | Where-Object { $_.Path -and $_.Path.StartsWith($env:KEYSCRIBE_CROSS) }"
        " | Stop-Process -Force"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", question],
        env=dict(os.environ, KEYSCRIBE_CROSS=str(CROSS) + os.sep),
        capture_output=True,
        check=False,
    )


def warm_up(target: Target, selected: dict[str, str], task: report.Task) -> None:
    """Let Zig prepare the libraries of a system once, with one process.

    Several processes that find an empty cache wait for each other forever:
    https://github.com/ziglang/zig/issues/22453. A program of one line needs the same libraries.
    """
    folder = CACHE / f"{target.system}-{target.label}"
    ready = folder / "ready.txt"
    wanted = f"{REQUIREMENTS.read_text('utf-8')}\n{rust('-V')}\n"
    if ready.is_file() and ready.read_text("utf-8") == wanted:
        return
    task.show("preparing the libraries, only once")
    task.patience = 5 * 60
    source = folder / "first"
    (source / "src").mkdir(parents=True, exist_ok=True)
    (source / "Cargo.toml").write_text(
        '[package]\nname = "first"\nversion = "0.0.0"\nedition = "2021"\n[workspace]\n'
        '[profile.release]\nlto = "thin"\nstrip = true\n',
        "utf-8",
    )
    # On Windows the build scripts of the libraries are joined by Zig too.
    (source / "build.rs").write_text("fn main() {}\n", "utf-8")
    (source / "src/main.rs").write_text('fn main() {\n    println!("1");\n}\n', "utf-8")
    suffix = f".{GLIBC}" if target.system == "linux" else ""
    report.quiet(
        *(selected["KEYSCRIBE_ZIGBUILD"], "zigbuild", "--release"),
        *("--target", target.rust + suffix),
        environment=dict(
            selected, CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(source / "target")
        ),
        folder=source,
        task=task,
    )
    ready.write_text(wanted, "utf-8")
    task.patience = report.HANGS


def prepare(targets: list[Target]) -> dict[str, str]:
    """Everything that the compilation needs. Returns its environment."""
    TEMPORARY.mkdir(parents=True, exist_ok=True)
    report.step("Preparing the compilers")
    stop_leftovers()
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


def memory() -> int:
    """Memory of this computer in gigabytes."""
    if not WINDOWS:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") >> 30
    # MEMORYSTATUSEX: its own size, the load in percent and seven numbers, the first is the total.
    status = ctypes.create_string_buffer(64)
    struct.pack_into("<I", status, 0, 64)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(status)
    return int(struct.unpack_from("<Q", status, 8)[0]) >> 30


def shares(targets: int, cores: int, gigabytes: int) -> tuple[int, int]:
    """How many systems are built at the same time, and how many threads each may use.

    Alone a build keeps all cores busy only for a part of the time, so together the systems get
    half as many threads again as there are. The last step of each needs up to 4 GB of memory.
    KEYSCRIBE_PARALLEL=1 builds them one after another.
    """
    wanted = os.environ.get("KEYSCRIBE_PARALLEL")
    together = int(wanted) if wanted else min(cores // 4, gigabytes // 4)
    together = max(1, min(targets, together))
    threads = min(cores * 3 // 2, max(cores, gigabytes))
    return together, max(1, min(cores, -(-threads // together)))


def compile_for(
    target: Target,
    selected: dict[str, str],
    jobs: int | None = None,
    task: report.Task | None = None,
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
                f"{prefix}_LINKER": str(PROGRAMS / f"macos-ld{EXE}"),
                # Apple silicon starts only signed programs. The packager signs them again.
                f"{prefix}_RUSTFLAGS": "-Clinker-flavor=ld64.lld "
                "-Clink-arg=-adhoc_codesign -Clink-arg=--error-limit=0",
            }
        )
    selected.update(settings(target))
    # Cargo lets only one build at a time into a folder, so every system has its own.
    selected["CARGO_TARGET_DIR"] = str(APP / f"target/{target.system}-{target.label}")
    # The same for the cache of Zig: a common one makes the compilers wait for each other.
    cache = str(CACHE / f"{target.system}-{target.label}")
    selected.update(
        dict.fromkeys(("ZIG_GLOBAL_CACHE_DIR", "ZIG_LOCAL_CACHE_DIR"), cache),
        CARGO_ZIGBUILD_CACHE_DIR=cache,
        # The number of steps is read by report.py.
        CARGO_TERM_PROGRESS_WHEN="always",
        CARGO_TERM_PROGRESS_WIDTH="100",
        CARGO_TERM_COLOR="never",
    )
    task = task or report.Task(f"{target.system} {target.label}")
    warm_up(target, selected, task)
    task.show("starting", 0)
    if jobs:
        selected["CARGO_BUILD_JOBS"] = str(jobs)
    suffix = f".{GLIBC}" if target.system == "linux" else ""
    builder = [selected["KEYSCRIBE_ZIGBUILD"], "zigbuild"]
    return cargo(builder, target.rust + suffix, selected, task)


def cargo(
    builder: list[str],
    target: str,
    selected: dict[str, str],
    task: report.Task | None,
) -> tuple[dict[str, Path], set[str]]:
    binaries = [BIN, *CONFIG.get("cli_binaries", [])]
    output = report.quiet(
        *(*builder, "--release", "--locked", "--target", target),
        "--message-format=json-render-diagnostics",
        *(word for binary in binaries for word in ("--bin", binary)),
        environment=selected,
        status="compiling",
        task=task,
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
