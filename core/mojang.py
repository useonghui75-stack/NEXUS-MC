import socket
import urllib3.util.connection as urllib3_cn
urllib3_cn.allowed_gai_family = lambda: socket.AF_INET
import hashlib
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable
import requests

from core.config import ASSETS_DIR, LIBRARIES_DIR, VERSIONS_DIR, NATIVES_DIR

MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download_verified(url: str, dest: Path, expected_sha1: str | None = None) -> None:
    if dest.exists():
        if not expected_sha1 or sha1_file(dest) == expected_sha1:
            return
    dest.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    if expected_sha1 and sha1_file(dest) != expected_sha1:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"SHA1 mismatch for {dest.name}")


def rule_allows_linux(rules: list[dict] | None) -> bool:
    if not rules:
        return True
    allowed = False
    for rule in rules:
        action = rule.get("action") == "allow"
        os_info = rule.get("os")
        if not os_info:
            allowed = action
        elif os_info.get("name") == "linux":
            allowed = action
    return allowed


def maven_to_path(coord: str) -> Path:
    parts = coord.split(":")
    group = parts[0].replace(".", "/")
    artifact = parts[1]
    version = parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return Path(group) / artifact / version / f"{artifact}-{version}{classifier}.jar"


def fetch_version_list(releases_only: bool = True) -> list[str]:
    data = requests.get(MANIFEST_URL, timeout=30).json()
    versions = data.get("versions", [])
    if releases_only:
        return [v["id"] for v in versions if v.get("type") == "release"]
    return [v["id"] for v in versions]


def install_vanilla(version_id: str, log: Callable[[str], None]) -> dict:
    v_dir = VERSIONS_DIR / version_id
    v_json_path = v_dir / f"{version_id}.json"

    if not v_json_path.exists():
        log(f"Fetching Mojang manifest for {version_id}...")
        manifest = requests.get(MANIFEST_URL, timeout=30).json()
        entry = next((v for v in manifest["versions"] if v["id"] == version_id), None)
        if not entry:
            raise ValueError(f"Minecraft version '{version_id}' not found in Mojang manifest.")
        v_dir.mkdir(parents=True, exist_ok=True)
        v_data = requests.get(entry["url"], timeout=30).json()
        v_json_path.write_text(json.dumps(v_data, indent=2), encoding="utf-8")
    else:
        v_data = json.loads(v_json_path.read_text(encoding="utf-8"))

    # Client JAR
    client_dl = v_data["downloads"]["client"]
    client_jar = v_dir / f"{version_id}.jar"
    log(f"Verifying client {version_id}.jar...")
    download_verified(client_dl["url"], client_jar, client_dl.get("sha1"))

    # Libraries & Linux natives
    tasks: list[tuple[str, Path, str | None]] = []
    natives_jars: list[Path] = []

    for lib in v_data.get("libraries", []):
        if not rule_allows_linux(lib.get("rules")):
            continue
        downloads = lib.get("downloads", {})
        artifact = downloads.get("artifact")
        if artifact:
            dest = LIBRARIES_DIR / artifact["path"]
            tasks.append((artifact["url"], dest, artifact.get("sha1")))

        natives_map = lib.get("natives", {})
        if "linux" in natives_map:
            classifier_key = natives_map["linux"].replace("${arch}", "64")
            native_art = downloads.get("classifiers", {}).get(classifier_key)
            if native_art:
                n_dest = LIBRARIES_DIR / native_art["path"]
                tasks.append((native_art["url"], n_dest, native_art.get("sha1")))
                natives_jars.append(n_dest)

    # Assets
    asset_idx = v_data["assetIndex"]
    idx_path = ASSETS_DIR / "indexes" / f"{asset_idx['id']}.json"
    download_verified(asset_idx["url"], idx_path, asset_idx.get("sha1"))
    idx_data = json.loads(idx_path.read_text(encoding="utf-8"))

    for obj in idx_data.get("objects", {}).values():
        h = obj["hash"]
        prefix = h[:2]
        obj_path = ASSETS_DIR / "objects" / prefix / h
        obj_url = f"https://resources.download.minecraft.net/{prefix}/{h}"
        tasks.append((obj_url, obj_path, h))

    log(f"Downloading/verifying {len(tasks)} libraries & assets (16-thread pool)...")
    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(download_verified, u, p, s) for u, p, s in tasks]
        for f in futures:
            f.result()

    # Extract legacy Linux natives if present
    native_extract_dir = NATIVES_DIR / version_id
    native_extract_dir.mkdir(parents=True, exist_ok=True)
    for n_jar in natives_jars:
        if n_jar.exists():
            with zipfile.ZipFile(n_jar, "r") as zf:
                for member in zf.namelist():
                    if not member.startswith("META-INF/") and not member.endswith("/"):
                        zf.extract(member, native_extract_dir)

    return v_data
