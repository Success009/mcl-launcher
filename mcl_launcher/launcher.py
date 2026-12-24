import os
import sys
import re
import subprocess
from mcl_launcher.config import get_minecraft_dir
from mcl_launcher.instance_manager import prepare_instance
from mcl_launcher.metadata_repair import repair_version_metadata

from mcl_launcher.versions import resolve_local_version_id
from mcl_launcher import rust

def install_rust_version(item, settings, minecraft_dir):
    """Installs a Rust edition. A failed or cancelled install leaves no entry behind."""
    installed = settings.setdefault("explicitly_installed", [])
    print(f"\n\033[1;35mINSTALLING RUST EDITION: {rust.tag_of(item['version'])}\033[0m\n")
    done = False
    try:
        rust.install(item, settings, minecraft_dir)
        done = True
    except (rust.RustError, OSError, subprocess.SubprocessError) as e:
        print(f"\n\033[1;31mError during installation: {e}\033[0m")
        input("Press Enter to return...")
    finally:
        if not done and item in installed:
            installed.remove(item)

def install_game_version(version_name, settings, minecraft_dir=None):
    """
    Downloads and installs a Minecraft version and its dependencies via PortableMC dry-run.
    """
    if minecraft_dir is None:
        minecraft_dir = get_minecraft_dir()
        
    if isinstance(version_name, dict):
        ver_id = version_name["version"]
        inst_id = version_name["id"]
        display_name = version_name["name"]
    else:
        ver_id = version_name
        inst_id = version_name
        display_name = version_name
        
    if rust.is_rust(ver_id):
        install_rust_version(version_name, settings, minecraft_dir)
        return

    cmd = [sys.executable, "-m", "portablemc", "--main-dir", minecraft_dir]
    
    if settings.get("isolate_instances", True):
        instance_dir = prepare_instance(inst_id, settings, minecraft_dir)
        cmd += ["--work-dir", instance_dir]
    else:
        cmd += ["--work-dir", minecraft_dir]
        
    cmd += ["start", ver_id, "--dry"]
    
    # Purge standard input variables to avoid system freezes during subprocess run
    launch_env = os.environ.copy()
    launch_env.pop("XMODIFIERS", None)
    launch_env.pop("GTK_IM_MODULE", None)
    launch_env.pop("QT_IM_MODULE", None)
    
    print(f"\n\033[1;36m==================================================\033[0m")
    print(f"\033[1;35m        DOWNLOADING & INSTALLING: {display_name}\033[0m")
    print("\033[1;36m==================================================\033[0m\n")
    print("Downloading all required assets, libraries, and loaders...")
    
    try:
        subprocess.run(cmd, env=launch_env)
        # Add to explicitly installed versions list
        if "explicitly_installed" not in settings:
            settings["explicitly_installed"] = [ ]
            
        exists = False
        for item in settings["explicitly_installed"]:
            item_ver = item["version"] if isinstance(item, dict) else item
            if item_ver == ver_id:
                exists = True
                break
        if not exists:
            if isinstance(version_name, dict):
                settings["explicitly_installed"].append(version_name)
            else:
                settings["explicitly_installed"].append({
                    "name": ver_id,
                    "version": ver_id,
                    "id": inst_id.replace(":", "_")
                })
    except Exception as e:
        print(f"\n\033[1;31mError during installation: {e}\033[0m")
        print("Press any key to return...")
        if sys.platform.startswith("win"):
            import msvcrt
            msvcrt.getch()
        else:
            import tty, termios
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                sys.stdin.read(1)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

def launch_game(version_name, settings, minecraft_dir=None, mode="background"):
    """
    Launches the Minecraft game process via PortableMC.
    """
    if minecraft_dir is None:
        minecraft_dir = get_minecraft_dir()
        
    if isinstance(version_name, dict):
        ver_id = version_name["version"]
        inst_id = version_name["id"]
        display_name = version_name["name"]
    else:
        ver_id = version_name
        inst_id = version_name
        display_name = version_name
        
    if rust.is_rust(ver_id):
        item = version_name if isinstance(version_name, dict) else {
            "name": ver_id, "version": ver_id, "id": ver_id.replace(":", "_")}
        rust.launch(item, settings, mode)
        return

    # 1. Automatically heal any metadata issues (like the javaVersion/majorVersion bug)
    repaired = repair_version_metadata(ver_id, minecraft_dir)
    if repaired:
        print(f"\033[1;33m[REPAIR] Fixed corrupted majorVersion metadata for {display_name} in-place.\033[0m")
        
    # 2. Resolve exact installed on-disk version identifier for 100% offline startup
    launch_ver = resolve_local_version_id(ver_id, minecraft_dir)
    if launch_ver.startswith("forge:"):
        launch_ver = "forge:" + launch_ver[6:].replace(":", "-")
    
    # 3. Assemble PortableMC execution command with correct argument positioning
    # mc_runner passes the game's exit code through, which plain PortableMC does not.
    runner_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mc_runner.py")
    cmd = [sys.executable, runner_script, "--main-dir", minecraft_dir]
    
    # Global option '--work-dir' MUST come before 'start'
    if settings.get("isolate_instances", True):
        instance_dir = prepare_instance(inst_id, settings, minecraft_dir)
        cmd += ["--work-dir", instance_dir]
        print(f"\033[90m[SANDBOX] Game workspace isolated to: {instance_dir}\033[0m")
    else:
        cmd += ["--work-dir", minecraft_dir]
        print(f"\033[90m[GLOBAL] Game workspace running globally at: {minecraft_dir}\033[0m")
        
    # Update the author's mods (MCR, Play Together, Century) that are in this instance, before starting.
    from mcl_launcher.mod_updater import update_mods
    update_mods(cmd[cmd.index("--work-dir") + 1], settings)

    # Forge's early loading window crashes on some AMD drivers, so it is switched off unless asked for.
    if launch_ver.startswith(("forge:", "neoforge:")) and not settings.get("forge_early_window", False):
        from mcl_launcher.instance_manager import disable_forge_early_window
        disable_forge_early_window(cmd[cmd.index("--work-dir") + 1])

    # Now append 'start' subcommand with the exact offline version specifier
    cmd += ["start", launch_ver]
    
    # Subcommand options MUST come after 'start'
    username = settings.get("username", "Player")
    cmd += ["-u", username]
    
    # Standard Offline UUID generation (Java equivalence)
    import hashlib
    import uuid
    data = f"OfflinePlayer:{username}".encode("utf-8")
    md5_bytes = bytearray(hashlib.md5(data).digest())
    md5_bytes[6] = (md5_bytes[6] & 0x0f) | 0x30
    md5_bytes[8] = (md5_bytes[8] & 0x3f) | 0x80
    offline_uuid = str(uuid.UUID(bytes=bytes(md5_bytes)))
    cmd += ["-i", offline_uuid]
    
    # JVM optimization and RAM allocation arguments
    jvm_args = settings.get("jvm_args", "")
    ram = settings.get("ram_allocation", "2G")
    if ram:
        ram_arg = f"-Xmx{ram}"
        if jvm_args:
            jvm_args = f"{ram_arg} {jvm_args}"
        else:
            jvm_args = ram_arg
            
    if jvm_args:
        cmd += ["--jvm-args", jvm_args]
        
    # 4. Purge standard input method variables to completely bypass the Linux/Cinnamon keyboard lock bug
    launch_env = os.environ.copy()
    launch_env.pop("XMODIFIERS", None)
    launch_env.pop("GTK_IM_MODULE", None)
    launch_env.pop("QT_IM_MODULE", None)
    
    from mcl_launcher.restart_watch import run_with_restart, watcher_command, new_restart_file, detach_kwargs, crash_in_foreground
    restart_file = new_restart_file()
    launch_env["PT_RESTART_FILE"] = restart_file
    from mcl_launcher.config import get_config_dir
    os.makedirs(get_config_dir(), exist_ok=True)
    launch_env["MCL_GAME_OUTPUT"] = os.path.join(get_config_dir(), "last-game-output.log")

    # Ask about crash reports now: a background launch has no terminal to ask in later.
    if settings.get("report_consent") is None and not os.environ.get("MCL_NO_REPORT"):
        from mcl_launcher.reporter import ask_consent
        ask_consent(settings)

    if mode == "background":
        print(f"\033[1;32mLaunching {display_name} in background... Closing terminal tab.\033[0m")
        launch_log = open(os.path.join(get_config_dir(), "last-launch.log"), "w", encoding="utf-8", errors="replace")
        subprocess.Popen(watcher_command(cmd, restart_file), env=launch_env, stdout=launch_log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **detach_kwargs())
        sys.exit(0)
    else:
        print(f"\033[1;32mLaunching {display_name} in foreground with real-time logs...\033[0m")
        print()
        try:
            run_with_restart(cmd, launch_env, restart_file, on_exit=crash_in_foreground)
        except KeyboardInterrupt:
            print("\n\033[1;31mGame launch interrupted by user.\033[0m")
        except Exception as e:
            print(f"\n\033[1;31mError running PortableMC process: {e}\033[0m")
