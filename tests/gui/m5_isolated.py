"""分離起動 (Open in New Blender) の確認。WSL_REAL=1 で実行する。引数: Maya / Nemo / blender。"""
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L

target = h.args()[0]
RESULT = os.path.join(h.OUT, f"m5_child_{target}.json")
CHILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "m5_child.py")


def digest():
    path = os.path.join(bpy.utils.user_resource("CONFIG"), "userpref.blend")
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def scenario():
    L.install()
    yield from L.started()
    yield 2.0
    L.save_prefs()
    # 保存していない変更も、分離起動した側に渡る
    store = L.module("store")
    data = store.load()
    data["auto_switch"] = False
    store.save(data)
    before = (digest(), sorted(bpy.context.preferences.addons.keys()), store.preferences().data)

    isolated = L.module("isolated")
    if os.path.exists(RESULT):
        os.remove(RESULT)
    isolated.EXTRA_ARGS[:] = ["--gpu-backend", "opengl", "--window-geometry", "0", "0", "1600", "900",
                              "--enable-event-simulate", "--python", CHILD, "--", RESULT]
    started = []
    original = subprocess.Popen

    def popen(command, **options):
        process = original(command, **options)
        if "--background" not in command:
            started.append(process)
        return process

    subprocess.Popen = popen
    try:
        result = bpy.ops.workspace_launcher.open_isolated(profile=L.profile_id(target))
    finally:
        subprocess.Popen = original
    h.check(result == {"FINISHED"} and len(started) == 1, "Blender をもう 1 つ起動する")
    for _ in range(400):
        yield 0.5
        if started[0].poll() is not None:
            break
    h.check(started[0].returncode == 0, f"起動した側が正常に終わる {started[0].returncode}")
    with open(RESULT, encoding="utf-8") as f:
        child = json.load(f)
    h.log("child", child)
    managed = {"Maya": [L.MAYA], "Nemo": [L.NEMO], "blender": []}[target]
    others = [a for a in (L.MAYA, L.NEMO) if a not in managed]
    h.check(child["active"] == L.profile_id(target), "指定のプロファイルで始まる")
    h.check(child["loaded"] == managed, f"対象の Managed だけを読み込む {child['loaded']}")
    h.check(not set(others) & set(child["enabled"]), "対象外は設定でも有効でない")
    h.check(not child["dialog"], "選択画面を出さない")
    h.check(child["auto_switch"] is False, "保存していない変更が渡る")
    h.check(child["config"] != bpy.utils.user_resource("CONFIG"), "専用の設定フォルダーを使う")
    h.check(child["source"] == bpy.utils.user_resource("CONFIG"), "元の設定フォルダーを引き継ぐ")
    after = (digest(), sorted(bpy.context.preferences.addons.keys()), store.preferences().data)
    h.check(after[0] == before[0], "元の userpref.blend のハッシュが変わらない")
    h.check(after[1:] == before[1:], "起動した側のアドオンとデータは変わらない")


h.run(scenario)
