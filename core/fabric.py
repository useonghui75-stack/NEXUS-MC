import json
from concurrent.futures import ThreadPoolExecutor
from typing import Callable
import requests

from core.config import LIBRARIES_DIR, VERSIONS_DIR
from core.mojang import download_verified, maven_to_path

FABRIC_META = "https://meta.fabricmc.net/v2"


def get_latest_fabric_loader(mc_version: str) -> str:
    url = f"{FABRIC_META}/versions/loader/{mc_version}"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    loaders = resp.json()
    if not loaders:
        raise ValueError(f"No Fabric loader builds available for Minecraft {mc_version}")
    stable = next((x["loader"]["version"] for x in loaders if x["loader"].get("stable")), None)
    return stable or loaders[0]["loader"]["version"]


def install_fabric(mc_version: str, loader_version: str, log: Callable[[str], None]) -> dict:
    if not loader_version:
        loader_version = get_latest_fabric_loader(mc_version)

    profile_id = f"fabric-loader-{loader_version}-{mc_version}"
    p_dir = VERSIONS_DIR / profile_id
    p_json_path = p_dir / f"{profile_id}.json"

    if not p_json_path.exists():
        log(f"Fetching Fabric profile {profile_id}...")
        url = f"{FABRIC_META}/versions/loader/{mc_version}/{loader_version}/profile/json"
        f_data = requests.get(url, timeout=30).json()
        p_dir.mkdir(parents=True, exist_ok=True)
        p_json_path.write_text(json.dumps(f_data, indent=2), encoding="utf-8")
    else:
        f_data = json.loads(p_json_path.read_text(encoding="utf-8"))

    tasks = []
    for lib in f_data.get("libraries", []):
        rel_path = maven_to_path(lib["name"])
        dest = LIBRARIES_DIR / rel_path
        base_url = lib.get("url", "https://maven.fabricmc.net/")
        if not base_url.endswith("/"):
            base_url += "/"
        full_url = f"{base_url}{rel_path.as_posix()}"
        tasks.append((full_url, dest, None))

    log(f"Downloading {len(tasks)} Fabric libraries...")
    with ThreadPoolExecutor(max_workers=12) as pool:
        for f in [pool.submit(download_verified, u, p, s) for u, p, s in tasks]:
            f.result()

    return f_data
