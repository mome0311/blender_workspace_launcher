"""M2: 初回設定の案内は、本拡張を有効にした直後の 1 回だけ。"""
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
    startup.begin()  # 次の起動に当たる
    startup.open_dialog = original
    h.check(opened == [], f"Esc で閉じた後は出さない {opened}")


h.run(scenario)
