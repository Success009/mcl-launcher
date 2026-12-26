# MCL Launcher

## Rust
Press `O`, choose **Rust (Minecraft in Rust)** and pick a version. The instance is named after its Minecraft version with "(Rust)", for example `26.3 (Rust)`, and you can rename it with `r`.

- This is an unofficial rewrite of Minecraft in Rust, played under your MCL username (offline).
- 26.3 is one fixed build (nightly of 2026-12-20), kept in the list so people can stay on it together. Everyone who plays together should pick the same version.
- Mods: put a Rust mod zip into the `mods` folder of the instance (Linux: `~/.local/share/horizon/instances/<instance>/mods`), without unzipping it, and start the version. MCL builds it first, which can take a few minutes. Take the zip out to play without it. Mods can do anything on your computer that you can, so only add zips from people you trust.
- The first install downloads the launcher, the Rust release and, if needed, the matching Minecraft version. It takes a few gigabytes of disk space.
- Worlds and packs are kept apart from Java Edition. Java mods do not work in it.
- Supported on Linux (x86-64) and Windows.

**Download and run:** get the setup file from the [latest release](https://github.com/Success009/mcl-launcher/releases/latest).
- Windows: double-click `mcl-setup-windows.bat`. If Windows shows a warning, choose "More info", then "Run anyway".
- Linux: run `bash mcl-setup-linux.sh` in the download folder.

MCL runs on Windows and Linux, and on macOS (the Linux install command below, with Python 3 installed). macOS is tested automatically on every change, but less than the other two. Rust editions are not available on macOS.

Or install from a terminal:

### 🐧 Linux (Mint / Ubuntu / Debian / Arch / Fedora)
```bash
curl -sSL https://raw.githubusercontent.com/Success009/mcl-launcher/main/install.sh | sudo bash
```

### 🪟 Windows (PowerShell)
```powershell
irm https://raw.githubusercontent.com/Success009/mcl-launcher/main/install.ps1 | iex
```
