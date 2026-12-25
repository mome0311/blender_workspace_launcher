"""ユーザーのキー変更の退避と適用 (設計書 7.2)。

アドオンを無効化するとユーザーの変更は失われるため、無効化の前に記録し、有効化の後に適用し直す。
"""
import json

import bpy

from .model import owns

EVENT = ("map_type", "type", "value", "any", "shift", "ctrl", "alt", "oskey", "hyper",
         "key_modifier", "direction", "repeat")
MODIFIERS = ("shift", "ctrl", "alt", "oskey", "hyper")


def _keyconfigs():
    kc = bpy.context.window_manager.keyconfigs
    kc.update()
    return kc


def operator_module(idname):
    head, _, tail = idname.partition(".")
    cls = bpy.types.Operator.bl_rna_get_subclass_py(f"{head.upper()}_OT_{tail}")
    return cls.__module__ if cls else ""


def is_registered(idname):
    head, _, tail = idname.partition(".")
    try:
        getattr(getattr(bpy.ops, head), tail).get_rna_type()
    except (AttributeError, KeyError):
        return False
    return True


def _owner(idname, addons):
    module = operator_module(idname)
    return next((a for a in addons if owns(a, module)), None)


def _props(data):
    out = {}
    if data is None:
        return out
    for prop in data.bl_rna.properties:
        name = prop.identifier
        if name == "rna_type" or not data.is_property_set(name):
            continue
        if prop.type == "POINTER":
            sub = _props(getattr(data, name))
            if sub:
                out[name] = sub
        elif prop.type != "COLLECTION":
            value = getattr(data, name)
            if prop.type == "ENUM" and prop.is_enum_flag:
                value = sorted(value)
            elif getattr(prop, "is_array", False):
                value = list(value)
            out[name] = value
    return out


def spec(item):
    out = {name: getattr(item, name) for name in EVENT}
    # 登録解除済みの operator の properties は読むと Blender が落ちる
    props = _props(item.properties) if is_registered(item.idname) else {}
    out.update(idname=item.idname, active=item.active, props=props)
    return out


def _keymap_id(km):
    return [km.name, km.space_type, km.region_type]


def _find_keymap(keyconfig, ident):
    name, space, region = ident
    return keyconfig.keymaps.find(name, space_type=space, region_type=region)


def _key(ident, item_spec):
    """アドオンが追加した項目を識別する文字列。"""
    return json.dumps([ident, {k: v for k, v in item_spec.items() if k != "active"}], sort_keys=True)


def addon_items():
    """アドオンキーマップの全項目。enable 前後の差分で所有者を決める。"""
    return {_key(_keymap_id(km), spec(item))
            for km in _keyconfigs().addon.keymaps for item in km.keymap_items}


def _is_standard(idname):
    """Blender 本体の operator は Python のクラスがないか、bl_operators / bl_ui に属する。"""
    module = operator_module(idname)
    return is_registered(idname) and (not module or module.split(".")[0] in ("bl_operators", "bl_ui"))


def standard_keys(before, after):
    """追加分のうち、標準 operator (所有者をモジュールで判定できないもの) を呼ぶ項目。"""
    return sorted(k for k in after - before if _is_standard(json.loads(k)[1]["idname"]))


def capture(addons, owned):
    """{addon: [記録]}。addons は有効なまま (無効化の直前) に呼ぶ。"""
    kc = _keyconfigs()
    records = {a: [] for a in addons}
    builtin = {key: a for a in addons for key in owned.get(a, ())}
    for user_km in kc.user.keymaps:
        if not user_km.is_user_modified:
            continue
        ident = _keymap_id(user_km)
        for item in user_km.keymap_items:
            if item.is_user_defined:
                addon = _owner(item.idname, addons)
                if addon:
                    records[addon].append({"kind": "add", "keymap": ident, "after": spec(item)})
        addon_km = _find_keymap(kc.addon, ident)
        if not addon_km:
            continue
        for item in addon_km.keymap_items:
            addon = _owner(item.idname, addons)
            if not addon and not (builtin and _is_standard(item.idname)):
                continue
            before = spec(item)
            addon = addon or builtin.get(_key(ident, before))
            if not addon:
                continue
            match = user_km.keymap_items.find_match(addon_km, item)
            if match is None:
                records[addon].append({"kind": "del", "keymap": ident, "before": before})
            elif spec(match) != before:
                records[addon].append(
                    {"kind": "mod", "keymap": ident, "before": before, "after": spec(match)})
    return records


def _set_props(data, values):
    for name, value in values.items():
        if isinstance(value, dict):
            _set_props(getattr(data, name), value)
            continue
        prop = data.bl_rna.properties[name]
        if prop.type == "ENUM" and prop.is_enum_flag:
            value = set(value)
        setattr(data, name, value)


def _write(item, new):
    item.map_type = new["map_type"]
    item.type = new["type"]
    item.value = new["value"]
    item.any = bool(new["any"])
    if not new["any"]:
        for name in MODIFIERS:
            setattr(item, name, new[name])
    item.key_modifier = new["key_modifier"]
    if new["value"] == "CLICK_DRAG":
        item.direction = new["direction"]
    item.repeat = new["repeat"]
    _set_props(item.properties, new["props"])
    item.active = new["active"]


def _same_event(a, b):
    return all(a[name] == b[name] for name in EVENT)


def _apply_one(user_km, record, used):
    """適用できた (または適用済み) なら True。"""
    kind = record["kind"]
    want = record.get("after")
    idname = (record.get("before") or want)["idname"]
    items = [i for i in user_km.keymap_items if i.idname == idname]
    if kind == "add":
        for item in items:
            current = spec(item)
            if item.is_user_defined and current != want and _same_event(current, want):
                user_km.keymap_items.remove(item)  # 引数が空になった残骸
        if not any(i.is_user_defined and spec(i) == want
                   for i in user_km.keymap_items if i.idname == idname):
            _write(user_km.keymap_items.new(idname, want["type"], want["value"]), want)
        return True
    own = [i for i in items if not i.is_user_defined and i.id not in used]
    target = next((i for i in own if spec(i) == record["before"]), None)
    if kind == "del":
        if target:
            user_km.keymap_items.remove(target)
        return True
    if target:
        used.add(target.id)
        _write(target, want)
        return True
    return any(spec(i) == want for i in own)


def apply(records):
    """適用できなかった記録を {addon: [記録]} で返す。"""
    kc = _keyconfigs()
    failed = {}
    used = {}
    for addon, items in records.items():
        for record in items:
            user_km = _find_keymap(kc.user, record["keymap"])
            ok = False
            if user_km:
                try:
                    ok = _apply_one(user_km, record, used.setdefault(user_km.name, set()))
                except (AttributeError, TypeError, ValueError, KeyError, RuntimeError) as e:
                    print(f"Workspace Launcher: キー変更を適用できません: {e}")
            if not ok:
                failed.setdefault(addon, []).append(record)
    kc.update()
    return failed
