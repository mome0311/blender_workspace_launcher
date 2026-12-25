"""V7: アドオン登録直後のタイマーから "Choose Workspace" ダイアログを出す。

環境変数 WSL_CHOOSE_DELAY (秒) があるときだけ出す。
"""
import os

import bpy

bl_info = {"name": "WL Mock Chooser", "blender": (5, 2, 0), "category": "Development"}

events = []


class WM_OT_wl_mock_choose(bpy.types.Operator):
    bl_idname = "wl_mock.choose"
    bl_label = "Choose Workspace"

    profile: bpy.props.EnumProperty(
        items=[(n.upper(), n, "") for n in ("Maya", "Nemo", "Blender")], default="NEMO")
    always: bpy.props.BoolProperty(name="Always Start with This")

    def invoke(self, context, event):
        events.append("invoke")
        return context.window_manager.invoke_props_dialog(self, width=300, confirm_text="Start")

    def draw(self, context):
        self.layout.column().prop(self, "profile", expand=True)
        self.layout.prop(self, "always")

    def execute(self, context):
        events.append("start:" + self.profile)
        return {"FINISHED"}

    def cancel(self, context):
        events.append("cancel")


def _show():
    window = bpy.context.window_manager.windows[0]
    if os.environ.get("WSL_WARP"):
        window.cursor_warp(window.width // 2, window.height // 2)
    if os.environ.get("WSL_DISABLE_FIRST"):  # 設計 7.1 の手順 1
        import addon_utils
        for name in ("allset", "nemo_kit"):
            addon_utils.disable(f"bl_ext.user_default.{name}", default_set=False)
    with bpy.context.temp_override(window=window):
        bpy.ops.wl_mock.choose("INVOKE_DEFAULT")


def register():
    bpy.utils.register_class(WM_OT_wl_mock_choose)
    delay = os.environ.get("WSL_CHOOSE_DELAY")
    if delay:
        bpy.app.timers.register(_show, first_interval=float(delay), persistent=True)


def unregister():
    bpy.utils.unregister_class(WM_OT_wl_mock_choose)
