"""Workspace Launcher: ワークスペースを作り替えるアドオンを切り替えて使う。"""
import bpy
from bpy.app.handlers import persistent

from . import engine, model, prefs, store, ui

CLASSES = (prefs.WorkspaceLauncherPreferences, *ui.CLASSES)

_started = False  # 起動時の整理が済むまで、load_post からの切替はしない


def _assigned(data):
    """表示中のワークスペースに割り当てた Profile の id (知らない id は無視)。"""
    windows = bpy.context.window_manager.windows
    profile_id = windows[0].workspace.get(engine.WORKSPACE_KEY) if windows else None
    return profile_id if profile_id and model.find(data, profile_id) else None


def _startup():
    """起動時の整理。.blend を指定した起動では、表示中のワークスペースの割当を優先する。"""
    global _started
    _started = True
    data = store.load()
    if not data["profiles"]:
        return None
    saved = model.find(data, data["active"]) or model.find(data, model.BLENDER)
    engine.trust_loaded(saved.addons)  # 保存時に有効だった組は、キー変更が正しく載っている
    target = (_assigned(data) if bpy.data.filepath else None) or saved.id
    # 再起動すると Restart Required は解消する
    data["restart"] = {}
    store.save(data)
    engine.request(target, initial=True, show=False)
    return None


@persistent
def _on_load(_):
    windows = bpy.context.window_manager.windows
    if not _started or bpy.app.background or not windows:
        return
    data = store.load()
    profile_id = _assigned(data)
    if profile_id and profile_id != data["active"]:
        engine.request(profile_id)


def register():
    global _started
    _started = False
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    ui.add_menus()
    engine.on_switched = ui.add_menus
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.timers.register(_startup, first_interval=0.0, persistent=True)


def unregister():
    engine.restore_all()
    engine.stop()
    if bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    bpy.app.handlers.load_post.remove(_on_load)
    ui.remove_menus()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
