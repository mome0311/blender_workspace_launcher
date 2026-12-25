"""L3 シナリオの共通処理。シナリオはジェネレーターで、yield した秒数だけ待つ。"""
import os
import subprocess
import sys
import traceback

import bpy

OUT = os.environ["WSL_OUT"]
_GRAB = "import sys; from PIL import ImageGrab; ImageGrab.grab().save(sys.argv[1])"


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def log(*values):
    print("[L3]", *values, flush=True)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    log("pass:", message)


def window():
    return bpy.context.window_manager.windows[0]


def area(kind="VIEW_3D"):
    return next(a for a in window().screen.areas if a.type == kind)


def override(kind="VIEW_3D"):
    a = area(kind)
    region = next(r for r in a.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window(), area=a, region=region)


def key(kind, x=None, y=None, **mods):
    """キーを 1 回押して離す。座標の既定は 3D Viewport の中央。"""
    if x is None:
        a = area()
        x, y = a.x + a.width // 2, a.y + a.height // 2
    w = window()
    w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    for value in ("PRESS", "RELEASE"):
        w.event_simulate(type=kind, value=value, x=x, y=y, **mods)


def click(x, y):
    key("LEFTMOUSE", x, y)


def redraw():
    """トップバーを含む全体を描き直す。

    screen.areas の tag_redraw はトップバーに届かないため、ui_scale の再代入で
    ウィンドウ全体の通知を出す。Preferences の変更フラグは元に戻す。
    """
    prefs = bpy.context.preferences
    dirty = prefs.is_dirty
    prefs.view.ui_scale = prefs.view.ui_scale
    prefs.is_dirty = dirty


def screenshot(name):
    """X 側から撮る (bpy の screenshot は Xvfb で黒くなる)。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    subprocess.run(["python3", "-c", _GRAB, os.path.join(OUT, name + ".png")], env=env, check=True)


def _finish(status):
    with open(os.environ["WSL_RESULT"], "w") as f:
        f.write(status)
    sys.stdout.flush()
    os._exit(0 if status == "ok" else 1)


def run(scenario, close_splash=True):
    def all_steps():
        if close_splash:
            key("ESC")  # 起動時の Splash を閉じる
            yield 1.0
        yield from scenario()

    steps = all_steps()

    def tick():
        try:
            return next(steps)
        except StopIteration:
            _finish("ok")
        except BaseException as e:
            traceback.print_exc()
            _finish("error: %s" % e)

    bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
