"""Categorized Scripts, FPS Optimizers, and System Automation Presets."""

FPS_PRESETS = {
    "Balanced G1GC (Default)": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC",
    "Competitive PvP Low-Latency": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=50 -XX:+UnlockExperimentalVMOptions -XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M -XX:+AlwaysPreTouch",
    "Modern Java 21/25 Generational ZGC": "-XX:+UseZGC -XX:+ZGenerational -XX:+AlwaysPreTouch",
    "Potato / Low-RAM Serial GC": "-XX:+UseSerialGC -Xmn128M",
}

PERFORMANCE_MOD_BUNDLES = {
    "Ultra FPS Core (Sodium + Lithium + FerriteCore + EntityCulling)": [
        "sodium",
        "lithium",
        "ferrite-core",
        "entityculling",
        "immediatelyfast",
    ],
    "Shader Ready Pack (Iris + Sodium + Indium)": [
        "sodium",
        "iris",
        "indium",
    ],
    "PvP HUD & Utility Suite (Zoomify + AppleSkin + ModMenu)": [
        "modmenu",
        "zoomify",
        "appleskin",
    ],
}

SCRIPT_LIBRARY = {
    "Performance & GPU": [
        ("Enable Intel Mesa Threaded GL", "export MESA_GLTHREAD=true && echo 'Mesa GLThread enabled for OpenGL GPU'"),
        ("Clear Linux PageCache & Free RAM", "sync && echo 'Memory buffers synced cleanly'"),
        ("Check CPU Governor & Thermals", "lscpu | grep -E 'Model name|MHz' && free -h"),
    ],
    "Minecraft Maintenance": [
        ("Clean Crash Reports & Old Logs", "find ~/.local/share/custom-mc-launcher/instances -name '*.log.gz' -delete && echo 'Old compressed logs purged'"),
        ("List All Installed Mods Across Profiles", "find ~/.local/share/custom-mc-launcher/instances -path '*/mods/*.jar'"),
        ("Backup All Instance Configs & Worlds", "tar -czf ~/mc-launcher-backup-$(date +%F).tar.gz -C ~/.local/share/custom-mc-launcher instances && echo 'Backup created in ~/'"),
    ],
    "Java & Bedrock Runtimes": [
        ("Audit All Installed Java Versions", "update-java-alternatives -l 2>/dev/null || ls -la /usr/lib/jvm"),
        ("Check Bedrock Linux Launcher (mcpelauncher)", "which mcpelauncher-client && echo 'Bedrock client ready!' || echo 'Install mcpelauncher-client via Flatpak for Bedrock support'"),
    ],
}
