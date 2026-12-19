import subprocess
from pathlib import Path
from typing import Callable

from core.auth import build_offline_auth
from core.config import ASSETS_DIR, LIBRARIES_DIR, VERSIONS_DIR, NATIVES_DIR, InstanceProfile
from core.fabric import install_fabric
from core.java_manager import pick_best_java
from core.mojang import install_vanilla, maven_to_path, rule_allows_linux


def build_classpath(vanilla_data: dict, fabric_data: dict | None, mc_version: str) -> str:
    cp_entries: list[str] = []
    seen_coords: set[str] = set()

    # Fabric libraries take priority
    if fabric_data:
        for lib in fabric_data.get("libraries", []):
            coord_base = ":".join(lib["name"].split(":")[:2])
            seen_coords.add(coord_base)
            cp_entries.append(str(LIBRARIES_DIR / maven_to_path(lib["name"])))

    for lib in vanilla_data.get("libraries", []):
        if not rule_allows_linux(lib.get("rules")):
            continue
        coord_base = ":".join(lib.get("name", "").split(":")[:2])
        if coord_base in seen_coords:
            continue
        art = lib.get("downloads", {}).get("artifact")
        if art:
            cp_entries.append(str(LIBRARIES_DIR / art["path"]))

    cp_entries.append(str(VERSIONS_DIR / mc_version / f"{mc_version}.jar"))
    return ":".join(cp_entries)


def launch_instance(
    profile: InstanceProfile,
    username: str,
    log: Callable[[str], None],
) -> subprocess.Popen:
    vanilla_data = install_vanilla(profile.mc_version, log)
    fabric_data = None
    if profile.loader == "fabric":
        fabric_data = install_fabric(profile.mc_version, profile.fabric_version, log)

    required_java = vanilla_data.get("javaVersion", {}).get("majorVersion", 21)
    java_bin = pick_best_java(required_java, profile.java_path)
    log(f"Using Java {required_java}+ runtime: {java_bin}")

    cp = build_classpath(vanilla_data, fabric_data, profile.mc_version)
    main_class = (fabric_data or vanilla_data)["mainClass"]
    auth_vars = build_offline_auth(username)

    natives_path = str(NATIVES_DIR / profile.mc_version)
    asset_index = vanilla_data["assetIndex"]["id"]

    substitutions = {
        **auth_vars,
        "version_name": profile.mc_version,
        "game_directory": str(profile.game_dir),
        "assets_root": str(ASSETS_DIR),
        "assets_index_name": asset_index,
        "version_type": "release",
        "natives_directory": natives_path,
        "launcher_name": "CustomMCLauncher",
        "launcher_version": "1.0",
        "classpath": cp,
    }

    cmd: list[str] = [
        java_bin,
        f"-Xms{profile.min_ram_mb}M",
        f"-Xmx{profile.max_ram_mb}M",
        f"-Djava.library.path={natives_path}",
    ]
    if profile.jvm_args.strip():
        cmd.extend(profile.jvm_args.strip().split())

    # Assemble JVM arguments
    raw_jvm_args = vanilla_data.get("arguments", {}).get("jvm", [])
    if fabric_data:
        raw_jvm_args += fabric_data.get("arguments", {}).get("jvm", [])

    if raw_jvm_args:
        for item in raw_jvm_args:
            if isinstance(item, str):
                for k, v in substitutions.items():
                    item = item.replace(f"${{{k}}}", v)
                cmd.append(item)
            elif isinstance(item, dict) and rule_allows_linux(item.get("rules")):
                vals = item["value"] if isinstance(item["value"], list) else [item["value"]]
                for val in vals:
                    for k, v in substitutions.items():
                        val = val.replace(f"${{{k}}}", v)
                    cmd.append(val)
    else:
        cmd.extend(["-cp", cp])

    cmd.append(main_class)

    # Assemble Game arguments
    raw_game_args = vanilla_data.get("arguments", {}).get("game", [])
    if fabric_data:
        raw_game_args += fabric_data.get("arguments", {}).get("game", [])

    if raw_game_args:
        for item in raw_game_args:
            if isinstance(item, str):
                for k, v in substitutions.items():
                    item = item.replace(f"${{{k}}}", v)
                cmd.append(item)
    elif "minecraftArguments" in vanilla_data:
        for token in vanilla_data["minecraftArguments"].split():
            for k, v in substitutions.items():
                token = token.replace(f"${{{k}}}", v)
            cmd.append(token)

    # Optional multi-server direct connect
    if profile.server_address.strip():
        host_port = profile.server_address.strip()
        if any(profile.mc_version.startswith(p) for p in ("1.20", "1.21")):
            cmd.extend(["--quickPlayMultiplayer", host_port])
        else:
            host, _, port = host_port.partition(":")
            cmd.extend(["--server", host, "--port", port or "25565"])

    profile.game_dir.mkdir(parents=True, exist_ok=True)
    log(f"Launching Minecraft {profile.mc_version} ({profile.loader}) as {auth_vars['auth_player_name']}...")

    return subprocess.Popen(
        cmd,
        cwd=str(profile.game_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
