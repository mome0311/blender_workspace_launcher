"""M2: タブでの切替と代表キー (実物、WSL_REAL=1)。引数: solo_maya / solo_nemo / launcher。

solo_* はアドオン単独でのキーの結果を WSL_OUT に記録し、launcher はそれと比べる。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L
from bpy_extras import anim_utils

CENTER = (800, 450)
TABS = {"Maya-style": (428, 886), "Motion": (300, 886)}


def area(kind):
    found = [a for a in h.window().screen.areas if a.type == kind]
    return max(found, key=lambda a: a.width * a.height)


def ctx(kind="VIEW_3D"):
    a = area(kind)
    region = next(r for r in a.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=h.window(), area=a, region=region)


def middle(kind):
    a = area(kind)
    return a.x + a.width // 2, a.y + a.height // 2


def tool():
    with ctx():
        found = bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode)
    return found.idname if found else None


def press_tool(key):
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    yield 0.5
    h.key(key, *middle("VIEW_3D"))
    yield 1.0
    return tool()


def probe_maya():
    result = {}
    for key in ("W", "E", "R"):
        result[key] = yield from press_tool(key)
    return result


def handles(obj):
    animation = obj.animation_data
    bag = anim_utils.action_get_channelbag_for_slot(animation.action, animation.action_slot)
    return [[p.interpolation, round(p.handle_left.x, 2), round(p.handle_right.x, 2)]
            for curve in bag.fcurves for p in curve.keyframe_points]


def probe_nemo():
    result = {}
    for key in ("V", "W"):
        result[key] = yield from press_tool(key)
    with ctx():
        bpy.ops.nemo_kit.add_layer(kind="SOLID")
    yield 1.0
    obj = bpy.context.view_layer.objects.active
    for frame, x in ((1, 0.0), (25, 1.0)):
        obj.location.x = x
        obj.keyframe_insert("location", frame=frame)
    yield 1.0
    before = handles(obj)
    h.key("F9", *middle("DOPESHEET_EDITOR"))
    yield 1.5
    after = handles(obj)
    h.check(before != after, f"F9 でキーの補間が変わる ({before[0]} → {after[0]})")
    result["F9"] = after[:2]
    return result


def record(name, value=None):
    path = os.path.join(h.OUT, f"m2_solo_{name}.json")
    if value is None:
        with open(path) as f:
            return json.load(f)
    with open(path, "w") as f:
        json.dump(value, f)
    h.log(name, "単独:", value)


def click_tab(prefix):
    """タブは Layout / Maya-style / Motion の 3 つだけにしてある (並びは固定)。"""
    w, (x, y) = h.window(), TABS[prefix]
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.5
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.2
    yield 3.0
    for _ in range(100):
        if not L.module("engine").busy_switching():
            break
        yield 0.1


def only_three_tabs():
    keep = ("Layout", "Maya-style", "Motion")
    bpy.data.batch_remove([w for w in bpy.data.workspaces if w.name not in keep])
    h.redraw()
    yield 1.0
    h.screenshot("m2_tabs")


def check_tab(prefix, name):
    """Blender プロファイルからタブを押す (Maya の画面にはタブがない)。"""
    yield from L.switch("blender")
    yield 3.0
    h.check(h.window().workspace.name == "Layout", "Blender プロファイルは Layout を表示する")
    yield from click_tab(prefix)
    data = L.module("store").load()
    h.log("状態:", h.window().workspace.name, data["active"], data["error"])
    h.check(h.window().workspace.name.startswith(prefix), f"{prefix} のタブが表示される")
    h.check(data["active"] == L.profile_id(name) and not data["error"], f"{prefix} タブで {name} に切り替わる")
    loaded = [m for m in (L.MAYA, L.NEMO) if L.module("engine").is_loaded(m)]
    h.check(loaded == [L.MAYA if name == "Maya" else L.NEMO], f"読み込みは {name} だけ")


def scenario():
    yield 1.0
    phase = h.args()[0]
    if phase == "solo_maya":
        addon_utils.enable(L.MAYA, default_set=True, handle_error=None)
        yield 3.0
        h.key("ESC", *CENTER)
        yield 1.0
        with bpy.context.temp_override(window=h.window()):
            bpy.ops.allset.switch_mode(mode="MAYA")
        yield 3.0
        record("maya", (yield from probe_maya()))
        return
    if phase == "solo_nemo":
        addon_utils.enable(L.NEMO, default_set=True, handle_error=None)
        yield 2.0
        with bpy.context.temp_override(window=h.window()):
            bpy.ops.nemo_kit.start("EXEC_DEFAULT")
        yield 8.0
        record("nemo", (yield from probe_nemo()))
        return

    L.install()
    yield from L.started()
    yield 2.0
    h.key("ESC", *CENTER)
    yield 1.0
    for name in ("Maya", "Nemo", "blender"):
        yield from L.switch(name)
        yield 3.0
        if name == "Nemo":
            h.key("RET", *CENTER)  # Nemo 自身の確認画面
            yield 6.0
    h.log("ワークスペース:", [(w.name, w.get("workspace_launcher_profile", "")[:6])
                         for w in bpy.data.workspaces if "workspace_launcher_profile" in w])

    yield from only_three_tabs()
    for attempt in ("作成直後", "保存して開き直した後"):
        h.log("==", attempt)
        yield from check_tab("Motion", "Nemo")
        yield from check_tab("Maya-style", "Maya")
        h.key("ESC", *CENTER)
        yield 1.0
        maya = yield from probe_maya()
        h.check(maya == record("maya"), f"Maya の W / E / R が単独時と同じ {maya}")
        yield from check_tab("Motion", "Nemo")
        yield 8.0
        nemo = yield from probe_nemo()
        h.check(nemo == record("nemo"), f"Nemo の V / W / F9 が単独時と同じ {nemo}")
        h.screenshot("m2_tabs_nemo")
        if attempt == "作成直後":
            path = os.path.join(bpy.app.tempdir, "m2_tabs.blend")
            bpy.ops.wm.save_as_mainfile(filepath=path)
            bpy.ops.wm.read_homefile(app_template="")
            yield 3.0
            yield from L.switch("blender")
            bpy.ops.wm.open_mainfile(filepath=path)
            yield 6.0


h.run(scenario)
