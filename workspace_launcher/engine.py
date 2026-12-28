"""切替の状態機械 (設計書 5 章)。アドオンの有効化 / 無効化を呼ぶ唯一の場所。

_switch はジェネレーターで、yield した秒数だけ待ってから続きを実行する。
"""
import json
import time
import traceback

import addon_utils
import bpy
from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active

from . import appearance, footprint, keymap_edits, known, model, store

WORKSPACE_KEY = "workspace_launcher_profile"

_pending = None
_job = None
_trusted = set()     # キー変更が Blender 側に正しく載っているアドオン
_inactive = {}       # addon -> 有効化する前に無効だった標準キー
on_switched = None   # 切替の後に呼ぶ (メニューの追記し直し)
on_enter = None      # enter_operator を呼ぶ直前に呼ぶ (増えるワークスペースの監視)
on_workspaces_changed = None   # 本拡張の操作でワークスペースが増えた後に呼ぶ (使用中のものにしない)
_released = []       # Managed でなくなり、有効に戻すアドオン
free_workspace = ""  # 直前に表示していた未割当のワークスペース (watch が更新する)
_retry_initial = False   # 中止した initial は、次の要求に引き継ぐ
_analysis = None     # 予約した Analyze: (addon, 結果を受け取る関数)
SETTLE = 1.0         # 有効化の後、アドオンがタイマーで行う変更を待つ秒数


def is_loaded(addon):
    return addon_utils.check(addon)[1]


def trust_loaded(addons):
    _trusted.update(a for a in addons if is_loaded(a))


def busy_switching():
    return _job is not None or _pending is not None or _analysis is not None or bool(_released)


def request(profile_id, initial=False, show=True):
    """切替を予約する。実行中の要求は最後の 1 件だけ残す。

    initial は起動時と初回設定。Preferences の順に全部読み込まれているので、逆順に全部外してから
    対象だけを入れ直す。まだ実行していない initial は、後の要求に引き継ぐ。
    """
    global _pending
    record = not initial  # ユーザーが選んだ切替は "Last Used" に残す
    if _retry_initial or (_pending and _pending[1]):
        initial = True
    _pending = (profile_id, initial, show, record)
    _schedule()


def request_analysis(addon, done):
    """Analyze を予約する。done(理由の一覧, 増えたワークスペース名) で結果を返す。失敗は None。"""
    global _analysis
    _analysis = (addon, done)
    _schedule()


def set_base_look():
    """今の見た目を基準にする。切替中は呼ばない。"""
    data = store.load()
    model.rebase(data, appearance.capture())
    store.save(data)


def release_later(addons):
    """operator の中からはアドオンを有効化せず、タイマーから実行する。"""
    _released.extend(addons)
    _schedule()


def start_now():
    """予約した切替を、次のタイマーを待たずに最初の待ちまで進める (起動時、設計書 5 章)。

    次の回に回すと、アドオンが起動直後のタイマーでファイルを入れ替える方が先になる。
    """
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    delay = _tick()
    if delay is not None:
        bpy.app.timers.register(_tick, first_interval=delay, persistent=True)


def _schedule():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.01, persistent=True)


def run(profile_id, initial=False):
    """タイマーを使わずに最後まで実行する (テスト用)。"""
    for delay in _switch(profile_id, initial):
        time.sleep(delay)


def stop():
    global _pending, _job, _retry_initial, _analysis
    _pending = _job = _analysis = None
    _retry_initial = False
    _released.clear()
    _inactive.clear()  # モジュールは残るため、入れ直しの後に誤った残留を出さないようにする
    _trusted.clear()
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)


def _tick():
    global _pending, _job, _analysis
    if _job is None:
        if _released:
            addons, _released[:] = list(_released), []
            try:
                release(addons)
            except Exception:
                traceback.print_exc()
        if _pending is not None:
            _job, _pending = _switch(*_pending), None
        elif _analysis is not None:
            _job = _analyze(*_analysis)
        else:
            return None
    try:
        return next(_job)
    except StopIteration:
        pass
    except Exception as e:  # 例外でタイマーを止めない
        traceback.print_exc()
        _fall_back(f"Switch failed: {e}")
    _job = None
    return 0.01 if _pending or _analysis else None


def _report(message):
    data = store.load()
    data["error"] = message
    store.save(data)
    print("Workspace Launcher:", message)


def _fall_back(message):
    """想定外の例外の後は、Blender プロファイルに確定させる。"""
    data = store.load()
    try:
        for addon in reversed([a for a in model.managed(data) if is_loaded(a)]):
            _disable(data, addon)
        if data["base"]:
            appearance.apply(model.overlay(data["base"], data["blender_appearance"]))
        data["active"] = model.BLENDER
    except Exception:
        traceback.print_exc()
    data["error"] = message
    store.save(data)
    if on_switched:
        on_switched()
    redraw()


def _operator_busy(managed):
    for window in bpy.context.window_manager.windows:
        for operator in window.modal_operators:
            if operator is None:
                continue
            cls = bpy.types.Operator.bl_rna_get_subclass_py(operator.bl_idname)
            module = cls.__module__ if cls else ""
            if module.startswith(__package__ + "."):  # 画面の見張り役は次のイベントまで残る
                continue
            if not any(model.owns(a, module) for a in managed):
                return True
    return bpy.app.is_job_running("RENDER") or bpy.app.is_job_running("OBJECT_BAKE")


def _stop_playback():
    for window in bpy.context.window_manager.windows:
        if window.screen.is_animation_playing:
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.animation_cancel(restore_frame=False)


def _call(function, addon):
    """enable / disable を呼び、見た目以外の Preferences の変化を戻す。例外の一覧を返す。"""
    errors = []
    before = appearance.snapshot_other()
    function(addon, default_set=False, handle_error=errors.append)
    appearance.restore_other(before)
    return errors


def _disable(data, addon):
    own = footprint.operator_ids(addon)
    _count_keys(data, addon, own)
    tools = _tools()
    errors = _call(addon_utils.disable, addon)
    _remove_revived_tools(tools)
    _trusted.discard(addon)
    standard = data["owned"].get(addon, [])
    left = footprint.leftovers(addon, own, standard, _inactive.pop(addon, None))
    if left or errors:
        footprint.clean(addon, own)
        reason = [repr(e) for e in errors] + left
        data["restart"][addon] = reason[:20]
        print("Workspace Launcher: 残留", addon, reason[:20])


def _capture(data, addons):
    """有効なアドオンのキー変更を記録する。適用できなかった記録は残す。"""
    addons = [a for a in addons if a in _trusted or not data["edits"].get(a)]
    for addon, records in keymap_edits.capture(addons, data["owned"]).items():
        data["edits"][addon] = records + data["unapplied"].get(addon, [])


def _apply(data, addons):
    records = {a: data["edits"].get(a, []) for a in addons}
    failed = keymap_edits.apply(records)
    for addon in addons:
        data["unapplied"][addon] = failed.get(addon, [])
    _trusted.update(addons)


def _tools():
    """3D Viewport のツール ID をモードごとに返す。"""
    def walk(items, out):
        for item in items:
            if hasattr(item, "idname"):
                out.add(item.idname)
            elif isinstance(item, (tuple, list)):
                walk(item, out)
        return out

    return {mode: walk(items, set()) for mode, items in VIEW3D_PT_tools_active._tools.items()}


def _without(items, ids):
    for item in items:
        if hasattr(item, "idname"):
            if item.idname not in ids:
                yield item
        elif isinstance(item, (tuple, list)):
            group = type(item)(_without(item, ids))
            if group:
                yield group
        else:
            yield item


def _remove_revived_tools(before):
    """無効化の後に新しく現れたツールを除く。

    Maya は無効化のときに古いツール一覧を書き戻すため、先に外したアドオンのツールが復活し、
    次の有効化が "Tool already exists" で失敗する。一覧は差し替えず、中身を書き換える。
    """
    for mode, ids in _tools().items():
        revived = ids - before.get(mode, set())
        if revived:
            items = VIEW3D_PT_tools_active._tools[mode]
            items[:] = list(_without(items, revived))


def _record_keys(data, addon, before, after):
    """有効化で増えたキーを記録する。"""
    data["owned"][addon] = keymap_edits.standard_keys(before, after)
    data["events"][addon] = sorted(model.events(after - before))


def _count_keys(data, addon, own):
    """今あるキーを記録に足す。アドオンは有効化の後 (enter_operator など) にもキーを増やす。"""
    now = model.events(k for k in keymap_edits.addon_items() if json.loads(k)[1]["idname"] in own)
    data["events"][addon] = sorted(now.union(data["events"].get(addon, ())))


def _modals_closing():
    return any(m is None for w in bpy.context.window_manager.windows for m in w.modal_operators)


def run_analysis(addon):
    """タイマーを使わずに Analyze を最後まで実行する (テスト用)。"""
    result = []
    for delay in _analyze(addon, lambda *values: result.append(values)):
        time.sleep(delay)
    return result[0]


def _analyze(addon, done):
    """対象を一度外して入れ直し、差分で作り替えるアドオンか調べる (設計書 9 章)。

    終わったら、有効かどうか、見た目、キー変更を元に戻す。
    """
    global _analysis
    _analysis = None
    data = store.load()
    managed = model.managed(data)
    waited = 0.0
    # アドオンの常駐モーダルは消えないので待たない。待つのは Blender の操作とレンダリング
    while _operator_busy([*bpy.context.preferences.addons.keys()]):
        if waited >= 5.0:
            _report("Finish the current operation first")
            done(None, [])
            return
        waited += 0.2
        yield 0.2
    data = store.load()
    data["error"] = ""
    _stop_playback()

    was_loaded = is_loaded(addon)
    look = appearance.capture()
    if was_loaded:
        _capture(data, [addon])
        store.save(data)
        _disable(data, addon)
    waited = 0.0
    while waited < 1.0 and _modals_closing():
        waited += 0.1
        yield 0.1

    off_look, off_chrome = appearance.capture(), footprint.chrome()
    spaces = {w.name for w in bpy.data.workspaces}
    _inactive[addon] = footprint.inactive_keys()
    before = keymap_edits.addon_items()
    errors = _call(addon_utils.enable, addon)
    result, added_spaces = None, []
    if errors or not is_loaded(addon):
        data["error"] = f"Failed to enable {addon}: {errors[0] if errors else 'not loaded'}"
        print("Workspace Launcher:", data["error"])
        _disable(data, addon)
    else:
        yield SETTLE
        after = keymap_edits.addon_items()
        _record_keys(data, addon, before, after)
        added_spaces = sorted({w.name for w in bpy.data.workspaces} - spaces)
        for other in [a for a in managed if a != addon and is_loaded(a)]:
            _count_keys(data, other, footprint.operator_ids(other))
        others = set().union(*(data["events"].get(a, ()) for a in managed if a != addon))
        info = known.KNOWN.get(addon.rsplit(".", 1)[-1])
        result = model.judge(
            info[0] if info else "", footprint.replaced(off_chrome, footprint.chrome()),
            {k[1:] for k in footprint.inactive_keys() - _inactive[addon]}, model.events(after - before), others,
            added_spaces, model.diff(off_look, appearance.capture()))
        if was_loaded:
            _apply(data, [addon])
        else:
            _disable(data, addon)
    appearance.apply(look)
    store.save(data)
    if on_workspaces_changed:
        on_workspaces_changed()
    if on_switched:
        on_switched()
    redraw()
    done(result, added_spaces)


def _added_by(workspace, addons=()):
    """アドオンが作った印を持つか。addons のアドオンが作ったものは数えない。"""
    own = {a.rsplit(".", 1)[-1] for a in addons}
    return any(mark in workspace for name, (marks, _) in known.RETURN.items() if name not in own
               for mark in marks)


def _way_back():
    """Blender の配置として戻れるワークスペースがあるか。"""
    return any(w.get(WORKSPACE_KEY) == model.BLENDER
               or (WORKSPACE_KEY not in w and not _added_by(w)) for w in bpy.data.workspaces)


def _make_way_back(target):
    """ファイルごとアドオンの配置に入れ替わっていたら、外す前に戻る操作を呼ぶ。"""
    windows = bpy.context.window_manager.windows
    if bpy.app.background or not windows:
        return
    for addon in model.managed(store.load()):
        entry = known.RETURN.get(addon.rsplit(".", 1)[-1])
        if not entry or addon in target.addons or not is_loaded(addon) or _way_back():
            continue
        # 戻る操作はツール一覧を書き戻すので、ほかに読み込まれていれば先に逆順で外す (起動時)
        data = store.load()
        others = [a for a in model.managed(data) if a != addon and is_loaded(a)]
        order = list(bpy.context.preferences.addons.keys())
        others.sort(key=lambda a: order.index(a) if a in order else len(order), reverse=True)
        _capture(data, [*others, addon])
        # 戻る操作はキーを書き換えることがある。後の記録で、今の記録を上書きしない
        _trusted.discard(addon)
        store.save(data)
        for other in others:
            _disable(data, other)
        store.save(data)
        spaces = {w.name for w in bpy.data.workspaces}
        idname, context, kwargs = model.parse_call(entry[1])
        module, name = idname.split(".")
        try:
            with bpy.context.temp_override(window=windows[0]):
                getattr(getattr(bpy.ops, module), name)(context, **kwargs)
        except (AttributeError, RuntimeError, TypeError) as e:
            print("Workspace Launcher: Blender の配置へ戻れません:", e)
            continue
        for _ in range(10):
            if _way_back():
                break
            yield 0.2
        yield 0.5  # アドオンが表示を何度か選び直すのを待つ
        for workspace in bpy.data.workspaces:
            if workspace.name not in spaces and not _added_by(workspace):
                workspace[WORKSPACE_KEY] = model.BLENDER
        if on_workspaces_changed:
            on_workspaces_changed()


def _switch(target_id, initial=False, show=True, record=None):
    global _retry_initial
    data = store.load()
    target = model.find(data, target_id)
    if target is None:
        _report("Profile not found")
        return
    managed = model.managed(data)

    waited = 0.0
    while _operator_busy(managed):
        if waited >= 5.0:
            _retry_initial = initial
            _report("Finish the current operation first")
            return
        waited += 0.2
        yield 0.2
    _stop_playback()
    yield from _make_way_back(target)
    data = store.load()
    data["error"] = ""

    loaded = [a for a in managed if is_loaded(a)]
    off, on = model.plan(loaded, target)
    if initial:
        # Blender は Preferences の順に全部読み込んでいる。一部だけ先に外すと、後から読み込んだ
        # アドオンの解除が壊れることがあるため、逆順に全部外して対象だけを入れ直す
        order = list(bpy.context.preferences.addons.keys())
        loaded.sort(key=lambda a: order.index(a) if a in order else len(order))
        off, on = list(reversed(loaded)), list(target.addons)
    enabled = bpy.context.preferences.addons.keys()
    for addon in [a for a in on if a not in enabled]:
        data["error"] = f"Not enabled in Preferences: {addon}"
        on.remove(addon)

    if not data["base"]:
        data["base"] = appearance.capture()
    active = data["active"]
    if active:
        model.set_appearance(data, active, model.diff(data["base"], appearance.capture()))
        target = model.find(data, target_id)
    _capture(data, off)
    store.save(data)  # 外す前に記録を確定する

    for addon in off:
        _disable(data, addon)
    if active != target.id:
        appearance.apply(data["base"])

    waited = 0.0
    while waited < 1.0 and _modals_closing():
        waited += 0.1
        yield 0.1

    done, failed = [], False
    for addon in on:
        _inactive[addon] = footprint.inactive_keys()
        before = keymap_edits.addon_items()
        errors = _call(addon_utils.enable, addon)
        if errors or not is_loaded(addon):
            data["error"] = f"Failed to enable {addon}: {errors[0] if errors else 'not loaded'}"
            print("Workspace Launcher:", data["error"])
            for other in reversed([a for a in managed if is_loaded(a) or a == addon]):
                _disable(data, other)
            done, failed = [], True
            target = model.find(data, model.BLENDER)
            break
        _record_keys(data, addon, before, keymap_edits.addon_items())
        done.append(addon)

    _apply(data, done)
    if failed or active != target.id:
        appearance.apply(model.overlay(data["base"], target.appearance))
    data["active"] = target.id
    if (not initial if record is None else record) and not failed:
        data["last"] = target.id
    _retry_initial = False
    store.save(data)
    if on_switched:
        on_switched()
    redraw()
    if show:
        _show_workspace(target)


def redraw():
    """screen.areas の tag_redraw はトップバーに届かないため、ui_scale の再代入で全体を更新する。"""
    prefs = bpy.context.preferences
    dirty = prefs.is_dirty
    prefs.view.ui_scale = prefs.view.ui_scale
    prefs.is_dirty = dirty


def _show_workspace(profile):
    windows = bpy.context.window_manager.windows
    if bpy.app.background or not windows:
        return
    window = windows[0]
    if profile.id == model.BLENDER and not _way_back():
        # 戻る先がない (アドオンの配置で起動ファイルを保存した場合など)。標準の Layout を足す
        with bpy.context.temp_override(window=window):
            bpy.ops.workspace.append_activate(idname="Layout", filepath="<startup.blend>")
        return
    spaces = bpy.data.workspaces
    assigned = [w for w in spaces if w.get(WORKSPACE_KEY) == profile.id]
    if profile.start_workspace in spaces:
        window.workspace = spaces[profile.start_workspace]
    elif assigned:
        if window.workspace not in assigned:  # 直前に使っていたもの、Layout の順で選ぶ
            preferred = [spaces.get(free_workspace), spaces.get("Layout")]
            window.workspace = next((w for w in preferred if w in assigned), assigned[0])
    elif existing := [w for w in spaces if WORKSPACE_KEY not in w
                      and model.matches_workspace(w.name, profile.workspace_names)]:
        existing[0][WORKSPACE_KEY] = profile.id  # 前からあるものは割り当てて使う
        window.workspace = existing[0]
    elif profile.enter_operator:
        idname, context, kwargs = _enter_call(profile)
        module, name = idname.split(".")
        if on_enter:
            on_enter()
        if context.startswith("INVOKE"):
            # アドオン自身の確認画面はマウス位置に出るため、画面の中央で開く
            window.cursor_warp(window.width // 2, window.height // 2)
        with bpy.context.temp_override(window=window):
            getattr(getattr(bpy.ops, module), name)(context, **kwargs)
    elif (window.workspace.get(WORKSPACE_KEY) not in (None, profile.id)
          or (WORKSPACE_KEY not in window.workspace and _added_by(window.workspace, profile.addons))):
        free = [w for w in (spaces.get(free_workspace), spaces.get("Layout"), *spaces)
                if w and w.get(WORKSPACE_KEY) in (None, model.BLENDER) and not _added_by(w)]
        if free:
            window.workspace = free[0]


def _enter_call(profile):
    """(idname, context, 引数)。一度作った後は、確認画面を出さない呼び出しを使う。"""
    if profile.entered and profile.reenter_operator:
        idname, context, kwargs = model.parse_call(profile.reenter_operator)
        enabled = bpy.context.preferences.addons
        for argument, attribute in profile.reenter_prefs.items():
            for addon in profile.addons:
                prefs = enabled[addon].preferences if addon in enabled.keys() else None
                if hasattr(prefs, attribute):
                    kwargs[argument] = getattr(prefs, attribute)
                    break
            else:  # 設定が読めなければ、既定値で上書きしないように最初の呼び出しに戻す
                return model.parse_call(profile.enter_operator)
        return idname, context, kwargs
    return model.parse_call(profile.enter_operator)


def release(addons):
    """どの Profile にも入らなくなったアドオンを有効に戻す。"""
    data = store.load()
    managed = model.managed(data)
    back = [a for a in addons if a not in managed and not is_loaded(a)
            and a in bpy.context.preferences.addons.keys()]
    for addon in back:
        _call(addon_utils.enable, addon)
    keymap_edits.apply({a: data["edits"].get(a, []) for a in back if is_loaded(a)})
    _trusted.update(back)


def restore_all():
    """本拡張を無効化するときに、外したアドオンを戻す。

    本拡張のデータは無効化と同時に消えるため、必要な値をクロージャーに持って
    1 回限りのタイマーで実行する (Blender の終了時には実行されない)。
    """
    data = store.load()
    addons = model.managed(data)
    edits = data["edits"]
    enable, loaded, apply = addon_utils.enable, is_loaded, keymap_edits.apply

    def restore():
        back = [a for a in addons if a in bpy.context.preferences.addons.keys() and not loaded(a)]
        for addon in back:
            enable(addon, default_set=False, handle_error=lambda e: print(e))
        apply({a: edits.get(a, []) for a in back if loaded(a)})

    if addons:
        bpy.app.timers.register(restore, first_interval=0.01, persistent=True)
