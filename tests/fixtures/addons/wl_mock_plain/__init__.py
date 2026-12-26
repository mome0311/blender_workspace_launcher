"""模擬アドオン: ふつうのアドオン。operator とキーを 1 つ足し、ヘッダーの末尾に追加するだけ。"""
import bpy

bl_info = {"name": "WL Mock Plain", "blender": (5, 2, 0), "category": "Development"}

_keys = []


class WM_OT_wl_mock_plain(bpy.types.Operator):
    bl_idname = "wl_mock.plain"
    bl_label = "Mock Plain"

    def execute(self, context):
        return {"FINISHED"}


def _draw(self, context):
    self.layout.label(text="PLAIN")


def register():
    bpy.utils.register_class(WM_OT_wl_mock_plain)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Window")
        _keys.append((km, km.keymap_items.new("wl_mock.plain", "F12", "PRESS", ctrl=True)))
    bpy.types.VIEW3D_HT_header.append(_draw)


def unregister():
    bpy.types.VIEW3D_HT_header.remove(_draw)
    for km, item in _keys:
        km.keymap_items.remove(item)
    _keys.clear()
    bpy.utils.unregister_class(WM_OT_wl_mock_plain)
