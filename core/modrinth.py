"""NEXUS MC v7.0 — Modrinth API v2 Client with Sorting, Rich Metadata & .mrpack Importer."""
import base64
import json
import zipfile
from pathlib import Path
from urllib.parse import quote
import requests

MODRINTH_API = base64.b64decode("aHR0cHM6Ly9hcGkubW9kcmludGguY29tL3Yy").decode()
HEADERS = {"User-Agent": "NexusMC/7.0 (Linux)"}

def search_projects(
    query: str = "",
    project_type: str = "mod",
    mc_version: str = "1.21.11",
    loader: str = "fabric",
    index: str = "downloads",
    limit: int = 30,
) -> list[dict]:
    facets = [[f"project_type:{project_type}"]]
    if mc_version:
        facets.append([f"versions:{mc_version}"])
    if project_type == "mod" and loader:
        facets.append([f"categories:{loader}"])
    url = (
        f"{MODRINTH_API}/search?query={quote(query)}"
        f"&facets={quote(json.dumps(facets))}&index={quote(index)}&limit={limit}"
    )
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.json().get("hits", [])

def install_project_latest(project_id: str, target_dir: Path, mc_version: str = "", loader: str = "fabric") -> str:
    params = []
    if loader:
        params.append(f"loaders={quote(json.dumps([loader]))}")
    if mc_version:
        params.append(f"game_versions={quote(json.dumps([mc_version]))}")
    q_str = ("?" + "&".join(params)) if params else ""

    r = requests.get(f"{MODRINTH_API}/project/{project_id}/version{q_str}", headers=HEADERS, timeout=20)
    r.raise_for_status()
    versions = r.json()
    if not versions:
        r = requests.get(f"{MODRINTH_API}/project/{project_id}/version", headers=HEADERS, timeout=20)
        r.raise_for_status()
        versions = r.json()
    if not versions:
        raise ValueError(f"No downloadable files found for '{project_id}'")

    files = versions[0].get("files", [])
    primary = next((f for f in files if f.get("primary")), files[0])
    target_dir.mkdir(parents=True, exist_ok=True)
    dest = target_dir / primary["filename"]
    dl = requests.get(primary["url"], headers=HEADERS, timeout=45)
    dl.raise_for_status()
    dest.write_bytes(dl.content)
    return primary["filename"]

def import_mrpack_archive(mrpack_path: Path, instance_game_dir: Path, log_fn=None) -> tuple[str, str]:
    """Extracts overrides and downloads all Modrinth dependencies from a .mrpack file."""
    with zipfile.ZipFile(mrpack_path, "r") as zf:
        index_data = json.loads(zf.read("modrinth.index.json").decode("utf-8"))
        mc_ver = index_data.get("dependencies", {}).get("minecraft", "1.21.11")
        pack_name = index_data.get("name", mrpack_path.stem)

        # Extract overrides
        for member in zf.namelist():
            if member.startswith("overrides/") and not member.endswith("/"):
                rel = member[len("overrides/"):]
                out = instance_game_dir / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(zf.read(member))

        files = index_data.get("files", [])
        for idx, entry in enumerate(files, 1):
            rel_path = entry.get("path", "")
            downloads = entry.get("downloads", [])
            if not rel_path or not downloads:
                continue
            dest = instance_game_dir / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if log_fn:
                log_fn(f"[{idx}/{len(files)}] Downloading {dest.name}...")
            resp = requests.get(downloads[0], headers=HEADERS, timeout=45)
            resp.raise_for_status()
            dest.write_bytes(resp.content)

    return pack_name, mc_ver
