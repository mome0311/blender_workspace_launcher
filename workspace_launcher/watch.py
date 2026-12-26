"""ワークスペースの監視 (設計書 7 章)。割当に合わせて切り替え、増えたものに割り当てる。"""
import bpy
from bpy.app.handlers import persistent

from . import engine, model, store

INTERVAL = 0.25

_windows = {}   # ウィンドウ -> 直前に表示していたワークスペースの session_uid
_seen = None    # 既にあるワークスペースの session_uid


@persistent
def reset(*_):
    """ファイルを開いた直後にあるものは、増えた扱いにしない。"""
    global _seen
    _windows.clear()
    _seen = None


def prime():
    """まだ一度も見ていなければ、今あるワークスペースを覚える。"""
    global _seen
    if _seen is None:
        _seen = {space.session_uid for space in bpy.data.workspaces}


def _tick():
    global _seen
    if engine.busy_switching():
        _windows.clear()  # 切替中の画面の変化では切り替えない
        return INTERVAL
    summary = store.summary()
    active = summary["active"]
    spaces = list(bpy.data.workspaces)
    if _seen is not None and active:
        new = [space for space in spaces if space.session_uid not in _seen]
        for space in new:
            if engine.WORKSPACE_KEY not in space:
                space[engine.WORKSPACE_KEY] = active
        if new:
            data = store.load()
            if model.mark_entered(data, active, [space.name for space in new]):
                store.save(data)
    _seen = {space.session_uid for space in spaces}

    changed = None
    for window in bpy.context.window_manager.windows:
        if window.screen.is_temporary:
            continue
        space = window.workspace
        previous = _windows.get(window.as_pointer())
        _windows[window.as_pointer()] = space.session_uid
        if engine.WORKSPACE_KEY not in space:
            engine.free_workspace = space.name
        if previous is not None and previous != space.session_uid:
            changed = space
    if changed and summary.get("auto_switch", True):
        profile_id = changed.get(engine.WORKSPACE_KEY)
        if profile_id != active and profile_id in {row[0] for row in summary["profiles"]}:
            engine.request(profile_id, show=False)
    return INTERVAL


def register():
    reset()
    bpy.app.handlers.load_post.append(reset)
    bpy.app.timers.register(_tick, first_interval=INTERVAL, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    bpy.app.handlers.load_post.remove(reset)
    reset()
