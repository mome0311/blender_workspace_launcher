"""V2: キー変更 (変更 / 無効化 / 追加 / 削除) が切替と再起動の後も残るか。引数: 1 / 2 / 3。

同じ WSL_USER_RESOURCES で順に実行する。WSL_REAL=1 なら実物の 2 つで確認する。
1: 変更 → 10 往復 → Blender プロファイル (対象は無効) のまま Preferences を保存
2: 再起動 → 確認 → 別のプロファイルのまま保存
3: 再起動 → 確認 → 本拡張を無効化しても残る
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import addon_utils
import bpy
import harness as h
import launcher as L

EXPECTED = os.path.join(os.environ["BLENDER_USER_RESOURCES"], "expected_keys.json")


def keyconfigs():
    kc = bpy.context.window_manager.keyconfigs
    kc.update()
    return kc


def find(kc, ident):
    return kc.keymaps.find(ident[0], space_type=ident[1], region_type=ident[2])


def snapshot(watch):
    """watch = [[keymap, idname]]。該当する項目の内容を並び順によらない形で返す。"""
    edits = L.module("keymap_edits")
    user = keyconfigs().user
    return [sorted(json.dumps(edits.spec(i), sort_keys=True)
                   for i in find(user, ident).keymap_items if i.idname == idname)
            for ident, idname in watch]


def candidates(addon):
    """(キーマップ, アドオンの項目) をアドオンの operator と標準 operator に分けて返す。"""
    edits, model = L.module("keymap_edits"), L.module("model")
    own, standard = [], []
    builtin = set(L.module("store").load()["owned"].get(addon, ()))
    kc = keyconfigs()
    for akm in kc.addon.keymaps:
        ident = [akm.name, akm.space_type, akm.region_type]
        ukm = find(kc.user, ident)
        for item in akm.keymap_items if ukm else ():
            if item.map_type != "KEYBOARD":
                continue
            if ukm.keymap_items.find_match(akm, item) is None:
                continue
            if model.owns(addon, edits.operator_module(item.idname)):
                own.append((ident, item.idname, edits.spec(item)))
            elif edits._key(ident, edits.spec(item)) in builtin:
                standard.append((ident, item.idname, edits.spec(item)))
    return own, standard


def user_item(ident, spec):
    edits = L.module("keymap_edits")
    km = find(keyconfigs().user, ident)
    return km, next(i for i in km.keymap_items if edits.spec(i) == spec)


def change(addon):
    """キーを変更して、監視対象の一覧を返す。"""
    own, standard = candidates(addon)
    # 同じキーマップの中で、operator と引数が違う 3 件を使う
    picked, seen = [], set()
    for ident, idname, spec in own:
        mark = (idname, json.dumps(spec["props"], sort_keys=True))
        if mark not in seen:
            seen.add(mark)
            picked.append((ident, idname, spec))
    h.log(addon, "アドオンの項目", len(own), "標準 operator の項目", len(standard))
    h.check(len(picked) >= 1, f"{addon}: 変更できる項目がある")
    watch = []
    changes = ["retype", "deactivate", "delete"][:len(picked)]
    for what, (ident, idname, spec) in zip(changes, picked):
        km, item = user_item(ident, spec)
        if what == "retype":
            item.type = "F19"
        elif what == "deactivate":
            item.active = False
        else:
            km.keymap_items.remove(item)
        watch.append([ident, idname])
        h.log(addon, what, ident[0], idname, spec["type"])
    ident, idname, spec = picked[0]
    edits = L.module("keymap_edits")
    new = find(keyconfigs().user, ident).keymap_items.new(idname, "F18", "PRESS")
    edits._set_props(new.properties, spec["props"] or ({"tag": "added"} if not L.REAL else {}))
    h.log(addon, "add", ident[0], idname)
    if standard:
        ident, idname, spec = standard[0]
        _, item = user_item(ident, spec)
        item.type = "F17"
        watch.append([ident, idname])
        h.log(addon, "retype (標準 operator)", ident[0], idname)
    else:
        h.log(addon, "標準 operator の項目はない")
    return watch


def verify(expected, label):
    data = L.module("store").load()
    for name, addon in (("Maya", L.MAYA), ("Nemo", L.NEMO)):
        if addon not in expected:
            continue
        yield from L.switch(name)
        yield 1.0
        watch, want = expected[addon]
        got = snapshot(watch)
        if got != want:
            for w, a, b in zip(watch, got, want):
                if a != b:
                    h.log("不一致", w, "\n 今 ", set(a) - set(b), "\n 期待", set(b) - set(a))
        h.check(got == want, f"{label}: {name} のキー変更が残る ({len(watch)} 項目)")
    data = L.module("store").load()
    h.check(not any(data["unapplied"].values()), f"{label}: 適用できなかった記録はない")
    h.check(not data["restart"], f"{label}: 残留はない {data['restart']}")


def scenario():
    phase = h.args()[0]
    if phase == "1":
        L.install(enter=("Maya",))  # Maya のキーは Maya モードに入ると増える
        yield 1.0
        # 標準 operator の所有者は、本拡張が有効化したときに分かる
        yield from L.switch("blender")
        yield 1.0
        expected = {}
        targets = (("Maya", L.MAYA), ("Nemo", L.NEMO)) if L.REAL else (("Maya", L.MAYA),)
        for name, addon in targets:  # 模擬の Nemo はキーを持たない
            yield from L.switch(name)
            yield 5.0
            watch = change(addon)
            yield 1.0
            expected[addon] = [watch, snapshot(watch)]
        with open(EXPECTED, "w") as f:
            json.dump(expected, f)
        for _ in range(10):
            for name in ("Maya", "Nemo", "blender"):
                yield from L.switch(name)
        yield from verify(expected, "10 往復後")
        yield from L.switch("blender")
        L.save_prefs()
        return
    with open(EXPECTED) as f:
        expected = json.load(f)
    yield 3.0  # 起動時の整理
    yield from verify(expected, f"再起動 {phase}")
    if phase == "2":
        yield from L.switch("Nemo")
        L.save_prefs()
        return
    yield from L.switch("blender")
    addon_utils.disable(L.LAUNCHER, default_set=True)
    yield 2.0
    for addon in (L.MAYA, L.NEMO):
        h.check(addon_utils.check(addon)[1], f"本拡張を無効化すると {addon} が戻る")


h.run(scenario)
