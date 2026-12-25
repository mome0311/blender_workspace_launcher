"""M1: 実物で Maya / Nemo / Blender を 10 往復する。WSL_REAL=1 で実行する。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h
import launcher as L

SHARED = "wl_mock_shared"


def appearance():
    return L.module("appearance").capture()


def workspaces():
    return sorted(w.name for w in bpy.data.workspaces)


def flag(addon):
    """アドオンの設定のうち、表示される bool を 1 つ選ぶ。"""
    prefs = bpy.context.preferences.addons[addon].preferences
    name = next(p.identifier for p in prefs.bl_rna.properties
                if p.type == "BOOLEAN" and not p.is_hidden and not p.is_array and not p.is_readonly)
    return prefs, name


def go(name):
    yield from L.switch(name)
    yield 2.0


def scenario():
    L.install()
    addon_utils.enable(SHARED, default_set=True)
    yield 1.0
    yield from go("blender")
    yield from go("Maya")
    yield 4.0
    base = appearance()
    h.screenshot("m1_maya_first")
    yield from go("Nemo")
    h.key("RET")  # Nemo の確認ダイアログ (Créer)
    yield 10.0
    h.check(h.window().workspace.name.startswith("Motion"), "enter_operator で Motion が開く")
    look = appearance()
    changed = sorted(k for k in look if look[k] != base[k])
    h.check("system.use_region_overlap" in changed and "view.font_path_ui" in changed,
            f"Nemo の見た目が適用される ({len(changed)} 項目)")
    bpy.types.Scene.wl_probe = bpy.props.IntProperty()
    bpy.context.scene.wl_probe = 7
    scene = bpy.context.scene.name
    flags = {}
    for addon, name in ((L.NEMO, "Nemo"), (L.MAYA, "Maya")):
        yield from go(name)
        prefs, prop = flag(addon)
        setattr(prefs, prop, not getattr(prefs, prop))
        flags[addon] = (prop, getattr(prefs, prop))
    spaces = workspaces()
    h.log("ワークスペース:", spaces, "設定:", flags)
    counts = {}
    footprint = L.module("footprint")
    for i in range(10):
        for name in ("Maya", "Nemo", "blender"):
            yield from go(name)
            now = appearance()
            want = look if name == "Nemo" else base
            diff = [k for k in now if now[k] != want[k]]
            if diff:
                h.check(False, f"{i + 1} {name}: 見た目が違う {diff[:5]}")
            if workspaces() != spaces:
                h.check(False, f"{i + 1} {name}: ワークスペースが変わった {workspaces()}")
            count = json.loads(footprint.counts())
            counts.setdefault(name, []).append(count)
    for name, values in counts.items():
        h.log(name, "1 回目", values[0], "2 回目", values[1], "10 回目", values[-1])
        h.check(all(v == values[1] for v in values[1:]), f"{name}: 2 回目以降ハンドラとキーが増えない")
    data = L.module("store").load()
    h.check(not data["restart"], f"残留なし {data['restart']}")
    for addon, name in ((L.NEMO, "Nemo"), (L.MAYA, "Maya")):
        yield from go(name)
        prefs, _ = flag(addon)
        prop, value = flags[addon]
        h.check(getattr(prefs, prop) == value, f"{name} の設定 {prop} が残る")
    h.check(bpy.data.scenes[scene].wl_probe == 7, "シーンのプロパティが残る")
    h.check(addon_utils.check(SHARED)[1], "Shared のアドオンは有効なまま")
    yield 3.0
    h.screenshot("m1_maya_after")
    h.key("W", ctrl=True, alt=True, shift=True)
    yield 1.0
    h.screenshot("m1_maya_menu")
    h.key("ESC")
    yield 0.5
    yield from go("Nemo")
    yield 15.0
    h.screenshot("m1_nemo_after")


h.run(scenario)
