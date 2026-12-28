"""m5_isolated.py が起動した側の Blender。状態を書き出し、設定を保存して終わる。"""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L


def scenario():
    yield from L.started()
    yield 3.0
    window = h.window()
    data = L.module("store").load()
    screen = L.module("screen")
    child = {
        "active": data["active"], "auto_switch": data["auto_switch"],
        "loaded": [a for a in (L.MAYA, L.NEMO) if addon_utils.check(a)[1]],
        "enabled": list(bpy.context.preferences.addons.keys()),
        "dialog": screen._screen is not None,
        "config": bpy.utils.user_resource("CONFIG"),
        "source": os.environ[L.module("isolated").ENV_SOURCE],
        "workspace": window.workspace.name, "error": data["error"], "restart": list(data["restart"]),
    }
    h.screenshot(os.path.splitext(os.path.basename(h.args()[0]))[0])
    L.save_prefs()  # 分離起動した側で保存しても、元の設定には書かない
    with open(h.args()[0], "w", encoding="utf-8") as f:
        json.dump(child, f)
    bpy.app.timers.register(lambda: os._exit(0), first_interval=1.0)
    yield 30.0


# 結果は親が読む。harness の結果ファイル (親のもの) には書かない
h._finish = lambda status: (print("[L3] child", status, flush=True), os._exit(1))
h.run(scenario, close_splash=False)
