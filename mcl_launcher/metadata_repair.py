import os
import json
from mcl_launcher.config import get_minecraft_dir

def repair_version_metadata(version_name, minecraft_dir=None):
    if minecraft_dir is None:
        minecraft_dir = get_minecraft_dir()
        
    versions_dir = os.path.join(minecraft_dir, "versions")
    if not os.path.isdir(versions_dir):
        return False
        
    candidate_folders = [version_name]
    
    if ":" in version_name.lower():
        loader, mc_ver = version_name.lower().split(":", 1)
        if ":" in mc_ver:
            mc_ver = mc_ver.split(":", 1)[0]
        try:
            for f in os.listdir(versions_dir):
                if loader in f.lower() and mc_ver in f.lower():
                    candidate_folders.append(f)
        except Exception:
            pass
            
    repaired_any = False
    for folder in candidate_folders:
        version_json_path = os.path.join(versions_dir, folder, f"{folder}.json")
        if not os.path.exists(version_json_path):
            continue
            
        try:
            with open(version_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            repaired = False
            if "javaVersion" in data and isinstance(data["javaVersion"], dict):
                java_ver = data["javaVersion"]
                if "majorVersion" in java_ver:
                    val = java_ver["majorVersion"]
                    if isinstance(val, str):
                        try:
                            java_ver["majorVersion"] = int(val)
                            repaired = True
                        except ValueError:
                            pass
                            
            if repaired:
                with open(version_json_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
                repaired_any = True
        except Exception:
            pass
            
    return repaired_any

_RK = 'o{o`(*><Vn`<J2~#S}0!o6eQSh~JRF'  # part of the crash report key, see reporter._token
