# Changelog

The text of a version becomes the description of its release on GitHub.

## 0.0.8

### ✨ New

- 🏗️ One command, `command/Build`, builds all 22 files for Windows, macOS and Linux on one computer. Docker, Visual Studio and a Mac are not needed.
- ⚡ The systems are built at the same time, as many as the cores and the memory allow.
- 📊 The progress of every system is on the screen: percent, steps and time.
- 🧰 On Windows the command finds Python, Rust and NSIS by itself, also Python from `uv`, and offers to install what is missing.
- 🎨 The release page has a demo, tables of files by processor and a short list of what Keyscribe can do.

### 🧹 Changed

- 🧪 GitHub repeats this build on a clean Windows and opens the finished files on Linux and macOS.
- 📦 The Linux packages are written without the tools of Debian and Fedora, so any system can make them.

The application itself works as in 0.0.7.

## 0.0.7

### ✨ New

- 📦 22 files to choose from instead of 6.
- 🐧 Linux: RPM for Fedora, a package for Arch Linux, AppImage and an archive, next to the DEB.
- 🪟 Windows on ARM: installer, one file without installation and an archive.
- 🍎 macOS: separate files for Apple silicon and for Intel, next to the universal ones.
- 🔄 The updates button on Linux offers the same kind of package that is installed.

### 🧹 Changed

- 🧩 Linux packages now also work on Ubuntu 22.04.

> [!NOTE]
> If version 0.2.1 is installed, install this one by hand once. The numbers of the versions start again, so the updates button of 0.2.1 does not see it.

## 0.0.6

### ✨ New

- 🌍 25 keyboard layouts instead of two.
- 📖 Instructions with pictures inside the application.
- 👀 A new window with a preview of the typing.
- 🔄 Updates button: it asks GitHub for a new version only after a press.
- 🍎 On macOS the access to the keyboard can stay between your own builds.
