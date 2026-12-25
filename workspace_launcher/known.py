"""既知アドオンの初期値 (データのみ)。
モジュール名の末尾 -> (Profile 名, enter_operator, workspace_names)。
"""

KNOWN = {
    "allset": ("Maya", "allset.switch_mode(mode='MAYA')", ["Maya-style"]),
    "nemo_kit": ("Nemo", "nemo_kit.start('INVOKE_DEFAULT')", ["Motion"]),
}
