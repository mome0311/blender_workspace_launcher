import importlib
import os

import bpy  # isort: skip  (addon_utils より先に読み込む)
import addon_utils
import pytest

LAUNCHER = "bl_ext.user_default.workspace_launcher"
MAYA, NEMO, SHARED = "wl_mock_maya", "wl_mock_nemo", "wl_mock_shared"


@pytest.fixture(scope="module")
def wl():
    addon_utils.enable(LAUNCHER, default_set=True, handle_error=None)
    for mod in (MAYA, NEMO, SHARED, "wl_mock_broken", "wl_mock_leaky"):
        bpy.context.preferences.addons.new().module = mod
    for mod in (MAYA, NEMO, SHARED):
        addon_utils.enable(mod, default_set=True, handle_error=None)
    known = importlib.import_module(LAUNCHER + ".known")
    known.KNOWN.clear()  # known.py が空でも切替は動く
    names = ("engine", "model", "store", "footprint")
    return {n: importlib.import_module(f"{LAUNCHER}.{n}") for n in names}


@pytest.fixture(scope="module")
def ids(wl):
    model, store = wl["model"], wl["store"]
    data = store.load()
    made = {}
    for name, addons in (("maya", [MAYA]), ("nemo", [NEMO]), ("broken", [NEMO, "wl_mock_broken"]),
                         ("leaky", ["wl_mock_leaky"])):
        profile = model.new_profile(name, addons)
        model.add_profile(data, profile)
        made[name] = profile.id
    store.save(data)
    wl["engine"].trust_loaded([MAYA, NEMO])
    made["blender"] = model.BLENDER
    return made


def loaded():
    return {m for m in (MAYA, NEMO, SHARED, "wl_mock_broken", "wl_mock_leaky")
            if addon_utils.check(m)[1]}


def test_roundtrips_do_not_grow(wl, ids, monkeypatch):
    engine, footprint = wl["engine"], wl["footprint"]
    disabled = []
    original = addon_utils.disable
    monkeypatch.setattr(addon_utils, "disable",
                        lambda mod, **kw: (disabled.append(mod), original(mod, **kw)))
    bpy.context.preferences.addons[MAYA]  # Preferences に残ることを最後にも見る
    bpy.types.Scene.wl_probe = bpy.props.IntProperty()
    bpy.context.scene.wl_probe = 7
    counts = {}
    for i in range(10):
        for name, expected in (("maya", MAYA), ("nemo", NEMO), ("blender", None)):
            engine.run(ids[name])
            assert loaded() == {SHARED} | ({expected} if expected else set())
            counts.setdefault(name, footprint.counts())
            assert footprint.counts() == counts[name], (i, name)
    assert SHARED not in disabled
    data = wl["store"].load()
    assert data["restart"] == {} and data["error"] == ""
    assert bpy.context.scene.wl_probe == 7
    assert MAYA in bpy.context.preferences.addons


def test_appearance_follows_profile(wl, ids):
    engine = wl["engine"]
    theme = bpy.context.preferences.themes[0]
    system = bpy.context.preferences.system
    engine.run(ids["maya"])
    base = (list(theme.view_3d.grid), system.use_region_overlap, bpy.context.preferences.view.border_width)
    engine.run(ids["nemo"])
    theme.view_3d.grid = (1.0, 0.0, 0.0, 1.0)
    system.use_region_overlap = not base[1]
    bpy.context.preferences.view.border_width = base[2] + 2
    look = (list(theme.view_3d.grid), system.use_region_overlap, bpy.context.preferences.view.border_width)
    for name, expected in (("maya", base), ("nemo", look), ("blender", base), ("nemo", look)):
        engine.run(ids[name])
        assert (list(theme.view_3d.grid), system.use_region_overlap,
                bpy.context.preferences.view.border_width) == expected, name


def test_register_error_falls_back_to_blender(wl, ids):
    engine, store, model = wl["engine"], wl["store"], wl["model"]
    engine.run(ids["maya"])
    engine.run(ids["broken"])
    data = store.load()
    assert data["active"] == model.BLENDER
    assert "wl_mock_broken" in data["error"]
    assert loaded() == {SHARED}
    engine.run(ids["maya"])
    assert store.load()["error"] == "" and loaded() == {SHARED, MAYA}


def test_leftovers_are_detected(wl, ids):
    engine, store = wl["engine"], wl["store"]
    original = bpy.types.VIEW3D_HT_tool_header.draw
    engine.run(ids["leaky"])
    engine.run(ids["blender"])
    reasons = store.load()["restart"]["wl_mock_leaky"]
    bpy.types.VIEW3D_HT_tool_header.draw = original
    assert any(r.startswith("handler depsgraph_update_post") for r in reasons), reasons
    assert any(r.startswith("draw VIEW3D_HT_tool_header") for r in reasons), reasons
    assert any(r.startswith("key Window: wl_mock.leak") for r in reasons), reasons
    keys = bpy.context.window_manager.keyconfigs.addon.keymaps["Window"].keymap_items
    assert "wl_mock.leak" not in [k.idname for k in keys]
    assert not any(fn.__module__ == "wl_mock_leaky" for fn in bpy.app.handlers.depsgraph_update_post)


def test_failure_keeps_blender_look(wl, ids):
    engine = wl["engine"]
    theme = bpy.context.preferences.themes[0]
    engine.run(ids["blender"])
    theme.view_3d.grid = (0.0, 1.0, 0.0, 1.0)
    engine.run(ids["broken"])
    assert list(theme.view_3d.grid) == [0.0, 1.0, 0.0, 1.0]
    for name in ("maya", "blender"):
        engine.run(ids[name])
    assert list(theme.view_3d.grid) == [0.0, 1.0, 0.0, 1.0]


def test_cancelled_initial_goes_to_next_request(wl, ids, monkeypatch):
    engine, store = wl["engine"], wl["store"]
    engine.run(ids["maya"])
    monkeypatch.setattr(engine, "_operator_busy", lambda managed: True)
    engine.run(ids["nemo"], initial=True)  # 5 秒で中止する
    assert store.load()["active"] == ids["maya"] and MAYA in loaded() and NEMO not in loaded()
    assert store.load()["error"] == "Finish the current operation first"
    monkeypatch.undo()
    engine.request(ids["nemo"])
    assert engine._pending[1]  # initial を引き継ぐ
    engine.stop()
    assert not engine._inactive and not engine._trusted
    engine.trust_loaded([MAYA])


def test_exception_settles_to_blender(wl, ids, monkeypatch):
    engine, store = wl["engine"], wl["store"]
    engine.run(ids["maya"])

    def fail(*_):
        raise RuntimeError("boom")

    monkeypatch.setattr(engine, "_apply", fail)
    engine.request(ids["nemo"])
    while engine.busy_switching():
        engine._tick()
    data = store.load()
    assert data["active"] == ids["blender"] and loaded() == {SHARED}
    assert data["error"].startswith("Switch failed")
    engine.stop()


def test_preferences_edits(wl, ids):
    engine, store, model = wl["engine"], wl["store"], wl["model"]
    engine.run(ids["blender"])
    ops = bpy.ops.workspace_launcher

    def settle():
        while engine.busy_switching():
            engine._tick()

    ops.add_profile(name="Extra")
    extra = model.profiles(store.load())[-1].id
    ops.add_addon(profile=extra, addon=SHARED)  # 管理対象になり、Blender プロファイルでは外れる
    settle()
    assert SHARED not in loaded()
    ops.edit_profile(profile=extra, action="remove")  # どこにも入らなくなったので戻る
    settle()
    assert SHARED in loaded() and model.find(store.load(), extra) is None
    assert store.load()["error"] == ""
    engine.stop()


def test_removing_active_profile_restores_blender_look(wl, ids):
    engine, store, model = wl["engine"], wl["store"], wl["model"]
    ops = bpy.ops.workspace_launcher
    engine.run(ids["blender"])
    theme = bpy.context.preferences.themes[0].view_3d
    base = tuple(theme.wire)
    ops.add_profile(name="Look")
    look = model.profiles(store.load())[-1].id
    engine.run(look)
    theme.wire = (1.0, 0.0, 0.0)
    blender_before = store.load()["blender_appearance"]
    ops.edit_profile(profile=look, action="remove")
    while engine.busy_switching():
        engine._tick()
    data = store.load()
    assert data["active"] == model.BLENDER and data["error"] == ""
    assert tuple(theme.wire) == pytest.approx(base)
    assert data["blender_appearance"] == blender_before
    engine.stop()


def test_start_workspace_for_blender_profile(wl, ids):
    store, model = wl["store"], wl["model"]
    bpy.ops.workspace_launcher.start_workspace("EXEC_DEFAULT", profile=model.BLENDER, workspace="Modeling")
    assert model.find(store.load(), model.BLENDER).start_workspace == "Modeling"
    bpy.ops.workspace_launcher.start_workspace("EXEC_DEFAULT", profile=model.BLENDER, workspace="-")
    assert model.find(store.load(), model.BLENDER).start_workspace == ""


def test_enter_call_falls_back_without_preferences(wl, ids):
    engine, model = wl["engine"], wl["model"]
    profile = model.new_profile("P", [MAYA], "a.b('INVOKE_DEFAULT')", (),
                                "a.b('EXEC_DEFAULT', look=False)", {})
    assert engine._enter_call(profile)[1] == "INVOKE_DEFAULT"
    profile.entered = True
    assert engine._enter_call(profile) == ("a.b", "EXEC_DEFAULT", {"look": False})
    profile.reenter_prefs = {"keys": "after_keys"}  # 模擬には Preferences がない
    assert engine._enter_call(profile)[1] == "INVOKE_DEFAULT"


def test_choice_after_cancelled_initial_is_remembered(wl, ids, monkeypatch):
    engine, store = wl["engine"], wl["store"]
    engine.run(ids["blender"])
    monkeypatch.setattr(engine, "_operator_busy", lambda managed: True)
    engine.run(ids["nemo"], initial=True)
    monkeypatch.undo()
    engine.request(ids["maya"])
    while engine.busy_switching():
        engine._tick()
    assert store.load()["last"] == ids["maya"]
    engine.stop()


def test_startup_file_backup_and_restore(wl, ids):
    startup_file = importlib.import_module(LAUNCHER + ".startup_file")
    data = wl["model"].empty_data()
    file = startup_file.path()

    def write(text):
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(file, "w") as f:
            f.write(text)

    def read():
        with open(file) as f:
            return f.read()

    assert not os.path.exists(file)
    startup_file.check(data)                  # 最初は起動ファイルがない
    write("mine")
    assert startup_file.check(data) and data["startup_changed"]
    assert startup_file.restore(data) and not os.path.exists(file)  # 「なし」に戻す
    write("mine")
    data["startup_hash"] = None
    startup_file.check(data)
    write("other add-on")
    assert startup_file.check(data) and data["startup_changed"]
    assert startup_file.restore(data) and read() == "mine" and not data["startup_changed"]
    assert any(d == startup_file.digest(file) for _, d in startup_file.backups())
    overwritten = [n for n, d in startup_file.backups() if d != startup_file.digest(file)][-1]
    assert startup_file.restore(data, overwritten) and read() == "other add-on"  # 現物は残る
    for i in range(8):
        write(f"v{i}")
        startup_file.check(data)
    assert len(startup_file.backups()) == startup_file.KEEP
    assert not startup_file.restore(data, "../x.blend")
    os.remove(file)


@pytest.fixture
def startup(wl):
    """空の控えと、startup.blend を書く関数。"""
    module = importlib.import_module(LAUNCHER + ".startup_file")

    def write(text):
        os.makedirs(os.path.dirname(module.path()), exist_ok=True)
        with open(module.path(), "w") as f:
            f.write(text)

    def read():
        with open(module.path()) as f:
            return f.read()

    def clear():
        for name, _ in module.backups():
            os.remove(os.path.join(module.folder(), name))
        if os.path.exists(module.path()):
            os.remove(module.path())

    clear()
    yield module, write, read, wl["model"].empty_data()
    clear()


def test_restored_oldest_survives_next_overwrite(startup):
    module, write, read, data = startup
    for text in "ABCDE":
        write(text)
        module.check(data)
        data["startup_changed"] = False  # 知らせた
    oldest = module.backups()[0][0]
    assert module.restore(data, oldest) and read() == "A"
    write("X")
    assert module.check(data)
    assert module.restore(data) and read() == "A"


def test_restore_goes_back_before_the_first_unnoticed_change(startup):
    module, write, read, data = startup
    write("A")
    module.check(data)
    for text in "BCDEFGH":  # 知らせる前に何度も変わる
        write(text)
        module.check(data)
    assert len(module.backups()) == module.KEEP
    assert module.restore(data) and read() == "A"
    write("B")
    module.check(data)
    write("A")  # 元に戻っていれば知らせない
    module.check(data)
    assert not data["startup_changed"]


PLAIN = "wl_mock_plain"


def test_analyze_judges_and_restores(wl):
    engine, store, footprint = wl["engine"], wl["store"], wl["footprint"]
    if PLAIN not in bpy.context.preferences.addons.keys():
        addon_utils.enable(PLAIN, default_set=True, handle_error=None)
    for addon, customizes in ((PLAIN, False), (MAYA, True), (NEMO, True)):
        if not engine.is_loaded(addon):
            addon_utils.enable(addon, default_set=False, handle_error=None)
        counts = footprint.counts()
        look = importlib.import_module(LAUNCHER + ".appearance").capture()
        reasons, spaces = engine.run_analysis(addon)
        assert bool(reasons) is customizes, (addon, reasons)
        assert engine.is_loaded(addon), addon
        assert footprint.counts() == counts, addon
        assert importlib.import_module(LAUNCHER + ".appearance").capture() == look
        assert store.load()["error"] == ""


def test_analyze_leaves_disabled_addon_disabled(wl):
    engine = wl["engine"]
    if engine.is_loaded(MAYA):
        addon_utils.disable(MAYA, default_set=False)
    reasons, _ = engine.run_analysis(MAYA)
    assert reasons and not engine.is_loaded(MAYA)
    assert MAYA in bpy.context.preferences.addons


def test_classify_choices(wl):
    engine, model, store = wl["engine"], wl["model"], wl["store"]
    analyze = importlib.import_module(LAUNCHER + ".analyze")
    data = store.load()
    existing = model.new_profile("existing", [NEMO])
    model.add_profile(data, existing)
    store.save(data)

    def choose(addon, **kwargs):
        analyze._result = (addon, [], [])
        bpy.ops.workspace_launcher.classify("EXEC_DEFAULT", addon=addon, **kwargs)
        engine.stop()  # 切替の予約はここでは実行しない
        return store.load()

    data = choose(PLAIN, action="SHARED")
    assert PLAIN not in model.managed(data) and PLAIN in data["seen"]
    data = choose(PLAIN, action="EXISTING", profile=existing.id)
    assert model.find(data, existing.id).addons == [NEMO, PLAIN]
    data = choose(SHARED, action="NEW", name="Fresh")
    assert [p.addons for p in model.profiles(data) if p.name == "Fresh"] == [[SHARED]]


def test_start_screen_falls_back_even_if_splash_cannot_be_removed(wl, monkeypatch):
    screen = importlib.import_module(LAUNCHER + ".screen")
    shown = []

    def fail(*args):
        raise RuntimeError("broken")

    def locked(path):
        raise PermissionError("in use")

    monkeypatch.setattr(screen, "Screen", lambda *a, **k: type("S", (), {"free": lambda self: None})())
    monkeypatch.setattr(screen, "_show_start", fail)
    monkeypatch.setattr(screen, "show", lambda window, start=False: shown.append(start))
    monkeypatch.setattr(screen.os, "remove", locked)
    screen.show_start(None)
    assert shown == [True]


def test_replaced_draw_that_keeps_draw_funcs(wl):
    """Nemo のように元の一覧を引き継ぐ差し替えは見つけ、append だけの追加は置き換えにしない。"""
    footprint = wl["footprint"]
    cls = bpy.types.TOPBAR_HT_upper_bar
    before = footprint.chrome()

    def extra(self, context):
        pass

    cls.append(extra)
    assert footprint.replaced(before, footprint.chrome()) == []
    cls.remove(extra)
    original = cls.draw

    def draw(self, context):
        pass

    draw._draw_funcs = original._draw_funcs
    cls.draw = draw
    try:
        assert footprint.replaced(before, footprint.chrome()) == [cls.__name__]
    finally:
        cls.draw = original


def test_known_addon_is_reported(wl):
    engine = wl["engine"]
    known = importlib.import_module(LAUNCHER + ".known")
    known.KNOWN[PLAIN] = ("Plain", "", [], "", {})
    try:
        if not engine.is_loaded(PLAIN):
            addon_utils.enable(PLAIN, default_set=True, handle_error=None)
        reasons, _ = engine.run_analysis(PLAIN)
        assert len(reasons) == 1 and "Plain" in reasons[0]
    finally:
        known.KNOWN.clear()


def test_new_header_is_not_a_replacement(wl):
    """自分用のヘッダーを足すだけのアドオンは作り替えにしない。既にあるクラスへ足した属性は数える。"""
    footprint = wl["footprint"]
    before = footprint.chrome()

    class WLX_HT_extra(bpy.types.Header):
        bl_space_type = "VIEW_3D"

        def draw(self, context):
            pass

    bpy.utils.register_class(WLX_HT_extra)
    try:
        assert footprint.replaced(before, footprint.chrome()) == []
    finally:
        bpy.utils.unregister_class(WLX_HT_extra)
    added = "VIEW3D_PT_tools_active.tools_from_context"
    del before[added]   # 属性がまだなかったクラスに足された場合と同じ
    cls = bpy.types.VIEW3D_PT_tools_active
    original = cls.__dict__["tools_from_context"]
    cls.tools_from_context = classmethod(lambda c, context, mode=None: None)
    try:
        assert footprint.replaced(before, footprint.chrome()) == [added]
    finally:
        cls.tools_from_context = original


def test_isolated_data_starts_in_the_profile(wl):
    model = wl["model"]
    isolated = importlib.import_module(LAUNCHER + ".isolated")
    data = model.empty_data()
    profile = model.new_profile("Maya", [MAYA])
    model.add_profile(data, profile)
    data.update(active=profile.id, edits={MAYA: [{"kind": "add"}]})
    child = isolated.child_data(data, profile.id)
    assert model.startup_target(child, "", None) == (profile.id, False, True)
    assert child["active"] == model.BLENDER and child["edits"] == data["edits"]
    assert data["active"] == profile.id


def test_isolated_copy_failure_is_a_short_error(wl, ids, monkeypatch):
    isolated = importlib.import_module(LAUNCHER + ".isolated")

    def fail(source, dest):
        raise PermissionError("in use")

    monkeypatch.setattr(isolated, "_copy_config", fail)
    monkeypatch.setattr(isolated.bpy, "app", type("A", (), {"binary_path": "blender"})())
    with pytest.raises(isolated.Error, match="Could not copy"):
        isolated.prepare(ids["maya"])
