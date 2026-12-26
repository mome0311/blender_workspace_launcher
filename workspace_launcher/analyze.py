"""新しいアドオンの判定と、プロファイルへの追加 (設計書 9 章)。"""
import addon_utils
import bpy

from . import engine, known, model, prefs, startup, store

_items = []
_profile_items = []
_result = None  # (addon, 理由の一覧, 増えたワークスペース名)


def title(addon):
    """アドオンの表示名。入っていないものは内部名。"""
    module = next((m for m in addon_utils.modules(refresh=False) if m.__name__ == addon), None)
    if not module:
        return addon
    return addon_utils.module_bl_info(module).get("name") or addon.rsplit(".", 1)[-1]


def enabled():
    return [a for a in bpy.context.preferences.addons.keys() if a != __package__]


def new_addons(seen):
    return model.new_addons(seen, enabled())


def _candidates(self, context):
    """案内していないものがあればそれを、なければ有効なアドオンすべてを選べる。"""
    _items.clear()
    found = new_addons(store.summary().get("seen")) if self.only_new else []
    _items.extend((a, title(a), a) for a in (found or enabled()))
    return _items


def _ask(addon, reasons, spaces):
    """結果のダイアログを出す。"""
    global _result
    if reasons is None:  # 失敗した理由は store の error に入っている
        return
    _result = (addon, reasons, spaces)
    startup.open_dialog("classify")


class WORKSPACELAUNCHER_OT_analyze(bpy.types.Operator):
    bl_idname = "workspace_launcher.analyze"
    bl_label = "Analyze Add-on"
    bl_description = "アドオンを一度外して入れ直し、ワークスペースを作り替えるか調べます"
    bl_property = "choice"

    addon: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    only_new: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    choice: bpy.props.EnumProperty(items=_candidates, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return not engine.busy_switching()

    def invoke(self, context, event):
        found = new_addons(store.summary().get("seen")) if self.only_new else []
        if self.addon or len(found) == 1:
            self.addon = self.addon or found[0]
            return self.execute(context)
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        addon = self.addon or self.choice
        if addon not in enabled():
            self.report({"WARNING"}, "Not enabled in Preferences")
            return {"CANCELLED"}
        engine.request_analysis(addon, lambda reasons, spaces: _ask(addon, reasons, spaces))
        self.report({"INFO"}, f"Analyzing {title(addon)}…")
        return {"FINISHED"}


def _profiles(self, context):
    _profile_items.clear()
    _profile_items.extend((p.id, p.name, "") for p in model.profiles(store.load()))
    return _profile_items or [("", "No profile", "")]


class WORKSPACELAUNCHER_OT_classify(bpy.types.Operator):
    bl_idname = "workspace_launcher.classify"
    bl_label = "Analyze Result"
    bl_description = "調べたアドオンをどう使うか選びます"

    addon: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    action: bpy.props.EnumProperty(name="Action", options={"SKIP_SAVE"}, items=[
        ("NEW", "Add to New Profile", "このアドオンのプロファイルを作ります"),
        ("EXISTING", "Add to Existing Profile", "今あるプロファイルに加えます"),
        ("SHARED", "Keep Shared", "どのプロファイルでも有効のままにします")])
    name: bpy.props.StringProperty(name="Name", options={"SKIP_SAVE"})
    profile: bpy.props.EnumProperty(name="Profile", items=_profiles)

    def invoke(self, context, event):
        if not _result:
            return {"CANCELLED"}
        self.addon, self.reasons, _ = _result
        self.managed = self.addon in model.managed(store.load())
        info = known.KNOWN.get(self.addon.rsplit(".", 1)[-1])
        self.name = info[0] if info else title(self.addon)
        self.restart = self.addon in store.load()["restart"]
        self.action = "NEW" if self.reasons and not self.managed else "SHARED"
        return context.window_manager.invoke_props_dialog(self, width=420)

    def draw(self, context):
        column = self.layout.column()
        head = "Customizes Workspace" if self.reasons else "No workspace changes found"
        column.label(text=f"{title(self.addon)}: {head}", icon="INFO")
        for reason in self.reasons:
            column.label(text=reason, icon="DOT")
        if not self.reasons:
            column.label(text="ボタンを押して初めて画面を変えるアドオンは、調べても分かりません。手動で追加できます。")
        if self.restart:
            column.label(text="Restart Required: 外しきれないものがありました。", icon="ERROR")
        if self.managed:
            column.label(text="このアドオンは、すでにプロファイルに入っています。")
            return
        column.separator()
        column.prop(self, "action", expand=True)
        if self.action == "NEW":
            column.prop(self, "name")
        elif self.action == "EXISTING":
            column.prop(self, "profile")

    def execute(self, context):
        global _result
        if not _result or _result[0] != self.addon:
            return {"CANCELLED"}
        spaces, _result = _result[2], None
        data = store.load()
        model.mark_seen(data, [self.addon])
        managed = self.addon in model.managed(data)
        target = ""
        if not managed and self.action == "NEW":
            info = known.KNOWN.get(self.addon.rsplit(".", 1)[-1])
            profile = model.new_profile(self.name or (info[0] if info else title(self.addon)), [self.addon],
                                        *(info[1:] if info else ()))
            model.add_profile(data, profile)
            target = profile.id
        elif not managed and self.action == "EXISTING" and model.find(data, self.profile):
            model.edit_profile(data, self.profile, "add_addon", self.addon)
            target = self.profile
        if not target:  # 共有のまま。何も切り替えない
            store.save(data)
            return {"FINISHED"}
        for name in spaces:  # 調べるときに増えたワークスペースは、このプロファイルのもの
            if name in bpy.data.workspaces:
                bpy.data.workspaces[name][engine.WORKSPACE_KEY] = target
        engine.trust_loaded([self.addon])
        prefs.apply(data)
        return {"FINISHED"}


CLASSES = (WORKSPACELAUNCHER_OT_analyze, WORKSPACELAUNCHER_OT_classify)
