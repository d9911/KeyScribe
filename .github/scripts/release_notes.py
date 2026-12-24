"""Text above the list of changes in a release: which file to take."""

import sys

version = sys.argv[1].removeprefix("v")
print(f"""| System | File |
| --- | --- |
| Windows 10 and 11, 64-bit | `Keyscribe-{version}-windows-x86_64-setup.exe` |
| macOS, Apple silicon and Intel | `Keyscribe-{version}-macos-universal.dmg` |
| Ubuntu 24.04, Intel or AMD | `keyscribe_{version}_amd64.deb` |
| Ubuntu 24.04, ARM | `keyscribe_{version}_arm64.deb` |

The ZIP files hold the same application without an installer. `SHA256SUMS.txt` holds the checksums.
Keyscribe 0.2.0 and newer finds this version with the updates button at the bottom left.

The files are not signed with a paid certificate, so Windows and macOS warn about an unknown
developer. The [README](https://github.com/d9911/KeyScribe#install) explains the first start.
""")
