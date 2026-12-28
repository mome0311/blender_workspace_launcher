"""起動時の選択画面と初回設定 (設計書 7.1)。"""
import os

import addon_utils
import bpy

from . import engine, known, model, screen, splash, startup_file, store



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


def show_at_startup(window, launching):
    """起動時の画面を、この起動で使える形で出す (設計書 7.1 の表)。

    launching は Blender の起動中。拡張を後から有効にしたときは標準の Splash が出ていない。
    """
    if _suppressed:
        screen.show_start(window)
    elif not launching or not bpy.context.preferences.view.show_splash:  # Splash が出ていない
        screen.show(window, start=True)
    else:
        if not os.path.exists(splash.path()):
            splash.capture(window)  # 撮れなくても、Splash は出ているので横に出す
        screen.show_beside_splash(window)  # 標準の Splash の下に帯は描けない


def open_start(launching):
    """切替が終わってから、起動時の画面を出す。"""
    def show():
        if engine.busy_switching():
            return 0.1
        show_at_startup(_dialog_window(), launching)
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


def begin(launching):
    """起動時と、本拡張を有効にした直後に 1 回実行する。"""
    if bpy.app.background:
        return
    data = store.load()
    _check_startup_file(data)
    if data["seen"] is None:  # 導入した時点のアドオンは、新しいものとして案内しない
        model.mark_seen(data, [a for a in bpy.context.preferences.addons.keys() if a != __package__])
        store.save(data)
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
    engine.start_now()  # この回の中で外し終える
    if ask:
        open_start(launching)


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
            open_dialog("open_screen")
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


CLASSES = (WORKSPACELAUNCHER_OT_restore_startup, WORKSPACELAUNCHER_OT_setup)
