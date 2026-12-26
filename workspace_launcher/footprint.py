"""アドオンを外した後に残ったものの採取と掃除 (設計書 6 章)。

所有者は __module__ で判定する。標準キーは所有者が分からないので、有効化前との差分を見る。
"""
import json

import bpy
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

from . import keymap_edits
from .model import owns


def _module(fn):
    return getattr(fn, "__module__", "") or ""


def _handlers():
    for name in dir(bpy.app.handlers):
        value = getattr(bpy.app.handlers, name)
        if isinstance(value, list):
            for fn in value:
                yield name, value, fn


def _draws():
    for name in dir(bpy.types):
        if "_HT_" not in name and "_MT_" not in name and "_PT_" not in name:
            continue
        draw = getattr(getattr(bpy.types, name, None), "draw", None)
        if draw is None:
            continue
        for fn in (draw, *getattr(draw, "_draw_funcs", ())):
            yield name, fn


def chrome():
    """ヘッダーとツールバーの描画関数。作り替えの判定で、前後を比べる。"""
    out = {}
    for name in dir(bpy.types):
        if "_HT_" not in name and not name.endswith("_PT_tools_active"):
            continue
        draw = getattr(getattr(bpy.types, name, None), "draw", None)
        if draw is not None:
            out[name] = list(getattr(draw, "_draw_funcs", (draw,)))
    toolbar = ToolSelectPanelHelper.__dict__.get("tools_from_context")
    out["tools_from_context"] = [getattr(toolbar, "__func__", toolbar)]
    return out


def replaced(before, after):
    """前にあった描画関数がなくなったもの。末尾や先頭への追加は置き換えではない。"""
    return [name for name, funcs in before.items()
            if any(fn not in after.get(name, ()) for fn in funcs)]


def operator_ids(addon):
    """addon がキーを割り当てている自分の operator。無効化すると所有者が分からなくなるので先に呼ぶ。"""
    return {item.idname for km in bpy.context.window_manager.keyconfigs.addon.keymaps
            for item in km.keymap_items
            if owns(addon, keymap_edits.operator_module(item.idname))}


def _addon_keys(own, standard):
    """アドオンキーマップに残った項目。own は operator_ids()、standard は標準 operator の記録。"""
    idnames = {json.loads(key)[1]["idname"] for key in standard}
    for km in bpy.context.window_manager.keyconfigs.addon.keymaps:
        for item in km.keymap_items:
            if item.idname in own:
                yield km, item
            elif item.idname in idnames and keymap_edits._key(
                    keymap_edits._keymap_id(km), keymap_edits.spec(item)) in standard:
                yield km, item


def inactive_keys():
    """無効になっている標準キー。ユーザーが編集した項目は除く。"""
    kc = bpy.context.window_manager.keyconfigs
    kc.update()
    return {(config.name, km.name, item.idname, item.type, item.id)
            for config in (kc.default, kc.user) for km in config.keymaps
            for item in km.keymap_items if not item.active and not item.is_user_modified}


def leftovers(addon, own, standard, inactive_before):
    """残っているものの説明の一覧。空なら正常。"""
    found = []
    found += [f"handler {name}: {fn.__qualname__}" for name, _, fn in _handlers()
              if owns(addon, _module(fn))]
    found += [f"key {km.name}: {item.idname} {item.type}"
              for km, item in _addon_keys(own, set(standard))]
    found += [f"draw {name}" for name, fn in _draws() if owns(addon, _module(fn))]
    toolbar = ToolSelectPanelHelper.__dict__.get("tools_from_context")
    if owns(addon, _module(getattr(toolbar, "__func__", toolbar))):
        found.append("tools_from_context")
    if inactive_before is not None:
        found += [f"standard key inactive: {k[1]}: {k[2]} {k[3]}"
                  for k in sorted(inactive_keys() - inactive_before)]
    return found


def clean(addon, own):
    """所有が確定したキー項目とハンドラだけを掃除する。draw は書き換えない。

    標準 operator のキーは、Shared のアドオンが後から同じものを足した可能性があるので消さない。
    """
    for _, handlers, fn in list(_handlers()):
        if owns(addon, _module(fn)) and fn in handlers:
            handlers.remove(fn)
    for km, item in list(_addon_keys(own, set())):
        km.keymap_items.remove(item)


def counts():
    """テスト用: ハンドラとアドオンキーの数。"""
    keys = sum(len(km.keymap_items) for km in bpy.context.window_manager.keyconfigs.addon.keymaps)
    return json.dumps({"handlers": sum(1 for _ in _handlers()), "keys": keys})
