"""The files of a release: the full list, checksums and the text for GitHub.

release.py plan            what the version in app/Cargo.toml needs; docs/CHANGELOG.md must describe it
release.py describe FOLDER write SHA256SUMS.txt and DOWNLOADS.md for the files in the folder
release.py check FOLDER    the same, and every file of the list must be there

GitHub can write a list of changes itself, but it names every pull request author, bots included.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from typing import NamedTuple

from builder.common import NAME, ROOT, VERSION

SITE = "https://github.com/d9911/KeyScribe"


class Table(NamedTuple):
    """Files of one system: a row for every kind of file, a column for every processor."""

    title: str
    # {processor for people: its name in the files}
    columns: dict[str, str]
    # (what it is, name of the file)
    rows: tuple[tuple[str, str], ...]


BASE = f"{NAME}-{VERSION}"
DEBIAN = {"x86_64": "amd64", "aarch64": "arm64"}
TABLES = (
    Table(
        "🪟 Windows 10 and 11",
        {"Intel, AMD": "x86_64", "ARM64: Snapdragon": "arm64"},
        (
            ("💿 **Installer**", BASE + "-windows-{}-setup.exe"),
            ("⚡ One file, no installation", BASE + "-windows-{}.exe"),
            ("🗜️ Portable archive", BASE + "-windows-{}-portable.zip"),
        ),
    ),
    Table(
        "🍎 macOS 11 and newer",
        {"Any Mac": "universal", "Apple silicon": "arm64", "Intel": "x86_64"},
        (
            ("💿 **Disk image**", BASE + "-macos-{}.dmg"),
            ("🗜️ Archive", BASE + "-macos-{}.zip"),
        ),
    ),
    Table(
        "🐧 Linux",
        {"Intel, AMD": "x86_64", "ARM64": "aarch64"},
        (
            ("💿 **Ubuntu, Debian, Mint**", f"{NAME.lower()}_{VERSION}_{{debian}}.deb"),
            ("💿 **Fedora**", BASE + "-linux-{}.rpm"),
            ("💿 **Arch Linux**", BASE + "-linux-{}.pkg.tar.zst"),
            ("⚡ Any system, one file", BASE + "-linux-{}.AppImage"),
            ("🗜️ Archive", BASE + "-linux-{}.tar.gz"),
        ),
    ),
)
FEATURES = """| | |
| --- | --- |
| ⌨️ **Real key presses** | not a paste: every character is pressed as a key, for remote desktops and old forms |
| 🌍 **25 layouts** | two languages in one text, the layout switches by itself |
| 👀 **Preview** | a drawn keyboard plays your text before the start |
| 🔁 **Cycles of actions** | keys, clicks, moves and pauses, up to 10,000 repetitions |
| 🖱️ **Pointer movement** | curves and pauses inside an area you set |
| 🛑 **Emergency stop** | a shortcut that works from any window |
| 🔒 **Private** | the text stays in memory; no account, no logs |

The interface is in Russian for now, the [guide]({link}/docs/GUIDE.md) is in English."""
START = """| | |
| --- | --- |
| 🪟 **Windows** | If SmartScreen appears: **More info**, then **Run anyway** |
| 🍎 **macOS** | System Settings → Privacy & Security → **Open Anyway**, then give access to the keyboard |
| 🐧 **Linux** | Sign in to an X11 (Xorg) session: on Wayland Keyscribe opens but does not type. Needs glibc 2.35, for example Ubuntu 22.04 |
| 🛑 **Stop typing** | Windows <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>F12</kbd> · macOS <kbd>Control</kbd> <kbd>Option</kbd> <kbd>F12</kbd> · Linux <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>F12</kbd> |

The files have no paid signature, so Windows and macOS warn about an unknown developer.
The [README]({link}/README.md#install) explains the first start. `SHA256SUMS.txt` lets you check a download."""


def file_name(pattern: str, processor: str) -> str:
    return pattern.format(processor, debian=DEBIAN.get(processor))


def files() -> list[str]:
    """Every file of a release. A release without one of them is not published."""
    return [
        file_name(pattern, processor)
        for table in TABLES
        for processor in table.columns.values()
        for _, pattern in table.rows
    ]


def changes() -> str:
    text = (ROOT / "docs/CHANGELOG.md").read_text("utf-8")
    section = re.search(
        rf"^## {re.escape(VERSION)}\n(.*?)(?=^## |\Z)", text, re.M | re.S
    )
    if not section or not section[1].strip():
        raise SystemExit(f"Describe {VERSION} in docs/CHANGELOG.md")
    return section[1].strip()


def table_of(table: Table, folder: Path) -> str:
    """Rows are kinds of files, columns are processors; a cell is a link and the size."""

    def cell(name: str) -> str:
        path = folder / name
        if not path.is_file():
            return "—"
        link = f"{SITE}/releases/download/v{VERSION}/{name}"
        ending = next(e for e in ENDINGS if name.endswith(e))
        return f"[`{ending}`]({link}) {path.stat().st_size / 1_000_000:.1f} MB"

    lines = [
        f"| {table.title} | {' | '.join(table.columns)} |",
        "| --- |" + " --- |" * len(table.columns),
    ]
    for what, pattern in table.rows:
        cells = [cell(file_name(pattern, name)) for name in table.columns.values()]
        lines.append(f"| {what} | {' | '.join(cells)} |")
    return "\n".join(lines)


# The longer endings come first.
ENDINGS = (
    *("-setup.exe", "-portable.zip", ".pkg.tar.zst", ".tar.gz"),
    *(".exe", ".dmg", ".zip", ".deb", ".rpm", ".AppImage"),
)


def describe(folder: Path) -> list[str]:
    """Write the checksums and the page; return the files of the list that are missing."""
    names = files()
    present = [name for name in names if (folder / name).is_file()]
    sums = "".join(
        f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n"
        for name in present
    )
    (folder / "SHA256SUMS.txt").write_text(sums, "utf-8", newline="\n")
    link = f"{SITE}/blob/v{VERSION}"
    picture = f"{SITE}/raw/v{VERSION}/docs/demo.gif"
    page = "\n\n".join(
        [
            f'<p align="center"><img src="{picture}" width="820" '
            'alt="Keyscribe types a text into another window"></p>',
            changes(),
            f"## 📦 Files: {len(names)}\n\nNot sure? **Windows:** installer for Intel, AMD. **macOS:** disk image for any Mac. "
            "**Linux:** the package of your system, or the AppImage.",
            *(table_of(table, folder) for table in TABLES),
            "## 🚀 First start",
            START.replace("{link}", link),
            "## 💡 What Keyscribe can do",
            FEATURES.replace("{link}", link),
        ]
    )
    (folder / "DOWNLOADS.md").write_text(page + "\n", "utf-8", newline="\n")
    return [name for name in names if name not in present]


def main() -> None:
    if len(sys.argv) == 2 and sys.argv[1] == "plan":
        changes()
        print(f"{VERSION}: {len(files())} files")
    elif len(sys.argv) == 3 and sys.argv[1] in ("describe", "check"):
        missing = describe(Path(sys.argv[2]))
        if missing and sys.argv[1] == "check":
            raise SystemExit("Missing files:\n" + "\n".join(missing))
        print(f"{len(files()) - len(missing)} of {len(files())} files")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
