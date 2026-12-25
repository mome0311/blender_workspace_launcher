"""V3 (模擬アドオン): Edit Mode 中・再生中に 20 往復しても落ちず、状態が保たれるか。"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h

A, B = "wl_mock_maya", "wl_mock_nemo"


def switch(off, on):
    addon_utils.disable(off, default_set=False)
    addon_utils.enable(on, default_set=False)


def scenario():
    addon_utils.enable(A, default_set=True)
    yield 0.5
    with h.override():
        bpy.ops.object.mode_set(mode="EDIT")
    for label, play in (("Edit Mode", False), ("Edit Mode + 再生中", True)):
        if play:
            with h.override():
                bpy.ops.screen.animation_play()
            yield 0.5
            h.check(h.window().screen.is_animation_playing, "再生が始まった")
        start = bpy.context.scene.frame_current
        for i in range(20):
            with h.override():
                bpy.ops.wl_mock.resident("INVOKE_DEFAULT")
            yield 0.1
            switch(A, B)
            yield 0.2
            switch(B, A)
            yield 0.2
        h.check(bpy.context.object.mode == "EDIT", f"{label}: 20 往復後も Edit Mode")
        h.check(h.window().screen.is_animation_playing == play, f"{label}: 再生状態 = {play}")
        if play:
            h.check(bpy.context.scene.frame_current != start, "フレームが進んでいる")
        h.redraw()
        yield 0.8
        h.check(bpy.types.TOPBAR_HT_upper_bar.draw.__module__ != B, "トップバーの draw が元に戻っている")
        h.screenshot("v3_play" if play else "v3_edit")

    with h.override():
        bpy.ops.wl_mock.resident("INVOKE_DEFAULT")
    yield 0.3
    h.log("無効化の前:", [m and m.bl_idname for m in h.window().modal_operators])
    addon_utils.disable(A, default_set=False)
    yield 0.5
    h.log("常駐モーダル中に無効化した直後:", [m and m.bl_idname for m in h.window().modal_operators])
    h.key("ESC")
    yield 0.5
    h.log("次の入力の後:", [m and m.bl_idname for m in h.window().modal_operators])


h.run(scenario)
