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


def new_profile(name, addons, enter_operator="", workspace_names=()):
    return Profile(uuid.uuid4().hex, name, list(addons), enter_operator,
                   workspace_names=list(workspace_names))


def empty_data():
    return {"profiles": [], "active": "", "edits": {}, "owned": {}, "base": {},
            "blender_appearance": {}, "restart": {}, "unapplied": {}, "error": "",
            "on_startup": ASK, "last": "", "auto_switch": True}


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
        return Profile(BLENDER, "Blender", appearance=data["blender_appearance"])
    return next((p for p in profiles(data) if p.id == profile_id), None)


def set_appearance(data, profile_id, appearance):
    if profile_id == BLENDER:
        data["blender_appearance"] = appearance
    for p in data["profiles"]:
        if p["id"] == profile_id:
            p["appearance"] = appearance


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
            "auto_switch": data["auto_switch"]}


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
