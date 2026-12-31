"""What a person sees during the build, in English, and the full log in build/logs.

In a terminal every running build has a line with its progress, renewed each second. In a file or
on GitHub the same is printed twice a minute. Messages of the compilers go to the logs: current.log
for the whole build and one for every system beside it, such as current-linux-x86_64.log.
The logs of the two builds before it have their dates as names, older ones are deleted.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import re
import shutil
import signal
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
LIVE = sys.stdout.isatty()
# Seconds between two pictures of the progress.
PULSE = 1 if LIVE else 30
# A compiler that says nothing for so long hangs. The longest quiet step takes a few minutes.
HANGS = 15 * 60
# Cargo shows how many of its steps are done.
STEPS = re.compile(r"Building \[[^]]*\] (\d+)/(\d+)")
SPEAKING = threading.RLock()


def clock(since: float) -> str:
    return duration(time.monotonic() - since)


def duration(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02}"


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


def console() -> None:
    """Ask the window of Windows to wrap long lines and to understand movements of the cursor."""
    if sys.platform == "win32":
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = ctypes.c_void_p
        screen = ctypes.c_void_p(kernel.GetStdHandle(-11))
        mode = ctypes.c_uint32()
        if kernel.GetConsoleMode(screen, ctypes.byref(mode)):
            kernel.SetConsoleMode(screen, mode.value | 7)


def log(text: str, place: Path = LOG) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    with place.open("a", encoding="utf-8") as file:
        file.write(text.rstrip("\n") + "\n")


def say(text: str = "") -> None:
    # Lines of builds that run at the same time do not mix, and the progress stays below them.
    with SPEAKING:
        Progress.wipe()
        console()
        print(text, flush=True)
        log(text)
        Progress.draw()


def step(title: str) -> None:
    say(f"\n== {title}")


class Progress:
    """Shows lines from time to time while a step runs; in a terminal always in the same place."""

    current: Progress | None = None
    drawn = 0

    def __init__(self, lines: Callable[[str], list[str]]) -> None:
        self.lines = lines
        self.started = time.monotonic()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.work, daemon=True)

    def work(self) -> None:
        while not self.stopped.wait(PULSE):
            with SPEAKING:
                if LIVE:
                    self.wipe()
                    self.draw()
                else:
                    print(" | ".join(self.lines(clock(self.started))), flush=True)

    @classmethod
    def wipe(cls) -> None:
        if cls.drawn:
            # Up to the first line of the progress and clear everything below.
            print(f"\x1b[{cls.drawn}A\r\x1b[J", end="", flush=True)
            cls.drawn = 0

    @classmethod
    def draw(cls) -> None:
        if not LIVE or not cls.current:
            return
        # A line that wraps would take two rows and break the count.
        width, height = shutil.get_terminal_size()
        lines = cls.current.lines(clock(cls.current.started))[: max(1, height - 2)]
        print("\n".join(line[: width - 1] for line in lines), flush=True)
        cls.drawn = len(lines)

    def __enter__(self) -> Progress:
        console()
        Progress.current = self
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stopped.set()
        self.thread.join()
        with SPEAKING:
            self.wipe()
            Progress.current = None


def bar(percent: int, width: int = 24) -> str:
    done = percent * width // 100
    return f"[{'#' * done}{'.' * (width - done)}] {percent:3}%"


class Task:
    """One of several builds that run at the same time: its own log and a line on the screen."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.log = LOGS / f"current-{title.replace(' ', '-')}.log"
        self.status = "waiting for its turn"
        self.percent = 0
        self.spent = ""
        self.started = self.changed = time.monotonic()
        self.process: subprocess.Popen[str] | None = None
        # Seconds without progress after which the compiler is stopped.
        self.patience = HANGS

    def begin(self) -> None:
        self.log.write_text("", "utf-8")
        self.started = time.monotonic()
        self.show("starting", 0)

    def show(self, status: str, percent: int | None = None) -> None:
        self.status, self.changed = status, time.monotonic()
        self.percent = self.percent if percent is None else percent

    def finish(self, status: str) -> str:
        """The build is over. Returns how long it took."""
        self.spent = clock(self.started)
        self.show(status, 100)
        return self.spent

    def heard(self, line: str) -> bool:
        """Read the progress of Cargo; such lines do not belong into the log."""
        found = STEPS.search(line)
        if not found:
            return False
        done, total = int(found[1]), int(found[2])
        # The last step joins and optimises the whole program and takes long.
        status = (
            f"step {done} of {total}" if done < total - 1 else "joining the program"
        )
        if status != self.status:
            # The rest is for packing.
            self.show(status, 95 * done // max(total, 1))
        return True

    def line(self) -> str:
        if self.spent:
            return (
                f"  {self.title:16} {bar(self.percent)}  {self.spent:>5}  {self.status}"
            )
        waits = self.percent == 0 and self.status.startswith("waiting")
        spent = "" if waits else clock(self.started)
        silent = time.monotonic() - self.changed
        note = f", quiet for {duration(silent)}" if silent > 60 and not waits else ""
        return f"  {self.title:16} {bar(self.percent)}  {spent:>5}  {self.status}{note}"

    def check(self) -> None:
        """Stop a compiler that hangs, so that the build ends with an error and not never."""
        if self.process and time.monotonic() - self.changed > self.patience:
            self.changed = time.monotonic()
            log(f"\nStopped: no progress for {duration(self.patience)}", self.log)
            # The last of them is the one that hangs.
            commands = family(self.process.pid).values()
            log("\n  ".join(("It was running:", *commands)), self.log)
            stop(self.process)


RUNNING: set[subprocess.Popen[str]] = set()


def family(first: int) -> dict[int, str]:
    """A program and those that it started: their numbers and commands."""
    command = ["ps", "-eo", "pid=,ppid=,args="]
    if sys.platform == "win32":
        question = (
            "Get-CimInstance Win32_Process | ForEach-Object"
            " { '{0} {1} {2} {3}' -f $_.ProcessId, $_.ParentProcessId, $_.Name, $_.CommandLine }"
        )
        command = ["powershell.exe", "-NoProfile", "-Command", question]
    try:
        text = subprocess.run(
            command, capture_output=True, errors="replace", timeout=60, check=False
        ).stdout
    except (OSError, subprocess.SubprocessError) as error:
        return {first: f"unknown: {error}"}
    rows = [line.split(None, 2) for line in text.splitlines()]
    known = {row[0]: row for row in rows if len(row) == 3}
    members = [str(first)]
    for member in members:
        members += [
            pid for pid, row in known.items() if row[1] == member and pid not in members
        ]
    return {int(pid): known[pid][2] for pid in members if pid in known}


def stop(process: subprocess.Popen[str]) -> None:
    """Stop a program together with those that it started."""
    if sys.platform == "win32":
        command = ["taskkill", "/T", "/F", "/PID", str(process.pid)]
        subprocess.run(command, capture_output=True, check=False)
    else:
        for pid in family(process.pid) or (process.pid,):
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)


def stop_all() -> None:
    for process in list(RUNNING):
        stop(process)


def quiet(
    *command: str | Path,
    environment: dict[str, str] | None = None,
    status: str = "working",
    folder: Path = APP,
    task: Task | None = None,
) -> str:
    """Run a program, send its messages to the log and return what it prints as a result."""
    words = [str(word) for word in command]
    place = task.log if task else LOG
    log("\n> " + " ".join(words), place)
    tail: deque[str] = deque(maxlen=60)
    results: list[str] = []
    with (
        # Several builds have a common picture instead.
        contextlib.nullcontext()
        if task
        else Progress(lambda spent: [f"  {spent:>5}  {status}"]),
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
        place.open("a", encoding="utf-8") as file,
    ):
        assert process.stdout and process.stderr
        RUNNING.add(process)
        if task:
            task.process = process
        output = process.stdout
        reader = threading.Thread(target=lambda: results.extend(output))
        reader.start()
        for line in process.stderr:
            if not line.strip() or (task and task.heard(line)):
                continue
            tail.append(line.rstrip())
            file.write(line)
            file.flush()
        reader.join()
    RUNNING.discard(process)
    if task:
        task.process = None
    if process.returncode:
        text = "\n".join(tail) or "".join(results[-30:])
        raise subprocess.CalledProcessError(process.returncode, words[:2], stderr=text)
    return "".join(results)
