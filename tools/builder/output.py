"""Puts finished files into build. After an error the previous ones stay."""

from __future__ import annotations

import json
import os
import platform
import re
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .common import BIN, DIST, NAME, VERSION, WORK, run

# A folder for work -> the unpacked application, if this computer can start it, and the files.
Create = Callable[[Path], tuple[Path | None, list[Path]]]
REPLACING = threading.Lock()
VERSIONED = re.compile(
    r"[-_](\d+\.\d+\.\d+)[-_].*\.(?:dmg|deb|exe|zip|rpm|AppImage|zst|gz)$"
)


def require_closed() -> None:
    """Only a copy opened from build is in the way; the installed one does not matter."""
    if sys.platform == "win32":
        question = (
            f"Get-Process -Name '{BIN}*' -ErrorAction SilentlyContinue | Where-Object "
            "{ $_.Path -and $_.Path.StartsWith($env:KEYSCRIBE_BUILD) } | ForEach-Object Path"
        )
        opened = run(
            *("powershell.exe", "-NoProfile", "-Command", question),
            env=dict(os.environ, KEYSCRIBE_BUILD=str(DIST) + os.sep),
            capture_output=True,
            text=True,
        ).stdout.strip()
    elif sys.platform == "darwin":
        listed = run("/bin/ps", "-axo", "comm=", capture_output=True, text=True).stdout
        opened = any(
            line.strip().startswith(f"{DIST}/") for line in listed.splitlines()
        )
    else:
        opened = False
        for entry in Path("/proc").glob("[0-9]*/exe"):
            try:
                opened = opened or entry.resolve().is_relative_to(DIST)
            except (OSError, RuntimeError):
                continue
    if opened:
        raise ValueError(f"Close the {NAME} that was opened from build and repeat.")


@contextmanager
def exclusive() -> Iterator[None]:
    """Only one build of this project at a time."""
    if WORK.is_symlink() or DIST.is_symlink():
        raise ValueError("The build folders must be ordinary project directories")
    WORK.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(exist_ok=True)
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
        yield


def package(create: Create, target: str) -> list[Path]:
    """Build in a temporary folder; replace the finished files only when all of them are ready."""
    with tempfile.TemporaryDirectory(
        prefix="package-", dir=WORK, ignore_cleanup_errors=True
    ) as directory:
        stage = Path(directory)
        application, files = create(stage)
        if not files or not all(path.is_file() for path in files):
            raise ValueError("A file was not made; the previous ones are kept")
        outputs = list(files)
        if application:
            outputs += [application, describe(stage, application, files, target)]
        with REPLACING:
            replace(stage, outputs)
    return [DIST / path.name for path in files]


def describe(stage: Path, application: Path, files: list[Path], target: str) -> Path:
    """The file from which the command Start learns what to open."""
    about = {
        "name": NAME,
        "version": VERSION,
        "target": target,
        "host": platform.platform(),
        "application": application.name,
        "installers": [path.name for path in files],
    }
    path = stage / "package.json"
    path.write_text(json.dumps(about, indent=2) + "\n", "utf-8")
    return path


def replace(stage: Path, outputs: list[Path]) -> None:
    """Move finished files to build. After an error the previous ones are put back."""
    # Validate every destination before replacing even the first output.
    if any((DIST / source.name).is_symlink() for source in outputs):
        raise ValueError("A link in build is not replaced; the previous files are kept")
    require_closed()
    backup = stage / "previous"
    backup.mkdir()
    saved: list[tuple[Path, Path]] = []
    moved: list[Path] = []
    try:
        for source in outputs:
            target = DIST / source.name
            if target.exists():
                previous = backup / source.name
                target.rename(previous)
                saved.append((previous, target))
            source.rename(target)
            moved.append(target)
    except BaseException:
        for target in reversed(moved):
            target.rename(stage / ("incomplete-" + target.name))
        for previous, target in reversed(saved):
            previous.rename(target)
        raise


def archive_previous() -> None:
    """Files of other versions leave build, so an old installer is not opened by mistake."""
    previous = DIST / "previous"
    for path in list(DIST.iterdir()):
        match = VERSIONED.search(path.name)
        if match and match[1] != VERSION and path.is_file():
            previous.mkdir(exist_ok=True)
            path.replace(previous / path.name)
