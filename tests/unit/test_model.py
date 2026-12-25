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
