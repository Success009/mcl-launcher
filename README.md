# MCL Launcher for Linux

A fast, lightweight, terminal-based Minecraft launcher (TUI) designed for Linux Mint, Ubuntu, Debian, and other Linux distributions.

## 🚀 Fast 1-Line Installation

Run the following command in your terminal to install MCL Launcher and all required dependencies automatically:

```bash
curl -sSL https://raw.githubusercontent.com/Success009/mcl-launcher-linux/main/install.sh | sudo bash
```

## 🎮 Features
- **Vim-like Fluid Navigation**: Browse, install, and launch Minecraft versions right inside your terminal.
- **Instance Isolation & Renaming**: Multiple instances of the same Minecraft version with custom names and independent isolated folders.
- **Configurable RAM Allocation**: Set custom RAM limits (e.g. `2G`, `4G`, `8G`) dynamically.
- **Automated Dependency Management**: Manages JVM libraries, modloaders (Fabric, Forge, NeoForge, Quilt), and game files cleanly.
- **Standardized Offline UUIDs**: Generates standard offline UUIDs for seamless compatibility with offline and LAN multiplayer matches.

## ⌨️ Controls & Usage
Run the launcher anytime by typing:
```bash
mcl
```

### Keybindings inside the TUI
- `[j] / [k]` or `[Up] / [Down]` : Navigate instances list
- `[l]` : Launch Minecraft in Background (closes terminal tab)
- `[Shift+L]` : Launch in Foreground (outputs live console logs)
- `[r]` : Rename selected instance
- `[o]` : Download & Install new Minecraft / Fabric / Forge versions
- `[f]` : Open mods folder in file manager (Nemo)
- `[d]` : Delete selected version / instance from disk
- `[s]` : Open Configuration & Settings menu
- `[x]` / `[Esc]` : Exit
