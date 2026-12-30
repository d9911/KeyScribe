"""What a person sees during the build, in English, and the full log in build/logs.

The screen shows only steps, their time and errors. Everything else goes to current.log.
The logs of the two builds before it have their dates as names, older ones are deleted.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path

from .common import APP, DIST

LOGS = DIST / "logs"
LOG = LOGS / "current.log"
PREVIOUS = 2
# The build starts itself again in another Python and goes on with the same log.
STARTED = "KEYSCRIBE_LOG_STARTED"
# How often a long step says that it is still alive, in seconds.
PULSE = 30


def clock(since: float) -> str:
    minutes, seconds = divmod(int(time.monotonic() - since), 60)
    return f"{minutes}:{seconds:02}"


def begin() -> None:
    """A new current.log; the last one gets the date of its build."""
    if STARTED in os.environ:
        return
    os.environ[STARTED] = "1"
    LOGS.mkdir(parents=True, exist_ok=True)
    if LOG.is_file():
        made = time.localtime(LOG.stat().st_mtime)
        LOG.replace(LOGS / time.strftime("%Y-%m-%d_%H-%M-%S.log", made))
    dated = sorted(LOGS.glob("[0-9]*-*-*_*.log"))
    for path in dated[:-PREVIOUS]:
        path.unlink()


def show(text: str) -> None:
    if sys.platform == "win32":
        # Programs of MSYS2 switch the console to a mode where line ends are drawn as signs.
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = ctypes.c_void_p
        screen = ctypes.c_void_p(kernel.GetStdHandle(-11))
        mode = ctypes.c_uint32()
        if kernel.GetConsoleMode(screen, ctypes.byref(mode)):
            # Processed output and wrapping of long lines.
            kernel.SetConsoleMode(screen, mode.value | 3)
    print(text, flush=True)


def log(text: str) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as file:
        file.write(text.rstrip("\n") + "\n")


def say(text: str = "") -> None:
    show(text)
    log(text)


def step(title: str) -> None:
    say(f"\n== {title}")


class Pulse:
    """Prints a line from time to time while a step runs."""

    def __init__(self, status: Callable[[], str]) -> None:
        self.status = status
        self.started = time.monotonic()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.work, daemon=True)

    def work(self) -> None:
        while not self.stopped.wait(PULSE):
            show(f"   {clock(self.started):>6}  {self.status()}")

    def __enter__(self) -> Pulse:
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stopped.set()
        self.thread.join()


def quiet(
    *command: str | Path,
    environment: dict[str, str] | None = None,
    status: str = "working",
    folder: Path = APP,
) -> str:
    """Run a program, send its messages to the log and return what it prints as a result."""
    words = [str(word) for word in command]
    log("\n> " + " ".join(words))
    tail: deque[str] = deque(maxlen=60)
    results: list[str] = []
    done = 0

    def progress() -> str:
        return f"{status}, package {done}" if done else status

    with (
        Pulse(progress),
        subprocess.Popen(
            words,
            cwd=folder,
            env=environment or dict(os.environ),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        ) as process,
    ):
        assert process.stdout and process.stderr
        output = process.stdout
        reader = threading.Thread(target=lambda: results.extend(output))
        reader.start()
        for line in process.stderr:
            done += line.lstrip().startswith("Compiling ")
            tail.append(line.rstrip())
            log(line)
        reader.join()
    if process.returncode:
        text = "\n".join(tail) or "".join(results[-30:])
        raise subprocess.CalledProcessError(process.returncode, words[:2], stderr=text)
    return "".join(results)
