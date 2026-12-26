"""初回設定の案内 (実物、WSL_REAL=1)。同じ案内は繰り返さず、後から既知のアドオンを入れたら 1 回出す。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import harness as h
import launcher as L


def scenario():
    yield 1.0
    addon_utils.enable(L.LAUNCHER, default_set=True, handle_error=None)
    yield from L.started()
    yield 2.0
    h.check(L.module("store").load()["setup_done"], "有効にした直後に案内を出したことを保存する")
    h.screenshot("m2_once")
    h.key("ESC", 800, 450)
    yield 1.0
    startup = L.module("startup")
    opened = []
    original, startup.open_dialog = startup.open_dialog, opened.append

    def next_start():
        del opened[:]
        startup.begin(True)  # 次の起動に当たる
        return list(opened)

    h.check(next_start() == [], "Esc で閉じた後は出さない")
    addon_utils.enable(L.MAYA, default_set=True, handle_error=None)
    yield 2.0
    h.check(next_start() == ["setup"], "後からアドオンを入れると、次の起動で 1 回出る")
    h.check(next_start() == [], "その次は出さない")
    startup.open_dialog = original
    h.key("ESC", 800, 450)  # Maya の Welcome
    yield 1.0
    h.click(14, 12)
    yield 1.0
    h.screenshot("m2_once_menu")


h.run(scenario)
