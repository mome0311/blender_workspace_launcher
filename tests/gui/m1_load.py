"""M1: .blend を開くと、表示中のワークスペースの割当に合わせて切り替わる (模擬)。"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h
import launcher as L


def scenario():
    L.install()
    yield from L.started()
    yield from L.switch("Nemo")
    h.window().workspace[L.module("engine").WORKSPACE_KEY] = L.profile_id("Nemo")
    path = os.path.join(os.environ["BLENDER_USER_RESOURCES"], "nemo.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    yield from L.switch("Maya")
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.wm.open_mainfile(filepath=path)
    yield 3.0
    h.check(L.module("store").load()["active"] == L.profile_id("Nemo"), "開いたファイルの割当に合わせる")
    h.check(addon_utils.check(L.NEMO)[1] and not addon_utils.check(L.MAYA)[1], "アドオンも入れ替わる")


h.run(scenario)
