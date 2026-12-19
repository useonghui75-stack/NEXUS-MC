import re
import shutil
import subprocess
from pathlib import Path


def detect_java_installations() -> dict[int, str]:
    """Scans /usr/lib/jvm and PATH for installed Java versions (8, 17, 21, 25, etc.)."""
    found: dict[int, str] = {}
    candidates = list(Path("/usr/lib/jvm").glob("*/bin/java")) if Path("/usr/lib/jvm").exists() else []
    which_java = shutil.which("java")
    if which_java:
        candidates.append(Path(which_java))

    for java_bin in candidates:
        if not java_bin.is_file():
            continue
        try:
            proc = subprocess.run([str(java_bin), "-version"], capture_output=True, text=True, timeout=3)
            out = proc.stderr + proc.stdout
            match = re.search(r'version "(\d+)(?:\.(\d+))?', out)
            if match:
                major = int(match.group(1))
                if major == 1 and match.group(2):
                    major = int(match.group(2))
                found[major] = str(java_bin.resolve())
        except Exception:
            pass
    return found


def pick_best_java(required_major: int, configured_path: str = "auto") -> str:
    if configured_path and configured_path != "auto" and Path(configured_path).exists():
        return configured_path

    installs = detect_java_installations()
    if required_major in installs:
        return installs[required_major]

    # Pick closest newer version if exact match is absent
    newer = sorted(v for v in installs if v >= required_major)
    if newer:
        return installs[newer[0]]

    if installs:
        return installs[max(installs)]

    return shutil.which("java") or "java"
