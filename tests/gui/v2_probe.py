"""V2 の切り分け。状態を記録するだけで、合否は判定しない。引数は条件名。

plain / sametick        : 変更 → 無効 → 有効 (sametick は同じタイマー処理内で実行)
none / disabled-nosave / disabled-save / cycled-save : 変更して保存し、条件ごとの操作で終了
check                   : 再起動して状態を記録 (WSL_USER_RESOURCES を共有して使う)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h

MOD = "wl_mock_maya"


def items():
    kc = bpy.context.window_manager.keyconfigs
    kc.update()
    return [k for k in kc.user.keymaps["3D View"].keymap_items if k.idname == "wl_mock.ping"]


def state():
    return sorted((k.type, k.active, getattr(k.properties, "tag", None)) for k in items())


def change():
    by_tag = {k.properties.tag: k for k in items()}
    by_tag["one"].type = "F7"
    by_tag["two"].active = False
    km = bpy.context.window_manager.keyconfigs.user.keymaps["3D View"]
    km.keymap_items.new("wl_mock.ping", "F8", "PRESS", head=True).properties.tag = "added"


def save():
    bpy.context.preferences.is_dirty = True
    bpy.ops.wm.save_userpref()


def disable():
    addon_utils.disable(MOD, default_set=False)


def enable():
    addon_utils.enable(MOD, default_set=False)


def scenario():
    case = h.args()[0]
    if case == "check":
        h.log("再起動後", state())
        return
    addon_utils.enable(MOD, default_set=True)
    yield 1.0
    change()
    yield 0.5
    h.log(case, "変更後", state())
    if case in ("plain", "sametick"):
        for n in (1, 2):
            disable()
            if not (case == "sametick" and n == 1):
                yield 0.5
                h.log(case, f"無効中 {n}", state())
            enable()
            yield 0.5
            h.log(case, f"有効化 {n} 回目", state())
        return
    save()
    yield 0.3
    if case == "none":
        return
    disable()
    yield 0.5
    if case == "disabled-save":
        save()
    elif case == "cycled-save":
        enable()
        yield 0.5
        save()


h.run(scenario)
