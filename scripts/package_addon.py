"""Writes dist/ai_copilot-<version>.zip for Preferences > Get Extensions > Install from Disk."""
import pathlib, tomllib, zipfile

root = pathlib.Path(__file__).resolve().parents[1]
src = root / "addon" / "ai_copilot"
version = tomllib.loads((src / "blender_manifest.toml").read_text())["version"]
out = root / "dist" / f"ai_copilot-{version}.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(src.iterdir()):
        if f.suffix in (".py", ".toml"):
            z.write(f, f.name)
print(out)
