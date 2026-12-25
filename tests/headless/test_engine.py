import importlib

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
