"""M2: 起動時の選択と初回設定 (実物、WSL_REAL=1)。引数: prep / first / esc / always / auto / blend。

同じ WSL_USER_RESOURCES で順に実行する。blend は WSL_BLEND を指定する。
画面の座標は 1600x900 の固定ウィンドウで、中央に出たダイアログと一覧の画面のもの。
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L

CREATE = (745, 449) if bpy.app.version >= (5, 3) else (735, 411)
# 中央の一覧の画面の行 (Xvfb では Splash の絵を撮れないので、起動時もこの画面になる)
ROWS = ("Maya", "Nemo", "blender")
FIRST_ROW = {"work": 295, "start": 307}  # 作業中 (初回設定の直後) と起動時
ALWAYS = (800, 224)


def nemo_state():
    """Nemo の確認画面の Create で上書きされうる値と、ユーザーが変えた見た目。"""
    prefs = bpy.context.preferences
    return {"after_keys": prefs.addons[L.NEMO].preferences.after_keys,
            "wire": [round(v, 2) for v in prefs.themes[0].view_3d.wire],
            "font": prefs.view.font_path_ui}


def entered():
    return next(p["entered"] for p in data()["profiles"] if p["name"] == "Nemo")


def startup_hash():
    path = os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend")
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def shot(name):
    h.redraw()
    yield 1.0
    h.screenshot(name)


STATE = os.path.join(os.environ.get("WSL_USER_RESOURCES", "."), "nemo_state.json")


def data():
    return L.module("store").load()


def loaded():
    engine = L.module("engine")
    return [name for name, mod in (("Maya", L.MAYA), ("Nemo", L.NEMO)) if engine.is_loaded(mod)]


def settle():
    for _ in range(200):
        yield 0.1
        if not L.module("engine").busy_switching():
            break


def press(x, y):
    """ポップアップのボタンは、移動が処理されてから押す。"""
    w = h.window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.5
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.2


def list_x():
    """一覧の中央。起動時に Splash を撮れないと、Splash の右に出る。"""
    shown = L.module("screen")._screen
    return int(shown.center_x) if shown else 800


def choose(name, always=False, screen="start"):
    if always:
        yield from press(list_x() + ALWAYS[0] - 800, ALWAYS[1])
        yield 1.0
    y = FIRST_ROW[screen] - ROWS.index(name) * 23
    x = list_x()
    w = h.window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.8
    yield from shot("m2_selected_" + name)
    yield from press(x, y)
    yield 2.0
    yield from settle()


def tool():
    a = h.area()
    region = next(r for r in a.regions if r.type == "WINDOW")
    with bpy.context.temp_override(window=h.window(), area=a, region=region):
        found = bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode)
    return found.idname if found else None


def check_profile(name, workspace):
    h.log("状態:", data()["active"], loaded(), h.window().workspace.name, data()["error"])
    h.check(not data()["error"], f"{name}: エラーなし")
    h.check(data()["active"] == L.profile_id(name), f"{name} で始まる")
    h.check(loaded() == ([] if name == "blender" else [name]), f"読み込みは {name} の分だけ")
    if workspace:
        h.check(h.window().workspace.name.startswith(workspace), f"ワークスペースは {workspace}")


def scenario():
    phase = h.args()[0]
    if phase == "prep":
        yield 1.0
        for mod in (L.MAYA, L.NEMO):
            addon_utils.enable(mod, default_set=True, handle_error=None)
        yield 3.0
        h.key("ESC", 800, 450)
        yield 1.0
        L.save_prefs()
        bpy.ops.wm.save_homefile()
        return

    yield 4.0
    before = startup_hash()
    if phase == "first":
        h.key("ESC")  # Splash と Maya の Welcome
        yield 1.0
        addon_utils.enable(L.LAUNCHER, default_set=True, handle_error=None)
        yield 3.0
        yield from shot("m2_setup")
        yield from press(*CREATE)
        yield 3.0
        yield from settle()
        yield 2.0
        h.check([p["name"] for p in data()["profiles"]] == ["Maya", "Nemo"], "Maya / Nemo の Profile ができる")
        check_profile("blender", None)
        yield from shot("m2_choose")
        yield from choose("Maya", screen="work")
        yield 5.0
        yield from shot("m2_maya")
        check_profile("Maya", "Maya-style")
        h.key("ESC")  # Welcome が出ていれば閉じる
        yield 1.0
        results = []
        for key, expected in (("W", "move"), ("E", "rotate"), ("R", "scale")):
            h.key(key)
            yield 1.0
            results.append((key, tool()))
            h.check(expected in (tool() or ""), f"Maya の {key} で {expected} ({tool()})")
        bpy.ops.wm.save_as_mainfile(
            filepath=os.path.join(os.environ["WSL_USER_RESOURCES"], "maya.blend"), copy=True)
        L.save_prefs()
    elif phase == "prefs":
        h.key("ESC")
        yield 1.0
        bpy.ops.screen.userpref_show()
        yield 2.0
        addon_utils.enable(L.LAUNCHER, default_set=True, handle_error=None)
        yield 3.0
        yield from shot("m2_prefs_setup")
        dialog = bpy.context.window_manager.windows[-1]
        h.check(dialog.screen.is_temporary, "Preferences ウィンドウが開いている")
        for _ in range(2):  # Create、続けて一覧の画面で Enter (Blender のまま)
            x, y = dialog.width // 2, dialog.height // 2
            for value in ("PRESS", "RELEASE"):
                dialog.event_simulate(type="RET", value=value, x=x, y=y)
            yield 4.0
            yield from settle()
            yield from shot("m2_prefs_next")
        h.check([p["name"] for p in data()["profiles"]] == ["Maya", "Nemo"], "Preferences から有効にしても作れる")
        check_profile("blender", None)
    elif phase == "esc":
        yield from shot("m2_splash")  # Splash の上に一覧の画面が出ている
        h.key("ESC", 800, 450)
        yield 3.0
        check_profile("blender", None)
        h.check(data()["on_startup"] == "ask", "Esc では何も変えない")
    elif phase == "always":
        yield from choose("Nemo", always=True)
        yield 3.0
        yield from shot("m2_nemo_confirm")
        h.key("RET", 800, 450)  # Nemo 自身の確認画面
        yield 5.0
        yield from shot("m2_nemo")
        check_profile("Nemo", "Motion")
        h.check(data()["on_startup"] == L.profile_id("Nemo"), "Always Start with This が保存される")
        h.check(entered(), "一度作ったことが保存される")
        # 次の起動で残ることを見るため、キー設定と見た目を変える
        bpy.context.preferences.addons[L.NEMO].preferences.after_keys = False
        bpy.context.preferences.themes[0].view_3d.wire = (1.0, 0.0, 0.0)
        with open(STATE, "w") as f:
            json.dump(nemo_state(), f)
        L.save_prefs()
    elif phase == "auto":
        yield from settle()
        yield 3.0
        yield 5.0
        yield from shot("m2_auto")
        check_profile("Nemo", "Motion")  # キーは押していないので、確認画面なしで開いている
        with open(STATE) as f:
            saved = json.load(f)
        h.check(nemo_state() == saved and not saved["after_keys"],
                f"Nemo のキー設定と見た目が残る {nemo_state()}")
    elif phase == "blend":
        yield from settle()
        yield 3.0
        yield from shot("m2_blend")
        h.log("開いた .blend:", bpy.data.filepath)
        check_profile("Maya", None)
    h.check(startup_hash() == before, "startup.blend は変わらない")


h.run(scenario, close_splash=False)
