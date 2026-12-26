"""既知アドオンの初期値 (データのみ)。
モジュール名の末尾 -> (Profile 名, enter_operator, workspace_names, reenter_operator, reenter_prefs)。
reenter_* は、2 回目から確認画面を出さずに開くための呼び出し。
"""

KNOWN = {
    "allset": ("Maya", "allset.switch_mode(mode='MAYA')", ["Maya-style"], "", {}),
    "nemo_kit": ("Nemo", "nemo_kit.start('INVOKE_DEFAULT')", ["Motion"],
                 "nemo_kit.start('EXEC_DEFAULT', look=False)", {"keys": "after_keys"}),
}

# モジュール名の末尾 -> (同梱するスクショの名前, アイコン)
LOOKS = {"allset": ("maya", "MESH_CUBE"), "nemo_kit": ("nemo", "IMAGE_ALPHA")}
BLENDER_LOOK = ("blender", "BLENDER")
OTHER_LOOK = ("", "WORKSPACE")


def look(profile):
    """プロファイルのスクショの名前とアイコン。"""
    if profile.id == "blender":
        return BLENDER_LOOK
    return next((LOOKS[m.rsplit(".", 1)[-1]] for m in profile.addons
                 if m.rsplit(".", 1)[-1] in LOOKS), OTHER_LOOK)
