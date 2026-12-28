"""拡張の zip を dist などに作る。版は blender_manifest.toml から読む。

使い方: python3 tools/build_zip.py <出力フォルダー>   (作った zip のパスを表示する)
"""
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "workspace_launcher"


def main(out):
    manifest = tomllib.loads((SOURCE / "blender_manifest.toml").read_text(encoding="utf-8"))
    target = Path(out) / f"{manifest['id']}-{manifest['version']}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    files = [p for p in sorted(SOURCE.rglob("*"))
             if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(SOURCE).as_posix())
        archive.write(ROOT / "LICENSE", "LICENSE")
    print(target)


if __name__ == "__main__":
    main(sys.argv[1])
