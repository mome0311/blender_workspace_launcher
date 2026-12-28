"""最小限のメニュー (M2 で拡充する)。独自のショートカットは設けない。"""
import bpy

from . import analyze, engine, model, startup, store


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
        if not startup.create_profiles():
            self.report({"INFO"}, "No known add-on found")
            return {"CANCELLED"}
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_assign(bpy.types.Operator):
    bl_idname = "workspace_launcher.assign"
    bl_label = "Profile for This Workspace"
    bl_description = "表示中のワークスペースに使うプロファイルを割り当てます (空なら割当なし)"

    profile: bpy.props.StringProperty()

    def execute(self, context):
        workspace = context.window.workspace
        if self.profile:
            workspace[engine.WORKSPACE_KEY] = self.profile
        elif engine.WORKSPACE_KEY in workspace:
            del workspace[engine.WORKSPACE_KEY]
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_auto_switch(bpy.types.Operator):
    bl_idname = "workspace_launcher.auto_switch"
    bl_label = "Auto Switch with Workspace"
    bl_description = "割り当てたワークスペースを表示したら、プロファイルを切り替えます"

    def execute(self, context):
        data = store.load()
        data["auto_switch"] = not data["auto_switch"]
        store.save(data)
        return {"FINISHED"}


class WORKSPACELAUNCHER_MT_assign(bpy.types.Menu):
    bl_label = "Profile for This Workspace"

    def draw(self, context):
        current = context.window.workspace.get(engine.WORKSPACE_KEY, "")
        rows = [("", "None", ""), *store.summary()["profiles"]]
        for profile_id, name, _ in rows:
            icon = "CHECKMARK" if profile_id == current else "BLANK1"
            self.layout.operator(
                "workspace_launcher.assign", text=name, icon=icon).profile = profile_id


class WORKSPACELAUNCHER_MT_isolated(bpy.types.Menu):
    bl_label = "Open in New Blender"

    def draw(self, context):
        for profile_id, name, _ in store.summary()["profiles"]:
            self.layout.operator(
                "workspace_launcher.open_isolated", text=name).profile = profile_id


class WORKSPACELAUNCHER_MT_profiles(bpy.types.Menu):
    bl_label = "Workspace Launcher"

    def draw(self, context):
        summary = store.summary()
        for profile_id, name, note in summary["profiles"]:
            icon = "CHECKMARK" if profile_id == summary["active"] else "BLANK1"
            self.layout.operator(
                "workspace_launcher.switch", text=name + note, icon=icon).profile = profile_id
        layout = self.layout
        layout.separator()
        _draw_entry(layout, summary)
        layout.menu("WORKSPACELAUNCHER_MT_assign")
        layout.menu("WORKSPACELAUNCHER_MT_isolated")
        layout.operator("workspace_launcher.auto_switch",
                        icon="CHECKBOX_HLT" if summary.get("auto_switch", True) else "CHECKBOX_DEHLT")
        if analyze.new_addons(summary.get("seen")):  # 案内 (設計書 9 章)
            layout.operator("workspace_launcher.analyze", text="Analyze New Add-on…",
                            icon="VIEWZOOM").only_new = True
        layout.operator("preferences.addon_show", text="Preferences…").module = __package__
        if summary.get("startup_changed"):  # 選択画面を出さない設定でも気づけるように
            layout.separator()
            layout.operator("workspace_launcher.restore_startup",
                            text="Restore Startup File…", icon="ERROR")
        if summary["error"]:
            layout.separator()
            layout.label(text=summary["error"], icon="ERROR")


def _draw_entry(layout, summary):
    if len(summary["profiles"]) > 1:
        layout.operator("workspace_launcher.open_screen", text="Choose Workspace…")
    else:  # Profile がまだない (Blender の行だけ)
        layout.operator("workspace_launcher.setup", text="Set Up Workspace Launcher…")


def _draw_window_menu(self, context):
    _draw_entry(self.layout, store.summary())  # F3 でも探せる


MENU_UNITS = 5  # 名前の長さで位置や大きさが変わらない幅
NARROW_UNITS = 90  # これより狭いステータスバーでは、右端のボタンを押し出さないようアイコンだけ


def _draw_menu(layout, compact=False):
    summary = store.summary()
    name = next((n for i, n, _ in summary["profiles"] if i == summary["active"]), "Launcher")
    row = layout.row()
    if not compact:
        row.ui_units_x = MENU_UNITS
    row.menu("WORKSPACELAUNCHER_MT_profiles", text="" if compact else name, icon="WORKSPACE")


def draw_statusbar(self, context):
    """ステータスバーの左端。どのプロファイルでも同じ位置 (設計書 10 章)。"""
    narrow = context.region.width < NARROW_UNITS * 20 * context.preferences.system.ui_scale
    _draw_menu(self.layout, compact=narrow)


def draw_topbar(self, context):
    """ステータスバーを切ってある画面だけ、トップバー右側に出す。"""
    if context.region.alignment == "RIGHT" and not context.screen.show_statusbar:
        _draw_menu(self.layout)


def _menu_targets():
    """(ヘッダー, 描画関数, 先頭に足すか)"""
    return ((bpy.types.STATUSBAR_HT_header, draw_statusbar, True),
            (bpy.types.TOPBAR_HT_upper_bar, draw_topbar, False))


def add_menus():
    """メニューの追記がなければ足す。他アドオンが draw を置き換えている間は包まない。"""
    for header, function, first in (*_menu_targets(),
                                    (bpy.types.TOPBAR_MT_window, _draw_window_menu, False)):
        draw = header.draw
        funcs = getattr(draw, "_draw_funcs", None)
        if funcs is None and not draw.__module__.startswith("bl_ui"):
            continue
        if function not in (funcs or ()):
            (header.prepend if first else header.append)(function)


def remove_menus():
    bpy.types.TOPBAR_MT_window.remove(_draw_window_menu)
    for header, function, _ in _menu_targets():
        header.remove(function)


CLASSES = (WORKSPACELAUNCHER_OT_switch, WORKSPACELAUNCHER_OT_create_profiles,
           WORKSPACELAUNCHER_OT_assign, WORKSPACELAUNCHER_OT_auto_switch,
           WORKSPACELAUNCHER_MT_isolated,
           WORKSPACELAUNCHER_MT_assign, WORKSPACELAUNCHER_MT_profiles)
