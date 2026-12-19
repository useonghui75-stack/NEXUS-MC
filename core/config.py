import json
from dataclasses import dataclass, asdict
from pathlib import Path

BASE_DIR = Path.home() / ".local" / "share" / "custom-mc-launcher"
INSTANCES_DIR = BASE_DIR / "instances"
ASSETS_DIR = BASE_DIR / "assets"
LIBRARIES_DIR = BASE_DIR / "libraries"
VERSIONS_DIR = BASE_DIR / "versions"
NATIVES_DIR = BASE_DIR / "natives"


@dataclass
class InstanceProfile:
    id: str
    name: str
    mc_version: str
    loader: str = "vanilla"      # "vanilla" or "fabric"
    fabric_version: str = ""
    java_path: str = "auto"
    min_ram_mb: int = 1024
    max_ram_mb: int = 4096
    server_address: str = ""
    jvm_args: str = "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions"

    @property
    def game_dir(self) -> Path:
        return INSTANCES_DIR / self.id


def ensure_dirs() -> None:
    for d in (BASE_DIR, INSTANCES_DIR, ASSETS_DIR, LIBRARIES_DIR, VERSIONS_DIR, NATIVES_DIR):
        d.mkdir(parents=True, exist_ok=True)


def save_profile(profile: InstanceProfile) -> None:
    ensure_dirs()
    inst_dir = profile.game_dir
    (inst_dir / "mods").mkdir(parents=True, exist_ok=True)
    (inst_dir / "config").mkdir(parents=True, exist_ok=True)
    profile_file = inst_dir / "profile.json"
    profile_file.write_text(json.dumps(asdict(profile), indent=2), encoding="utf-8")


def delete_profile(profile_id: str) -> None:
    import shutil
    target = INSTANCES_DIR / profile_id
    if target.exists():
        shutil.rmtree(target)


def load_profiles() -> list[InstanceProfile]:
    ensure_dirs()
    profiles = []
    for p_file in sorted(INSTANCES_DIR.glob("*/profile.json")):
        try:
            data = json.loads(p_file.read_text(encoding="utf-8"))
            profiles.append(InstanceProfile(**data))
        except Exception:
            pass
    if not profiles:
        default_p = InstanceProfile(
            id="horizon-1-21-11",
            name="Horizon / Main Server (1.21.11 Fabric)",
            mc_version="1.21.11",
            loader="fabric",
            java_path="auto",
        )
        save_profile(default_p)
        profiles.append(default_p)
    return profiles
