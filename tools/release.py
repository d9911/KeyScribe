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

from builder.common import NAME, ROOT, VERSION

SITE = "https://github.com/d9911/KeyScribe"
INTEL, ARM = "Intel, AMD", "ARM64"


def files() -> list[tuple[str, str, str, str]]:
    """System, processor, file and what it is."""
    base = f"{NAME}-{VERSION}"
    listed = []
    for processor, label in ((INTEL, "x86_64"), (ARM, "arm64")):
        listed += [
            ("Windows 10, 11", processor, f"{base}-windows-{label}{end}", what)
            for end, what in (
                ("-setup.exe", "installer"),
                (".exe", "one file, no installation"),
                ("-portable.zip", "archive with the licences"),
            )
        ]
    for processor, label in (
        ("any Mac", "universal"),
        ("Apple silicon", "arm64"),
        ("Intel", "x86_64"),
    ):
        listed += [
            ("macOS 11+", processor, f"{base}-macos-{label}.dmg", "disk image"),
            ("macOS 11+", processor, f"{base}-macos-{label}.zip", "archive"),
        ]
    for processor, label, debian in (
        (INTEL, "x86_64", "amd64"),
        (ARM, "aarch64", "arm64"),
    ):
        listed += [
            (
                "Ubuntu, Debian, Mint",
                processor,
                f"{NAME.lower()}_{VERSION}_{debian}.deb",
                "package",
            ),
            ("Fedora", processor, f"{base}-linux-{label}.rpm", "package"),
            ("Arch Linux", processor, f"{base}-linux-{label}.pkg.tar.zst", "package"),
            (
                "Any Linux",
                processor,
                f"{base}-linux-{label}.AppImage",
                "one file, no installation",
            ),
            ("Any Linux", processor, f"{base}-linux-{label}.tar.gz", "archive"),
        ]
    return listed


def changes() -> str:
    text = (ROOT / "docs/CHANGELOG.md").read_text("utf-8")
    section = re.search(
        rf"^## {re.escape(VERSION)}\n(.*?)(?=^## |\Z)", text, re.M | re.S
    )
    if not section or not section[1].strip():
        raise SystemExit(f"Describe {VERSION} in docs/CHANGELOG.md")
    return section[1].strip()


def describe(folder: Path) -> list[str]:
    """Write the checksums and the page; return the files of the list that are missing."""
    present = [row for row in files() if (folder / row[2]).is_file()]
    sums = "".join(
        f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n"
        for _, _, name, _ in present
    )
    (folder / "SHA256SUMS.txt").write_text(sums, "utf-8", newline="\n")
    rows = "".join(
        f"| {system} | {processor} | [{name}]({SITE}/releases/download/v{VERSION}/{name}) | {what} "
        f"| {(folder / name).stat().st_size / 1_000_000:.1f} MB |\n"
        for system, processor, name, what in present
    )
    page = f"""## What is new

{changes()}

## Files

| System | Processor | File | What it is | Size |
| --- | --- | --- | --- | --- |
{rows}
`SHA256SUMS.txt` holds the checksums. Linux needs glibc 2.35 or newer, for example Ubuntu 22.04,
and an X11 session for typing.

The files are not signed with a paid certificate, so Windows and macOS warn about an unknown
developer. The [README]({SITE}#install) explains the first start.
"""
    (folder / "DOWNLOADS.md").write_text(page, "utf-8", newline="\n")
    return [name for _, _, name, _ in files() if not (folder / name).is_file()]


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
