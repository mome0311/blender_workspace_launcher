"""M3.5: 画面が中央に出るか。引数: 画面 (work) 倍率 Profile の数 (3 か 4)。WSL_REAL=1 で実行する。

画像は out/m35_center_<画面>_<倍率>_<数>.png。余白は measure.py で測る。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L


def scenario():
    kind, scale, count = h.args()
    yield 1.0
    L.install(enter=())
    yield from L.started()
    yield 2.0
    if count == "4":
        model, store = L.module("model"), L.module("store")
        data = store.load()
        model.add_profile(data, model.new_profile("Grease Pencil", []))
        store.save(data)
    bpy.context.preferences.view.ui_scale = float(scale)
    yield 2.0
    h.screenshot(f"m35_before_{kind}_{scale}_{count}")
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.workspace_launcher.open_screen()
    yield 2.0
    h.screenshot(f"m35_center_{kind}_{scale}_{count}")


h.run(scenario)
