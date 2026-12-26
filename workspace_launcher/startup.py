"""起動時の選択画面と初回設定 (設計書 7.1)。"""
import os

import addon_utils
import bpy

from . import engine, known, model, screen, splash, startup_file, store

_items = []  # EnumProperty の文字列は参照を保つ必要がある


def assigned(data):
    """表示中のワークスペースに割り当てた Profile の id (知らない id は無視)。"""
    windows = bpy.context.window_manager.windows
    profile_id = windows[0].workspace.get(engine.WORKSPACE_KEY) if windows else None
    return profile_id if profile_id and model.find(data, profile_id) else None


def known_addons(data):
    """有効で、まだどの Profile にも入っていない既知アドオン。[(module, info)]"""
    managed = model.managed(data)
    found = []
    for module in bpy.context.preferences.addons.keys():
        info = known.KNOWN.get(module.rsplit(".", 1)[-1])
        if info and module not in managed and addon_utils.check(module)[1]:
            found.append((module, info))
    return found


def create_profiles():
    """既知アドオンの Profile を作り、Blender プロファイルにする。作った module の一覧を返す。"""
    data = store.load()
    found = known_addons(data)
    for module, (name, *info) in found:
        model.add_profile(data, model.new_profile(name, [module], *info))
    if found:
        engine.trust_loaded([m for m, _ in found])  # 一度も外していないので、そのまま記録できる
        store.save(data)
        engine.request(model.BLENDER, initial=True)
    return [m for m, _ in found]


def _dialog_window():
    """Preferences から有効にした直後は、その手前のウィンドウに出す。"""
    windows = bpy.context.window_manager.windows
    for window in windows:
        if window.screen.is_temporary and any(a.type == "PREFERENCES" for a in window.screen.areas):
            return window
    return windows[0]


def _check_startup_file(data):
    try:
        if startup_file.check(data):
            store.save(data)
    except OSError as e:  # 控えが取れなくても起動は続ける
        print("Workspace Launcher: startup.blend を確認できません:", e)


_splash_setting = None  # 抑止する前の (show_splash, is_dirty)
_suppressed = False  # この起動で標準の Splash を止めた


def suppress_splash():
    """起動時の画面を出すときは、標準の Splash を出さない。register() から呼ぶ。"""
    global _splash_setting, _suppressed
    _suppressed = False
    preferences = bpy.context.preferences
    if bpy.app.background or not preferences.view.show_splash:
        return
    data = store.load()
    saved = os.path.join(bpy.utils.user_resource("CONFIG"), "userpref.blend")
    if (data["on_startup"] == model.ASK and data["profiles"] and os.path.exists(saved)
            and os.path.exists(splash.path())):
        _splash_setting = (True, preferences.is_dirty)
        _suppressed = True
        preferences.view.show_splash = False


def restore_splash():
    """見た目の退避や切替より先に呼ぶ (show_splash は退避の対象)。"""
    global _splash_setting
    if _splash_setting:
        preferences = bpy.context.preferences
        preferences.view.show_splash, preferences.is_dirty = _splash_setting
        _splash_setting = None


def open_start():
    """起動時の画面。初めてで絵がないときは、出ている Splash から保存する。"""
    def show():
        if engine.busy_switching():
            return 0.1
        window = _dialog_window()
        shown = not _suppressed and bpy.context.preferences.view.show_splash
        if shown and not os.path.exists(splash.path()):
            splash.capture(window)
        if not (_suppressed and screen.show_start(window)):  # 標準の Splash の下に帯は描けない
            window.cursor_warp(window.width // 2, window.height // 2)
            with bpy.context.temp_override(window=window):
                bpy.ops.workspace_launcher.choose("INVOKE_DEFAULT")
        return None

    bpy.app.timers.register(show, first_interval=0.1, persistent=True)


def open_dialog(operator):
    """切替が終わってから、ウィンドウ中央にダイアログを出す。"""
    def show():
        if engine.busy_switching():
            return 0.1
        window = _dialog_window()
        window.cursor_warp(window.width // 2, window.height // 2)
        with bpy.context.temp_override(window=window):
            getattr(bpy.ops.workspace_launcher, operator)("INVOKE_DEFAULT")
        return None

    bpy.app.timers.register(show, first_interval=0.1, persistent=True)


def begin():
    """起動時と、本拡張を有効にした直後に 1 回実行する。"""
    if bpy.app.background:
        return
    data = store.load()
    _check_startup_file(data)
    if not data["profiles"]:
        # 同じ案内は繰り返さない。以後はメニューの "Set Up Workspace Launcher…" から開ける
        if not bpy.data.filepath and model.announce(data, [m for m, _ in known_addons(data)]):
            store.save(data)
            open_dialog("setup")
        return
    saved = model.find(data, data["active"]) or model.find(data, model.BLENDER)
    engine.trust_loaded(saved.addons)  # 保存時に有効だった組は、キー変更が正しく載っている
    data["restart"] = {}  # 再起動すると解消する
    store.save(data)
    target, ask, show = model.startup_target(data, bpy.data.filepath, assigned(data))
    engine.request(target, initial=True, show=show)
    if ask:
        open_start()


def _profile_items(self, context):
    _items.clear()
    _items.extend((i, name, "") for i, name, _ in store.summary()["profiles"])
    return _items


class WorkspaceLauncherStartRow(bpy.types.PropertyGroup):
    profile: bpy.props.StringProperty()
    workspace: bpy.props.StringProperty(name="Start Workspace")


class WORKSPACELAUNCHER_OT_choose(bpy.types.Operator):
    bl_idname = "workspace_launcher.choose"
    bl_label = "Choose Workspace"
    bl_description = "作業を始めるプロファイルを選びます"

    profile: bpy.props.EnumProperty(name="Profile", items=_profile_items)
    always: bpy.props.BoolProperty(
        name="Always Start with This", description="次の起動から、この画面を出さずにこのプロファイルで始めます")
    rows: bpy.props.CollectionProperty(type=WorkspaceLauncherStartRow)
    startup_changed: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        data = store.load()
        _check_startup_file(data)
        self.startup_changed = data["startup_changed"] and startup_file.source(data) is not None
        self.rows.clear()
        for profile in (*model.profiles(data), model.find(data, model.BLENDER)):
            row = self.rows.add()
            row.profile, row.workspace = profile.id, profile.start_workspace
        last = data["last"] if model.find(data, data["last"]) else model.BLENDER
        self.profile = last
        self.always = False
        return context.window_manager.invoke_props_dialog(self, width=360, confirm_text="Start")

    def draw(self, context):
        column = self.layout.column()
        head = column.split(factor=0.5)
        head.label(text="Profile")
        head.label(text="Start Workspace")
        for row in self.rows:
            split = column.split(factor=0.5)
            split.prop_enum(self, "profile", row.profile)
            split.prop_search(row, "workspace", bpy.data, "workspaces", text="")
        column.separator()
        column.prop(self, "always")
        if self.startup_changed:
            box = column.box()
            box.label(text="startup.blend が変更されています", icon="ERROR")
            box.operator("workspace_launcher.restore_startup", text="Restore Startup File…")

    def execute(self, context):
        data = store.load()
        for row in self.rows:
            model.set_start_workspace(data, row.profile, row.workspace)
        if self.always:
            data["on_startup"] = self.profile
        data["startup_changed"] = False  # 知らせたので、次の起動からは出さない
        store.save(data)
        engine.request(self.profile)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_setup(bpy.types.Operator):
    bl_idname = "workspace_launcher.setup"
    bl_label = "Set Up Workspace Launcher"
    bl_description = "有効なアドオンからプロファイルを作ります"

    def invoke(self, context, event):
        found = known_addons(store.load())
        self.names = ", ".join(info[0] for _, info in found)
        return context.window_manager.invoke_props_dialog(
            self, width=420, confirm_text="Create" if found else "OK")

    def draw(self, context):
        column = self.layout.column()
        if self.names:
            column.label(text=f"次のプロファイルを作ります: {self.names}")
        else:
            column.label(text="対応する既知のアドオンが見つかりません。")
            column.label(text="Preferences の Workspace Launcher でプロファイルを作ってください。")

    def execute(self, context):
        if create_profiles():
            open_dialog("choose")
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_restore_startup(bpy.types.Operator):
    bl_idname = "workspace_launcher.restore_startup"
    bl_label = "Restore Startup File"
    bl_description = "startup.blend を控えから戻します。今のファイルも控えに残ります"

    backup: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        target = startup_file.source(store.load(), self.backup)
        if target is None:
            self.report({"WARNING"}, "No backup to restore")
            return {"CANCELLED"}
        self.when = (f"{startup_file.saved_time(target)} の控え" if target
                     else "起動ファイルがない状態 (Blender の初期状態)")
        return context.window_manager.invoke_props_dialog(self, width=420, confirm_text="Restore")

    def draw(self, context):
        column = self.layout.column()
        column.label(text="startup.blend を次の状態に戻します。")
        column.label(text=self.when)
        column.label(text="今のファイルも控えに残ります。次の起動と File > New から反映されます。")

    def execute(self, context):
        data = store.load()
        try:
            done = startup_file.restore(data, self.backup)
        except OSError as e:
            self.report({"ERROR"}, f"Restore failed: {e}")
            return {"CANCELLED"}
        if not done:
            self.report({"WARNING"}, "No backup to restore")
            return {"CANCELLED"}
        store.save(data)
        self.report({"INFO"}, "Startup file restored")
        return {"FINISHED"}


CLASSES = (WORKSPACELAUNCHER_OT_restore_startup, WorkspaceLauncherStartRow, WORKSPACELAUNCHER_OT_choose, WORKSPACELAUNCHER_OT_setup)
