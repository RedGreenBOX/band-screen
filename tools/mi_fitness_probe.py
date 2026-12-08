"""Read-only, local Android diagnostics for Mi Fitness watchface caches."""
import argparse
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

PACKAGES = ("com.xiaomi.wearable", "com.mi.health")
CACHE_NAMES = ("WatchFace", "watchFace", "watchface")
def adb(*args, executable="adb"):
    return subprocess.run([executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)

def classify_cache(output):
    """Report only file types and counts; do not retain device/account IDs."""
    counts = {"bin": 0, "zip": 0, "json": 0, "other": 0}
    for line in output.splitlines():
        if line.startswith("/sdcard/Android/data/"):
            suffix = PurePosixPath(line.strip()).suffix.lower().lstrip(".")
            counts[suffix if suffix in ("bin", "zip", "json") else "other"] += 1
    return counts

def version_from_dump(output):
    m = re.search(r"(?m)^\s*versionName=([^\r\n]+)", output)
    return m.group(1).strip() if m else None

def probe(executable="adb", root=False):
    state = adb("get-state", executable=executable)
    if state.returncode or state.stdout.strip() != "device":
        raise RuntimeError("Connect exactly one authorized Android device with USB debugging enabled.")
    android = adb("shell", "getprop", "ro.build.version.release", executable=executable)
    result = {"android_version": android.stdout.strip(), "root_requested": root, "packages": []}
    for pkg in PACKAGES:
        installed = adb("shell", "pm", "path", pkg, executable=executable)
        if installed.returncode or not installed.stdout.startswith("package:"):
            continue
        dump = adb("shell", "dumpsys", "package", pkg, executable=executable)
        row = {"package": pkg, "version": version_from_dump(dump.stdout), "cache": []}
        for name in CACHE_NAMES:
            path = f"/sdcard/Android/data/{pkg}/files/{name}"
            cmd = f"if [ -d {path} ]; then find {path} -maxdepth 6 -type f; else exit 3; fi"
            args = ("shell", "su", "-c", "'" + cmd + "'") if root else ("shell", cmd)
            scan = adb(*args, executable=executable)
            status = "readable" if scan.returncode == 0 else "missing_or_inaccessible"
            row["cache"].append({"name": name, "status": status, "counts": classify_cache(scan.stdout)})
        result["packages"].append(row)
    result["stock_import_confirmed"] = False
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--root", action="store_true", help="Use existing authorized su for read-only directory listing")
    parser.add_argument("--out", type=Path, default=Path("mi-fitness-report.json"))
    args = parser.parse_args()
    try:
        report = probe(args.adb, args.root)
        text = json.dumps(report, indent=2)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(text)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        parser.exit(1, f"Diagnostics failed: {e}\n")
if __name__ == "__main__":
    main()
