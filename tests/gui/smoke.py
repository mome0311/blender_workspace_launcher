"""L3 土台の確認: キー、ワークスペースのタブのクリック、画像保存。"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import bpy
import harness as h


def scenario():
    import addon_utils
    addon_utils.enable("wl_mock_maya", default_set=True, handle_error=None)
    yield 1.0
    from wl_mock_maya import pings
    h.key("F5")
    yield 0.5
    h.check(pings == ["one"], "F5 キーでアドオンの operator が動く")
    h.screenshot("smoke_layout")
    before = h.window().workspace.name
    # Modeling タブ (1600x900、英語 UI の Factory 配置)
    h.click(*[int(v) for v in h.args()] or (364, 886))
    yield 1.0
    h.screenshot("smoke_tab")
    h.check(before == "Layout" and h.window().workspace.name == "Modeling", "タブのクリックで切り替わる")


h.run(scenario)
