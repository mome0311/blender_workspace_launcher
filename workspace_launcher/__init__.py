"""Workspace Launcher: ワークスペースを作り替えるアドオンを切り替えて使う。"""
import bpy
from bpy.app.handlers import persistent

from . import analyze, engine, isolated, prefs, screen, startup, store, ui, watch

CLASSES = (*startup.CLASSES, *screen.CLASSES, *prefs.CLASSES, *analyze.CLASSES,
           *isolated.CLASSES, *ui.CLASSES)

_started = False  # 起動時の整理が済むまで、load_post からの切替はしない
_launching = False  # Blender の起動中に有効になった


def _startup():
    global _started
    _started = True
    startup.restore_splash()  # 見た目を扱う処理より先に
    startup.begin(_launching)
    return None


@persistent
def _on_load(_):
    global _launching
    if not _started:
        # 起動時だけ、register() の後・最初のタイマーの前に起動ファイルの load_post が来る
        _launching = True
    windows = bpy.context.window_manager.windows
    if not _started or bpy.app.background or not windows:
        return
    data = store.load()
    profile_id = startup.assigned(data)
    if profile_id and profile_id != data["active"]:
        engine.request(profile_id)


def register():
    global _started, _launching
    _started = _launching = False
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    screen.register()
    prefs.register()
    startup.suppress_splash()
    ui.add_menus()
    engine.on_switched = ui.add_menus
    engine.on_enter = watch.prime
    engine.on_workspaces_changed = watch.reset
    watch.register()
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.timers.register(_startup, first_interval=0.0, persistent=True)


def unregister():
    startup.restore_splash()
    screen.unregister()
    prefs.unregister()
    watch.unregister()
    engine.restore_all()
    engine.stop()
    if bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    bpy.app.handlers.load_post.remove(_on_load)
    ui.remove_menus()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
