"""同梱するワークスペースの画像 (空のシーン) を撮る。

    WSL_REAL=1 tests/gui/run.sh tools/capture_thumbnails.py

実物のアドオンで 1600x900 の画面を撮り、480x270 にして workspace_launcher/thumbnails/ に書く。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "gui"))
import bpy
import harness as h
import launcher as L

OUT = os.path.join(ROOT, "workspace_launcher", "thumbnails")


def save(name):
    h.redraw()
    yield 1.5
    h.screenshot("thumb_" + name)
    image = bpy.data.images.load(os.path.join(h.OUT, f"thumb_{name}.png"))
    image.scale(480, 270)
    image.filepath_raw = os.path.join(OUT, name + ".png")
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def empty_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)


def scenario():
    yield 1.0
    empty_scene()
    L.install()
    yield from L.started()
    yield 2.0
    yield from L.switch("Maya")
    yield 3.0
    h.key("ESC", 800, 450)  # Maya の Welcome
    yield 1.0
    empty_scene()
    yield from save("maya")
    yield from L.switch("Nemo")
    yield 2.0
    h.key("RET")  # Nemo の初回の確認ダイアログ
    yield 8.0
    empty_scene()
    yield from save("nemo")
    yield from L.switch("blender")
    yield 2.0
    h.window().workspace = bpy.data.workspaces["Layout"]
    yield 1.5
    empty_scene()
    yield from save("blender")


h.run(scenario)
