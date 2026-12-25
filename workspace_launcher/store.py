"""本拡張のデータ。AddonPreferences の 1 つの JSON 文字列に持つ。"""
import bpy

from . import model


def preferences():
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def load():
    prefs = preferences()
    return model.loads(prefs.data if prefs else "")


def save(data):
    prefs = preferences()
    if prefs:
        prefs.data = model.dumps(data)
        bpy.context.preferences.is_dirty = True
