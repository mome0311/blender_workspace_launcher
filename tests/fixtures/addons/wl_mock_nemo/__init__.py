"""模擬アドオン: トップバーの draw を丸ごと置換する (他アドオンの追記は消える)。"""
import bpy

bl_info = {"name": "WL Mock Nemo", "blender": (5, 2, 0), "category": "Development"}

_saved = None


def _draw(self, context):
    self.layout.label(text="MOCK NEMO TOPBAR")


def register():
    global _saved
    cls = bpy.types.TOPBAR_HT_upper_bar
    _saved = cls.draw
    cls.draw = _draw


def unregister():
    bpy.types.TOPBAR_HT_upper_bar.draw = _saved
