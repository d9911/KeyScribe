# Commands

Windows: double-click the `.cmd` file. macOS: double-click the `.command` file. Linux: `sh command/Build.command`.

| File | What it does |
| --- | --- |
| `Start` | opens the application, compiles it first if needed |
| `Build` | builds the files for Windows, macOS and Linux into `build` |
| `Check` | formatting, Clippy and tests |

`Build` works on any computer, without Docker, Visual Studio or a Mac: the compiler for the other systems is Zig, downloaded once into `app/target` (about 110 MB). It makes all 22 files of a release. The systems are built at the same time, as many as the cores and the memory allow. At the end there is a list of the files; the logs are in `build/logs`.

On Windows missing Python, Rust and NSIS are installed after one question. On macOS and Linux Python 3.11 or later and Rust are needed, on Linux also NSIS (`sudo apt install nsis`).

On a Mac the files for macOS are made by the tools of Apple. Elsewhere they are signed locally and do not show the picture for Retina screens.

Another action can follow the name: `command\Build.cmd doctor`, `sh command/Build.command sign`. Details: [INSTALLERS.md](../docs/INSTALLERS.md).
