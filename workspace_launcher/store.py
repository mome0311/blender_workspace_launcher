"""本拡張のデータ。AddonPreferences の 1 つの JSON 文字列に持つ。"""
import json

import bpy

from . import model


def preferences():
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def load():
    prefs = preferences()
    return model.loads(prefs.data if prefs else "")


def summary():
    """描画用の値。save のたびに書き直す。"""
    prefs = preferences()
    if prefs and prefs.summary:
        return json.loads(prefs.summary)
    return model.summary(load())


def save(data):
    prefs = preferences()
    if prefs:
        prefs.data = model.dumps(data)
        prefs.summary = json.dumps(model.summary(data))
        bpy.context.preferences.is_dirty = True
