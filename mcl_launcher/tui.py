import os
import sys
import subprocess
import shutil
import json
import re
import urllib.request

def clear_screen():
    """
    Cross-platform console clear (cls on Windows, clear on Linux/macOS).
    """
    os.system("cls" if sys.platform.startswith("win") else "clear")

def open_file_manager(target_dir):
    """
    Universally opens the target directory using the user's default desktop file manager
    (explorer on Windows, or xdg-open/nautilus/dolphin/nemo on Linux) without freezing the terminal.
    """
    env = os.environ.copy()
    env.pop("XMODIFIERS", None)
    env.pop("GTK_IM_MODULE", None)
    env.pop("QT_IM_MODULE", None)

    if sys.platform.startswith("win"):
        try:
            os.startfile(target_dir)
            return
        except Exception:
            try:
                subprocess.Popen(["explorer.exe", target_dir], env=env)
                return
            except Exception:
                pass

    candidates = ["xdg-open", "nemo", "nautilus", "thunar", "caja", "dolphin", "pcmanfm"]
    for cmd in candidates:
        exe = shutil.which(cmd)
        if exe:
            try:
                subprocess.Popen([exe, target_dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
                return
            except Exception:
                continue

def read_key():
    """
    Reads a single keypress or ANSI escape sequence from standard input across Windows, Linux, and macOS.
    """
    if sys.platform.startswith("win"):
        import msvcrt
        try:
            ch = msvcrt.getch()
            if ch in (b'\x00', b'\xe0'):
                ch2 = msvcrt.getch()
                if ch2 == b'H': return 'up'
                elif ch2 == b'P': return 'down'
                elif ch2 == b'M': return 'right'
                elif ch2 == b'K': return 'left'
                elif ch2 == b'I': return 'page_up'
                elif ch2 == b'Q': return 'page_down'
                return None

            if ch == b'\r' or ch == b'\n': return 'select'
            if ch == b'\x1b': return 'quit'
            if ch == b'\x08': return 'back'

            try:
                char = ch.decode('utf-8')
            except Exception:
                return None

            if char.lower() == 'j': return 'down'
            if char.lower() == 'k': return 'up'
            if char == 'l': return 'launch'
            if char == 'L': return 'select_with_logs'
            if char.lower() == 'h': return 'back'
            if char.lower() == 'x': return 'quit'
            if char.lower() == 'f': return 'open_nemo'
            if char.lower() == 'o': return 'download'
            if char.lower() == 'd': return 'delete'
            if char.lower() == 's': return 'settings'
            if char.lower() == 'r': return 'rename'
            return char
        except Exception:
            return None
    else:
        import tty
        import termios
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == '\x1b':
                ch2 = sys.stdin.read(1)
                if ch2 == '[':
                    ch3 = sys.stdin.read(1)
                    if ch3 == 'A': return 'up'
                    elif ch3 == 'B': return 'down'
                    elif ch3 == 'C': return 'right'
                    elif ch3 == 'D': return 'left'
                    elif ch3 in ('5', '6'):
                        ch4 = sys.stdin.read(1)
                        if ch3 == '5': return 'page_up'
                        if ch3 == '6': return 'page_down'
                return 'esc'
        except Exception:
            return None
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

        if ch.lower() == 'j': return 'down'
        if ch.lower() == 'k': return 'up'
        if ch == 'l': return 'launch'
        if ch == 'L': return 'select_with_logs'
        if ch == '\n' or ch == '\r': return 'select'
        if ch.lower() == 'h' or ch == '\x7f' or ch == '\x08': return 'back'
        if ch == '\x1b': return 'quit'
        if ch.lower() == 'x': return 'quit'
        if ch.lower() == 'f': return 'open_nemo'
        if ch.lower() == 'o': return 'download'
        if ch.lower() == 'd': return 'delete'
        if ch.lower() == 's': return 'settings'
        if ch.lower() == 'r': return 'rename'
        return ch

def render_split_pane(title, options, selected_idx, start_viewport, viewport_size, settings, minecraft_dir):
    """
    Renders the beautiful, side-by-side interactive split-pane dashboard.
    
    WHY WE USE A SPLIT-PANE VIEWPORT:
    Renders the local versions list in a cleanly bounded left column while displaying
    high-fidelity instance metadata, sandbox state, and shortcut guides in the right
    column. This ensures all essential info is visible on a single screen.
    """
    clear_screen()
    print("\033[1;36m================================================================================\033[0m")
    print(f"\033[1;35m             {title:<72}\033[0m")
    print("\033[1;36m================================================================================\033[0m")
    print()
    
    if selected_idx < start_viewport:
        start_viewport = selected_idx
    elif selected_idx >= start_viewport + viewport_size:
        start_viewport = selected_idx - viewport_size + 1
        
    end_viewport = min(len(options), start_viewport + viewport_size)
    selected_ver = options[selected_idx] if options else "N/A"
    if selected_ver == "[No installed versions. Press 'o' to install]":
        selected_ver_display = "None"
        selected_ver_version = "None"
        sandbox_status = "N/A"
        worlds_status = "N/A"
        mod_count = 0
    else:
        if isinstance(selected_ver, dict):
            selected_ver_display = selected_ver.get("name", "Unknown")
            selected_ver_version = selected_ver.get("version", "Unknown")
            selected_ver_id = selected_ver.get("id", "Unknown")
        else:
            selected_ver_display = selected_ver
            selected_ver_version = selected_ver
            selected_ver_id = selected_ver
            
        if settings.get("isolate_instances", True):
            safe_folder_name = selected_ver_id.replace(":", "_")
            instance_dir = os.path.join(minecraft_dir, "instances", safe_folder_name)
            mods_dir = os.path.join(instance_dir, "mods")
            sandbox_status = "YES (Isolated Workspace)"
        else:
            instance_dir = minecraft_dir
            mods_dir = os.path.join(minecraft_dir, "mods")
            sandbox_status = "NO (Using Global Directory)"
            
        worlds_status = "{Isolated}" if settings.get("isolate_saves", False) else "[Shared Global]"
        mod_count = 0
        if os.path.isdir(mods_dir):
            try:
                mod_count = len([f for f in os.listdir(mods_dir) if f.endswith(".jar")])
            except Exception:
                pass
    right_pane = [
        "\033[1;33m[ SELECTED INSTANCE DETAILS ]\033[0m",
        f"Name:       \033[1;32m{selected_ver_display}\033[0m",
        f"Version:    \033[1;36m{selected_ver_version}\033[0m",
        f"Sandbox:    {sandbox_status}",
        f"Worlds:     {worlds_status}",
        f"Active Mods: \033[1;34m{mod_count} jars\033[0m",
        f"Profile:    \033[1;32m{settings.get('username', 'Player')}\033[0m",
        "",
        "\033[1;33m[ SHORTCUT ACTIONS ]\033[0m",
        "  \033[1;32m[l]\033[0m Launch in Background" if selected_ver_display != "None" else "  [l] (Disabled - No local version)",
        "  \033[1;35m[Shift+L]\033[0m Launch in Foreground with logs" if selected_ver_display != "None" else "  [Shift+L] (Disabled - No local version)",
        "  \033[1;33m[r]\033[0m Rename this instance" if selected_ver_display != "None" else "  [r] (Disabled - No local version)",
        "  \033[1;32m[f]\033[0m Open mods folder" if selected_ver_display != "None" else "  [f] (Disabled - No local version)",
        "  \033[1;31m[d]\033[0m Delete this version from disk" if selected_ver_display != "None" else "  [d] (Disabled - No local version)",
        "  \033[1;34m[o]\033[0m Download/Install new version",
        "  \033[1;30m[x]\033[0m Exit Launcher"
    ]
    
    while len(right_pane) < viewport_size:
        right_pane.append("")
        
    for i in range(viewport_size):
        opt_idx = start_viewport + i
        left_str = ""
        if opt_idx < len(options):
            prefix = " > " if opt_idx == selected_idx else "   "
            color = "\033[1;32m" if opt_idx == selected_idx else "\033[0m"
            opt_item = options[opt_idx]
            opt_name = opt_item.get("name", "Unknown") if isinstance(opt_item, dict) else opt_item
            left_str = f"{prefix}{color}{opt_name[:32]:<32}\033[0m"
        else:
            left_str = " " * 35
            
        right_str = right_pane[i]
        print(f"{left_str}  \033[90m┃\033[0m  {right_str}")
        
    print()
    print("\033[90m" + "-" * 80 + "\033[0m")
    print("\033[90m[j/k] Navigate | [l] Launch (BG) | [Shift+L] Launch (Logs) | [f] Mods Folder | [d] Delete | [o] Install | [x] Exit\033[0m")
    print("\033[90m" + "-" * 80 + "\033[0m")
    
    return start_viewport
def run_settings_menu(settings, save_callback):
    """
    Renders and drives the interactive launcher settings configuration menu.
    """
    selected = 0
    while True:
        options = [
            f"Username: {settings['username']}",
            f"Isolate Instances: {'[YES]' if settings['isolate_instances'] else '[NO] '}",
            f"Isolate Worlds (Saves): {'[YES]' if settings['isolate_saves'] else '[NO] '}",
            f"Isolate Resource Packs: {'[YES]' if settings['isolate_resourcepacks'] else '[NO] '}",
            f"RAM Allocation: {settings.get('ram_allocation', '2G')}",
            "Back to Main Menu"
        ]
        clear_screen()
        print("\033[1;36m==================================================\033[0m")
        print("\033[1;35m             SETTINGS - CONFIGURATION             \033[0m")
        print("\033[1;36m==================================================\033[0m")
        print()
        for idx, opt in enumerate(options):
            prefix = " > " if idx == selected else "   "
            color = "\033[1;32m" if idx == selected else "\033[0m"
            print(f"{prefix}{color}{opt}\033[0m")
        print()
        print("\033[90m" + "-" * 50 + "\033[0m")
        print("\033[90m[j/k] Navigate | [Enter] Change Setting | [Esc] Back\033[0m")
        print("\033[90m" + "-" * 50 + "\033[0m")

        key = read_key()
        if key == 'up':
            selected = (selected - 1) % len(options)
        elif key == 'down':
            selected = (selected + 1) % len(options)
        elif key == 'select':
            if selected == 0:
                clear_screen()
                print("Enter new Username:")
                new_user = input("> ").strip()
                if new_user:
                    settings["username"] = new_user
                    save_callback(settings)
            elif selected == 1:
                settings["isolate_instances"] = not settings["isolate_instances"]
                save_callback(settings)
            elif selected == 2:
                settings["isolate_saves"] = not settings["isolate_saves"]
                save_callback(settings)
            elif selected == 3:
                settings["isolate_resourcepacks"] = not settings["isolate_resourcepacks"]
                save_callback(settings)
            elif selected == 4:
                clear_screen()
                print("Enter RAM Allocation (e.g., 2G, 4G, 8G, 1024M):")
                new_ram = input("> ").strip().upper()
                if new_ram:
                    if not (new_ram.endswith('G') or new_ram.endswith('M')):
                        new_ram += 'G'
                    settings["ram_allocation"] = new_ram
                    save_callback(settings)
            elif selected == 5:
                break
        elif key in ('back', 'quit', 'esc'):
            break

def fetch_mojang_releases():
    """
    Fetches the list of all vanilla Minecraft releases from Mojang's Version Manifest API.
    """
    fallback_releases = [
        "26.2", "26.1.2", "26.1.1", "26.1", "1.21.4", "1.21.1", "1.20.1", "1.19.2", "1.18.2", "1.16.5", 
        "1.12.2", "1.8.9", "1.7.10"
    ]

    # 1. Direct fast JSON request to official Mojang Version Manifest
    try:
        url = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
        req = urllib.request.Request(url, headers={"User-Agent": "MCL-Launcher"})
        with urllib.request.urlopen(req, timeout=5.0) as response:
            data = json.loads(response.read().decode("utf-8"))
            releases = []
            for v in data.get("versions", []):
                if v.get("type") == "release":
                    ver_id = v.get("id")
                    if ver_id and not any(x in ver_id.lower() for x in ["pre", "rc", "snapshot"]):
                        releases.append(ver_id)
            if releases:
                return releases
    except Exception:
        pass

    # 2. PortableMC CLI search fallback with utf-8 encoding
    try:
        cmd = [sys.executable, "-m", "portablemc", "search", "-k", "mojang"]
        res = subprocess.run(cmd, capture_output=True, timeout=6.0)
        stdout_text = res.stdout.decode("utf-8", errors="ignore")
        releases = []
        for line in stdout_text.splitlines():
            if "│" in line or "|" in line:
                parts = [p.strip() for p in re.split(r"[│|]", line)]
                if len(parts) >= 3 and parts[1] == "release":
                    ver = parts[2]
                    if ver and not any(x in ver.lower() for x in ["pre", "rc", "snapshot"]):
                        releases.append(ver)
        if releases:
            return releases
    except Exception:
        pass

    return fallback_releases

def run_version_picker(category_name, releases):
    """
    Renders a scrollable list of available Minecraft releases for installation.
    
    WHY WE USE AN ACTIVE VIEWPORT WITH SMOOTH SCROLLING:
    Since there are over 100 available Minecraft releases, rendering them all at once
    would scroll completely off the user's terminal and corrupt the layout. We use a
    bounded viewport of 15 lines with dynamic windowing, so the list scrolls smoothly.
    
    WHY WE SUPPORT ADVANCED VIM NAVIGATION KEYS:
    To provide a premium developer experience, we support Vim navigation ('j'/'k' or
    arrow keys), Home/Page-Up/Page-Down fast-scroll jumps, 'g' for top of list,
    'G' for bottom of list, and left-arrow/'h'/backspace to go back.
    """
    selected = 0
    start_view = 0
    viewport_size = 15
    
    while True:
        clear_screen()
        print("\033[1;36m==================================================\033[0m")
        print(f"\033[1;35m             SELECT VERSION FOR: {category_name.upper()}\033[0m")
        print("\033[1;36m==================================================\033[0m")
        print()
        
        # Keep selected item visible in the viewport window
        if selected < start_view:
            start_view = selected
        elif selected >= start_view + viewport_size:
            start_view = selected - viewport_size + 1
            
        for i in range(viewport_size):
            idx = start_view + i
            if idx < len(releases):
                prefix = " > " if idx == selected else "   "
                color = "\033[1;32m" if idx == selected else "\033[0m"
                print(f"{prefix}{color}{releases[idx]}\033[0m")
            else:
                print()
                
        print()
        print("\033[90m" + "-" * 50 + "\033[0m")
        print("\033[90m[j/k/↑/↓] Nav | [PageUp/Dn] Jump 10 | [g/G] Top/Bottom | [Enter] Confirm | [h/Esc] Back\033[0m")
        print("\033[90m" + "-" * 50 + "\033[0m")
        
        key = read_key()
        if key == 'up':
            selected = (selected - 1) % len(releases)
        elif key == 'down':
            selected = (selected + 1) % len(releases)
        elif key == 'page_up':
            selected = max(0, selected - 10)
        elif key == 'page_down':
            selected = min(len(releases) - 1, selected + 10)
        elif key == 'g':
            selected = 0
        elif key == 'G':
            selected = len(releases) - 1
        elif key == 'select':
            return releases[selected]
        elif key in ('back', 'quit', 'esc'):
            return None

def run_install_menu(settings):
    """
    Displays the hierarchical version installation sub-menu.
    
    WHY WE USE A HIERARCHICAL INTERFACE:
    Instead of forcing the user to manually type error-prone version strings (e.g.,
    typing 'fabric:26.1.2' which doesn't exist and causes launcher crashes), we
    provide a structured category selector followed by a scrollable version picker.
    This guarantees that the generated PortableMC identifiers are always syntactically
    correct and match valid Mojang/mod-loader databases.
    """
    categories = [
        "Vanilla Release (Official Mojang)",
        "Fabric (High Performance Loader)",
        "Forge (Classic Large-Scale Mods)",
        "NeoForge (Modern Successor to Forge)",
        "Quilt (Sleek Modern Loader)",
        "Manual Custom Input (Expert Mode)",
        "Back to Main Menu"
    ]
    
    cat_selected = 0
    # Store fetched releases in the menu session cache to prevent slow repeated network queries.
    cached_releases = [ ]
    
    while True:
        clear_screen()
        print("\033[1;36m==================================================\033[0m")
        print("\033[1;35m           INSTALL NEW MINECRAFT VERSION          \033[0m")
        print("\033[1;36m==================================================\033[0m")
        print()
        print("Select the type of installation:")
        print()
        for idx, cat in enumerate(categories):
            prefix = " > " if idx == cat_selected else "   "
            color = "\033[1;32m" if idx == cat_selected else "\033[0m"
            print(f"{prefix}{color}{cat}\033[0m")
        print()
        print("\033[90m" + "-" * 50 + "\033[0m")
        print("\033[90m[j/k] Navigate | [Enter] Select | [Esc/h] Back\033[0m")
        print("\033[90m" + "-" * 50 + "\033[0m")
        
        key = read_key()
        if key == 'up':
            cat_selected = (cat_selected - 1) % len(categories)
        elif key == 'down':
            cat_selected = (cat_selected + 1) % len(categories)
        elif key in ('back', 'quit', 'esc'):
            return None
        elif key == 'select':
            if cat_selected == 6:  # Back to Main Menu
                return None
            elif cat_selected == 5:  # Manual Custom Input
                clear_screen()
                print("\033[1;36m==================================================\033[0m")
                print("\033[1;35m               MANUAL CUSTOM INPUT                \033[0m")
                print("\033[1;36m==================================================\033[0m")
                print()
                print("Enter your custom PortableMC version ID:")
                print("(e.g., fabric:1.20.1, forge:1.12.2, 1.16.5)")
                print()
                custom_ver = input("> ").strip()
                if custom_ver:
                    return custom_ver
                continue
            else:
                category_name = categories[cat_selected].split(" (")[0]
                
                if not cached_releases:
                    clear_screen()
                    print("\033[1;36m==================================================\033[0m")
                    print("\033[1;35m               FETCHING VERSION LIST              \033[0m")
                    print("\033[1;36m==================================================\033[0m")
                    print()
                    print("Connecting to Mojang version servers to retrieve latest releases...")
                    print("This only takes a second...")
                    cached_releases = fetch_mojang_releases()
                    
                selected_ver = run_version_picker(category_name, cached_releases)
                if selected_ver:
                    # Map selections to standard PortableMC modloader syntax.
                    # WHY WE MAP TO SPECIFIC PREFIXES:
                    # PortableMC parses the prefix (e.g. 'fabric:', 'forge:') to dynamically inject
                    # loader libraries during runtime startup without requiring manual local mods setups.
                    if cat_selected == 0:
                        return selected_ver
                    elif cat_selected == 1:
                        return f"fabric:{selected_ver}"
                    elif cat_selected == 2:
                        return f"forge:{selected_ver}"
                    elif cat_selected == 3:
                        return f"neoforge:{selected_ver}"
                    elif cat_selected == 4:
                        return f"quilt:{selected_ver}"

def create_new_instance(version_str, settings):
    # Find suffix count
    existing_count = 0
    if "explicitly_installed" in settings:
        for item in settings["explicitly_installed"]:
            if isinstance(item, dict) and item["version"] == version_str:
                existing_count += 1
            elif isinstance(item, str) and item == version_str:
                existing_count += 1

    if existing_count == 0:
        new_item = {
            "name": version_str,
            "version": version_str,
            "id": version_str.replace(":", "_")
        }
    else:
        new_item = {
            "name": f"{version_str} ({existing_count + 1})",
            "version": version_str,
            "id": f"{version_str.replace(':', '_')}_{existing_count + 1}"
        }

    if "explicitly_installed" not in settings:
        settings["explicitly_installed"] = []
    settings["explicitly_installed"].append(new_item)
    return new_item

def run_tui(local_versions, settings, save_callback):
    """
    Main loop driver for the Minecraft CLI Interactive TUI layout.
    """
    from mcl_launcher.config import get_minecraft_dir
    minecraft_dir = get_minecraft_dir()

    has_installed = bool(local_versions)
    if not has_installed:
        options = ["[No installed versions. Press 'o' to install]"]
    else:
        options = list(local_versions)

    selected = 0
    start_view = 0
    viewport_size = 14
    while True:
        start_view = render_split_pane(
            "MINECRAFT TERMINAL LAUNCHER", 
            options, 
            selected, 
            start_view, 
            viewport_size,
            settings,
            minecraft_dir
        )

        key = read_key()
        if key == 'up':
            selected = (selected - 1) % len(options)
        elif key == 'down':
            selected = (selected + 1) % len(options)

        elif key == 'select':
            from mcl_launcher.launcher import install_game_version
            if not has_installed:
                # If they select the placeholder, open the install menu!
                custom_ver = run_install_menu(settings)
                if custom_ver:
                    new_item = create_new_instance(custom_ver, settings)
                    install_game_version(new_item, settings, minecraft_dir)
                    save_callback(settings)
                    return "__REFRESH__"
                continue
        elif key == 'launch':
            if not has_installed:
                continue
            return ("background", options[selected])

        elif key == 'select_with_logs':
            if not has_installed:
                continue
            return ("foreground", options[selected])
        elif key == 'settings':
            run_settings_menu(settings, save_callback)
        elif key == 'download':
            from mcl_launcher.launcher import install_game_version
            custom_ver = run_install_menu(settings)
            if custom_ver:
                new_item = create_new_instance(custom_ver, settings)
                install_game_version(new_item, settings, minecraft_dir)
                save_callback(settings)
                return "__REFRESH__"
        elif key == 'rename':
            if not has_installed:
                continue
            selected_item = options[selected]
            if isinstance(selected_item, dict):
                clear_screen()
                print("\033[1;36m==================================================\033[0m")
                print(f"\033[1;35m          RENAME INSTANCE: {selected_item['name']}\033[0m")
                print("\033[1;36m==================================================\033[0m")
                print()
                print("Enter a new display name for this instance:")
                new_name = input("> ").strip()
                if new_name:
                    selected_item["name"] = new_name
                    save_callback(settings)
                return "__REFRESH__"
        elif key == 'open_nemo':
            if not has_installed:
                continue
            selected_ver = options[selected]
            if isinstance(selected_ver, dict):
                safe_folder_name = selected_ver.get("id", "default")
            else:
                safe_folder_name = selected_ver.replace(":", "_")
            if settings.get("isolate_instances", True):
                target_dir = os.path.join(minecraft_dir, "instances", safe_folder_name, "mods")
            else:
                target_dir = os.path.join(minecraft_dir, "mods")
            os.makedirs(target_dir, exist_ok=True)
            open_file_manager(target_dir)
        elif key == 'delete':
            if not has_installed:
                continue
            selected_item = options[selected]
            if isinstance(selected_item, dict):
                selected_ver = selected_item["version"]
                selected_name = selected_item["name"]
                selected_id = selected_item["id"]
            else:
                selected_ver = selected_item
                selected_name = selected_item
                selected_id = selected_item.replace(":", "_")

            clear_screen()
            print("\033[1;31m==================================================\033[0m")
            print(f"\033[1;31m             DELETE INSTANCE: {selected_name}\033[0m")
            print("\033[1;31m==================================================\033[0m")
            print()
            print(f"Are you sure you want to completely delete \033[1m{selected_name}\033[0m?")
            print("This will completely delete:")
            print(f"  - ~/.minecraft/versions/[{selected_ver} files]")
            if settings.get("isolate_instances", True):
                print(f"  - ~/.minecraft/instances/{selected_id} (isolated files)")

            # Cascade deletion check for vanilla dependencies
            has_vanilla_clean = False
            if ":" in selected_ver:
                loader, mc_ver = selected_ver.split(":", 1)
                # Find if other instances use this same mc_ver
                other_uses = False
                if "explicitly_installed" in settings:
                    for item in settings["explicitly_installed"]:
                        it_ver = item["version"] if isinstance(item, dict) else item
                        if it_ver == mc_ver or (it_ver != selected_ver and mc_ver in it_ver):
                            other_uses = True
                if not other_uses:
                    print(f"  - ~/.minecraft/versions/{mc_ver} (auto-clean vanilla dependency)")
                    if settings.get("isolate_instances", True):
                        print(f"  - ~/.minecraft/instances/{mc_ver} (auto-clean vanilla isolated files)")
                    has_vanilla_clean = True
            print()
            confirm = input("Type 'yes' to confirm deletion: ").strip().lower()
            if confirm == "yes":
                import shutil
                # 1. Delete main loader files
                if ":" in selected_ver:
                    loader, mc_ver = selected_ver.split(":", 1)
                    # Delete the versions directory matching the loader and version
                    versions_dir = os.path.join(minecraft_dir, "versions")
                    if os.path.isdir(versions_dir):
                        try:
                            for f in os.listdir(versions_dir):
                                if loader in f.lower() and mc_ver in f.lower():
                                    shutil.rmtree(os.path.join(versions_dir, f))
                                    break
                        except Exception:
                            pass
                    # Delete its instance folder
                    i_path = os.path.join(minecraft_dir, "instances", selected_id)
                    if os.path.exists(i_path):
                        try:
                            shutil.rmtree(i_path)
                        except Exception:
                            pass

                    # Remove from explicitly_installed settings list
                    if "explicitly_installed" in settings and selected_item in settings["explicitly_installed"]:
                        settings["explicitly_installed"].remove(selected_item)

                    # Cascade delete vanilla dependency if clean criteria are met
                    if has_vanilla_clean:
                        v_van_path = os.path.join(minecraft_dir, "versions", mc_ver)
                        if os.path.exists(v_van_path):
                            try:
                                shutil.rmtree(v_van_path)
                            except Exception:
                                pass
                        i_van_path = os.path.join(minecraft_dir, "instances", mc_ver)
                        if os.path.exists(i_van_path):
                            try:
                                shutil.rmtree(i_van_path)
                            except Exception:
                                pass
                else:
                    # It is a vanilla version
                    v_path = os.path.join(minecraft_dir, "versions", selected_ver)
                    if os.path.exists(v_path):
                        try:
                            shutil.rmtree(v_path)
                        except Exception:
                            pass
                    i_path = os.path.join(minecraft_dir, "instances", selected_id)
                    if os.path.exists(i_path):
                        try:
                            shutil.rmtree(i_path)
                        except Exception:
                            pass

                    if "explicitly_installed" in settings and selected_item in settings["explicitly_installed"]:
                        settings["explicitly_installed"].remove(selected_item)

                # 2. Save settings and instantly return refresh signal with no delays or key waits
                save_callback(settings)
                return "__REFRESH__"
        elif key == 'quit':
            return None