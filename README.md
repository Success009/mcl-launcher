# MCL Launcher

## Rust
Press `O`, choose **Rust (Minecraft in Rust)** and pick a version. The instance is named after its Minecraft version with "(Rust)", for example `26.3 (Rust)`, and you can rename it with `r`.

- This is an unofficial rewrite of Minecraft in Rust, played under your MCL username (offline).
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
