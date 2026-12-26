"""M3.5 (1): メニューの入口はステータスバーの左端の同じ位置。WSL_REAL=1 で実行する。

引数 (任意): 開いたメニューの項目の位置 "blender=x,y maya=x,y nemo=x,y"。
指定すると、左下をクリックして開いたメニューから切り替える。なければ画像を撮るだけ。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L

BUTTON = (14, 12)  # 1600px (80 単位) ではアイコンだけ


def click(x, y):
    h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.8
    h.click(x, y)
    yield 1.0


def entries():
    """ステータスバーに足してある描画関数の中の、本拡張のもの。(数, 先頭か)"""
    funcs = bpy.types.STATUSBAR_HT_header.draw._draw_funcs
    ours = [f for f in funcs if f.__name__ == "draw_statusbar"]
    return len(ours), funcs[0] in ours


def scenario():
    yield 1.0
    L.install()
    yield from L.started()
    yield 2.0
    items = {k: tuple(map(int, v.split(","))) for k, v in (a.split("=") for a in h.args())}
    for step, name in enumerate(("Maya", "Nemo", "Maya", "blender")):
        if name.lower() in items:
            yield from click(*BUTTON)
            yield from click(*items[name.lower()])
            for _ in range(150):
                yield 0.1
                if not L.module("engine").busy_switching():
                    break
            yield 2.0
            h.check(L.module("store").load()["active"] == L.profile_id(name),
                    f"左下のメニューから {name} に切り替わる")
        else:
            yield from L.switch(name)
            yield 2.0
        if name == "Nemo" and step == 1:
            h.key("RET")  # Nemo の初回の確認ダイアログ
            yield 8.0
        h.check(entries() == (1, True), f"{name}: 入口は先頭に 1 つ")
        h.screenshot(f"m35_entry_{name}")
    yield from click(*BUTTON)
    h.screenshot("m35_entry_menu")
    h.key("ESC", 800, 450)
    yield 1.0
    # ステータスバーを切った画面では、トップバー右側に出る
    h.window().screen.show_statusbar = False
    L.module("engine").redraw()
    yield 1.5
    h.screenshot("m35_entry_topbar")
    h.window().screen.show_statusbar = True
    bpy.context.preferences.view.ui_scale = 0.8  # 100 単位になり、名前も出る
    yield 1.5
    h.screenshot("m35_entry_wide")


h.run(scenario)
