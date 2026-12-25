import bpy

from . import model, store


class WorkspaceLauncherPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    data: bpy.props.StringProperty(options={"HIDDEN"})

    def draw(self, context):
        layout = self.layout
        data = store.load()
        layout.operator("workspace_launcher.create_profiles")
        for profile in model.profiles(data):
            layout.label(text=f"{profile.name}: {', '.join(profile.addons)}")
        for addon in data["restart"]:
            layout.label(text=f"Restart Required: {addon}", icon="ERROR")
        for addon, records in data["unapplied"].items():
            if records:
                layout.label(text=f"Keymap edits not applied: {addon}", icon="ERROR")
        if data["error"]:
            layout.label(text=data["error"], icon="ERROR")
