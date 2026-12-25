"""最小限のメニュー (M2 で拡充する)。"""
import addon_utils
import bpy

from . import engine, known, model, store


class WORKSPACELAUNCHER_OT_switch(bpy.types.Operator):
    bl_idname = "workspace_launcher.switch"
    bl_label = "Switch Profile"
    bl_description = "使うアドオンの組 (プロファイル) を切り替えます"

    profile: bpy.props.StringProperty()

    def execute(self, context):
        engine.request(self.profile)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_create_profiles(bpy.types.Operator):
    bl_idname = "workspace_launcher.create_profiles"
    bl_label = "Create Profiles from Known Add-ons"
    bl_description = "有効なアドオンから既知のものを選び、プロファイルを作ります"

    def execute(self, context):
        data = store.load()
        managed = model.managed(data)
        added = []
        for module in context.preferences.addons.keys():
            info = known.KNOWN.get(module.rsplit(".", 1)[-1])
            if info and module not in managed and addon_utils.check(module)[1]:
                model.add_profile(data, model.new_profile(info[0], [module], info[1]))
                added.append(module)
        if not added:
            self.report({"INFO"}, "No known add-on found")
            return {"CANCELLED"}
        engine.trust_loaded(added)  # 一度も外していないので、キー変更はそのまま記録できる
        store.save(data)
        engine.request(model.BLENDER)
        return {"FINISHED"}


class WORKSPACELAUNCHER_MT_profiles(bpy.types.Menu):
    bl_label = "Workspace Launcher"

    def draw(self, context):
        data = store.load()
        for profile in (model.find(data, model.BLENDER), *model.profiles(data)):
            text = profile.name
            if any(a in data["restart"] for a in profile.addons):
                text += " (Restart Required)"
            if any(data["unapplied"].get(a) for a in profile.addons):
                text += " (Keymap edits not applied)"
            icon = "CHECKMARK" if profile.id == data["active"] else "BLANK1"
            self.layout.operator("workspace_launcher.switch", text=text, icon=icon).profile = profile.id
        if data["error"]:
            self.layout.label(text=data["error"], icon="ERROR")


def draw_statusbar(self, context):
    data = store.load()
    active = model.find(data, data["active"])
    self.layout.menu("WORKSPACELAUNCHER_MT_profiles", text=active.name if active else "Launcher")


_keys = []


def register_keys():
    """Maya モードではステータスバーの追記が出ないため、ショートカットでもメニューを開けるようにする。"""
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig:
        keymap = keyconfig.keymaps.new(name="Window")
        item = keymap.keymap_items.new("wm.call_menu", "W", "PRESS", ctrl=True, alt=True, shift=True)
        item.properties.name = "WORKSPACELAUNCHER_MT_profiles"
        _keys.append((keymap, item))


def unregister_keys():
    for keymap, item in _keys:
        keymap.keymap_items.remove(item)
    _keys.clear()


CLASSES = (WORKSPACELAUNCHER_OT_switch, WORKSPACELAUNCHER_OT_create_profiles,
           WORKSPACELAUNCHER_MT_profiles)
