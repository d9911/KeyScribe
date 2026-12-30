"""Paths, settings and small helpers shared by the packagers."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
PACKAGING = ROOT / "tools/packaging"
CONFIG = json.loads((PACKAGING / "app.json").read_text("utf-8"))
PACKAGE = tomllib.loads((APP / "Cargo.toml").read_text("utf-8"))["package"]
NAME, BIN, VERSION = CONFIG["name"], CONFIG["binary"], PACKAGE["version"]
# Finished files go to build, everything temporary stays next to the Cargo output.
DIST, WORK = ROOT / "build", APP / "target/packaging"
TOOLS = WORK / "tools"
TOOL_PYTHON = TOOLS / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
CARGO = os.environ.get("CARGO", "cargo")


def run(*args: str | Path, **options: Any) -> subprocess.CompletedProcess[Any]:
    options.setdefault("cwd", APP)
    return subprocess.run([str(a) for a in args], check=True, **options)


def quietly(*args: str | Path) -> None:
    """Hide the output of a successful tool; a failure prints all of it in main()."""
    run(*args, capture_output=True, text=True)


def public_resources(destination: Path, packages: set[str]) -> None:
    """Instructions, examples and licenses that travel with every package."""
    (destination / "docs").mkdir(parents=True, exist_ok=True)
    for source in (
        ROOT / "README.md",
        ROOT / "LICENSE",
        ROOT / "docs/INSTALLERS.md",
        *(ROOT / "docs").glob("README.*.md"),
    ):
        shutil.copy2(source, destination / source.relative_to(ROOT))
    for name in CONFIG["resources"]:
        shutil.copytree(
            APP / name,
            destination / name,
            ignore=shutil.ignore_patterns(".DS_Store", "Icon", "Icon\r"),
        )
    third_party_licenses(destination / "third-party-licenses", packages)


def third_party_licenses(notices: Path, packages: set[str]) -> None:
    notices.mkdir()
    cargo_home = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
    for package in sorted(packages):
        match = re.search(r"#([^#@]+)@([^@]+)$", package)
        if not match or not package.startswith("registry+"):
            continue
        crate = "-".join(match.groups())
        for folder in (cargo_home / "registry/src").glob(f"*/{crate}"):
            for source in folder.rglob("*"):
                if source.is_file() and any(
                    source.name.upper().startswith(word)
                    for word in ("LICENSE", "COPYING", "NOTICE")
                ):
                    # One level: disk images and Windows do not like deep folders.
                    name = "-".join(source.relative_to(folder).parts)
                    output = notices / crate / name
                    output.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, output)
    (notices / "cargo-packages.json").write_text(
        json.dumps(sorted(packages), indent=2) + "\n"
    )
