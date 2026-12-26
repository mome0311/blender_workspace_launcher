"""Preferences 画面: On Startup、Profile の一覧、アドオンの割当、最後のエラー。"""
import bpy

from . import engine, known, model, startup_file, store

_addon_items = []
_workspace_items = []
_startup_items = []
_open = None  # 開いているプロファイル。None は使用中のもの、"" はなし。保存しない


def _enabled_addons(self, context):
    _addon_items.clear()
    _addon_items.extend((m, m.rsplit(".", 1)[-1], m) for m in context.preferences.addons.keys()
                        if m != __package__)
    return _addon_items


def apply(data, released=()):
    """編集を保存し、今のプロファイルの状態に合わせ直す。

    使用中の Profile を削除したときは active を書き換えない。切替処理が、削除した
    プロファイルの見た目を Blender のものとして記録しないようにするため。
    """
    store.save(data)
    active = data["active"]
    removed = bool(active) and not model.find(data, active)
    if released:
        engine.release_later(released)
    if data["profiles"] or released or removed:
        engine.request(model.BLENDER if removed or not active else active, show=False)


def _startup_choices(self, context):
    _startup_items.clear()
    _startup_items.extend([(model.ASK, "Ask Every Time", "起動のたびに選びます"),
                           (model.LAST, "Last Used", "前回のプロファイルで始めます"),
                           (model.BLENDER, "Blender", "")])
    _startup_items.extend((p.id, p.name, "") for p in model.profiles(store.load()))
    return _startup_items


class WORKSPACELAUNCHER_OT_on_startup(bpy.types.Operator):
    bl_idname = "workspace_launcher.on_startup"
    bl_label = "On Startup"
    bl_description = "起動時の動作を選びます"

    value: bpy.props.EnumProperty(name="On Startup", items=_startup_choices)

    def execute(self, context):
        data = store.load()
        data["on_startup"] = self.value
        store.save(data)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_add_profile(bpy.types.Operator):
    bl_idname = "workspace_launcher.add_profile"
    bl_label = "Add Profile"
    bl_description = "空のプロファイルを追加します"

    name: bpy.props.StringProperty(name="Name", default="Profile")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        global _open
        data = store.load()
        profile = model.new_profile(self.name, [])
        model.add_profile(data, profile)
        store.save(data)
        _open = profile.id
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_edit_profile(bpy.types.Operator):
    bl_idname = "workspace_launcher.edit_profile"
    bl_label = "Edit Profile"
    bl_description = "プロファイルの削除、並べ替え、アドオンを外す操作です"

    profile: bpy.props.StringProperty()
    action: bpy.props.StringProperty()
    value: bpy.props.StringProperty()

    def execute(self, context):
        data = store.load()
        before = model.managed(data)
        model.edit_profile(data, self.profile, self.action, self.value)
        if self.action in ("up", "down"):
            store.save(data)
        else:
            apply(data, [a for a in before if a not in model.managed(data)])
        return {"FINISHED"}


def _shown(data):
    """開いているプロファイルの id。"""
    return data["active"] or model.BLENDER if _open is None else _open


def _get_name(self):
    data = store.load()
    profile = model.find(data, _shown(data))
    return profile.name if profile else ""


def _set_name(self, value):
    data = store.load()
    shown = _shown(data)
    if shown != model.BLENDER and model.find(data, shown) and value.strip():
        model.edit_profile(data, shown, "rename", value.strip())
        store.save(data)


class WORKSPACELAUNCHER_OT_toggle_profile(bpy.types.Operator):
    bl_idname = "workspace_launcher.toggle_profile"
    bl_label = "Show Profile Settings"
    bl_description = "このプロファイルの設定を開きます"
    bl_options = {"INTERNAL"}

    profile: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        global _open
        _open = "" if _shown(store.load()) == self.profile else self.profile
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_profile_menu(bpy.types.Operator):
    bl_idname = "workspace_launcher.profile_menu"
    bl_label = "Profile Menu"
    bl_description = "並べ替えと削除"
    bl_options = {"INTERNAL"}

    profile: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        profile_id = self.profile

        def draw(menu, context):
            for action, text, icon in (("up", "Move Up", "TRIA_UP"), ("down", "Move Down", "TRIA_DOWN"),
                                       ("remove", "Remove", "X")):
                op = menu.layout.operator("workspace_launcher.edit_profile", text=text, icon=icon)
                op.profile, op.action = profile_id, action

        context.window_manager.popup_menu(draw)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_addon_info(bpy.types.Operator):
    bl_idname = "workspace_launcher.addon_info"
    bl_label = "Show Add-on"
    bl_options = {"INTERNAL"}

    addon: bpy.props.StringProperty(options={"HIDDEN"})

    @classmethod
    def description(cls, context, properties):
        return properties.addon  # 内部名

    def execute(self, context):
        bpy.ops.preferences.addon_show(module=self.addon)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_add_addon(bpy.types.Operator):
    bl_idname = "workspace_launcher.add_addon"
    bl_label = "Add Add-on"
    bl_description = "このプロファイルで使うアドオンを追加します"
    bl_property = "addon"

    profile: bpy.props.StringProperty()
    addon: bpy.props.EnumProperty(items=_enabled_addons)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        data = store.load()
        engine.trust_loaded([self.addon] if self.addon not in model.managed(data) else [])
        model.edit_profile(data, self.profile, "add_addon", self.addon)
        apply(data)
        return {"FINISHED"}


def _workspaces(self, context):
    _workspace_items.clear()
    _workspace_items.append(("-", "Automatic", "プロファイルに合うワークスペースを開きます"))
    _workspace_items.extend((w.name, w.name, "") for w in bpy.data.workspaces)
    return _workspace_items


class WORKSPACELAUNCHER_OT_start_workspace(bpy.types.Operator):
    bl_idname = "workspace_launcher.start_workspace"
    bl_label = "Start Workspace"
    bl_description = "このプロファイルに切り替えたときに開くワークスペースを選びます"
    bl_property = "workspace"

    profile: bpy.props.StringProperty()
    workspace: bpy.props.EnumProperty(items=_workspaces)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        data = store.load()
        model.set_start_workspace(data, self.profile, "" if self.workspace == "-" else self.workspace)
        store.save(data)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_set_base_look(bpy.types.Operator):
    bl_idname = "workspace_launcher.set_base_look"
    bl_label = "Set Current Look as Base"
    bl_description = "今のテーマと UI 設定を、すべてのプロファイルの基準にします"

    @classmethod
    def poll(cls, context):
        return not engine.busy_switching()

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=420, confirm_text="Set")

    def draw(self, context):
        column = self.layout.column()
        column.label(text="今の見た目を基準にします。")
        column.label(text="Blender と使用中のプロファイルは、この見た目になります。")
        column.label(text="ほかのプロファイルは、変えてある項目だけを保ちます。")

    def execute(self, context):
        engine.set_base_look()
        self.report({"INFO"}, "Base look updated")
        return {"FINISHED"}


class WorkspaceLauncherPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    data: bpy.props.StringProperty(options={"HIDDEN"})
    summary: bpy.props.StringProperty(options={"HIDDEN"})

    def draw(self, context):
        from . import analyze, startup  # どちらも prefs を使うため、ここで読み込む
        layout = self.layout
        data = store.load()  # Preferences を開いている間だけなので、全体を読む

        names = {value: text for value, text, _ in _startup_choices(None, context)}
        value = _field(layout, "On Startup")
        value.operator_context = "EXEC_DEFAULT"
        value.operator_menu_enum("workspace_launcher.on_startup", "value",
                                 text=names.get(data["on_startup"], "Ask Every Time"))
        if data["on_startup"] != model.ASK:
            _field(layout, "").label(text="起動時の画面は出しません。選び直すには左下のメニューを使います。",
                                     icon="INFO")
        if data["error"]:
            layout.label(text=data["error"], icon="ERROR")

        layout.separator()
        layout.label(text="Profiles")
        for profile in (model.find(data, model.BLENDER), *model.profiles(data)):
            self._profile(layout.box(), context, data, profile)
        for addon in analyze.new_addons(model.summary(data)["seen"]):
            line = layout.row()
            line.label(text=f"New: {analyze.title(addon)}", icon="PLUGIN")
            line.operator("workspace_launcher.analyze", text="Analyze").addon = addon
        row = layout.row()
        row.operator("workspace_launcher.add_profile", text="Add Profile…", icon="ADD")
        row.operator("workspace_launcher.analyze", text="Analyze Add-on…", icon="VIEWZOOM").only_new = False
        if startup.known_addons(data):
            layout.operator("workspace_launcher.create_profiles")

        layout.separator()
        header, body = layout.panel("workspace_launcher_look", default_closed=True)
        header.label(text="Look")
        if body:
            body.operator("workspace_launcher.set_base_look")
        header, body = layout.panel("workspace_launcher_backups", default_closed=True)
        header.label(text="Startup File Backups")
        if body:
            self._backups(body)

    @staticmethod
    def _profile(box, context, data, profile):
        """1 行。開いているものだけ、下に設定を出す。"""
        from . import analyze
        blender = profile.id == model.BLENDER
        opened = profile.id == _shown(data)
        installed = context.preferences.addons.keys()
        warning = any(a not in installed or a in data["restart"] or data["unapplied"].get(a)
                      for a in profile.addons)

        split = box.row().split(factor=0.34)
        head = split.row(align=True)
        head.alignment = "LEFT"
        head.operator("workspace_launcher.toggle_profile", text="", emboss=False,
                      icon="DOWNARROW_HLT" if opened else "RIGHTARROW").profile = profile.id
        head.label(text=profile.name, icon=known.look(profile)[1])
        rest = split.split(factor=0.55)
        summary = rest.row()
        summary.active = False
        summary.label(text=", ".join(analyze.title(a) for a in profile.addons) or "No add-ons",
                      icon="ERROR" if warning else "NONE")
        end = rest.row()
        if profile.id == data["active"]:
            end.label(text="In Use", icon="CHECKMARK")
        else:
            end.operator("workspace_launcher.switch", text="Switch").profile = profile.id
        if blender:
            end.label(text="", icon="BLANK1")
        else:
            end.operator("workspace_launcher.profile_menu", text="", icon="COLLAPSEMENU").profile = profile.id
        if not opened:
            return

        column = box.column()
        if not blender:
            _field(column, "Name").prop(context.window_manager, "workspace_launcher_name", text="")
        value = _field(column, "Start Workspace")
        value.operator_context = "EXEC_DEFAULT"
        value.operator_menu_enum("workspace_launcher.start_workspace", "workspace",
                                 text=profile.start_workspace or "Automatic").profile = profile.id
        if blender:
            return
        for index, addon in enumerate(profile.addons):
            line = _field(column, "" if index else "Add-ons").row()
            note = " (Not enabled in Preferences)" if addon not in installed else ""
            if addon in data["restart"]:
                note += " (Restart Required)"
            if data["unapplied"].get(addon):
                note += " (Keymap edits not applied)"
            name = line.row()
            name.alignment = "LEFT"
            name.operator("workspace_launcher.addon_info", text=analyze.title(addon) + note,
                          icon="ERROR" if note else "PLUGIN", emboss=False).addon = addon
            end = line.row()
            end.alignment = "RIGHT"
            op = end.operator("workspace_launcher.edit_profile", text="", icon="X", emboss=False)
            op.profile, op.action, op.value = profile.id, "remove_addon", addon
        _field(column, "" if profile.addons else "Add-ons").operator(
            "workspace_launcher.add_addon", text="Add Add-on…", icon="ADD").profile = profile.id

    @staticmethod
    def _backups(layout):
        made = startup_file.backups()
        current = startup_file.current_digest()
        if not made:
            layout.label(text="No backup yet")
        for name, digest in reversed(made):
            line = layout.row()
            line.label(text=startup_file.saved_time(name) + (" (current)" if digest == current else ""))
            if digest != current:
                line.operator("workspace_launcher.restore_startup",
                              text="Restore Startup File…").backup = name


def _field(layout, label):
    """項目名を右寄せ、値を左寄せにそろえる。値を置く列を返す。"""
    split = layout.split(factor=0.28)
    left = split.row()
    left.alignment = "RIGHT"
    left.label(text=label)
    return split.column()


def register():
    bpy.types.WindowManager.workspace_launcher_name = bpy.props.StringProperty(
        name="Name", get=_get_name, set=_set_name, options={"SKIP_SAVE"})


def unregister():
    global _open
    _open = None
    del bpy.types.WindowManager.workspace_launcher_name


CLASSES = (WORKSPACELAUNCHER_OT_on_startup, WORKSPACELAUNCHER_OT_add_profile,
           WORKSPACELAUNCHER_OT_edit_profile, WORKSPACELAUNCHER_OT_toggle_profile,
           WORKSPACELAUNCHER_OT_profile_menu, WORKSPACELAUNCHER_OT_addon_info,
           WORKSPACELAUNCHER_OT_add_addon, WORKSPACELAUNCHER_OT_start_workspace,
           WORKSPACELAUNCHER_OT_set_base_look,
           WorkspaceLauncherPreferences)
