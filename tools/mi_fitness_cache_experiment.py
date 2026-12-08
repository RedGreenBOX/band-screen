"""Experimental, reversible cache replacement for a freely downloaded Band 9 face.

Does not modify the APK, account, database, firmware or catalog. Mi Fitness may
redownload or reject the file. Only use on your own Android phone and Band 9.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import tempfile
import uuid

EXPECTED = "04a35e76415ce49d4ae6fab971c6f01f76792661fe907f0b7e5b28d67a4f4164"
MAGIC = bytes.fromhex("5aa53412")
CACHE = re.compile(r"/sdcard/Android/data/(com\.xiaomi\.wearable|com\.mi\.health)/files/(WatchFace|watchFace|watchface)/[A-Za-z0-9._/-]+\.bin\Z")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def validate_target(target):
    if not CACHE.fullmatch(target) or any(p in (".", "..") for p in target.split("/")) or "//" in target:
        raise ValueError("Choose an existing .bin inside the external Mi Fitness WatchFace directory")
    return target

def validate_original(data):
    if len(data) < 256 or len(data) > 16 * 1024 * 1024 or data[:4] != MAGIC:
        raise ValueError("Cache does not contain a recognized raw Band watchface BIN")
    return data

def validate_candidate(data):
    validate_original(data)
    if digest(data) != EXPECTED:
        raise ValueError("Only the hardware-tested Minimal RU v0.2 BIN is allowed")

class Device:
    def __init__(self, adb="adb", root=False):
        self.adb = adb
        self.root = root
        if self.run("get-state").strip() != b"device":
            raise RuntimeError("Exactly one authorized Android device must be connected")

    def run(self, *args):
        p = subprocess.run([self.adb, *args], capture_output=True, timeout=60)
        if p.returncode:
            raise RuntimeError("ADB operation failed; check connection and cache access")
        return p.stdout

    def shell(self, cmd, binary=False):
        if self.root:
            cmd = "su -c " + shlex.quote(cmd)
        return self.run("exec-out" if binary else "shell", cmd)

    def read(self, target):
        validate_target(target)
        q = shlex.quote(target)
        # Reject final symlink and verify realpath stays within the requested package/cache.
        package, cache = target.split("/")[4], target.split("/")[6]
        base = f"/storage/emulated/0/Android/data/{package}/files/{cache}/"
        cmd = f'test -f {q} && test ! -L {q} && p=$(realpath {q}) && case "$p" in {base}*) cat {q};; *) exit 4;; esac'
        return validate_original(self.shell(cmd, binary=True))

    def write(self, target, data, expected_before):
        validate_target(target)
        validate_original(data)
        if digest(self.read(target)) != expected_before:
            raise RuntimeError("Cache changed since it was backed up; no write performed")
        tmp = "/data/local/tmp/band-screen-" + uuid.uuid4().hex + ".bin"
        try:
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "resource.bin"
                f.write_bytes(data)
                self.run("push", str(f), tmp)
            q, t = shlex.quote(target), shlex.quote(tmp)
            package, cache = target.split("/")[4], target.split("/")[6]
            base = f"/storage/emulated/0/Android/data/{package}/files/{cache}/"
            # Stage beside the target, verify, then replace atomically. Never
            # truncate the original in place, even on a failed transfer.
            stage = shlex.quote(str(PurePosixPath(target).parent / (".band-screen-" + uuid.uuid4().hex + ".tmp")))
            cmd = (f'trap \'rm -f {stage}\' EXIT; '
                   f'test -f {q} && test ! -L {q} && p=$(realpath {q}) && '
                   f'case "$p" in {base}*) '
                   f'test "$(sha256sum {q} | cut -d " " -f 1)" = {expected_before} && '
                   f'test "$(sha256sum {t} | cut -d " " -f 1)" = {digest(data)} && '
                   f'test ! -e {stage} && cp -p {q} {stage} && cat {t} > {stage} && '
                   f'test "$(sha256sum {stage} | cut -d " " -f 1)" = {digest(data)} && '
                   f'test "$(sha256sum {q} | cut -d " " -f 1)" = {expected_before} && '
                   f'mv -f {stage} {q};; *) exit 4;; esac')
            self.shell(cmd)
            if digest(self.read(target)) != digest(data):
                raise RuntimeError("Verification failed; restore the backup before further testing")
        finally:
            try:
                self.shell("rm -f " + shlex.quote(tmp))
            except RuntimeError:
                pass

def apply(device, target, source, backup):
    validate_target(target)
    candidate = source.read_bytes()
    validate_candidate(candidate)
    original = device.read(target)
    backup.mkdir(parents=True, exist_ok=False)
    (backup / "original.bin").write_bytes(original)
    (backup / "backup.json").write_text(json.dumps({
        "target": target, "original_sha256": digest(original), "replacement_sha256": digest(candidate)
    }, indent=2), encoding="utf-8")
    print("Backup saved before modification:", backup)
    device.write(target, candidate, digest(original))
    print("Cache replacement verified. Mi Fitness acceptance is NOT verified.")

def restore(device, backup):
    info = json.loads((backup / "backup.json").read_text(encoding="utf-8"))
    target = validate_target(info["target"])
    original = validate_original((backup / "original.bin").read_bytes())
    if digest(original) != info["original_sha256"]:
        raise ValueError("Backup checksum mismatch")
    current = digest(device.read(target))
    if current == digest(original):
        print("Already restored")
        return
    if current != info["replacement_sha256"]:
        raise ValueError("Cache was changed by another process; refusing to overwrite it")
    device.write(target, original, current)
    print("Original cache restored")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--root", action="store_true")
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("inspect")
    check.add_argument("target")
    install = sub.add_parser("apply")
    install.add_argument("target")
    install.add_argument("source", type=Path)
    install.add_argument("backup", type=Path)
    install.add_argument("--confirm-free", action="store_true", required=True,
                         help="Confirm that the target is a freely downloaded face on your own phone")
    undo = sub.add_parser("restore")
    undo.add_argument("backup", type=Path)
    args = parser.parse_args()
    try:
        device = Device(args.adb, args.root)
        if args.action == "inspect":
            b = device.read(args.target)
            print(json.dumps({"bytes": len(b), "sha256": digest(b), "screens": b[28]}))
        elif args.action == "apply":
            apply(device, args.target, args.source, args.backup)
        else:
            restore(device, args.backup)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
        parser.exit(1, f"Failed: {e}\n")
if __name__ == "__main__":
    main()
