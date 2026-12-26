"""M4: 案内から、known.py にないアドオンをプロファイルに入れて切り替える (WSL_REAL=1)。

引数 (任意): "item=x,y ok=x,y row=x,y" (メニューの Analyze の項目、ダイアログの OK、
メニューの新しいプロファイルの行)。足りない所までで画像を撮って終わる。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L

MOCK = "wl_mock_maya"
MENU = (14, 12)


def press(x, y):
    w = h.window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.8
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.3
    yield 1.0


def data():
    return L.module("store").load()


def scenario():
    points = {k: tuple(map(int, v.split(","))) for k, v in (a.split("=") for a in h.args())}
    yield 1.0
    L.install()
    yield from L.started()
    yield 2.0
    addon_utils.enable(MOCK, default_set=True, handle_error=None)  # 後から入れたアドオン
    yield 1.0
    yield from press(*MENU)
    h.screenshot("m4_menu")
    if "item" not in points:
        return
    yield from press(*points["item"])
    yield 4.0
    h.screenshot("m4_result")
    if "ok" not in points:
        return
    yield from press(*points["ok"])
    yield 4.0
    made = next((p for p in data()["profiles"] if p["addons"] == [MOCK]), None)
    h.check(made and made["name"] == "WL Mock Maya", f"新しいプロファイルができる {data()['error']}")
    h.check(not L.module("engine").is_loaded(MOCK), "使っていないプロファイルのアドオンは外れる")
    yield from press(*MENU)
    h.screenshot("m4_menu_after")
    if "row" not in points:
        return
    yield from press(*points["row"])
    for _ in range(150):
        yield 0.1
        if not L.module("engine").busy_switching():
            break
    yield 2.0
    h.check(data()["active"] == made["id"] and L.module("engine").is_loaded(MOCK)
            and not data()["error"], f"メニューから切り替わる {data()['error']}")
    h.screenshot("m4_switched")
    bpy.ops.preferences.addon_show(module=L.LAUNCHER)
    yield 3.0
    prefs = next(w for w in bpy.context.window_manager.windows if w.screen.is_temporary)
    for _ in range(20):
        prefs.event_simulate(type="WHEELDOWNMOUSE", value="PRESS",
                             x=prefs.width // 2, y=prefs.height // 2)
    yield 1.0
    h.screenshot("m4_preferences")


h.run(scenario)
