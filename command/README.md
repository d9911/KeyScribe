# Commands

Windows: double-click the `.cmd` file. macOS: double-click the `.command` file. Linux: `sh command/Build.command`.

| File | What it does |
| --- | --- |
| `Start` | builds the application and opens it |
| `Build` | builds the files for this system into `build` and opens the installer |
| `BuildAll` | builds the files for every system into `build`, as far as this computer can |
| `Check` | formatting, Clippy and tests |

Another action can follow the name: `command\Build.cmd doctor`, `sh command/Build.command sign`.

What `BuildAll` builds:

| Files | Where they are built | Windows | macOS | Linux |
| --- | --- | --- | --- | --- |
| Linux x86_64 and ARM64: DEB, RPM, Arch, AppImage, archive | Docker | yes | yes | yes |
| Windows x64: installer, EXE, archive | Docker | yes | yes | yes |
| Windows ARM64: installer, EXE, archive | Visual Studio | yes | no | no |
| macOS: universal, Apple silicon, Intel | Apple tools | no | yes | no |

GitHub builds all 22 files for a release.

`Start`, `Build` and `Check` need Rust and Python 3.11 or later. Windows also needs Visual Studio Build Tools with C++ and NSIS, for ARM64 their ARM64 tools and Clang. Ubuntu needs the packages from `tools/linux-packages.sh`. What is missing is listed. Details: [INSTALLERS.md](../docs/INSTALLERS.md).
