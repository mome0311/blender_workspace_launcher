"""V5 (模擬アドオン): ステータスバーの追記と Ctrl+Alt+Shift+W が両方の状態で使えるか。"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h

drawn = {"status": 0, "menu": 0}


class WL_MT_probe(bpy.types.Menu):
    bl_label = "Workspace Launcher (probe)"

    def draw(self, context):
        drawn["menu"] += 1
        self.layout.label(text="Probe Item")


def status(self, context):
    drawn["status"] += 1
    self.layout.menu("WL_MT_probe", text="WL PROBE")


def scenario():
    kc = bpy.context.window_manager.keyconfigs
    used = [f"{km.name}:{k.idname}" for km in kc.default.keymaps for k in km.keymap_items
            if k.type == "W" and k.ctrl == 1 and k.alt == 1 and k.shift == 1]
    h.log("標準の Ctrl+Alt+Shift+W:", used)
    bpy.utils.register_class(WL_MT_probe)
    bpy.types.STATUSBAR_HT_header.append(status)
    km = kc.addon.keymaps.new(name="Window")
    km.keymap_items.new("wm.call_menu", "W", "PRESS", ctrl=True, alt=True, shift=True).properties.name = "WL_MT_probe"
    for mod in ("wl_mock_maya", "wl_mock_nemo"):
        addon_utils.enable(mod, default_set=True)
        yield 0.5
        drawn.update(status=0, menu=0)
        for a in h.window().screen.areas:
            a.tag_redraw()
        h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=800, y=10)
        yield 0.8
        h.key("W", ctrl=True, alt=True, shift=True)
        yield 0.8
        h.check(drawn["menu"] > 0, f"{mod}: ショートカットでメニューが開く")
        h.check(drawn["status"] > 0, f"{mod}: ステータスバーの追記が描画される ({drawn['status']} 回)")
        h.screenshot(f"v5_{mod}")
        h.key("ESC")
        yield 0.3
        h.redraw()
        yield 0.8
        h.screenshot(f"v5_{mod}_bars")
        h.key("ESC")
        yield 0.5
        addon_utils.disable(mod, default_set=False)
        yield 0.5


h.run(scenario)
