"""実物のアドオンでの確認。WSL_REAL=1 で実行する。引数は v34 / v6。

v34: 単独時のキーの動作を記録 → 往復 (Edit Mode、再生中、レイヤーのあるコンポ) → 同じ動作かを比べる。
v6 : 単独のプロセスでの有効化時間 (引数 2 つ目に maya / nemo)。
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h

MAYA, NEMO = "bl_ext.user_default.allset", "bl_ext.user_default.nemo_kit"


def enable(mod, default_set=False):
    errors = []
    start = time.perf_counter()
    addon_utils.enable(mod, default_set=default_set, handle_error=errors.append)
    if errors:
        raise errors[0]
    return time.perf_counter() - start


def disable(mod):
    errors = []
    addon_utils.disable(mod, default_set=False, handle_error=errors.append)
    if errors:
        raise errors[0]


def view():
    return max((a for a in h.window().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width)


def ctx():
    a = view()
    region = next(r for r in a.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=h.window(), area=a, region=region)


def probe_key(key):
    """キーを押した結果: (動いたモーダル, 3D Viewport のツール)。モーダルは ESC で抜ける。"""
    a = view()
    x, y = a.x + a.width // 2, a.y + a.height // 2
    h.key(key, x, y)
    yield 0.8
    modals = sorted(m.bl_idname for m in h.window().modal_operators if m and "allset" not in m.bl_idname.lower())
    with ctx():
        tool = bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode)
    result = (modals, tool.idname if tool else None)
    h.key("ESC", x, y)
    yield 0.5
    return result


def probe(keys):
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    yield 0.5
    results = {}
    for k in keys:
        results[k] = yield from probe_key(k)
    return results


def layers():
    return sorted(o.name for o in bpy.context.scene.objects)


def enter_maya():
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.allset.switch_mode(mode="MAYA")


def enter_nemo():
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.nemo_kit.start("EXEC_DEFAULT")  # INVOKE は確認ダイアログが出る


def show(workspace):
    h.window().workspace = bpy.data.workspaces[workspace]


def workspaces():
    return [w.name for w in bpy.data.workspaces]


def v34():
    enable(MAYA, default_set=True)
    yield 3.0
    enter_maya()
    yield 3.0
    maya_ws = h.window().workspace.name
    h.log("Maya の画面:", maya_ws)
    base_maya = yield from probe(("W", "E", "R"))
    h.log("Maya 単独:", base_maya)
    h.screenshot("real_maya_before")
    disable(MAYA)
    yield 1.0
    h.log("Maya を外した後:", h.window().workspace.name, workspaces())

    enable(NEMO, default_set=True)
    yield 1.0
    enter_nemo()
    yield 4.0
    nemo_ws = h.window().workspace.name
    h.check(nemo_ws.startswith("Motion") and bpy.context.scene.name.startswith("Comp"),
            f"Nemo のコンポが開く ({nemo_ws} / {bpy.context.scene.name})")
    for kind in ("SOLID", "TEXT", "RECT"):
        with ctx():
            bpy.ops.nemo_kit.add_layer(kind=kind)
        yield 1.0
        if bpy.context.mode != "OBJECT":
            with ctx():
                bpy.ops.object.mode_set(mode="OBJECT")
    comp_scene = bpy.context.scene.name
    before_layers = layers()
    h.log("Nemo の画面:", nemo_ws, comp_scene, "レイヤー:", before_layers)
    yield 15.0  # アイコンの遅延読み込み
    base_nemo = yield from probe(("V", "W", "F9"))
    h.log("Nemo 単独:", base_nemo)
    h.screenshot("real_nemo_before")

    def switch(to):
        off, on = (NEMO, MAYA) if to == MAYA else (MAYA, NEMO)
        disable(off)
        return enable(on)

    # レイヤーのあるコンポを表示したまま往復 (停止中 3 回、再生中 7 回)
    for i in range(10):
        if i >= 3:
            show(nemo_ws)
            yield 0.3
            with bpy.context.temp_override(window=h.window()):
                if not h.window().screen.is_animation_playing:
                    bpy.ops.screen.animation_play()
            yield 0.5
        t_maya = switch(MAYA)
        yield 1.0
        t_nemo = switch(NEMO)
        yield 1.0
        h.log(f"往復 {i + 1}: Maya {t_maya:.2f}s Nemo {t_nemo:.2f}s",
              "再生中" if h.window().screen.is_animation_playing else "停止")
    with bpy.context.temp_override(window=h.window()):
        if h.window().screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
    show(nemo_ws)
    yield 2.0
    h.check(bpy.context.scene.name == comp_scene and layers() == before_layers, "コンポとレイヤーが残る")

    # V4: load_post なしで Nemo が動くか
    after_nemo = yield from probe(("V", "W", "F9"))
    h.log("往復後の Nemo:", after_nemo)
    with ctx():
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE")
    yield 1.0
    h.check(len(layers()) == len(before_layers) + 1, "往復後もレイヤーを追加できる")
    yield 5.0
    h.screenshot("real_nemo_after")

    # V4 / V3: Maya の画面と Edit Mode
    switch(MAYA)
    yield 1.0
    enter_maya()
    yield 3.0
    h.log("Motion 表示中の switch_mode(MAYA) の後:", h.window().workspace.name)
    show(maya_ws)
    yield 3.0
    h.log("往復後の Maya の画面:", h.window().workspace.name, workspaces())
    after_maya = yield from probe(("W", "E", "R"))
    h.log("往復後の Maya:", after_maya)
    h.screenshot("real_maya_after")
    mesh = next((o for o in bpy.context.scene.objects if o.type == "MESH" and o.name == "Cube"), None)
    if mesh is None:
        with ctx():
            bpy.ops.mesh.primitive_cube_add()
        mesh = bpy.context.object
    bpy.context.view_layer.objects.active = mesh
    with ctx():
        bpy.ops.object.mode_set(mode="EDIT")
    for play in (False, True):
        if play:
            with bpy.context.temp_override(window=h.window()):
                bpy.ops.screen.animation_play()
            yield 0.5
        for _ in range(5):
            switch(NEMO)
            yield 0.8
            switch(MAYA)
            yield 0.8
        h.check(bpy.context.object.mode == "EDIT", f"Edit Mode の 5 往復 (再生={play}) 後も Edit Mode")
        h.log("再生状態:", h.window().screen.is_animation_playing)
    h.screenshot("real_maya_edit")
    h.check(after_nemo == base_nemo, "往復後の Nemo の V / W / F9 が単独時と同じ")
    h.check(after_maya == base_maya, "往復後の Maya の W / E / R が単独時と同じ")


def v6():
    mod = {"maya": MAYA, "nemo": NEMO}[h.args()[1]]
    first = enable(mod, default_set=True)
    yield 2.0
    disable(mod)
    yield 1.0
    second = enable(mod)
    h.log(f"{h.args()[1]}: 初回 {first:.2f}s 2 回目 {second:.2f}s")


def nemo_solo():
    """Nemo だけで、無効化→有効化の有無で例外の出方が変わるかを記録する。"""
    enable(NEMO, default_set=True)
    yield 1.0
    h.log("MARK 開始")
    enter_nemo()
    yield 10.0
    h.log("MARK 無効/有効")
    disable(NEMO)
    yield 1.0
    enable(NEMO)
    yield 10.0
    h.log("MARK 終了")


h.run({"v34": v34, "v6": v6, "solo": nemo_solo}[h.args()[0]])
