"""Preferences 画面: On Startup、Profile の一覧、アドオンの割当、最後のエラー。"""
import bpy

from . import engine, model, startup_file, store

_addon_items = []
_workspace_items = []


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


class WORKSPACELAUNCHER_OT_on_startup(bpy.types.Operator):
    bl_idname = "workspace_launcher.on_startup"
    bl_label = "On Startup"
    bl_description = "起動時の動作を選びます"

    value: bpy.props.StringProperty()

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
        data = store.load()
        model.add_profile(data, model.new_profile(self.name, []))
        store.save(data)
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


class WORKSPACELAUNCHER_OT_rename_profile(bpy.types.Operator):
    bl_idname = "workspace_launcher.rename_profile"
    bl_label = "Rename Profile"
    bl_description = "プロファイルの名前を変えます"

    profile: bpy.props.StringProperty(options={"HIDDEN"})  # 画面には ID を出さない
    name: bpy.props.StringProperty(name="Name")

    def invoke(self, context, event):
        self.name = model.find(store.load(), self.profile).name
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        data = store.load()
        model.edit_profile(data, self.profile, "rename", self.name)
        store.save(data)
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
        layout = self.layout
        data = store.load()  # Preferences を開いている間だけなので、全体を読む

        layout.label(text="On Startup")
        row = layout.row(align=True)
        choices = [(model.ASK, "Ask"), (model.LAST, "Last Used"), (model.BLENDER, "Blender")]
        choices += [(p.id, p.name) for p in model.profiles(data)]
        for value, text in choices:
            row.operator("workspace_launcher.on_startup", text=text,
                         depress=data["on_startup"] == value).value = value
        if data["on_startup"] != model.ASK:
            layout.label(text="起動時の画面は出しません。選び直すには左下のメニューを使います。", icon="INFO")

        layout.separator()
        layout.label(text="Profiles")
        blender = model.find(data, model.BLENDER)
        box = layout.box()
        self._switch_button(box, data, blender)
        self._start_workspace(box, blender)
        for profile in model.profiles(data):
            box = layout.box()
            head = box.row()
            self._switch_button(head, data, profile)
            head.operator("workspace_launcher.rename_profile", text="", icon="GREASEPENCIL").profile = profile.id
            for action, icon in (("up", "TRIA_UP"), ("down", "TRIA_DOWN"), ("remove", "X")):
                op = head.operator("workspace_launcher.edit_profile", text="", icon=icon)
                op.profile, op.action = profile.id, action
            for addon in profile.addons:
                line = box.row()
                missing = addon not in context.preferences.addons.keys()
                note = " (Not enabled in Preferences)" if missing else ""
                if addon in data["restart"]:
                    note += " (Restart Required)"
                if data["unapplied"].get(addon):
                    note += " (Keymap edits not applied)"
                line.label(text=addon + note, icon="PLUGIN")
                op = line.operator("workspace_launcher.edit_profile", text="", icon="REMOVE")
                op.profile, op.action, op.value = profile.id, "remove_addon", addon
            box.operator("workspace_launcher.add_addon", icon="ADD").profile = profile.id
            self._start_workspace(box, profile)
        row = layout.row()
        row.operator("workspace_launcher.add_profile", icon="ADD")
        row.operator("workspace_launcher.create_profiles")

        layout.separator()
        layout.label(text="Analyze")
        self._new_addons(layout, data)
        layout.operator("workspace_launcher.analyze", text="Analyze Add-on…").only_new = False

        layout.separator()
        layout.label(text="Base Look")
        layout.operator("workspace_launcher.set_base_look")

        layout.separator()
        layout.label(text="Startup File")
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
        if data["error"]:
            layout.label(text=data["error"], icon="ERROR")

    @staticmethod
    def _new_addons(layout, data):
        from . import analyze  # analyze は prefs を使うため、ここで読み込む
        seen = model.summary(data)["seen"]
        for addon in analyze.new_addons(seen):
            line = layout.row()
            line.label(text=f"New: {analyze.title(addon)}", icon="PLUGIN")
            line.operator("workspace_launcher.analyze", text="Analyze").addon = addon

    @staticmethod
    def _start_workspace(layout, profile):
        line = layout.row()
        line.label(text="Start Workspace")
        line.operator("workspace_launcher.start_workspace",
                      text=profile.start_workspace or "Automatic").profile = profile.id

    @staticmethod
    def _switch_button(layout, data, profile):
        icon = "CHECKMARK" if profile.id == data["active"] else "BLANK1"
        layout.operator("workspace_launcher.switch", text=profile.name, icon=icon).profile = profile.id


CLASSES = (WORKSPACELAUNCHER_OT_on_startup, WORKSPACELAUNCHER_OT_add_profile,
           WORKSPACELAUNCHER_OT_edit_profile, WORKSPACELAUNCHER_OT_rename_profile,
           WORKSPACELAUNCHER_OT_add_addon, WORKSPACELAUNCHER_OT_start_workspace,
           WORKSPACELAUNCHER_OT_set_base_look,
           WorkspaceLauncherPreferences)
