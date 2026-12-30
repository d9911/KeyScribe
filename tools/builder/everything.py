"""Every file of a release for Windows, Linux and macOS on one computer."""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import release

from . import cross, linux, output, report, windows
from .common import DIST, NAME, VERSION
from .macos_image import mac_packages

Programs = dict[str, Path]


def build(systems: list[str]) -> int:
    """One system that fails does not stop the others."""
    started = time.monotonic()
    report.say(f"{NAME} {VERSION}, files for: {', '.join(systems)}")
    # Better now than after ten minutes.
    output.require_closed()
    targets = [target for target in cross.TARGETS if target.system in systems]
    environment = cross.prepare(targets)
    failed: dict[str, str] = {}
    made: set[str] = set()
    macs: dict[str, Programs] = {}
    crates: set[str] = set()
    for number, target in enumerate(targets, 1):
        title = f"{target.system} {target.label}"
        report.step(f"[{number}/{len(targets)}] {title}")
        begun = time.monotonic()
        try:
            programs, used = cross.compile_for(target, environment)
            if target.system == "macos":
                # The packages for macOS need the programs for both processors.
                macs[target.label] = programs
                crates |= used
            else:
                made |= show(pack(target, programs, used))
            report.say(f"   done in {report.clock(begun)}")
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            failed[title] = reason(error)
            report.say(f"   FAILED: {failed[title]}")
    if macs:
        report.step("macOS files")
        try:
            made |= show(
                output.package(
                    lambda stage: (None, mac_packages(stage, macs, crates)), "macos"
                )
            )
        except (OSError, ValueError) as error:
            failed["macOS files"] = reason(error)
    output.archive_previous()
    report.step(f"Finished in {report.clock(started)}")
    return summary(made, failed)


def pack(target: cross.Target, programs: Programs, crates: set[str]) -> list[Path]:
    maker = linux.linux_package if target.system == "linux" else windows.windows_package

    def create(stage: Path) -> tuple[Path | None, list[Path]]:
        application, files = maker(stage, programs, crates, target.label)
        return application if own(target) else None, files

    return output.package(create, target.rust)


def own(target: cross.Target) -> bool:
    """Can this computer start the program?"""
    machine = platform.machine().lower()
    machine = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"win32": "windows", "linux": "linux"}.get(sys.platform)
    return system == target.system and target.rust.startswith(machine + "-")


def show(files: list[Path]) -> set[str]:
    for path in files:
        report.say(f"   new  {path.name}")
    return {path.name for path in files}


def reason(error: Exception) -> str:
    """The lines that say what went wrong, without the long command of the linker."""
    text = getattr(error, "stderr", None) or str(error)
    lines = [line.strip() for line in str(text).splitlines() if line.strip()]
    signs = ("error", "not found", "panicked")
    found = [line for line in lines if any(sign in line.lower() for sign in signs)]
    found = found or lines[-3:]
    return "\n".join(line[:300] for line in found[:3])


def summary(made: set[str], failed: dict[str, str]) -> int:
    """The table of all files of a release, their checksums and the text for GitHub."""
    missing = release.describe(DIST)
    report.say(f"\nFolder: {DIST}")
    for _, _, name, _ in release.files():
        path = DIST / name
        if name in missing:
            report.say(f"  MISSING             {name}")
            continue
        mark = "new" if name in made else "old"
        report.say(f"  {mark}  {path.stat().st_size / 1_000_000:>8.1f} MB   {name}")
    total = len(release.files())
    report.say(f"\nNew: {len(made)} of {total}, missing: {len(missing)}")
    for name, why in failed.items():
        report.say(f"\nNOT BUILT: {name}\n{why}")
    report.say(f"Full log: build{os.sep}logs{os.sep}{report.LOG.name}")
    return int(bool(failed or missing))
