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

    # 再生中はタイマーのイベントで None が片付くため、止めてから確認する
    with h.override():
        bpy.ops.screen.animation_cancel(restore_frame=False)
    yield 0.5
    h.key("ESC")
    yield 0.5
    with h.override():
        for _ in range(3):
            bpy.ops.wl_mock.resident("INVOKE_DEFAULT")
    yield 0.5
    h.check(len(h.window().modal_operators) == 3, "常駐モーダルが 3 件動いている")
    addon_utils.disable(A, default_set=False)
    h.check(list(h.window().modal_operators) == [None] * 3, "無効化と同じ処理内で None が 3 件残る")
    yield 1.0
    h.check(list(h.window().modal_operators) == [None] * 3, "入力がなければ 1 秒後も残る")
    h.key("ESC")
    yield 0.5
    h.check(list(h.window().modal_operators) == [], "次の入力で消える")


h.run(scenario)
