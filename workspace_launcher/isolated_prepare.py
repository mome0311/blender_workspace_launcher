"""分離起動の前に、写した設定を整える。isolated.py が別の background Blender で実行する。"""
import importlib
import json
import os
import sys

import bpy

with open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8") as f:
    spec = json.load(f)

# 元の設定には絶対に保存しない
if not os.path.samefile(bpy.utils.user_resource("CONFIG"), spec["config"]):
    raise SystemExit("BLENDER_USER_CONFIG が使われていません")

addons = bpy.context.preferences.addons
for module in spec["disable"]:  # 無効化の処理は走らせず、次の起動で読み込まないようにする
    if module in addons:
        addons.remove(addons[module])
for module in (spec["package"], *spec["enable"]):
    if module not in addons:
        bpy.ops.preferences.addon_enable(module=module)

importlib.import_module(spec["package"] + ".startup").restore_splash()
importlib.import_module(spec["package"] + ".store").save(spec["data"])
bpy.ops.wm.save_userpref()
