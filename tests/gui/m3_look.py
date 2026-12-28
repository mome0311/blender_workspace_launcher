"""M3: プロファイル別の見た目の保持、基準の取り直し、startup.blend の検知と復元 (実物、WSL_REAL=1)。

引数: prep / check / overwrite / menu / restore / after [座標]。同じ WSL_USER_RESOURCES で順に実行する。
restore の座標は "button=x,y ok=x,y" (起動時の画面の Restore Startup File… と、確認画面の Restore)、
menu の座標は "item=x,y ok=x,y" (メニューの項目と、確認画面の Restore)。
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L

WIRE = {"Maya": (1.0, 0.0, 0.0), "Nemo": (0.0, 1.0, 0.0), "blender": (0.0, 0.0, 1.0)}


def theme():
    return bpy.context.preferences.themes[0].view_3d


def color(value):
    return tuple(round(v, 2) for v in value)


def data():
    return L.module("store").load()


def startup_hash():
    with open(os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def note(name, value=None):
    path = os.path.join(os.environ["WSL_USER_RESOURCES"], name)
    if value is None:
        with open(path) as f:
            return f.read()
    with open(path, "w") as f:
        f.write(value)


def shot(name):
    h.redraw()
    yield 1.0
    h.screenshot(name)


def press(x, y):
    w = h.window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.5
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.3
    yield 1.5


def looks():
    """切り替えながら、各プロファイルのワイヤー色を確かめる。"""
    for name, expected in WIRE.items():
        yield from L.switch(name)
        yield 1.0
        h.check(color(theme().wire) == expected, f"{name} の見た目 {color(theme().wire)}")


def scenario():
    yield 1.0
    phase = h.args()[0]
    if phase == "prep":
        h.key("ESC", 800, 450)
        bpy.ops.wm.save_homefile()  # 利用者の起動ファイル
        L.install(enter=())
        yield from L.started()
        yield 1.0
        h.key("ESC", 800, 450)
        yield 1.0
        for name, wire in WIRE.items():
            yield from L.switch(name)
            yield 1.0
            theme().wire = wire
        yield from L.switch("Maya")
        note("original", startup_hash())
        L.save_prefs()
        return

    yield from L.started()
    yield 3.0
    if phase == "check":
        h.key("ESC", 800, 450)
        yield 1.0
        h.check(data()["active"] == L.profile_id("Maya") and color(theme().wire) == WIRE["Maya"],
                "再起動後も Maya の見た目")
        yield from looks()

        # 基準を取り直す: Blender の見た目を変えて基準にする
        vertex = color(theme().vertex)
        theme().wire = (1.0, 1.0, 0.0)
        theme().vertex = (0.0, 1.0, 1.0)
        bpy.ops.workspace_launcher.set_base_look()
        h.check(data()["blender_appearance"] == {}, "Blender は基準と同じになる")
        yield from L.switch("Maya")
        yield 1.0
        h.check(color(theme().wire) == WIRE["Maya"], "Maya は変えた色を保つ")
        h.check(color(theme().vertex) == (0.0, 1.0, 1.0) != vertex, "変えていない項目は新しい基準に従う")
        yield from L.switch("blender")
        yield 1.0
        h.check(color(theme().wire) == (1.0, 1.0, 0.0), "Blender は新しい基準")
        L.save_prefs()
    elif phase == "overwrite":  # 他のアドオンが起動ファイルを保存した状態を作る
        h.key("ESC", 800, 450)
        yield 1.0
        h.check(not data()["startup_changed"], "ここまでは変更なし")
        bpy.data.objects["Cube"].name = "Overwritten"
        bpy.ops.wm.save_homefile()
        d = data()
        d["on_startup"] = "ask"
        L.module("store").save(d)
        L.save_prefs()
    elif phase == "menu":  # 選択画面を閉じた後も、左下のメニューから戻せる。その後もう一度上書きする
        h.key("ESC", 800, 450)  # 選択画面
        yield 1.0
        h.check(L.module("store").summary()["startup_changed"], "Cancel の後もメニューに出す")
        h.key("ESC", 800, 450)  # Splash
        yield 1.0
        yield from press(14, 12)
        yield from shot("m3_menu_restore")
        clicks = {k: tuple(map(int, v.split(","))) for k, v in (a.split("=") for a in h.args()[1:])}
        if not clicks:
            return
        yield from press(*clicks["item"])
        yield from shot("m3_menu_confirm")
        yield from press(*clicks["ok"])
        h.check(startup_hash() == note("original") and not data()["startup_changed"],
                "メニューから復元できる")
        bpy.data.objects["Overwritten" if "Overwritten" in bpy.data.objects else "Cube"].name = "Overwritten"
        bpy.ops.wm.save_homefile()
        L.save_prefs()
    elif phase == "restore":
        yield from shot("m3_choose_changed")
        h.check(data()["startup_changed"] and "Overwritten" in bpy.data.objects, "上書きを検知する")
        clicks = {k: tuple(map(int, v.split(","))) for k, v in (a.split("=") for a in h.args()[1:])}
        if not clicks:
            return
        # 座標は一覧が中央にあるときの値。Splash の右に出たときは、その分ずらす
        shown = L.module("screen")._screen
        shift = int(shown.center_x) - 800 if shown else 0   # 確認画面もポインタに付いて動く
        x, y = clicks["button"]
        yield from press(x + shift, y)
        yield from shot("m3_restore_confirm")
        x, y = clicks["ok"]
        yield from press(x + shift, y)
        h.check(startup_hash() == note("original"), "元の startup.blend に戻る")
        startup_file = L.module("startup_file")
        h.check(len(startup_file.backups()) >= 2, f"復元前の現物も残る ({len(startup_file.backups())} 件)")
        h.key("ESC", 800, 450)
        L.save_prefs()
    elif phase == "after":
        yield from shot("m3_choose_restored")
        h.check("Cube" in bpy.data.objects and not data()["startup_changed"], "戻した起動ファイルで始まる")
        h.check(startup_hash() == note("original"), "startup.blend は変わらない")
        h.key("ESC", 800, 450)
        yield 1.0
        with bpy.context.temp_override(window=h.window()):
            bpy.ops.preferences.addon_show(module=L.LAUNCHER)
        yield 3.0
        prefs = next(w for w in bpy.context.window_manager.windows if w.screen.is_temporary)
        x, y = prefs.width // 2, prefs.height // 2
        for _ in range(20):
            prefs.event_simulate(type="WHEELDOWNMOUSE", value="PRESS", x=x, y=y)
        yield from shot("m3_preferences")


h.run(scenario, close_splash=False)
