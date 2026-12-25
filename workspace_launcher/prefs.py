import bpy

from . import store


class WorkspaceLauncherPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    data: bpy.props.StringProperty(options={"HIDDEN"})
    summary: bpy.props.StringProperty(options={"HIDDEN"})

    def draw(self, context):
        layout = self.layout
        summary = store.summary()
        layout.operator("workspace_launcher.create_profiles")
        row = layout.row()
        for profile_id, name, note in summary["profiles"]:
            icon = "CHECKMARK" if profile_id == summary["active"] else "BLANK1"
            row.operator("workspace_launcher.switch", text=name + note, icon=icon).profile = profile_id
        if summary["error"]:
            layout.label(text=summary["error"], icon="ERROR")
