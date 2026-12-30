"""The names of the macOS functions that the program uses, for the linker.

Windows and Linux have no macOS SDK, and it may not be copied. The linker needs only one thing
from it: which library of the system owns each name. packaging/macos/imports.json lists the names
from the frameworks, the list of libSystem comes with Zig. When the linker reports an undefined
symbol after an update of a dependency, add the name to the JSON file.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PACKAGING

IMPORTS = PACKAGING / "macos/imports.json"
FRAMEWORKS = "/System/Library/Frameworks/"
TARGETS = "[ arm64-macos, x86_64-macos ]"
# Names under which the compiler looks for the libraries of /usr/lib.
SHORT = {"libobjc.A": ("libobjc",), "libiconv.2": ("libiconv",)}


def stub(library: str, entry: dict[str, list[str]]) -> str:
    compatible, current = entry["versions"]
    lines = [
        "--- !tapi-tbd",
        "tbd-version: 4",
        f"targets: {TARGETS}",
        f"install-name: '{library}'",
        f"current-version: {current}",
        f"compatibility-version: {compatible}",
    ]
    # Programs may ask this library for functions of the others.
    if others := entry.get("reexports"):
        names = ", ".join(f"'{name}'" for name in others)
        lines += [
            "reexported-libraries:",
            f"  - targets: {TARGETS}",
            f"    libraries: [ {names} ]",
        ]
    if entry["symbols"]:
        names = ", ".join(f"'{name}'" for name in entry["symbols"])
        lines += ["exports:", f"  - targets: {TARGETS}", f"    symbols: [ {names} ]"]
    return "\n".join([*lines, "...", ""])


def write(folder: Path, zig: Path) -> Path:
    """A folder that the linker takes for an SDK. `zig` is the folder of Zig."""
    for library, entry in json.loads(IMPORTS.read_text("utf-8")).items():
        text = stub(library, entry)
        if library.startswith(FRAMEWORKS):
            name = library.rpartition("/")[2]
            files = [f"{FRAMEWORKS}{name}.framework/{name}.tbd", library + ".tbd"]
        else:
            stem = library.rpartition("/")[2].removesuffix(".dylib")
            files = [f"/usr/lib/{name}.tbd" for name in (stem, *SHORT.get(stem, ()))]
        for file in files:
            path = folder / file.lstrip("/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")
    system = (zig / "lib/libc/darwin/libSystem.tbd").read_text("utf-8")
    # Zig lists arm64e, which has the same functions as arm64. A linker rejects the whole file
    # when one name in it, such as arm64e.x1, is new to it.
    system = re.sub(r"\barm64e(?:\.\w+)?-", "arm64-", system)
    for name in ("libSystem", "libSystem.B", "libc", "libm"):
        (folder / f"usr/lib/{name}.tbd").write_text(system, "utf-8")
    return folder
