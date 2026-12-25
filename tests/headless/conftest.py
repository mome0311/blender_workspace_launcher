"""L2: PyPI の bpy で実行する。bpy の import より前に空の設定フォルダーを用意する。"""
import os
import pathlib
import shutil
import tempfile

ROOT = pathlib.Path(__file__).parents[2]
RES = pathlib.Path(tempfile.mkdtemp())
os.environ["BLENDER_USER_RESOURCES"] = str(RES)
shutil.copytree(ROOT / "tests/fixtures/addons", RES / "scripts/addons")
shutil.copytree(ROOT / "workspace_launcher", RES / "extensions/user_default/workspace_launcher",
                ignore=shutil.ignore_patterns("__pycache__"))


def pytest_sessionfinish():
    shutil.rmtree(RES, ignore_errors=True)
