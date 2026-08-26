import os
import json

CONFIG_DIR = os.path.expanduser("~/.config/mcl")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

DEFAULT_SETTINGS = {
    "username": "success009",
    "isolate_instances": True,
    "last_played_version": "",
    "jvm_args": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions -XX:+AlwaysPreTouch",
    "isolate_saves": False,
    "isolate_resourcepacks": False,
    "ram_allocation": "2G"
}

def load_settings():
    if not os.path.exists(CONFIG_FILE):
        return save_settings(DEFAULT_SETTINGS)
    try:
        with open(CONFIG_FILE, "r") as f:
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
        with open(CONFIG_FILE, "w") as f:
            json.dump(settings, f, indent=4)
    except Exception:
        pass
    return settings
