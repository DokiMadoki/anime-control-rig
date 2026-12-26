"""Package anime_control_rig as a Blender 4.2+ Extension zip in dist/anime_control_rig.zip."""

from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "dist"
OUT_ZIP = OUT_DIR / "anime_control_rig.zip"
PKG_DIR = ROOT / "anime_control_rig"
MANIFEST = ROOT / "blender_manifest.toml"


def build_zip() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(MANIFEST, arcname="anime_control_rig/blender_manifest.toml")
        for path in sorted(PKG_DIR.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            rel = path.relative_to(ROOT)
            zf.write(path, arcname=str(rel))
    return OUT_ZIP


if __name__ == "__main__":
    zip_path = build_zip()
    print(f"Packaged: {zip_path} ({zip_path.stat().st_size} bytes)")
