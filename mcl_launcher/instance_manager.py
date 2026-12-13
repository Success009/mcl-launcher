import os
from mcl_launcher.config import get_minecraft_dir
from mcl_launcher.osutil import is_link, link_dir, link_file


def prepare_instance(version_name, settings, minecraft_dir=None):
    if minecraft_dir is None:
        minecraft_dir = get_minecraft_dir()

    safe_folder_name = version_name.replace(":", "_")
    instance_dir = os.path.join(minecraft_dir, "instances", safe_folder_name)
    os.makedirs(instance_dir, exist_ok=True)

    # Always create local mods and config folders
    os.makedirs(os.path.join(instance_dir, "mods"), exist_ok=True)
    os.makedirs(os.path.join(instance_dir, "config"), exist_ok=True)

    # Optional shared folders: saves and resourcepacks
    to_link = []
    if not settings.get("isolate_saves", False):
        to_link.append("saves")
    if not settings.get("isolate_resourcepacks", False):
        to_link.append("resourcepacks")

    for item in to_link:
        global_path = os.path.join(minecraft_dir, item)
        instance_path = os.path.join(instance_dir, item)
        os.makedirs(global_path, exist_ok=True)

        # An empty real folder is what a failed link attempt left behind (common on Windows). Replace it.
        if os.path.isdir(instance_path) and not is_link(instance_path):
            try:
                if not os.listdir(instance_path):
                    os.rmdir(instance_path)
            except OSError:
                pass

        if not os.path.exists(instance_path) and not is_link(instance_path):
            link_dir(global_path, instance_path)

    # Always link servers.dat for multiplayer sharing
    global_servers = os.path.join(minecraft_dir, "servers.dat")
    instance_servers = os.path.join(instance_dir, "servers.dat")
    if os.path.exists(global_servers) and not os.path.exists(instance_servers) and not is_link(instance_servers):
        link_file(global_servers, instance_servers)

    return instance_dir
