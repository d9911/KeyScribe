<div align="center">

<img src="assets/icons/keyscribe.svg" alt="" width="120">

# Keyscribe

**Paste your text, and the keys type it into the window you choose.**

<b>English</b> · <a href="docs/README.ru.md">Русский</a> · <a href="docs/README.es.md">Español</a>

[![Release](https://img.shields.io/github/v/release/d9911/KeyScribe?label=release&color=8fbf26)](https://github.com/d9911/KeyScribe/releases/latest)
[![Check](https://github.com/d9911/KeyScribe/actions/workflows/check.yml/badge.svg)](https://github.com/d9911/KeyScribe/actions/workflows/check.yml)
![Windows, macOS, Ubuntu](https://img.shields.io/badge/Windows_%C2%B7_macOS_%C2%B7_Ubuntu-007048)
[![GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-52695f)](LICENSE)

### [Download for Windows, macOS or Ubuntu](https://github.com/d9911/KeyScribe/releases/latest)

<img src="docs/demo.gif" alt="Keyscribe types a mixed English and Russian text into another window while the drawn keyboard shows every key" width="920">

</div>

A small desktop application for places where pasting does not work: remote desktops, Citrix sessions, old forms. It presses real keys, switches between English and Russian by itself, and stops at any moment.

## What it does

- **Types mixed text.** English US and Russian ЙЦУКЕН in one text, with capitals, digits, punctuation, `№`, tabs and line breaks. The layout changes when the next character needs it.
- **Shows it first.** The keyboard on the screen plays your text in the chosen tempo and counts key presses, layout changes and time. Nothing is sent during the preview.
- **Checks before the start.** An unsupported character is reported with its line and column before the first key is pressed.
- **Repeats routine steps.** A cycle of keys, clicks, pointer moves and pauses: up to 200 steps and 10,000 repetitions.
- **Moves the pointer.** New points, curves and pauses inside an area you set. It never clicks in this mode.
- **Stops at once.** The emergency shortcut, the Stop button, or a return to the Keyscribe window.

Your text stays in memory: Keyscribe does not write logs and forgets everything when it closes. It goes online only when you press the updates button, to ask GitHub for the latest version.

## How it looks

<table>
<tr><td width="50%"><img src="docs/screenshots/keyscribe-light.png" alt="Text, light theme"><br>Text, light theme</td><td width="50%"><img src="docs/screenshots/keyscribe-dark.png" alt="Text, dark theme"><br>Text, dark theme</td></tr>
<tr><td width="50%"><img src="docs/screenshots/keyscribe-cycle.png" alt="Action cycle"><br>Action cycle</td><td width="50%"><img src="docs/screenshots/keyscribe-mouse.png" alt="Pointer movement"><br>Pointer movement</td></tr>
</table>

The interface is in Russian for now.

## Install

Take the file for your system from the [latest release](https://github.com/d9911/KeyScribe/releases/latest).

| System | File |
| --- | --- |
| Windows 10 and 11, 64-bit | `Keyscribe-…-windows-x86_64-setup.exe` |
| macOS, Apple silicon and Intel | `Keyscribe-…-macos-universal.dmg` |
| Ubuntu 24.04, Intel or AMD | `keyscribe_…_amd64.deb` |
| Ubuntu 24.04, ARM | `keyscribe_…_arm64.deb` |

The files are not signed with a paid developer certificate, so Windows and macOS warn about an unknown developer. Every release contains `SHA256SUMS.txt`, so you can compare the checksum of your download.

**Windows.** Run the setup file. If SmartScreen appears, choose More info, then Run anyway. Administrator rights are not needed. Remove the application in the usual list of installed apps.

**macOS.** Open the DMG and drag Keyscribe to Applications. If macOS blocks the first start, open System Settings → Privacy & Security and choose Open Anyway ([Apple instructions](https://support.apple.com/guide/mac-help/mh40616/mac)). Then give Keyscribe access. On macOS 27.3 and newer: System & App Protection Override, +, Keyscribe, and the grey button Override System Protections. Choose Apps is not enough, macOS drops the key presses. On older versions: Accessibility.

**Ubuntu.** Install the package from the folder with the download:

```sh
sudo apt install ./keyscribe_*.deb
```

Choose an X11 (Xorg) session when you sign in. On Wayland Keyscribe opens but does not send keys, because the emergency stop cannot work there.

**Updates.** Press **Обновления** (Updates) at the bottom left. Keyscribe downloads the new installer, compares its checksum and opens it. On macOS drag the new copy to Applications and replace the old one; the access has to be given again.

## First run

1. Paste the text and look at the preview.
2. Choose where Keyscribe runs and which layout is active in the target window.
3. Tick the check, press **Начать набор** (Start typing) and click the target field before the countdown ends.

| System | Emergency stop |
| --- | --- |
| Windows | Ctrl + Alt + F12 |
| macOS | Control + Option + F12, with Fn if F12 controls media |
| Ubuntu | Ctrl + Shift + F12 or Ctrl + Shift + Pause |

Try a short text in an empty editor first. The [guide](docs/GUIDE.md) covers layouts, cycles, Citrix settings and macOS access.

## Good to know

- Keyscribe does not see the target window: it cannot notice a lost key or a wrong layout. Compare the result.
- Emoji and letters outside the two layouts are not supported.
- A real run was tested on Ubuntu 24.04 with X11. The Windows package is built and installed automatically on GitHub, but nobody has tried typing on Windows yet. Behaviour in a particular Citrix session is not confirmed.
- Use it where automated input is allowed.

## Build it yourself

You need Rust 1.88 or newer and Python 3.11 or newer. The [build notes](docs/INSTALLERS.md) (in Russian) list the system packages.

| Command | Result |
| --- | --- |
| `build.command` on a Mac | Installers for macOS, Windows and Ubuntu in `dist/`; a double click works too. Windows and Ubuntu are built in Docker, for example [OrbStack](https://orbstack.dev) |
| `./build.command local`, on Windows `build.cmd` | Only the installer for this computer |
| `make dev` | Start the development version |
| `make check` | Formatting, Clippy and tests |

GitHub Actions checks every change on all three systems. A tag such as `v0.2.0` builds the four installers and prepares a draft release.

### Inside

```text
src/keyboard.rs, shortcut.rs   which physical keys to press
src/playback.rs, desktop.rs    pressing, stopping, releasing
src/cycle.rs, motion.rs        cycles and pointer paths
src/preview.rs, stage.rs       timing and the drawn keyboard
src/update.rs                  updates from GitHub Releases
src/*_ui.rs, sidebar.rs        the window
packaging/, scripts/           installers
samples/                       texts to try
```

Rust, [egui](https://github.com/emilk/egui) for the window, [Enigo](https://github.com/enigo-rs/enigo) for key events and [global-hotkey](https://github.com/tauri-apps/global-hotkey) for the emergency stop.

## Author and licence

Denis Gutsuliak, [d9911.org](https://d9911.org/), 2026

The project is distributed under the [GNU GPL v3](LICENSE). The Onest font has its own licence, [SIL Open Font License 1.1](assets/fonts/OFL.txt).

Found a problem? [Report it](https://github.com/d9911/KeyScribe/issues/new/choose).
