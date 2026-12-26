"""実機の不具合 1 (docs/reviews/field-1.md) の確認。WSL_REAL=1、同じ WSL_USER_RESOURCES で順に実行する。

引数: 段階
  prep on=ask|Maya   Maya Kit の "Make Blender feel like Maya" と同じ設定で保存する
  boot               起動直後を 0.1 秒待たせて起動し、ファイルが入れ替わらないことを確かめる
  newscene           Maya で新規シーン → Blender → Maya → Nemo → Blender
  saved              Maya の配置で起動ファイルを保存する
  restored           その起動ファイルから始め、Blender に戻すと Layout が開く
"""
import importlib
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import addon_utils
import bpy
import harness as h
import launcher as L

phase = h.args()[0]
options = dict(a.split("=") for a in h.args()[1:])


def grab(window, target):
    """screen.screenshot は Xvfb で黒くなるので、撮影だけ X 側の撮影に差し替える (m35_start.py と同じ)。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    subprocess.run(["python3", "-c", h._GRAB, target], env=env, check=True)


if phase in ("boot", "restored"):
    importlib.import_module(L.LAUNCHER + ".splash").grab = grab
    time.sleep(0.1)  # 起動直後のタイマーを遅らせる (待たせると必ず再現する)


def data():
    return L.module("store").load()


def names():
    return [w.name for w in bpy.data.workspaces]


def dump(tag):
    engine = L.module("engine")
    h.log(tag, "shown", h.window().workspace.name, "free", engine.free_workspace,
          {w.name: (w.get(engine.WORKSPACE_KEY, "")[:4], engine._added_by(w)) for w in bpy.data.workspaces})


def check_blender(tag):
    window = h.window()
    dump(tag)
    h.log(tag, "workspace", window.workspace.name, "all", names(), "error", data()["error"])
    h.check(window.workspace.name == "Layout", f"{tag}: Layout が開く")
    h.check([n for n in names() if n.startswith("Layout")] == ["Layout"], f"{tag}: Layout は 1 つ")
    h.check(not data()["error"] and not data()["restart"], f"{tag}: エラーと残留がない {data()['restart']}")
    h.screenshot(f"field1_{tag}")


def switch(name, wait=4.0):
    yield from L.switch(name)
    yield wait
    h.key("ESC", 800, 450)
    yield 1.0
    dump(f"after {name}")


def scenario():
    if phase == "prep":
        h.key("ESC", 800, 450)
        yield 1.0
        L.install()
        yield from L.started()
        yield 2.0
        yield from switch("Maya")
        preferences = bpy.context.preferences.addons[L.MAYA].preferences
        preferences.maya_mode = True
        preferences.start_in_maya_layout = True
        d = data()
        d["on_startup"] = "ask" if options["on"] == "ask" else L.profile_id(options["on"])
        L.module("store").save(d)
        L.save_prefs()
        return
    if phase in ("boot", "restored"):
        yield from L.started()
        yield 5.0
        h.screenshot(f"field1_{phase}_start")
        screen = L.module("screen")._screen
        h.log(phase, "workspace", h.window().workspace.name, "screen", screen and screen.panel,
              "band", bool(screen and screen.band), "splash", os.path.exists(L.module("splash").path()))
        if phase == "boot":
            h.check("Layout" in names(), f"起動ファイルは入れ替わらない {names()}")
            if options.get("expect"):
                h.check(os.path.exists(L.module("splash").path()), "絵が保存されている")
            if options.get("expect") == "band":
                h.check(screen is not None and screen.band is not None, "2 回目は帯が出る")
        h.key("ESC", 800, 450)
        yield 1.0
        if phase == "restored":
            yield from switch("Maya")
            yield from switch("blender")
            check_blender("restored")
        elif data()["active"] != "blender":
            yield from switch("blender")
            check_blender("boot_blender")
        return
    h.key("ESC", 800, 450)
    yield 1.0
    L.install()
    yield from L.started()
    yield 2.0
    d = data()
    d["on_startup"] = "last"
    L.module("store").save(d)
    yield from switch("Maya")
    with bpy.context.temp_override(window=h.window()):
        bpy.ops.allset.new_maya_scene("EXEC_DEFAULT")
    yield 5.0
    h.key("ESC", 800, 450)
    yield 1.0
    h.log("new scene", names())
    h.check("Layout" not in names(), "Maya の新規シーンには Layout がない (再現)")
    if phase == "saved":
        with bpy.context.temp_override(window=h.window()):
            bpy.ops.wm.save_homefile()
        d = data()
        d["on_startup"] = "blender"
        L.module("store").save(d)
        yield from switch("Maya", 1.0)
        L.save_prefs()
        return
    yield from switch("blender")
    check_blender("newscene")
    yield from switch("Maya")
    yield from switch("Nemo", 8.0)
    h.key("RET")
    yield 6.0
    yield from switch("blender")
    check_blender("roundtrip")


h.run(scenario, close_splash=False)
