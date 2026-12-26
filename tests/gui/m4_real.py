"""M4: 実物の 2 つを Analyze し、判定と、元の状態に戻ることを確かめる (WSL_REAL=1)。

引数: fresh = 入れた直後 (Maya モードも Nemo のテーマも未使用)。
      used  = 両方を使った後。
      どちらも 2 つが "Customizes Workspace" になり、付属の Node Wrangler と Rigify はならない。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L


def analyze(expected, addons=(L.MAYA, L.NEMO)):
    engine, store = L.module("engine"), L.module("store")
    appearance, footprint = L.module("appearance"), L.module("footprint")
    for addon in addons:
        name = addon.rsplit(".", 1)[-1]
        was, look, counts = engine.is_loaded(addon), appearance.capture(), footprint.counts()
        out = []
        engine.request_analysis(addon, lambda *v: out.append(v))
        for _ in range(150):
            yield 0.2
            if out:
                break
        data = store.load()
        h.log(name, "loaded", was, "reasons", out and out[0][0], "workspaces", out and out[0][1])
        h.check(out and out[0][0] is not None and bool(out[0][0]) is expected,
                f"{name}: 判定は {expected}")
        left = [a for a in data["restart"] if a in (L.MAYA, L.NEMO)]  # 付属は残ることがある
        h.log(name, "restart", list(data["restart"]))
        h.check(not data["error"] and not left, f"{name}: エラーと残留がない {data['error']}")
        h.check(engine.is_loaded(addon) == was and appearance.capture() == look
                and footprint.counts() == counts, f"{name}: 有効・見た目・キー数が元のまま")


BUNDLED = ("node_wrangler", "rigify")


def bundled():
    for addon in BUNDLED:
        addon_utils.enable(addon, default_set=True, handle_error=None)
    yield 1.0
    yield from analyze(False, BUNDLED)


def scenario():
    yield 1.0
    if h.args()[0] == "fresh":
        for mod in (L.LAUNCHER, L.MAYA, L.NEMO):
            addon_utils.enable(mod, default_set=True, handle_error=None)
        yield 3.0
        h.key("ESC", 800, 450)
        yield 1.0
        yield from analyze(True)
        yield from bundled()
        return
    L.install()
    yield from L.started()
    yield 1.0
    yield from L.switch("Nemo")
    yield 1.0
    h.key("RET")
    yield 8.0
    yield from L.switch("Maya")
    yield 3.0
    h.key("ESC", 800, 450)
    yield 1.0
    yield from L.switch("blender")
    yield 3.0
    yield from analyze(True)          # 2 つとも外れている状態
    yield from L.switch("Maya")
    yield 3.0
    yield from analyze(True)          # Maya を使っている状態
    yield from L.switch("Nemo")
    yield 3.0
    yield from analyze(True)          # Nemo を使っている状態
    yield from bundled()
    yield from L.switch("Nemo")
    yield 3.0
    h.check(not L.module("store").load()["error"], "Analyze の後も切り替えられる")
    h.screenshot("m4_real_nemo")
    yield from L.switch("Maya")
    yield 3.0
    h.check(not L.module("store").load()["error"], "Analyze の後も切り替えられる (2)")
    h.screenshot("m4_real_maya")


h.run(scenario)
