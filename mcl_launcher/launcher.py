import os
import sys
import re
import subprocess
from mcl_launcher.config import get_minecraft_dir
from mcl_launcher.instance_manager import prepare_instance
from mcl_launcher.metadata_repair import repair_version_metadata

def resolve_local_version_id(ver_id, minecraft_dir):
    """
    If ver_id is a generic modloader string like 'fabric:26.1.2', check versions dir
    for installed versions like 'fabric-26.1.2-0.19.4' and return the full exact specifier
    'fabric:26.1.2:0.19.4' so that PortableMC can start completely offline without internet.
    """
    if not isinstance(ver_id, str):
        return ver_id
        
    versions_dir = os.path.join(minecraft_dir, "versions")
    if not os.path.isdir(versions_dir):
        return ver_id
        
    try:
        folders = os.listdir(versions_dir)
    except Exception:
        return ver_id
        
    ver_lower = ver_id.lower()
    if ":" in ver_lower:
        parts = ver_lower.split(":")
        loader = parts[0]
        mc_ver = parts[1]
        
        # If loader version is already specified, e.g. fabric:1.20.1:0.15.0, return as is
        if len(parts) >= 3:
            return ver_id
            
        candidates = []
        for f in folders:
            f_lower = f.lower()
            if loader in f_lower and mc_ver in f_lower:
                candidates.append(f)
                
        if candidates:
            candidates.sort(reverse=True)
            best_folder = candidates[0]
            
            # Match formats like 'fabric-26.1.2-0.19.4'
            match = re.search(rf"{loader}[-_]{mc_ver}[-_]([\w\.\-]+)", best_folder, re.IGNORECASE)
            if match:
                loader_ver = match.group(1)
                return f"{loader}:{mc_ver}:{loader_ver}"
                
            # Match formats like 'fabric-loader-0.19.4-26.1.2'
            match_rev = re.search(rf"{loader}[-_]loader[-_]([\w\.\-]+)[-_]{mc_ver}", best_folder, re.IGNORECASE)
            if match_rev:
                loader_ver = match_rev.group(1)
                return f"{loader}:{mc_ver}:{loader_ver}"
                
            return best_folder
    return ver_id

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
        
    # 1. Automatically heal any metadata issues (like the javaVersion/majorVersion bug)
    repaired = repair_version_metadata(ver_id, minecraft_dir)
    if repaired:
        print(f"\033[1;33m[REPAIR] Fixed corrupted majorVersion metadata for {display_name} in-place.\033[0m")
        
    # 2. Resolve exact installed on-disk version identifier for 100% offline startup
    launch_ver = resolve_local_version_id(ver_id, minecraft_dir)
    
    # 3. Assemble PortableMC execution command with correct argument positioning
    cmd = [sys.executable, "-m", "portablemc", "--main-dir", minecraft_dir]
    
    # Global option '--work-dir' MUST come before 'start'
    if settings.get("isolate_instances", True):
        instance_dir = prepare_instance(inst_id, settings, minecraft_dir)
        cmd += ["--work-dir", instance_dir]
        print(f"\033[90m[SANDBOX] Game workspace isolated to: {instance_dir}\033[0m")
    else:
        cmd += ["--work-dir", minecraft_dir]
        print(f"\033[90m[GLOBAL] Game workspace running globally at: {minecraft_dir}\033[0m")
        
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
    
    if mode == "background":
        print(f"\033[1;32mLaunching {display_name} in background... Closing terminal tab.\033[0m")
        subprocess.Popen(cmd, env=launch_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
        sys.exit(0)
    else:
        print(f"\033[1;32mLaunching {display_name} in foreground with real-time logs...\033[0m")
        print()
        try:
            subprocess.run(cmd, env=launch_env)
        except KeyboardInterrupt:
            print("\n\033[1;31mGame launch interrupted by user.\033[0m")
        except Exception as e:
            print(f"\n\033[1;31mError running PortableMC process: {e}\033[0m")
