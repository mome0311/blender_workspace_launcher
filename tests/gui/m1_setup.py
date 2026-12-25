"""M1: Maya モード中の初回設定、未割当の Maya-style、メニューのクリック。WSL_REAL=1 で実行する。

引数 (任意): 状態ごとのクリック座標 "maya=x,y,x,y nemo=... blender=..."
(メニューのボタン、続けて開いたメニューの項目)。なければ画像を撮るだけでメニューの確認はしない。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h
import launcher as L


def spaces():
    return sorted(w.name for w in bpy.data.workspaces)


def settle():
    for _ in range(300):
        yield 0.1
        if not L.module("engine").busy_switching():
            break
    error = L.module("store").load()["error"]
    if error:
        raise AssertionError(error)


def go(name):
    yield from L.switch(name)
    yield 2.0
    if name == "Nemo" and not any(w.name.startswith("Motion") for w in bpy.data.workspaces):
        h.key("RET")  # Nemo の初回の確認ダイアログ
        yield 8.0


def scenario():
    for mod in (L.MAYA, L.NEMO):
        addon_utils.enable(mod, default_set=True, handle_error=None)
    yield 2.0
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.allset.switch_mode(mode="MAYA")
    yield 5.0
    h.window().workspace = bpy.data.workspaces["Layout"]
    yield 1.0
    addon_utils.enable(L.LAUNCHER, default_set=True, handle_error=None)
    yield 3.0
    h.key("ESC", 800, 450)  # M2 の初回設定の画面は使わず、operator で作る
    yield 1.0
    before = spaces()
    h.check("Maya-style" in before, "Maya モードで Maya-style がある")
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.workspace_launcher.create_profiles()
    yield from settle()

    yield from go("Maya")
    key = L.module("engine").WORKSPACE_KEY
    h.check(spaces() == before, f"Maya-style は増えない {spaces()}")
    h.check(h.window().workspace.name == "Maya-style"
            and h.window().workspace.get(key) == L.profile_id("Maya"), "前からの Maya-style を割り当てて開く")
    for name in ("Nemo", "Maya", "Nemo", "Maya", "Nemo"):
        yield from go(name)
        h.check(not L.module("store").load()["restart"], f"{name}: 残留なし")
    h.check(addon_utils.check(L.NEMO)[1], "Maya モード中の初回設定の後も Nemo を使える")

    clicks = dict(a.split("=") for a in h.args())
    # 現在の状態 -> クリックで移る先
    for current, target in (("Nemo", "Maya"), ("Maya", "blender"), ("blender", "Nemo")):
        h.check(L.module("store").load()["active"] == L.profile_id(current), f"いまは {current}")
        yield 3.0
        h.screenshot(f"menu_{current}")
        if current.lower() not in clicks:
            yield from go(target)
            continue
        x1, y1, x2, y2 = map(int, clicks[current.lower()].split(","))
        for x, y in ((x1, y1), (x2, y2)):
            h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
            yield 0.8
            h.click(x, y)
            yield 1.0
            if (x, y) == (x1, y1):
                h.screenshot(f"menu_{current}_open")
        yield from settle()
        yield 3.0
        h.check(L.module("store").load()["active"] == L.profile_id(target),
                f"{current} のメニューをクリックして {target} へ切り替わる")


h.run(scenario)
