"""Profile の計算。bpy を import しない。"""
import ast
import json
import re
import uuid
from dataclasses import asdict, dataclass, field

BLENDER = "blender"
ASK, LAST = "ask", "last"   # on_startup の値。それ以外は Profile の id


@dataclass
class Profile:
    id: str
    name: str
    addons: list = field(default_factory=list)
    enter_operator: str = ""
    start_workspace: str = ""
    appearance: dict = field(default_factory=dict)
    workspace_names: list = field(default_factory=list)
    reenter_operator: str = ""   # 2 回目からの呼び出し
    reenter_prefs: dict = field(default_factory=dict)   # {引数名: アドオン Preferences の属性名}
    entered: bool = False        # enter_operator で一度ワークスペースを作ったか


def new_profile(name, addons, enter_operator="", workspace_names=(),
                reenter_operator="", reenter_prefs=None):
    return Profile(uuid.uuid4().hex, name, list(addons), enter_operator,
                   workspace_names=list(workspace_names), reenter_operator=reenter_operator,
                   reenter_prefs=dict(reenter_prefs or {}))


def empty_data():
    return {"profiles": [], "active": "", "edits": {}, "owned": {}, "base": {},
            "blender_appearance": {}, "restart": {}, "unapplied": {}, "error": "",
            "on_startup": ASK, "last": "", "auto_switch": True,
            "blender_start_workspace": "", "setup_done": False, "announced": [],
            "startup_hash": None, "startup_previous": None, "startup_changed": False,
            "events": {}, "seen": None}   # addon が足したキー / 案内が要らないアドオン


def loads(text):
    data = empty_data()
    if text:
        data.update(json.loads(text))
    return data


def dumps(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def profiles(data):
    return [Profile(**p) for p in data["profiles"]]


def add_profile(data, profile):
    data["profiles"].append(asdict(profile))


def find(data, profile_id):
    """固定の Blender プロファイルを含めて探す。"""
    if profile_id == BLENDER:
        return Profile(BLENDER, "Blender", appearance=data["blender_appearance"],
                       start_workspace=data["blender_start_workspace"])
    return next((p for p in profiles(data) if p.id == profile_id), None)


def set_appearance(data, profile_id, appearance):
    if profile_id == BLENDER:
        data["blender_appearance"] = appearance
    for p in data["profiles"]:
        if p["id"] == profile_id:
            p["appearance"] = appearance


def set_start_workspace(data, profile_id, name):
    if profile_id == BLENDER:
        data["blender_start_workspace"] = name
    for p in data["profiles"]:
        if p["id"] == profile_id:
            p["start_workspace"] = name


def mark_entered(data, profile_id, workspace_names):
    """アドオンのワークスペースが増えたら記録する。変わったときは True。"""
    for p in data["profiles"]:
        if p["id"] == profile_id and not p.get("entered") and any(
                matches_workspace(n, p["workspace_names"]) for n in workspace_names):
            p["entered"] = True
            return True
    return False


def managed(data):
    return list(dict.fromkeys(a for p in data["profiles"] for a in p["addons"]))


def plan(loaded, target):
    """(外すアドオン: 逆順, 入れるアドオン: 一覧順)。両方に入るものは触らない。"""
    off = [a for a in reversed(loaded) if a not in target.addons]
    on = [a for a in target.addons if a not in loaded]
    return off, on


def parse_call(text):
    """"a.b('INVOKE_DEFAULT', x=1)" -> ("a.b", "INVOKE_DEFAULT", {"x": 1})"""
    node = ast.parse(text, mode="eval").body
    idname = "%s.%s" % (node.func.value.id, node.func.attr)
    context = ast.literal_eval(node.args[0]) if node.args else "EXEC_DEFAULT"
    return idname, context, {k.arg: ast.literal_eval(k.value) for k in node.keywords}


def diff(base, current):
    return {k: v for k, v in current.items() if k in base and base[k] != v}


def overlay(base, changes):
    return {**base, **{k: v for k, v in changes.items() if k in base}}


def owns(addon, module):
    return module == addon or module.startswith(addon + ".")


def matches_workspace(name, names):
    """末尾の ".001" などを無視して、アドオンが作るワークスペースか調べる。"""
    return re.sub(r"\.\d{3}$", "", name) in names


def summary(data):
    """描画で使う小さな値。データ全体は大きいので描画では読まない。"""
    rows = []
    for profile in (find(data, BLENDER), *profiles(data)):
        note = ""
        if any(a in data["restart"] for a in profile.addons):
            note += " (Restart Required)"
        if any(data["unapplied"].get(a) for a in profile.addons):
            note += " (Keymap edits not applied)"
        rows.append([profile.id, profile.name, note])
    return {"profiles": rows, "active": data["active"], "error": data["error"],
            "auto_switch": data["auto_switch"], "startup_changed": data["startup_changed"],
            "seen": None if data["seen"] is None else [*data["seen"], *managed(data)]}


def rebase(data, look):
    """今の見た目を基準にする。

    差分はそのまま持ち続ける。使用中のプロファイルと Blender プロファイルは基準と同じになる。
    """
    data["base"] = look
    data["blender_appearance"] = {}
    set_appearance(data, data["active"] or BLENDER, {})


SAME_KEYS = 10   # 既存のプロファイルと同じキーがこの数以上なら、作り替えるアドオンとみなす


def events(keys):
    """addon_items() の形の文字列から、"どのキーマップのどのキー操作か" の集合を作る。"""
    names = ("type", "value", "any", "shift", "ctrl", "alt", "oskey", "key_modifier")
    out = set()
    for key in keys:
        keymap, spec = json.loads(key)
        out.add(json.dumps([keymap[0], *(spec[n] for n in names)]))
    return out


def judge(known_name, replaced, disabled_keys, added, others, workspaces, look):
    """作り替えるアドオンと判定する理由の一覧 (設計書 9 章)。空なら判定しない。"""
    reasons = []
    if known_name:
        reasons.append(f"ワークスペースを作り替える既知のアドオン ({known_name})")
    if replaced:
        reasons.append("ヘッダーやツールバーを置き換える: " + ", ".join(sorted(replaced)[:3]))
    if disabled_keys:
        reasons.append(f"標準のキーを {len(disabled_keys)} 個無効にする")
    same = added & others
    if len(same) >= SAME_KEYS:
        reasons.append(f"ほかのプロファイルと同じキーが {len(same)} 組ある")
    if workspaces:
        reasons.append("ワークスペースを増やす: " + ", ".join(sorted(workspaces)[:3]))
    if look:
        reasons.append(f"テーマや UI 設定を {len(look)} 項目変える")
    return reasons


def new_addons(seen, enabled):
    """まだ案内していないアドオン。"""
    return [] if seen is None else [a for a in enabled if a not in seen]


def mark_seen(data, addons):
    data["seen"] = list(dict.fromkeys([*(data["seen"] or []), *addons]))


def announce(data, known_modules):
    """初回設定の案内を出すか決めて記録する。最初の 1 回と、まだ案内していない既知のアドオンがあるとき。"""
    if data["setup_done"] and not set(known_modules) - set(data["announced"]):
        return False
    data["setup_done"] = True
    data["announced"] = sorted(set(data["announced"]) | set(known_modules))
    return True


def startup_target(data, filepath, assigned):
    """起動時の行き先と動作。(profile_id, 選択画面を出すか, ワークスペースを開くか)

    .blend を指定した起動では選択画面を出さず、割当 (なければ前回) に合わせる。
    """
    last = data["last"] or data["active"]
    last = last if find(data, last) else BLENDER
    if filepath:
        return assigned or last, False, False
    mode = data["on_startup"]
    if mode == LAST:
        return last, False, True
    if mode != ASK and find(data, mode):
        return mode, False, True
    return BLENDER, True, False


def edit_profile(data, profile_id, action, value=""):
    """Profile の一覧の編集。action: remove / up / down / rename / add_addon / remove_addon"""
    rows = data["profiles"]
    index = next(i for i, p in enumerate(rows) if p["id"] == profile_id)
    row = rows[index]
    if action == "remove":
        del rows[index]
        if data["on_startup"] == profile_id:
            data["on_startup"] = ASK
    elif action in ("up", "down"):
        other = index + (-1 if action == "up" else 1)
        if 0 <= other < len(rows):
            rows[index], rows[other] = rows[other], row
    elif action == "rename" and value:
        row["name"] = value
    elif action == "add_addon" and value and value not in row["addons"]:
        row["addons"].append(value)
    elif action == "remove_addon" and value in row["addons"]:
        row["addons"].remove(value)
