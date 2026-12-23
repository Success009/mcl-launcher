"""
Matching between launcher version IDs (forge:1.20.1) and folders in .minecraft/versions.
PortableMC formats: fabric:<mc>:<loader>, forge:<mc>-<forge>, neoforge:<neoforge version>.
"""
import os
import re
import shutil
from mcl_launcher.osutil import remove_tree

MC = r"(?:\d+\.\d+(?:\.\d+)?(?:-(?:pre|rc|snapshot)-?\d+)?|\d\dw\d\d[a-z])"
FORGE_LIKE = ("forge", "neoforge")


def parse_folder(name):
    """Returns (loader, minecraft_version, loader_version) for a modloader folder, else None."""
    n = name.lower()
    m = re.match(rf"^(fabric|quilt|legacyfabric|babric)-loader-(.+)-({MC})$", n)
    if m:
        return m.group(1), m.group(3), m.group(2)
    m = re.match(rf"^(fabric|quilt|legacyfabric|babric)-({MC})(?:-(.+))?$", n)
    if m:
        return m.group(1), m.group(2), m.group(3) or ""
    m = re.match(rf"^forge-({MC})(?:-(.+))?$", n) or re.match(rf"^({MC})-forge-?(.+)$", n)
    if m:
        return "forge", m.group(1), m.group(2) or ""
    m = re.match(r"^neoforge-1\.20\.1-(.+)$", n)
    if m:
        return "neoforge", "1.20.1", m.group(1)
    m = re.match(r"^neoforge-((\d\d)\.(\d+)\.(.+))$", n)
    if m:
        full, major, minor, rest = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        if major >= 25:
            patch = rest.split(".")[0] if "." in rest else "0"
            mc = f"{major}.{minor}" + ("" if patch == "0" else f".{patch}")
        else:
            mc = f"1.{major}" + ("" if minor == "0" else f".{minor}")
        return "neoforge", mc, full
    return None


def _full_spec(loader, mc, loader_ver):
    if loader == "neoforge" and mc != "1.20.1":
        return loader_ver
    return f"{mc}-{loader_ver}"


def matches(ver_id, folder):
    """True if the on-disk folder belongs to the launcher version ID."""
    v = ver_id.lower()
    if ":" not in v:
        return folder.lower() == v
    loader, rest = v.split(":", 1)
    parsed = parse_folder(folder)
    if not parsed or parsed[0] != loader:
        return False
    _, mc, loader_ver = parsed
    if loader in FORGE_LIKE:
        rest = rest.replace(":", "-")
        return rest == mc or rest == _full_spec(loader, mc, loader_ver)
    want_mc, _, want_loader = rest.partition(":")
    return mc == want_mc and (not want_loader or loader_ver == want_loader)


def folder_to_version_id(name):
    parsed = parse_folder(name)
    return f"{parsed[0]}:{parsed[1]}" if parsed else name


def mc_version_of(ver_id):
    if ":" not in ver_id:
        return ver_id
    loader, rest = ver_id.lower().split(":", 1)
    if loader == "neoforge" and not rest.startswith("1."):
        parsed = parse_folder("neoforge-" + rest)
        if parsed:
            return parsed[1]
    found = re.match(MC, rest)
    return found.group(0) if found else rest


def list_versions(minecraft_dir):
    try:
        return os.listdir(os.path.join(minecraft_dir, "versions"))
    except OSError:
        return []


def _order(loader_ver):
    return [int(x) for x in re.findall(r"\d+", loader_ver)], "beta" not in loader_ver


def resolve_local_version_id(ver_id, minecraft_dir):
    """Turns forge:1.20.1 into the exact installed build, so PortableMC can start offline."""
    if not isinstance(ver_id, str) or ":" not in ver_id:
        return ver_id
    loader, rest = ver_id.lower().split(":", 1)
    if loader in FORGE_LIKE:
        fallback = f"{loader}:{rest.replace(':', '-')}"
    elif ":" in rest:
        return ver_id
    else:
        fallback = ver_id
    found = [parse_folder(f) for f in list_versions(minecraft_dir) if matches(ver_id, f)]
    found = [p for p in found if p[2]]
    if not found:
        return fallback
    _, mc, loader_ver = max(found, key=lambda p: _order(p[2]))
    if loader in FORGE_LIKE:
        return f"{loader}:{_full_spec(loader, mc, loader_ver)}"
    return f"{loader}:{mc}:{loader_ver}"


def _others(settings, item):
    return [i for i in settings.get("explicitly_installed", []) if i is not item and i != item]


def vanilla_is_orphaned(settings, item):
    """True if deleting this modloader instance leaves its vanilla version unused."""
    if ":" not in item["version"]:
        return False
    mc = mc_version_of(item["version"])
    return not any(mc_version_of(o["version"]) == mc for o in _others(settings, item))


def delete_instance(minecraft_dir, settings, item):
    """Deletes one instance. Files that another instance still uses are kept."""
    from mcl_launcher import rust
    if rust.is_rust(item["version"]):
        return rust.delete(settings, item)
    others = _others(settings, item)
    versions_dir = os.path.join(minecraft_dir, "versions")
    instances_dir = os.path.join(minecraft_dir, "instances")
    version = item["version"]
    if ":" in version:
        shared = any(o["version"] == version for o in others)
    else:
        shared = any(mc_version_of(o["version"]) == version for o in others)
    targets = []
    if not shared:
        targets += [os.path.join(versions_dir, f) for f in list_versions(minecraft_dir) if matches(version, f)]
    if item["id"] and not any(o["id"] == item["id"] for o in others):
        targets.append(os.path.join(instances_dir, item["id"]))
    if vanilla_is_orphaned(settings, item):
        mc = mc_version_of(version)
        targets += [os.path.join(versions_dir, mc), os.path.join(instances_dir, mc)]
    failed = []
    for path in targets:
        if os.path.isdir(path) or os.path.islink(path):
            failed += remove_tree(path)
    # Keep the entry listed when something could not be deleted, so the user can retry.
    if not failed and item in settings.get("explicitly_installed", []):
        settings["explicitly_installed"].remove(item)
    return failed

_RK = '?pncd(hb)Is6}&Dhz7N0`_N>QER;ea'  # part of the crash report key, see reporter._token
