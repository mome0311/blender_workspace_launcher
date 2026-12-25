"""V2: 変更したアドオンのキーが、無効→有効と再起動の後も残るか。引数: 1 / 2 / 3 (起動回数)。

1: 変更 → 無効/有効 20 回 → 無効のまま Preferences を保存して終了
2: 再起動 → 確認 → 無効にして保存し直して終了
3: 再起動 → 確認
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h

MOD = "wl_mock_maya"
EXPECTED = [("F6", False, "two"), ("F7", True, "one"), ("F8", True, "added")]


def items():
    kc = bpy.context.window_manager.keyconfigs
    kc.update()
    return [k for k in kc.user.keymaps["3D View"].keymap_items if k.idname == "wl_mock.ping"]


def state():
    return sorted((k.type, k.active, getattr(k.properties, "tag", None)) for k in items())


def toggle(on):
    fn = addon_utils.enable if on else addon_utils.disable
    fn(MOD, default_set=False, handle_error=None)
    bpy.context.window_manager.keyconfigs.update()


def pressed(key):
    pings = sys.modules[MOD].pings
    pings.clear()
    h.key(key)
    yield 0.3
    return list(pings)


def verify(label):
    h.check(state() == EXPECTED, f"{label}: 変更後のキー一覧 {state()}")
    for key, expected in (("F7", ["one"]), ("F5", []), ("F6", []), ("F8", ["added"])):
        got = yield from pressed(key)
        h.check(got == expected, f"{label}: {key} -> {got}")


def scenario():
    phase = h.args()[0]
    if phase == "1":
        addon_utils.enable(MOD, default_set=True, handle_error=None)
        yield 1.0
        by_tag = {k.properties.tag: k for k in items()}
        by_tag["one"].type = "F7"
        by_tag["two"].active = False
        km = bpy.context.window_manager.keyconfigs.user.keymaps["3D View"]
        km.keymap_items.new("wl_mock.ping", "F8", "PRESS", head=True).properties.tag = "added"
        yield 0.5
        yield from verify("変更直後")
        for i in range(20):
            toggle(False)
            yield 0.2
            toggle(True)
            yield 0.2
        yield from verify("無効/有効 20 回後")
        toggle(False)
        yield 0.5
        bpy.context.preferences.is_dirty = True
        bpy.ops.wm.save_userpref()
    else:
        h.check(MOD in bpy.context.preferences.addons, "Preferences にアドオンが残っている")
        yield from verify(f"再起動 {phase}")
        if phase == "2":
            toggle(False)
            yield 0.5
            bpy.ops.wm.save_userpref()
            toggle(True)
            yield 0.5
            yield from verify("無効のまま保存した直後に有効化")


if __name__ == "__main__":
    h.run(scenario)
