"""Description of a release: what is new, from docs/CHANGELOG.md, and which file to take.

GitHub can write a list of changes itself, but it names every pull request author, bots included.
"""

import re
import sys
from pathlib import Path

version = sys.argv[1].removeprefix("v")
changelog = Path(__file__).resolve().parents[2] / "docs/CHANGELOG.md"
section = re.search(
    rf"^## {re.escape(version)}\n(.*?)(?=^## |\Z)", changelog.read_text(encoding="utf-8"), re.M | re.S
)
if not section or not section[1].strip():
    raise SystemExit(f"Describe {version} in docs/CHANGELOG.md")
print(f"""## What is new

{section[1].strip()}

## Files

| System | File |
| --- | --- |
| Windows 10 and 11, 64-bit | `Keyscribe-{version}-windows-x86_64-setup.exe` |
| macOS, Apple silicon and Intel | `Keyscribe-{version}-macos-universal.dmg` |
| Ubuntu 24.04, Intel or AMD | `keyscribe_{version}_amd64.deb` |
| Ubuntu 24.04, ARM | `keyscribe_{version}_arm64.deb` |

The ZIP files hold the same application without an installer. `SHA256SUMS.txt` holds the checksums.

The files are not signed with a paid certificate, so Windows and macOS warn about an unknown
developer. The [README](https://github.com/d9911/KeyScribe#install) explains the first start.
""")
