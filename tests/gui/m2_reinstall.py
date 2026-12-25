"""M2: 本拡張を入れ直しても、Nemo に誤った Restart Required が付かない (実物、WSL_REAL=1)。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L


def go(name):
    yield from L.switch(name)
    yield 3.0
    if name == "Nemo":
        h.key("RET", 800, 450)  # Nemo の確認ダイアログ
        yield 6.0


def scenario():
    yield 1.0
    for attempt in ("1 回目", "入れ直した後"):
        L.install(enter=("Nemo",))
        yield from L.started()
        yield 2.0
        h.key("ESC", 800, 450)
        yield 1.0
        for name in ("Nemo", "blender", "Nemo", "blender"):
            yield from go(name)
        data = L.module("store").load()
        h.check(not data["restart"], f"{attempt}: 残留の報告がない {data['restart']}")
        if attempt == "1 回目":
            addon_utils.disable(L.LAUNCHER, default_set=True)
            yield 4.0


h.run(scenario)
