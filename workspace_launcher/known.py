"""既知アドオンの初期値 (データのみ)。
モジュール名の末尾 -> (Profile 名, enter_operator, workspace_names, reenter_operator, reenter_prefs)。
reenter_* は、2 回目から確認画面を出さずに開くための呼び出し。
"""

KNOWN = {
    "allset": ("Maya", "allset.switch_mode(mode='MAYA')", ["Maya-style"], "", {}),
    "nemo_kit": ("Nemo", "nemo_kit.start('INVOKE_DEFAULT')", ["Motion"],
                 "nemo_kit.start('EXEC_DEFAULT', look=False)", {"keys": "after_keys"}),
}
