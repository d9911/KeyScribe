"""Every file of a release for Windows, Linux and macOS on one computer."""

from __future__ import annotations

import json
import os
import platform
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from subprocess import CalledProcessError

import release

from . import cross, linux, output, report, windows
from .common import DIST, NAME, VERSION, WORK
from .macos_image import mac_packages

Programs = dict[str, Path]


def build(systems: list[str]) -> int:
    """All systems at the same time, as far as the cores allow. A failure does not stop the others."""
    with output.exclusive():
        return build_together([t for t in cross.TARGETS if t.system in systems])


def build_together(targets: list[cross.Target]) -> int:
    started = time.monotonic()
    cores, gigabytes = os.cpu_count() or 2, cross.memory()
    together, jobs = cross.shares(len(targets), cores, gigabytes)
    report.say(f"{NAME} {VERSION}, files for: {', '.join(map(title, targets))}")
    # Better now than after some minutes.
    output.require_closed()
    environment = cross.prepare(targets)
    report.step(
        f"Building {together} of {len(targets)} at a time, up to {jobs} threads each, "
        f"on {cores} threads and {gigabytes} GB of memory"
    )
    failed: dict[str, str] = {}
    made: set[str] = set()
    macs: dict[str, Programs] = {}
    crates: set[str] = set()
    tasks = {title(target): report.Task(title(target)) for target in targets}
    last = last_time(targets)

    def picture(spent: str) -> list[str]:
        total = sum(task.percent for task in tasks.values()) // len(tasks)
        before = f", last time {report.duration(last)}" if last else ""
        whole = f"  {'All':16} {report.bar(total)}  {spent:>5}{before}"
        return [whole, *(task.line() for task in tasks.values())]

    def work(target: cross.Target) -> None:
        name = title(target)
        task = tasks[name]
        task.begin()
        programs, used = cross.compile_for(target, environment, jobs, task)
        if target.system == "macos":
            # The packages for macOS need the programs for both processors.
            crates.update(used)
            macs[target.label] = programs
            tell(name, task.finish("compiled"), [])
            return
        task.show("packing", 97)
        files = pack(target, programs, used)
        made.update(path.name for path in files)
        tell(name, task.finish(f"{len(files)} files"), files)

    def work_mac() -> None:
        task = tasks["macos files"]
        task.begin()
        task.show("packing", 50)
        files = output.package(
            lambda stage: (None, mac_packages(stage, macs, crates)), "macos"
        )
        made.update(path.name for path in files)
        tell(task.title, task.finish(f"{len(files)} files"), files)

    pool = ThreadPoolExecutor(together)
    running = {pool.submit(work, target): title(target) for target in targets}
    waiting = {title(target) for target in targets if target.system == "macos"}
    if waiting:
        tasks["macos files"] = report.Task("macos files")
    try:
        with report.Progress(picture):
            while running:
                # A short wait, so that Ctrl+C is noticed on Windows too.
                done, _ = wait(running, timeout=1, return_when=FIRST_COMPLETED)
                for task in tasks.values():
                    task.check()
                for job in done:
                    name = running.pop(job)
                    error = job.exception()
                    if isinstance(error, (OSError, ValueError, CalledProcessError)):
                        failed[name] = reason(error)
                        tasks[name].finish("FAILED")
                        report.say(f"   FAILED {name}: {failed[name]}")
                    elif error:
                        raise error
                    if name in waiting:
                        waiting.remove(name)
                        if not waiting and macs:
                            running[pool.submit(work_mac)] = "macos files"
                        elif not waiting:
                            tasks["macos files"].finish("nothing to pack")
    except BaseException:
        report.stop_all()
        raise
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    output.archive_previous()
    report.step(f"Finished in {report.clock(started)}")
    if not failed:
        remember_time(targets, time.monotonic() - started)
    return summary(made, failed)


TIMES = WORK / "times.json"


def last_time(targets: list[cross.Target]) -> float | None:
    """How many seconds the last good build of the same systems took."""
    try:
        return float(
            json.loads(TIMES.read_text("utf-8"))[" ".join(map(title, targets))]
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None


def remember_time(targets: list[cross.Target], seconds: float) -> None:
    text = json.dumps({" ".join(map(title, targets)): round(seconds)})
    TIMES.write_text(text + "\n", "utf-8")


def title(target: cross.Target) -> str:
    return f"{target.system} {target.label}"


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


def tell(name: str, spent: str, files: list[Path]) -> None:
    what = f"{len(files)} files" if files else "compiled"
    report.say(f"   {spent:>6}  ready  {name}: {what}")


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
    for name in release.files():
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
