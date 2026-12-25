"""M2: レンダー中の中止、割当と Auto Switch、メニューと Preferences の表示。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L


def state():
    engine = L.module("engine")
    data = L.module("store").load()
    return data, [m for m in (L.MAYA, L.NEMO) if engine.is_loaded(m)]


def settle():
    for _ in range(150):
        yield 0.1
        if not L.module("engine").busy_switching():
            break


def click(x, y):
    w = h.window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.5
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.3


def scenario():
    yield 1.0
    L.install(enter=())
    yield from L.started()
    yield 2.0
    yield from L.switch("Maya")
    yield 1.0

    # レンダー中の切替は、アドオンを変えずに 5 秒で中止する
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 100000
    scene.cycles.use_adaptive_sampling = False
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.render.render("INVOKE_DEFAULT")
    yield 2.0
    h.check(bpy.app.is_job_running("RENDER"), "レンダー中")
    before = state()[1]
    L.module("engine").request(L.profile_id("Nemo"))
    yield 3.0
    h.check(L.module("engine").busy_switching() and state()[1] == before, "3 秒の時点では待っている")
    yield 5.0
    data, loaded = state()
    h.check(bpy.app.is_job_running("RENDER"), "レンダーは続いている")
    h.check(not L.module("engine").busy_switching(), "要求は中止された")
    h.check(data["active"] == L.profile_id("Maya") and loaded == before, "アドオンは変わらない")
    h.check(data["error"] == "Finish the current operation first", data["error"])
    h.screenshot("m2_render_abort")
    for window in bpy.context.window_manager.windows:
        x, y = window.width // 2, window.height // 2
        for value in ("PRESS", "RELEASE"):
            window.event_simulate(type="ESC", value=value, x=x, y=y)
    for _ in range(100):
        yield 0.2
        if not bpy.app.is_job_running("RENDER"):
            break
    for window in list(bpy.context.window_manager.windows)[1:]:
        with bpy.context.temp_override(window=window):
            bpy.ops.wm.window_close()
    yield 1.0

    # 割当と Auto Switch
    yield from L.switch("blender")
    yield 1.0
    spaces = bpy.data.workspaces
    with bpy.context.temp_override(window=h.window()):
        h.window().workspace = spaces["Modeling"]
    yield 1.0
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.workspace_launcher.assign(profile=L.profile_id("Nemo"))
    h.window().workspace = spaces["Layout"]
    yield 1.5
    h.window().workspace = spaces["Modeling"]
    yield 1.5
    yield from settle()
    h.check(state()[0]["active"] == L.profile_id("Nemo"), "割り当てたワークスペースで切り替わる")
    bpy.ops.workspace_launcher.auto_switch()
    yield from L.switch("blender")
    yield 1.0
    h.window().workspace = spaces["Layout"]
    yield 1.5
    h.window().workspace = spaces["Modeling"]
    yield 2.0
    h.check(state()[0]["active"] == "blender", "Auto Switch を切ると切り替わらない")
    bpy.ops.workspace_launcher.auto_switch()

    # 増えたワークスペースには、今のプロファイルを割り当てる
    h.window().workspace = spaces["Layout"]  # 割当のないものを複製する (割当は複製に引き継がれる)
    yield 1.5
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.workspace.duplicate()
    yield 1.5
    h.check(h.window().workspace.get("workspace_launcher_profile") == "blender",
            f"複製したワークスペースに割り当てる ({h.window().workspace.name})")

    h.window().workspace = spaces["Layout"]
    yield 2.0
    # メニュー (右上)。位置は m2_menu.png で確認する
    yield from click(1555, 886)
    yield 1.0
    h.screenshot("m2_menu")
    h.key("ESC", 800, 450)
    yield 1.0
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.preferences.addon_show(module=L.LAUNCHER)
    yield 2.0
    h.screenshot("m2_preferences")


h.run(scenario)
