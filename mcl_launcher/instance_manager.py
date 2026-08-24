import os

def prepare_instance(version_name, settings, minecraft_dir=None):
    if minecraft_dir is None:
        minecraft_dir = os.path.expanduser("~/.minecraft")
        
        # WHY WE REPLACE COLONS WITH UNDERSCORES IN THE INSTANCE DIRECTORY PATH:
    # On Unix-like operating systems (Linux, macOS), the system path separator is ':' (colon).
    # If the workspace path contains a colon (such as 'fabric:1.20.1' or 'fabric:26.1.2'), 
    # Java splits the `-Djava.library.path` property on the colon character. This causes JVM
    # native libraries resolution (e.g. loading native liblwjgl.so for LWJGL) to fail, leading
    # to NoClassDefFoundError and UnsatisfiedLinkError crashes. Sanitizing the folder name to
    # use underscores instead of colons completely avoids this deep JVM-level platform bug.
    safe_folder_name = version_name.replace(":", "_")
    instance_dir = os.path.join(minecraft_dir, "instances", safe_folder_name)
    os.makedirs(instance_dir, exist_ok=True)
    
    # Always create local mods and config folders
    os.makedirs(os.path.join(instance_dir, "mods"), exist_ok=True)
    os.makedirs(os.path.join(instance_dir, "config"), exist_ok=True)
    
    # Optional shared symlinks: saves, resourcepacks, and servers.dat
    to_link = [ ]
    if not settings.get("isolate_saves", False):
        to_link.append("saves")
    if not settings.get("isolate_resourcepacks", False):
        to_link.append("resourcepacks")
        
    for item in to_link:
        global_path = os.path.join(minecraft_dir, item)
        instance_path = os.path.join(instance_dir, item)
        
        # Ensure global folder exists
        os.makedirs(global_path, exist_ok=True)
        
        # Create symlink if it doesn't exist
        if not os.path.exists(instance_path) and not os.path.islink(instance_path):
            try:
                os.symlink(global_path, instance_path)
            except Exception:
                pass
                
    
    # Always link servers.dat for multiplayer sharing
    global_servers = os.path.join(minecraft_dir, "servers.dat")
    instance_servers = os.path.join(instance_dir, "servers.dat")
    if os.path.exists(global_servers) and not os.path.exists(instance_servers) and not os.path.islink(instance_servers):
        try:
            os.symlink(global_servers, instance_servers)
        except Exception:
            pass
            
    return instance_dir

