"""模擬アドオン: unregister がハンドラと draw の差し替えを片付けない。"""
import bpy
from bpy.app.handlers import persistent

bl_info = {"name": "WL Mock Leaky", "blender": (5, 2, 0), "category": "Development"}


@persistent
def _leak(scene, depsgraph):
    pass


def _draw(self, context):
    pass


class WM_OT_wl_leak(bpy.types.Operator):
    bl_idname = "wl_mock.leak"
    bl_label = "Leak"

    def execute(self, context):
        return {"FINISHED"}


def register():
    bpy.utils.register_class(WM_OT_wl_leak)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        kc.keymaps.new(name="Window").keymap_items.new("wl_mock.leak", "F11", "PRESS")
    bpy.app.handlers.depsgraph_update_post.append(_leak)
    bpy.types.VIEW3D_HT_tool_header.draw = _draw


def unregister():
    bpy.utils.unregister_class(WM_OT_wl_leak)  # キー、ハンドラ、draw は残す
