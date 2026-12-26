import json
import importlib.util
import pathlib
import sys

path = pathlib.Path(__file__).parents[2] / "workspace_launcher" / "model.py"
spec = importlib.util.spec_from_file_location("wl_model", path)
model = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = model
spec.loader.exec_module(model)


def data():
    d = model.empty_data()
    model.add_profile(d, model.new_profile("A", ["a", "shared"]))
    model.add_profile(d, model.new_profile("B", ["b", "shared"]))
    return d


def test_roundtrip_and_managed():
    d = model.loads(model.dumps(data()))
    assert model.managed(d) == ["a", "shared", "b"]
    assert [p.name for p in model.profiles(d)] == ["A", "B"]
    assert model.find(d, model.BLENDER).addons == []
    assert model.find(d, "unknown") is None


def test_plan_keeps_common_and_reverses_disable():
    d = data()
    b = model.profiles(d)[1]
    assert model.plan(["a", "shared"], b) == (["a"], ["b"])
    assert model.plan(["a", "b"], model.find(d, model.BLENDER)) == (["b", "a"], [])


def test_parse_call():
    assert model.parse_call("x.go('INVOKE_DEFAULT', mode='M')") == ("x.go", "INVOKE_DEFAULT", {"mode": "M"})
    assert model.parse_call("x.go()") == ("x.go", "EXEC_DEFAULT", {})


def test_appearance_diff_overlay():
    base = {"k": 1, "j": 2}
    changes = model.diff(base, {"k": 3, "j": 2, "new": 0})
    assert changes == {"k": 3}
    assert model.overlay(base, {**changes, "gone": 1}) == {"k": 3, "j": 2}


def test_owns():
    assert model.owns("x.y", "x.y.z") and model.owns("x.y", "x.y")
    assert not model.owns("x.y", "x.yz")


def test_workspace_names_and_summary():
    assert model.matches_workspace("Maya-style.001", ["Maya-style"])
    assert not model.matches_workspace("Maya-style 2", ["Maya-style"])
    d = data()
    d["restart"] = {"a": ["x"]}
    assert [r[1:] for r in model.summary(d)["profiles"]] == [
        ["Blender", ""], ["A", " (Restart Required)"], ["B", ""]]


def test_startup_target():
    d = data()
    a, b = [p.id for p in model.profiles(d)]
    d["last"] = a
    assert model.startup_target(d, "", None) == (model.BLENDER, True, False)
    assert model.startup_target(d, "x.blend", None) == (a, False, False)
    assert model.startup_target(d, "x.blend", b) == (b, False, False)
    d["on_startup"] = model.LAST
    assert model.startup_target(d, "", b) == (a, False, True)
    d["on_startup"] = b
    assert model.startup_target(d, "", None) == (b, False, True)
    d["on_startup"] = "gone"
    assert model.startup_target(d, "", None) == (model.BLENDER, True, False)


def test_edit_profile():
    d = data()
    a, b = [p.id for p in model.profiles(d)]
    d["on_startup"] = b
    model.edit_profile(d, b, "up")
    assert [p.id for p in model.profiles(d)] == [b, a]
    model.edit_profile(d, a, "add_addon", "c")
    model.edit_profile(d, a, "remove_addon", "a")
    model.edit_profile(d, a, "rename", "Z")
    model.edit_profile(d, b, "remove")
    assert [(p.name, p.addons) for p in model.profiles(d)] == [("Z", ["shared", "c"])]
    assert d["on_startup"] == model.ASK


def test_blender_start_workspace_and_entered():
    d = data()
    a = model.profiles(d)[0].id
    model.set_start_workspace(d, model.BLENDER, "Modeling")
    assert model.find(d, model.BLENDER).start_workspace == "Modeling"
    d["profiles"][0]["workspace_names"] = ["Motion"]
    assert not model.mark_entered(d, a, ["Layout.001"])
    assert model.mark_entered(d, a, ["Motion.001"])
    assert model.profiles(d)[0].entered and not model.mark_entered(d, a, ["Motion"])


def test_announce_only_new_known_addons():
    d = model.empty_data()
    assert model.announce(d, [])            # 有効にした直後の 1 回
    assert not model.announce(d, [])
    assert model.announce(d, ["a"])         # 後から入れた
    assert not model.announce(d, ["a"])     # 閉じた後は繰り返さない
    assert model.announce(d, ["a", "b"])


def test_rebase_keeps_other_diffs():
    d = data()
    a, b = [p.id for p in model.profiles(d)]
    d["base"] = {"x": 1, "y": 1}
    d["blender_appearance"] = {"x": 2}
    model.set_appearance(d, a, {"x": 3})
    model.set_appearance(d, b, {"y": 4})
    d["active"] = a
    model.rebase(d, {"x": 5, "y": 5})
    assert d["base"] == {"x": 5, "y": 5} and d["blender_appearance"] == {}
    assert model.find(d, a).appearance == {} and model.find(d, b).appearance == {"y": 4}


def test_events_ignore_operator_and_keymap_space():
    def key(idname, type, ctrl=0):
        spec = {"idname": idname, "type": type, "value": "PRESS", "any": False, "shift": 0,
                "ctrl": ctrl, "alt": 0, "oskey": 0, "key_modifier": "NONE"}
        return json.dumps([["3D View", "VIEW_3D", "WINDOW"], spec])

    assert model.events([key("a.one", "W")]) == model.events([key("b.two", "W")])
    assert model.events([key("a.one", "W")]) != model.events([key("a.one", "W", ctrl=1)])


def test_judge_reasons():
    keys = {str(i) for i in range(model.SAME_KEYS)}
    assert model.judge("", [], set(), set(), set(), [], {}) == []
    assert len(model.judge("Maya", [], set(), set(), set(), [], {})) == 1
    assert model.judge("", [], set(), set(list(keys)[1:]), keys, [], {}) == []
    assert len(model.judge("", [], set(), keys, keys, [], {})) == 1
    assert len(model.judge("", ["VIEW3D_HT_header"], {("a",)}, set(), set(), ["Motion"], {"x": 1})) == 4


def test_new_addons_are_those_not_seen():
    data = model.empty_data()
    assert model.new_addons(data["seen"], ["a"]) == []  # まだ記録していない
    assert model.summary(data)["seen"] is None
    model.mark_seen(data, ["a"])
    model.add_profile(data, model.new_profile("P", ["b"]))
    assert model.new_addons(model.summary(data)["seen"], ["a", "b", "c"]) == ["c"]
