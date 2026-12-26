"""M3.5 (3): 起動時の画面 (実物、WSL_REAL=1)。同じ WSL_USER_RESOURCES で順に実行する。

引数: 段階 [座標]
  prep            プロファイルを作り、On Startup を Ask にして保存する
  first           絵がない初回。標準の Splash から絵を保存する
  show            帯とパネル。画像を撮り、Esc で閉じる
  close at=X,Y    その位置 (New File の General、Open…) を押すと、帯が残らない
  pick x=X y0=Y step=DY name=NAME [right=DX] [always=X,Y]
                  行を移動して明るくなる行を確かめ、NAME の行を押す
  nosplash / off  Splash を切って保存し、次の起動で中央の画面になる
screen.screenshot は Xvfb で黒くなるので、撮影だけ X 側の撮影に差し替える。
"""
import importlib
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L

phase = h.args()[0]
options = dict(a.split("=") for a in h.args()[1:])


def grab(window, target):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    subprocess.run(["python3", "-c", h._GRAB, target], env=env, check=True)


restored = []  # 抑止を戻した直後の (show_splash, is_dirty)
if phase != "prep":
    importlib.import_module(L.LAUNCHER + ".splash").grab = grab
    startup = importlib.import_module(L.LAUNCHER + ".startup")
    real_restore = startup.restore_splash

    def restore():
        real_restore()
        preferences = bpy.context.preferences
        restored.append((preferences.view.show_splash, preferences.is_dirty))

    startup.restore_splash = restore


def move(x, y):
    h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    yield 0.6


def press(x, y):
    yield from move(x, y)
    for value in ("PRESS", "RELEASE"):
        h.window().event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)
        yield 0.3
    yield 1.0


def left_behind():
    screen = L.module("screen")
    return (screen._screen is not None, bpy.app.timers.is_registered(screen._track))


def data():
    return L.module("store").load()


def scenario():
    if phase == "prep":
        h.key("ESC", 800, 450)
        yield 1.0
        L.install(enter=())
        yield from L.started()
        yield 2.0
        d = data()
        d["on_startup"] = "ask"
        L.module("store").save(d)
        L.save_prefs()
        return
    yield from L.started()
    yield 3.0
    preferences = bpy.context.preferences
    # この後の is_dirty は、本拡張のデータの保存で立つ (抑止とは関係ない)
    if phase == "off":
        screen = L.module("screen")._screen
        h.check(not preferences.view.show_splash and not restored[0][0], "Splash を切った設定は変えない")
        h.check(screen is not None and screen.panel == L.module("screen").PANEL and screen.band is None,
                "中央の一覧の画面で選べる")
        h.screenshot("m35_start_off")
        return
    h.check(preferences.view.show_splash and restored[0] == (True, False),
            f"show_splash と is_dirty は元のまま {restored}")
    h.check(all("show_splash" not in str(p["appearance"]) for p in data()["profiles"])
            and "show_splash" not in str(data()["blender_appearance"]), "差分に show_splash が混ざらない")
    splash = L.module("splash")
    if phase == "first":
        h.screenshot("m35_start_first")
        h.check(os.path.exists(splash.path()), "Splash の絵を保存する")
        image = bpy.data.images.load(splash.path())
        size = tuple(image.size)
        bpy.data.images.remove(image)
        h.check(size == (splash.width(), splash.width() // 2), f"絵の部分だけ {size}")
        h.check(sorted(os.listdir(splash.folder())) == [os.path.basename(splash.path())],
                "撮った全体は残さない")
        h.check(L.module("screen")._screen.panel == L.module("screen").SIDE_PANEL,
                "初回は Splash の横に一覧を出す")
        return
    if phase == "nosplash":
        h.key("ESC", 800, 450)
        yield 1.0
        preferences.view.show_splash = False
        L.save_prefs()
        return
    screen = L.module("screen")
    h.check(screen._screen is not None and screen._screen.band is not None, "帯とパネルが出る")
    h.screenshot("m35_start_show")
    h.check(not [i for i in bpy.data.images if i.filepath], "画像が bpy.data に残らない")
    if phase == "show":
        h.key("ESC", 800, 450)
        yield 1.0
        yield from move(200, 200)
        h.check(left_behind() == (False, False), "Esc で閉じた後は何も残らない")
        h.screenshot("m35_start_closed")
        return
    if phase == "close":
        yield from press(*map(int, options["at"].split(",")))
        yield 2.0
        h.check(left_behind() == (False, False), "押した後は何も残らない")
        h.screenshot("m35_start_clicked")
        return
    x, y0, step = (int(options[k]) for k in ("x", "y0", "step"))
    names = [r[1] for r in screen._screen.rows]
    for index, name in enumerate(names):
        yield from move(x, y0 - index * step)
        h.check(screen._screen.selected == index, f"{name} の行が明るくなる")
        h.screenshot(f"m35_start_hover_{index}")
    if "always" in options:
        yield from press(*map(int, options["always"].split(",")))
        h.check(screen._screen is not None and bpy.context.window_manager.workspace_launcher_always,
                "チェックを入れても閉じない")
        h.screenshot("m35_start_always")
    target = options["name"]
    yield from move(x + int(options.get("right", 0)), y0 - names.index(target) * step)
    h.screenshot("m35_start_before_press")
    yield from press(x + int(options.get("right", 0)), y0 - names.index(target) * step)
    for _ in range(150):
        yield 0.1
        if not L.module("engine").busy_switching():
            break
    yield 3.0
    wanted = L.profile_id("blender" if target == "Blender" else target)
    h.check(data()["active"] == wanted and data()["last"] == wanted, f"{target} で始まる")
    h.check(left_behind() == (False, False), "何も残らない")
    if "always" in options:
        h.check(data()["on_startup"] == wanted, "Always Start with This で On Startup が変わる")
    h.screenshot("m35_start_after")
    L.save_prefs()


h.run(scenario, close_splash=False)
