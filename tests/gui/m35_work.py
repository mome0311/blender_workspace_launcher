"""M3.5 (2): 作業中の画面 (実物、WSL_REAL=1)。

引数 (任意): "x=X y0=Y step=DY" (行の中央の x、最初の行の y、行の間隔)。なければ Maya で開いた画像を撮るだけ。
明るさは画素で確かめる: python3 check_bright.py 580 out/m35_work_hover_{Maya,Nemo,blender}.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L


def move(x, y):
    h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.6


def press(x, y):
    yield from move(x, y)
    for value in ("PRESS", "RELEASE"):
        h.window().event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.3
    yield 1.0


def settle():
    for _ in range(150):
        yield 0.1
        if not L.module("engine").busy_switching():
            break
    yield 2.0


def open_screen():
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.workspace_launcher.open_screen()
    yield 1.5


def left_behind():
    screen = L.module("screen")
    return (screen._screen is not None, bpy.app.timers.is_registered(screen._track))


def shot(name):
    h.screenshot(name)
    yield 0.3


def scenario():
    yield 1.0
    L.install()
    yield from L.started()
    yield 2.0
    yield from L.switch("Nemo")
    yield 1.0
    h.key("RET")  # Nemo の初回の確認ダイアログ
    yield 8.0
    yield from L.switch("Maya")
    yield 3.0
    h.key("ESC", 800, 450)  # Maya の Welcome
    yield 1.0
    images = sorted(i.name for i in bpy.data.images)
    yield from open_screen()
    yield from shot("m35_work_Maya")
    if not h.args():
        return
    args = {k: int(v) for k, v in (a.split("=") for a in h.args())}
    x = args["x"]
    rows = {name: args["y0"] - i * args["step"] for i, name in enumerate(("Maya", "Nemo", "blender"))}

    for name, y in rows.items():  # 強調中の行に合わせて画像が変わる
        yield from move(x + 100, y)
        h.check(L.module("screen")._screen.selected == list(rows).index(name), f"{name} の行が明るくなる")
        yield from shot(f"m35_work_hover_{name}")
    yield from move(x - 400, rows["Maya"])
    h.check(L.module("screen")._screen.selected == 2, "行を離れても最後の行のまま")

    h.key("ESC", x, rows["Maya"])
    yield 1.0
    yield from move(x - 300, 300)
    h.check(left_behind() == (False, False), "Esc で閉じた後は何も残らない")

    yield from open_screen()
    scene_objects = sorted(o.name for o in bpy.data.objects)
    yield from press(x, rows["Maya"])
    yield 1.0
    h.check(L.module("store").load()["active"] == L.profile_id("Maya") and left_behind() == (False, False),
            "使用中の行は閉じるだけ")
    for name in ("Nemo", "blender", "Maya"):
        yield from open_screen()
        # 行の右端でも、その行が選ばれる
        yield from press(x + (170 if name == "blender" else 0), rows[name])
        yield from settle()
        h.check(L.module("store").load()["active"] == L.profile_id(name), f"行を押して {name} に切り替わる")
        h.check(left_behind() == (False, False), f"{name}: 何も残らない")
        h.check(sorted(o.name for o in bpy.data.objects) == scene_objects, f"{name}: シーンはそのまま")
        yield from shot(f"m35_work_after_{name}")
    h.check(sorted(i.name for i in bpy.data.images if i.name in images) == images
            and not [i for i in bpy.data.images if i.filepath.endswith(("maya.png", "nemo.png", "blender.png"))],
            "画像が bpy.data に残らない")

    # 左下のメニューの "Choose Workspace…" から開く
    yield from press(14, 12)
    yield from press(100, 120)
    h.check(left_behind() == (True, True), "左下のメニューから開ける")
    h.key("ESC", x, rows["Maya"])
    yield 1.0

    with bpy.context.temp_override(window=h.window()):
        bpy.ops.preferences.addon_show(module=L.LAUNCHER)
    yield 3.0
    yield from shot("m35_preferences")
    for window in list(bpy.context.window_manager.windows)[1:]:
        with bpy.context.temp_override(window=window):
            bpy.ops.wm.window_close()
    yield 1.0

    yield from open_screen()
    with bpy.context.temp_override(window=h.window()):
        import addon_utils
        addon_utils.disable(L.LAUNCHER, default_set=True)
    yield 1.0
    h.check(L.LAUNCHER not in bpy.context.preferences.addons, "開いたまま拡張を無効にできる")


h.run(scenario)
