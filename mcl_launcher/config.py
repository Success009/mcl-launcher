import os
import sys
import json

def get_minecraft_dir():
    r"""
    Returns the standard platform-specific Minecraft directory:
    - Windows: %APPDATA%\.minecraft (e.g. C:\Users\<User>\AppData\Roaming\.minecraft)
    - macOS: ~/Library/Application Support/minecraft
    - Linux / others: ~/.minecraft
    """
    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if appdata:
            return os.path.join(appdata, ".minecraft")
        return os.path.join(os.path.expanduser("~"), "AppData", "Roaming", ".minecraft")
    elif sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/minecraft")
    else:
        return os.path.expanduser("~/.minecraft")

def get_config_dir():
    r"""
    Returns the platform-specific configuration directory:
    - Windows: %LOCALAPPDATA%\mcl or %APPDATA%\mcl
    - Linux / macOS: ~/.config/mcl
    """
    if sys.platform.startswith("win"):
        localappdata = os.environ.get("LOCALAPPDATA")
        if localappdata:
            return os.path.join(localappdata, "mcl")
        return os.path.join(os.path.expanduser("~"), "AppData", "Local", "mcl")
    else:
        return os.path.expanduser("~/.config/mcl")

def is_supported_system():
    """MCL supports Windows and Linux only. MCL_ALLOW_MAC=1 is for testing on a Mac."""
    if sys.platform == "darwin" and not os.environ.get("MCL_ALLOW_MAC"):
        return False
    return True

CONFIG_DIR = get_config_dir()
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

DEFAULT_SETTINGS = {
    "username": "Player",
    "isolate_instances": True,
    "last_played_version": "",
    "jvm_args": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions -XX:+AlwaysPreTouch",
    "isolate_saves": False,
    "isolate_resourcepacks": False,
    "ram_allocation": "2G",
    "report_consent": None,
    "forge_early_window": False,
    "mod_auto_update": True
}

def load_settings():
    if not os.path.exists(CONFIG_FILE):
        return save_settings(DEFAULT_SETTINGS)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
            # Ensure all default keys exist
            updated = False
            for k, v in DEFAULT_SETTINGS.items():
                if k not in data:
                    data[k] = v
                    updated = True

            # Sanitize explicitly_installed to be list of dicts!
            if "explicitly_installed" in data:
                cleaned = []
                for item in data["explicitly_installed"]:
                    if isinstance(item, str):
                        cleaned.append({
                            "name": item,
                            "version": item,
                            "id": item.replace(":", "_")
                        })
                        updated = True
                    elif isinstance(item, dict):
                        if "version" in item:
                            if "name" not in item:
                                item["name"] = item["version"]
                                updated = True
                            if "id" not in item:
                                item["id"] = item["version"].replace(":", "_")
                                updated = True
                            cleaned.append(item)
                data["explicitly_installed"] = cleaned

            if updated:
                save_settings(data)
            return data
    except Exception:
        return DEFAULT_SETTINGS

def save_settings(settings):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=4)
        os.replace(tmp, CONFIG_FILE)
    except Exception:
        pass
    return settings
