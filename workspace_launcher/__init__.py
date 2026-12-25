"""Workspace Launcher: ワークスペースを作り替えるアドオンを切り替えて使う。"""
import bpy
from bpy.app.handlers import persistent

from . import engine, model, prefs, store, ui

CLASSES = (prefs.WorkspaceLauncherPreferences, *ui.CLASSES)


def _startup():
    """起動時の整理: 前回のプロファイル以外の Managed を外す。"""
    data = store.load()
    if not data["profiles"]:
        return None
    target = model.find(data, data["active"]) or model.find(data, model.BLENDER)
    engine.trust_loaded(target.addons)
    # 再起動すると Restart Required は解消する
    data["restart"] = {}
    store.save(data)
    engine.request(target.id, startup=True)
    return None


@persistent
def _on_load(_):
    windows = bpy.context.window_manager.windows
    if bpy.app.background or not windows:
        return
    data = store.load()
    profile_id = windows[0].workspace.get(engine.WORKSPACE_KEY)
    if profile_id and profile_id != data["active"] and model.find(data, profile_id):
        engine.request(profile_id)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.STATUSBAR_HT_header.append(ui.draw_statusbar)
    ui.register_keys()
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.timers.register(_startup, first_interval=0.0, persistent=True)


def unregister():
    engine.restore_all()
    engine.stop()
    if bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    bpy.app.handlers.load_post.remove(_on_load)
    bpy.types.STATUSBAR_HT_header.remove(ui.draw_statusbar)
    ui.unregister_keys()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
