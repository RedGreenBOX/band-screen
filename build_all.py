from pathlib import Path
import hashlib, json, shutil, subprocess, sys, zipfile

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "MinimalRU_Band9_v0.1.bin": "55573008ba60be1a2beb812feb53face182f7eb1694e34a79db9f08e5ed4fd31",
    "MinimalRU_Band9_v0.2.bin": "04a35e76415ce49d4ae6fab971c6f01f76792661fe907f0b7e5b28d67a4f4164",
}
def zip_entry(archive, path, name):
    """Fixed ZIP timestamps and permissions for byte-reproducible archives."""
    info = zipfile.ZipInfo(str(name).replace(chr(92), "/"), (2026, 12, 9, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, path.read_bytes())

def main():
    for script in ("band9_project/build.py", "update_band.py", "MinimalRU_v0.2_project/build.py"):
        subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT, check=True)
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    checks = []
    for version, project, source in (
        ("0.1", ROOT / "band9_project", ROOT / "MinimalRU_Band9_v0.1.bin"),
        ("0.2", ROOT / "MinimalRU_v0.2_project", ROOT / "MinimalRU_v0.2_project/MinimalRU_Band9_v0.2.bin"),
    ):
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != EXPECTED[source.name]:
            raise SystemExit(f"{source.name}: checksum mismatch: {digest}; refusing to label as original")
        shutil.copyfile(source, dist / source.name)
        checks.append(f"{digest}  {source.name}")
        report = json.loads((project / "validation.json").read_text())
        report["physical_device_test"] = "OWNER_CONFIRMED"
        report["stock_mi_fitness_test"] = "NOT_CONFIRMED"
        (dist / f"validation-v{version}.json").write_text(json.dumps(report, indent=2) + "\n")
        with zipfile.ZipFile(dist / f"MinimalRU_Band9_v{version}_project.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(project.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".bin":
                    zip_entry(z, path, path.relative_to(project))
            zip_entry(z, source, source.name)
            if version == "0.2":
                zip_entry(z, ROOT / "update_band.py", "update_band.py")
        print(f"PASS: {source.name} {digest}")
    for path in (ROOT / "band9_project/images/preview.png", ROOT / "MinimalRU_v0.2_preview.png", ROOT / "MinimalRU_v0.2_AOD.png"):
        name = "MinimalRU_v0.1_preview.png" if path.name == "preview.png" else path.name
        shutil.copyfile(path, dist / name)
    (dist / "SHA256SUMS").write_text("\n".join(checks) + "\n")

if __name__ == "__main__":
    main()
