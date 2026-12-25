"""最小限のメニュー (M2 で拡充する)。独自のショートカットは設けない。"""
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
                model.add_profile(data, model.new_profile(info[0], [module], info[1], info[2]))
                added.append(module)
        if not added:
            self.report({"INFO"}, "No known add-on found")
            return {"CANCELLED"}
        engine.trust_loaded(added)  # 一度も外していないので、キー変更はそのまま記録できる
        store.save(data)
        engine.request(model.BLENDER, initial=True)
        return {"FINISHED"}


class WORKSPACELAUNCHER_MT_profiles(bpy.types.Menu):
    bl_label = "Workspace Launcher"

    def draw(self, context):
        summary = store.summary()
        for profile_id, name, note in summary["profiles"]:
            icon = "CHECKMARK" if profile_id == summary["active"] else "BLANK1"
            self.layout.operator(
                "workspace_launcher.switch", text=name + note, icon=icon).profile = profile_id
        if summary["error"]:
            self.layout.label(text=summary["error"], icon="ERROR")


def _draw_menu(layout):
    summary = store.summary()
    name = next((n for i, n, _ in summary["profiles"] if i == summary["active"]), "Launcher")
    layout.menu("WORKSPACELAUNCHER_MT_profiles", text=name)


def draw_statusbar(self, context):
    _draw_menu(self.layout)


def draw_topbar(self, context):
    if context.region.alignment == "RIGHT":  # draw は左右の領域で 1 回ずつ呼ばれる
        _draw_menu(self.layout)


def _menu_targets():
    return ((bpy.types.STATUSBAR_HT_header, draw_statusbar),
            (bpy.types.TOPBAR_HT_upper_bar, draw_topbar))


def add_menus():
    """メニューの追記がなければ足す。他アドオンが draw を置き換えている間は包まない。"""
    for header, function in _menu_targets():
        draw = header.draw
        funcs = getattr(draw, "_draw_funcs", None)
        if funcs is None and not draw.__module__.startswith("bl_ui"):
            continue
        if function not in (funcs or ()):
            header.append(function)


def remove_menus():
    for header, function in _menu_targets():
        header.remove(function)


CLASSES = (WORKSPACELAUNCHER_OT_switch, WORKSPACELAUNCHER_OT_create_profiles,
           WORKSPACELAUNCHER_MT_profiles)
