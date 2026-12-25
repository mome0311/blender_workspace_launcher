"""模擬アドオン: アドオンキー、ハンドラ、ヘッダー差し替え、常駐モーダル。"""
import bpy
from bpy.app.handlers import persistent

bl_info = {"name": "WL Mock Maya", "blender": (5, 2, 0), "category": "Development"}

_keys = []
_saved_draw = None
pings = []


class WM_OT_wl_mock_ping(bpy.types.Operator):
    bl_idname = "wl_mock.ping"
    bl_label = "Mock Ping"
    tag: bpy.props.StringProperty()

    def execute(self, context):
        pings.append(self.tag)
        return {"FINISHED"}


class WM_OT_wl_mock_resident(bpy.types.Operator):
    bl_idname = "wl_mock.resident"
    bl_label = "Mock Resident Modal"

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        return {"PASS_THROUGH"}


@persistent
def _on_depsgraph(scene, depsgraph):
    pass


def _draw_header(self, context):
    self.layout.label(text="MOCK MAYA HEADER")


def register():
    global _saved_draw
    bpy.utils.register_class(WM_OT_wl_mock_ping)
    bpy.utils.register_class(WM_OT_wl_mock_resident)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="3D View", space_type="VIEW_3D")
        for key, tag in (("F5", "one"), ("F6", "two"), ("F10", "three")):
            kmi = km.keymap_items.new("wl_mock.ping", key, "PRESS", head=True)
            kmi.properties.tag = tag
            _keys.append((km, kmi))
        # 実物の並びに近づけるため、末尾追加も 1 件入れる
        _keys.append((km, km.keymap_items.new("wm.context_toggle", "F9", "PRESS", ctrl=True, alt=True)))
    bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)
    _saved_draw = bpy.types.VIEW3D_HT_header.draw
    bpy.types.VIEW3D_HT_header.draw = _draw_header


def unregister():
    bpy.types.VIEW3D_HT_header.draw = _saved_draw
    bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
    for km, kmi in _keys:
        km.keymap_items.remove(kmi)
    _keys.clear()
    bpy.utils.unregister_class(WM_OT_wl_mock_resident)
    bpy.utils.unregister_class(WM_OT_wl_mock_ping)
