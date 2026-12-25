"""V7: 起動直後のタイマーからダイアログを出せるか。

引数: prep-on / prep-off (Splash の有効 / 無効を保存) 、look (起動時の画面と ESC を記録)、
      enter (Enter で Start)、center (マウスを中央に置いてから表示。続く引数は
      Maya の項目と Start をクリックする座標 x,y)。prep と同じ WSL_USER_RESOURCES で実行する。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h


def scenario():
    case = h.args()[0]
    if case.startswith("prep"):
        addon_utils.enable("wl_mock_chooser", default_set=True)
        if os.environ.get("WSL_REAL") == "1":
            for name in ("allset", "nemo_kit"):
                addon_utils.enable(f"bl_ext.user_default.{name}", default_set=True)
            yield 2.0
        bpy.context.preferences.view.show_splash = case == "prep-on"
        bpy.context.preferences.is_dirty = True
        bpy.ops.wm.save_userpref()
        return
    from wl_mock_chooser import events
    if case == "center":
        h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=800, y=450)
    yield float(os.environ["WSL_CHOOSE_DELAY"]) + 1.0
    label = f"{case}_splash{int(bpy.context.preferences.view.show_splash)}_{os.environ['WSL_CHOOSE_DELAY']}"
    h.log(label, "起動後:", events)
    h.screenshot(f"v7_{label}")
    h.check(events == ["invoke"], f"ダイアログが表示される {events}")
    if case == "center":
        for n, xy in enumerate(h.args()[1:], 1):
            x, y = map(int, xy.split(","))
            # ボタンを先にハイライトさせないと、続くクリックが届かない
            h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
            yield 0.5
            h.click(x, y)
            yield 1.0
            h.log(label, f"クリック {xy}:", events)
            h.screenshot(f"v7_{label}_{n}")
        h.check(events == ["invoke", "start:MAYA"], f"クリックで Maya を選んで Start {events}")
        return
    keys = ["RET"] if case == "enter" else ["ESC", "ESC"]
    for n, name in enumerate(keys, 1):
        h.window().event_simulate(type=name, value="PRESS", x=800, y=450)
        h.window().event_simulate(type=name, value="RELEASE", x=800, y=450)
        yield 1.0
        h.log(label, f"{name} {n} 回目:", events)
        h.screenshot(f"v7_{label}_{n}")
    last = "start:NEMO" if case == "enter" else "cancel"
    h.check(events == ["invoke", last], f"{keys[0]} の後は {last} {events}")


h.run(scenario, close_splash=False)
