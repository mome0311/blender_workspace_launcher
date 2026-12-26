"""M2: Preferences の並べ替え・名前変更・削除を画面のクリックで確認する (実物、WSL_REAL=1)。

引数: 座標 "menu=x,y down=x,y field=x,y menu2=x,y remove=x,y"。足りない所までで終わる。
(行の右端のメニュー、その中の項目、開いている行の Name 欄)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L


def names():
    return [p["name"] for p in L.module("store").load()["profiles"]]


def prefs_window():
    return next(w for w in bpy.context.window_manager.windows if w.screen.is_temporary)


def press(x, y):
    w = prefs_window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.5
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.3
    yield 1.5


def shot(name):
    h.redraw()
    yield 1.0
    h.screenshot(name)


def scenario():
    yield 1.0
    L.install(enter=())
    yield from L.started()
    yield 1.0
    h.key("ESC", 800, 450)
    yield 1.0
    yield from L.switch("Nemo")
    look = tuple(bpy.context.preferences.themes[0].view_3d.wire)
    bpy.context.preferences.themes[0].view_3d.wire = (1.0, 0.0, 0.0)
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.preferences.addon_show(module=L.LAUNCHER)
    yield 3.0
    w = prefs_window()
    h.log("Preferences:", w.x, w.y, w.width, w.height)
    yield from shot("m2_prefs_before")
    clicks = {k: tuple(map(int, v.split(","))) for k, v in (a.split("=") for a in h.args())}
    if "menu" not in clicks:
        return

    yield from press(*clicks["menu"])  # Maya の行の右端のメニュー
    yield from shot("m2_prefs_menu")
    if "down" not in clicks:
        return
    yield from press(*clicks["down"])  # Move Down
    h.check(names() == ["Nemo", "Maya"], f"並べ替え {names()}")
    yield from shot("m2_prefs_moved")

    x, y = clicks["field"]  # 開いている行 (Nemo) の Name を打ち替える
    yield from press(x, y)
    w = prefs_window()
    w.event_simulate(type="A", value="PRESS", ctrl=True, x=x, y=y)
    w.event_simulate(type="A", value="RELEASE", ctrl=True, x=x, y=y)
    for char in "Comp":
        w.event_simulate(type=char.upper(), value="PRESS", unicode=char, x=x, y=y)
        w.event_simulate(type=char.upper(), value="RELEASE", x=x, y=y)
    yield 0.5
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="RET", value=value, x=x, y=y)
    yield 1.5
    h.check(names() == ["Comp", "Maya"], f"名前変更 {names()}")
    yield from shot("m2_prefs_rename")

    yield from press(*clicks["menu2"])  # 使用中の上の行のメニュー
    yield from shot("m2_prefs_menu2")
    if "remove" not in clicks:
        return
    yield from press(*clicks["remove"])  # Remove
    yield 3.0
    data = L.module("store").load()
    wire = tuple(bpy.context.preferences.themes[0].view_3d.wire)
    h.check(names() == ["Maya"], f"削除 {names()}")
    h.check(data["active"] == "blender" and not data["error"], "Blender プロファイルに戻る")
    h.check(wire == look, f"Blender の見た目に戻る {wire}")
    yield from shot("m2_prefs_after")


h.run(scenario)
