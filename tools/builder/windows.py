"""Windows installer, archive and single file."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .common import (
    APP,
    BIN,
    CONFIG,
    NAME,
    PACKAGING,
    ROOT,
    VERSION,
    public_resources,
    quietly,
)


def makensis() -> str | None:
    result = shutil.which("makensis")
    if result or os.name != "nt":
        return result
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        candidate = Path(os.environ.get(variable, "")) / "NSIS/makensis.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def imported_libraries(program: Path) -> list[str]:
    """Names of the DLLs that a Windows program asks for when it starts."""
    data = program.read_bytes()

    def number(at: int, size: int = 4) -> int:
        return int.from_bytes(data[at : at + size], "little")

    header = number(0x3C)
    if data[:2] != b"MZ" or data[header : header + 4] != b"PE\0\0":
        raise ValueError(f"{program.name} is not a Windows program")
    options = header + 24
    # The list of directories starts later in a 64-bit program.
    directories = options + (112 if number(options, 2) == 0x20B else 96)
    sections = options + number(header + 20, 2)

    def position(address: int) -> int:
        for index in range(number(header + 6, 2)):
            section = sections + 40 * index
            size, start, stored, offset = (
                number(section + at) for at in (8, 12, 16, 20)
            )
            if start <= address < start + max(size, stored):
                return address - start + offset
        raise ValueError(f"Damaged import table in {program.name}")

    names = []
    # The import table is the second directory; delayed imports are the fourteenth.
    for directory, entry_size, name_at in ((1, 20, 12), (13, 32, 4)):
        address = number(directories + 8 * directory)
        entry = position(address) if address else 0
        while entry and number(entry + name_at):
            start = position(number(entry + name_at))
            names.append(data[start : data.index(b"\0", start)].decode("ascii"))
            entry += entry_size
    return names


def check_libraries(bundle: Path) -> None:
    """The programs must start on a clean Windows: with its own libraries only."""
    system = Path(os.environ.get("SystemRoot", "/")) / "System32"
    for program in bundle.glob("*.exe"):
        for name in imported_libraries(program):
            lower = name.lower()
            foreign = lower.startswith(
                ("vcruntime", "msvcp", "libgcc", "libstdc", "libwinpthread")
            )
            if lower.startswith(("api-ms-win-", "ext-ms-win-")):
                continue
            if foreign or (os.name == "nt" and not (system / name).exists()):
                raise ValueError(
                    f"{program.name} needs {name}, which Windows does not have"
                )


def nsis_files(bundle: Path) -> str:
    """List every file, so the uninstaller never deletes a folder with foreign files."""

    def quoted(path: Path) -> str:
        return str(path).replace("/", "\\").replace("$", "$$")

    install, remove = [], []
    for folder in [bundle, *sorted(p for p in bundle.rglob("*") if p.is_dir())]:
        inside = "$INSTDIR"
        if folder != bundle:
            inside += "\\" + quoted(folder.relative_to(bundle))
        files = sorted(path for path in folder.iterdir() if path.is_file())
        if files:
            install.append(f'  SetOutPath "{inside}"')
        for path in files:
            source = quoted(path) if os.name == "nt" else str(path)
            install.append(f'  File "{source}"')
            remove.append(f'  Delete "{inside}\\{quoted(Path(path.name))}"')
    folders = sorted((p for p in bundle.rglob("*") if p.is_dir()), reverse=True)
    remove.extend(
        f'  RMDir "$INSTDIR\\{quoted(folder.relative_to(bundle))}"'
        for folder in folders
    )
    return "\n".join(
        ["!macro INSTALL_FILES", *install, "!macroend"]
        + ["!macro REMOVE_FILES", *remove, "!macroend", ""]
    )


def windows_package(
    stage: Path, artifacts: dict[str, Path], packages: set[str], label: str
) -> tuple[Path, list[Path]]:
    bundle = stage / (
        CONFIG["windows_directory"] if label == "x86_64" else f"windows-{label}"
    )
    bundle.mkdir()
    for name, source in artifacts.items():
        filename = CONFIG["windows_executable"] if name == BIN else name + ".exe"
        shutil.copy2(source, bundle / filename)
    public_resources(bundle, packages)
    check_libraries(bundle)
    compiler = makensis()
    if not compiler:
        raise ValueError("NSIS is required")
    installer = stage / f"{NAME}-{VERSION}-windows-{label}-setup.exe"
    # The byte order mark tells NSIS that the text is UTF-8.
    script = stage / "installer.nsi"
    script.write_text(
        f'!include "{stage / "files.nsh"}"\n'
        + (PACKAGING / "installer.nsi").read_text(encoding="utf-8"),
        encoding="utf-8-sig",
    )
    (stage / "files.nsh").write_text(nsis_files(bundle), encoding="utf-8-sig")
    values = {
        "APP_NAME": NAME,
        "APP_ID": CONFIG["identifier"],
        "VERSION": VERSION,
        "EXE": CONFIG["windows_executable"],
        "ICON": APP / CONFIG["windows_icon"],
        "LICENSE": ROOT / "LICENSE",
        "OUTPUT": installer,
    }
    quietly(
        compiler,
        "-V2",
        "-WX",
        *(f"-D{key}={value}" for key, value in values.items()),
        script,
    )
    program = stage / f"{NAME}-{VERSION}-windows-{label}.exe"
    shutil.copy2(bundle / CONFIG["windows_executable"], program)
    portable = str(stage / f"{NAME}-{VERSION}-windows-{label}-portable")
    archive = Path(shutil.make_archive(portable, "zip", bundle))
    return bundle, [installer, program, archive]
