"""テーマと UI 設定の退避・適用。値は "themes.view_3d.grid" のようなパスで持つ。"""
import bpy

SETTINGS = ("view.font_path_ui", "view.font_path_ui_mono", "view.border_width",
            "view.show_splash", "view.language", "system.use_region_overlap")
OTHER_SECTIONS = ("view", "edit", "inputs", "system", "filepaths", "experimental")


def _value(obj, prop):
    value = getattr(obj, prop.identifier)
    if prop.type == "ENUM" and prop.is_enum_flag:
        return sorted(value)
    if getattr(prop, "is_array", False):
        return list(value)
    return value


def _walk(obj, path, out):
    for prop in obj.bl_rna.properties:
        name = prop.identifier
        if name == "rna_type":
            continue
        if prop.type == "POINTER":
            child = getattr(obj, name)
            if child is not None and not isinstance(child, bpy.types.ID):
                _walk(child, f"{path}.{name}", out)
        elif prop.type == "COLLECTION":
            for i, item in enumerate(getattr(obj, name)):
                _walk(item, f"{path}.{name}.{i}", out)
        elif not prop.is_readonly:
            out[f"{path}.{name}"] = _value(obj, prop)


def _translate_settings():
    return [f"view.{p.identifier}" for p in bpy.context.preferences.view.bl_rna.properties
            if p.identifier.startswith("use_translate")]


def _resolve(path):
    parts = path.split(".")
    obj = bpy.context.preferences
    if parts[0] == "themes":
        obj, parts = obj.themes[0], parts[1:]
    for part in parts[:-1]:
        obj = obj[int(part)] if part.isdigit() else getattr(obj, part)
    return obj, parts[-1]


def capture():
    out = {}
    _walk(bpy.context.preferences.themes[0], "themes", out)
    for path in (*SETTINGS, *_translate_settings()):
        obj, name = _resolve(path)
        out[path] = getattr(obj, name)
    return out


def _set(path, value):
    try:
        obj, name = _resolve(path)
        if obj.bl_rna.properties[name].type == "ENUM" and isinstance(value, list):
            value = set(value)
        setattr(obj, name, value)
    except (AttributeError, TypeError, ValueError, IndexError, KeyError) as e:
        print(f"Workspace Launcher: {path} を設定できません: {e}")


def apply(values):
    current = capture()
    for path, value in values.items():
        if path in current and current[path] != value:
            _set(path, value)


def snapshot_other():
    """見た目以外の Preferences。enable / disable が変えた値を戻すために使う。"""
    skip = set(SETTINGS) | set(_translate_settings())
    out = {}
    for section in OTHER_SECTIONS:
        obj = getattr(bpy.context.preferences, section)
        for prop in obj.bl_rna.properties:
            path = f"{section}.{prop.identifier}"
            if prop.type not in {"POINTER", "COLLECTION"} and not prop.is_readonly and path not in skip:
                out[path] = _value(obj, prop)
    return out


def restore_other(before):
    now = snapshot_other()
    for path, value in before.items():
        if now.get(path) != value:
            _set(path, value)
