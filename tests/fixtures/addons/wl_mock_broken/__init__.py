"""模擬アドオン: register の途中で例外。"""
bl_info = {"name": "WL Mock Broken", "blender": (5, 2, 0), "category": "Development"}


def register():
    raise RuntimeError("broken on purpose")


def unregister():
    pass
