import os
import sys
import re
from mcl_launcher import config
from mcl_launcher import rust
from mcl_launcher.config import get_minecraft_dir
from mcl_launcher.tui import run_tui
from mcl_launcher.launcher import launch_game

def get_version_tuple(version_str):
    """
    Parses a version identifier string into a sortable numeric tuple.
    
    WHY WE USE A REGEX TO PARSE MULTIPLE FORMATS:
    Minecraft version strings can be highly diverse (e.g. '1.20.1', 'fabric:1.20.1',
    'Forge 1.8.9', 'fabric-26.2-0.19.3'). This regex robustly extracts the first
    group of semantic version digits so they can be sorted descending.
    """
    if isinstance(version_str, tuple):
        # Prevent tuple passing errors
        version_str = version_str[1]
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?(?:\.(\d+))?", version_str)
    if match:
        major = int(match.group(1))
        minor = int(match.group(2))
        patch = int(match.group(3)) if match.group(3) else 0
        build = int(match.group(4)) if match.group(4) else 0
        return (major, minor, patch, build)
    return (0, 0, 0, 0)

def map_folder_to_version_id(folder_name):
    """
    Converts raw on-disk folder names back to clean launcher version IDs.
    
    WHY WE NEED THIS:
    When seeding existing versions from disk on a first-time upgrade of mcl, we need
    to reconstruct semantic identifiers (e.g. converting 'fabric-1.20.1-0.19.3'
    to 'fabric:1.20.1') so the user's previously installed modloaders are parsed
    correctly and not duplicated as plain vanilla.
    """
    folder_lower = folder_name.lower()
    if "fabric" in folder_lower:
        match = re.search(r"(\d+\.\d+(?:\.\d+)?)", folder_name)
        if match:
            return f"fabric:{match.group(1)}"
    elif "forge" in folder_lower:
        match = re.search(r"(\d+\.\d+(?:\.\d+)?)", folder_name)
        if match:
            return f"forge:{match.group(1)}"
    elif "neoforge" in folder_lower:
        match = re.search(r"(\d+\.\d+(?:\.\d+)?)", folder_name)
        if match:
            return f"neoforge:{match.group(1)}"
    elif "quilt" in folder_lower:
        match = re.search(r"(\d+\.\d+(?:\.\d+)?)", folder_name)
        if match:
            return f"quilt:{match.group(1)}"
            
    # If it is a standard vanilla release folder name (e.g. "1.20.1" or "26.1.2")
    match = re.search(r"^(\d+\.\d+(?:\.\d+)?)$", folder_name)
    if match:
        return match.group(1)
        
    return folder_name

def exists_on_disk(ver_id, installed_folders):
    """
    Verifies if a tracked explicit version ID has active assets/binaries folders on disk.
    
    WHY WE FILTER BY DISK EXISTENCE:
    If a user manually purges folders inside ~/.minecraft/versions, we should never show
    them in the local TUI selection list. Filtering ensures our UI is always a 100%
    accurate reflection of what is actually bootable on disk.
    """
    ver_id_lower = ver_id.lower()
    if ":" in ver_id_lower:
        loader, mc_ver = ver_id_lower.split(":", 1)
        # Search for any on-disk folder matching both loader and mc_ver
        for f in installed_folders:
            f_lower = f.lower()
            if loader in f_lower and mc_ver in f_lower:
                return True
        return False
    else:
        # Vanilla folder must match the ID name exactly
        for f in installed_folders:
            if f.lower() == ver_id_lower:
                return True
        return False

def get_local_versions(minecraft_dir, settings):
    """
    Retrieves the list of explicitly installed, active Minecraft versions.

    WHY WE SHIFTED FROM DYNAMIC DIRECTORY SCANNING TO EXPLICIT TRACKING:
    Dynamic scanning lists ALL directories in the versions folder, causing fabric
    installs to double-register (listing both 'fabric-1.20.1' and the underlying vanilla
    dependency '1.20.1' as two options). Explicit tracking solves this clutter:
    vanilla dependencies are kept hidden, unless the user explicitly installed vanilla
    separately.
    """
    if "explicitly_installed" in settings:
        cleaned_list = [ ]
        for item in settings["explicitly_installed"]:
            if isinstance(item, list) or isinstance(item, tuple):
                for subitem in item:
                    if isinstance(subitem, str) and subitem not in ("background", "foreground"):
                        cleaned_list.append({
                            "name": subitem,
                            "version": subitem,
                            "id": subitem.replace(":", "_")
                        })
            elif isinstance(item, str):
                cleaned_list.append({
                    "name": item,
                    "version": item,
                    "id": item.replace(":", "_")
                })
            elif isinstance(item, dict):
                cleaned_list.append(item)
        unique = [ ]
        seen_ids = set()
        for entry in cleaned_list:
            entry_id = entry.get("id") or str(entry.get("version", ""))
            if entry_id in seen_ids:
                continue
            seen_ids.add(entry_id)
            unique.append(entry)
        settings["explicitly_installed"] = unique

    if "last_played_version" in settings:
        lp = settings["last_played_version"]
        if isinstance(lp, list) or isinstance(lp, tuple):
            for subitem in lp:
                if isinstance(subitem, str) and subitem not in ("background", "foreground"):
                    settings["last_played_version"] = subitem
                    break

    # 1. Initialize explicitly installed list in settings if missing
    if "explicitly_installed" not in settings or not settings["explicitly_installed"]:
        settings["explicitly_installed"] = [ ]
        versions_dir = os.path.join(minecraft_dir, "versions")
        if os.path.isdir(versions_dir):
            try:
                folders = os.listdir(versions_dir)
                # First, identify which vanilla versions are dependencies of installed modloaders
                modloader_dependencies = set()
                for item in folders:
                    full_path = os.path.join(versions_dir, item)
                    if os.path.isdir(full_path):
                        folder_lower = item.lower()
                        if any(x in folder_lower for x in ["fabric", "forge", "neoforge", "quilt"]):
                            match = re.search(r"(\d+\.\d+(?:\.\d+)?)", item)
                            if match:
                                modloader_dependencies.add(match.group(1))

                # Seed the clean versions, suppressing vanilla folders that are only dependencies
                for item in folders:
                    full_path = os.path.join(versions_dir, item)
                    if os.path.isdir(full_path) and "error" not in item.lower():
                        ver_id = map_folder_to_version_id(item)
                        if ver_id in modloader_dependencies:
                            continue # Hide vanilla dependency from cluttering the menu

                        exists = False
                        for existing_item in settings["explicitly_installed"]:
                            existing_ver = existing_item["version"] if isinstance(existing_item, dict) else existing_item
                            if existing_ver == ver_id:
                                exists = True
                                break
                        if not exists:
                            settings["explicitly_installed"].append({
                                "name": ver_id,
                                "version": ver_id,
                                "id": ver_id.replace(":", "_")
                            })
            except Exception:
                pass
        config.save_settings(settings)

    # 2. Match with current on-disk folders to filter out manually deleted ones
    versions_dir = os.path.join(minecraft_dir, "versions")
    installed_folders = [ ]
    if os.path.isdir(versions_dir):
        try:
            installed_folders = os.listdir(versions_dir)
        except Exception:
            pass

    valid_versions = [ ]
    rust_tags = None
    for item in settings["explicitly_installed"]:
        ver_id = item["version"] if isinstance(item, dict) else item
        if rust.is_rust(ver_id):
            if rust_tags is None:
                rust_tags = rust.installed_tags()
            on_disk = rust.tag_of(ver_id) in rust_tags
        else:
            on_disk = exists_on_disk(ver_id, installed_folders)
        if on_disk:
            if item not in valid_versions:
                valid_versions.append(item)

    # 3. Sort chronologically descending (latest at top, oldest at bottom)
    valid_versions.sort(key=lambda x: get_version_tuple((x.get("mc") or x["version"]) if isinstance(x, dict) else x), reverse=True)
    return valid_versions

def fuzzy_find_version(query, local_versions):
    query_lower = query.lower()
    matches = [ ]
    for ver in local_versions:
        ver_name = ver["name"] if isinstance(ver, dict) else ver
        if query_lower in ver_name.lower():
            matches.append(ver)

    if not matches:
        return None

    for match in matches:
        match_name = match["name"] if isinstance(match, dict) else match
        if match_name.lower() == query_lower:
            return match

    return matches[0]

def find_or_create_instance_item(ver_id, settings):
    if "explicitly_installed" not in settings:
        settings["explicitly_installed"] = []

    ver_str = ver_id["version"] if isinstance(ver_id, dict) else ver_id
    for item in settings["explicitly_installed"]:
        if isinstance(item, dict) and item["version"] == ver_str:
            return item
        elif isinstance(item, str) and item == ver_str:
            idx = settings["explicitly_installed"].index(item)
            new_item = {
                "name": item,
                "version": item,
                "id": item.replace(":", "_")
            }
            settings["explicitly_installed"][idx] = new_item
            return new_item

    new_item = {
        "name": ver_str,
        "version": ver_str,
        "id": ver_str.replace(":", "_")
    }
    settings["explicitly_installed"].append(new_item)
    return new_item

def main():
    if not config.is_supported_system():
        print("MCL supports Windows and Linux only. macOS is not supported.")
        sys.exit(1)
    from mcl_launcher.osutil import setup_console
    setup_console()
    from mcl_launcher.reporter import install_excepthook
    install_excepthook()
    minecraft_dir = get_minecraft_dir()
    settings = config.load_settings()

    if len(sys.argv) > 1 and sys.argv[1] in ("-v", "--version", "version"):
        from mcl_launcher import __version__
        print(f"mcl {__version__}")
        return

    from mcl_launcher.updater import auto_update
    auto_update(sys.argv[1:], settings)

    # "mcl log", "mcl log 2" and "mcl log2"
    log_command = re.fullmatch(r"logs?(?: ?(\d+))?", " ".join(sys.argv[1:]))
    if log_command:
        from mcl_launcher import logs
        sys.exit(logs.run(int(log_command.group(1) or 1)))

    if len(sys.argv) > 1:
        args = sys.argv[1:]
        local_versions = get_local_versions(minecraft_dir, settings)

        if args[0] in ("-h", "--help", "help"):
            print("Minecraft CLI Launcher (mcl)")
            print("Usage:")
            print("  mcl                   - Start the interactive version selector (Vim keys!)")
            print("  mcl <version>         - Launch a specific local version (e.g. mcl \"Fabric 1.20.1\")")
            print("  mcl <query>           - Fuzzy-launch a matched version (e.g. mcl fabric, mcl forge)")
            print("  mcl search            - Search all globally available Minecraft versions")
            print("  mcl -u <username>     - Temporarily set username for this session")
            print("  mcl log [N]           - Send the latest game log to the developer (N=2: the one before)")
            return

        if args[0] == "-u" and len(args) > 2:
            settings["username"] = args[1]
            args = args[2:]
            if not args:
                pass
            else:
                query = " ".join(args)
                best_match = fuzzy_find_version(query, local_versions) or query
                best_match_str = best_match["version"] if isinstance(best_match, dict) else best_match
                new_item = find_or_create_instance_item(best_match_str, settings)
                config.save_settings(settings)
                launch_game(new_item, settings, minecraft_dir, mode="foreground")
                return

        query = " ".join(args)
        best_match = fuzzy_find_version(query, local_versions)
        if best_match:
            best_match_name = best_match["name"] if isinstance(best_match, dict) else best_match
            print(f"\033[1;32m[SMART-MATCH] Fuzzy-matched query \"{query}\" to installed version: \"{best_match_name}\"\033[0m")
            launch_game(best_match, settings, minecraft_dir, mode="foreground")
        else:
            print(f"\033[1;33m[REMOTE] Version \"{query}\" not found locally. Handing over to PortableMC download...\033[0m")
            new_item = find_or_create_instance_item(query, settings)
            config.save_settings(settings)
            launch_game(new_item, settings, minecraft_dir, mode="foreground")
        return

    while True:
        local_versions = get_local_versions(minecraft_dir, settings)
        selected_res = run_tui(local_versions, settings, config.save_settings)
        if selected_res == "__REFRESH__":
            continue
        if selected_res:
            mode, selected_version = selected_res
            selected_name = selected_version["name"] if isinstance(selected_version, dict) else selected_version
            settings["last_played_version"] = selected_name
            config.save_settings(settings)
            launch_game(selected_version, settings, minecraft_dir, mode=mode)
        break

if __name__ == "__main__":
    main()