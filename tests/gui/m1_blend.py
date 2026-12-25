"""M1: .blend を指定した起動で、ワークスペースの割当に合うプロファイルになる (模擬)。

引数 prep: 割り当て済みの .blend を作り、別のプロファイルで Preferences を保存する。
引数 check: WSL_BLEND でその .blend を指定して起動する (同じ WSL_USER_RESOURCES)。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h
import launcher as L


def scenario():
    if h.args()[0] == "prep":
        L.install()
        yield from L.started()
        yield from L.switch("Nemo")
        h.window().workspace[L.module("engine").WORKSPACE_KEY] = L.profile_id("Nemo")
        path = os.path.join(os.environ["BLENDER_USER_RESOURCES"], "nemo.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path)
        yield from L.switch("Maya")
        L.save_prefs()
        return
    yield 3.0
    h.check(bpy.data.filepath.endswith("nemo.blend"), ".blend を指定して起動した")
    h.check(L.module("store").load()["active"] == L.profile_id("Nemo"), "割当のプロファイルになる")
    h.check(addon_utils.check(L.NEMO)[1] and not addon_utils.check(L.MAYA)[1], "アドオンも合っている")


h.run(scenario)
