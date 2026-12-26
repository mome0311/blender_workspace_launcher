"""L3 で本拡張を操作する共通処理。"""
import importlib
import os
import sys

import addon_utils
import bpy
import harness as h

LAUNCHER = "bl_ext.user_default.workspace_launcher"
REAL = os.environ.get("WSL_REAL") == "1"
MAYA = "bl_ext.user_default.allset" if REAL else "wl_mock_maya"
NEMO = "bl_ext.user_default.nemo_kit" if REAL else "wl_mock_nemo"


def module(name):
    return importlib.import_module(f"{LAUNCHER}.{name}")


def profile_id(name):
    data = module("store").load()
    if name == "blender":
        return module("model").BLENDER
    return next(p["id"] for p in data["profiles"] if p["name"] == name)


def install(enter=("Maya", "Nemo")):
    """本拡張と 2 つのアドオンを有効にして、Maya / Nemo のプロファイルを作る。"""
    for mod in (LAUNCHER, MAYA, NEMO):
        addon_utils.enable(mod, default_set=True, handle_error=None)
    model, store = module("model"), module("store")
    known = module("known").KNOWN
    data = store.load()
    for name, mod, key in (("Maya", MAYA, "allset"), ("Nemo", NEMO, "nemo_kit")):
        operator = known[key][1] if name in enter and REAL else ""
        model.add_profile(data, model.new_profile(name, [mod], operator, *known[key][2:]))
    data["on_startup"] = model.LAST  # 選択画面を出さない (m2_startup.py で確認する)
    store.save(data)
    module("engine").trust_loaded([MAYA, NEMO])


def switch(name):
    """切替を予約して、終わるまで待つ。"""
    engine = module("engine")
    engine.request(profile_id(name))
    for _ in range(200):
        yield 0.1
        if not engine.busy_switching():
            break
    data = module("store").load()
    if data["error"]:
        raise AssertionError(data["error"])
    h.check(data["active"] == profile_id(name), f"{name} に切り替わる")


def save_prefs():
    bpy.context.preferences.is_dirty = True
    bpy.ops.wm.save_userpref()


def started():
    """install() の後、起動処理が終わるまで待つ。長い処理の後は yield の時間が当てにならない。"""
    for _ in range(200):
        yield 0.1
        if sys.modules[LAUNCHER]._started and not module("engine").busy_switching():
            break
