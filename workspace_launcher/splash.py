"""標準の Splash の絵を撮って保存する。起動時の画面の帯に使う (設計書 7.1)。

絵は Blender に内蔵されていて読めないので、出ている Splash を撮って絵の部分だけを切り出す。
拡張には同梱せず、利用者の拡張フォルダーに Blender の版ごとに 1 枚持つ。撮った全体はすぐ消す。
"""
import os

import bpy
import numpy


def folder():
    return bpy.utils.extension_path_user(__package__, path="splash", create=True)


def path():
    return os.path.join(folder(), "{}.{}.{}.png".format(*bpy.app.version))


def width():
    """標準の Splash の幅 (px)。"""
    preferences = bpy.context.preferences
    return int(45 * preferences.ui_styles[0].widget.points * preferences.system.ui_scale)


def grab(window, target):
    with bpy.context.temp_override(window=window):
        bpy.ops.screen.screenshot(filepath=target)


def picture_bottom(pixels, left, size, back):
    """撮った画像 (下の行から) で、絵の下端の行。見つからなければ None。

    絵の下は一様なメニューの下地なので、左右の端の列で、下地が続き始める所を探す。
    """
    columns = pixels[:, (left + 3, left + size - 4), :3]
    is_back = (numpy.abs(columns - back).max(axis=2) < 0.025).all(axis=1)
    y = len(is_back) // 2
    if is_back[y]:  # 中央が下地なら、上に絵がある
        while y < len(is_back) - 1 and is_back[y]:
            y += 1
        return None if is_back[y] else y
    while y > 8:
        if is_back[y - 8:y].all():
            return y
        y -= 1
    return None


def capture(window):
    """出ている Splash から絵を保存する。撮れなければ False。"""
    temporary = os.path.join(folder(), "window.png")
    try:
        grab(window, temporary)
        image = bpy.data.images.load(temporary, check_existing=False)
        try:
            w, h = image.size
            pixels = numpy.empty(w * h * 4, dtype=numpy.float32)
            image.pixels.foreach_get(pixels)
        finally:
            bpy.data.images.remove(image)
    except (OSError, RuntimeError) as e:
        print("Workspace Launcher: Splash を撮れません:", e)
        return False
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    pixels = pixels.reshape(h, w, 4)
    size = min(width(), w)
    left = (w - size) // 2
    theme = bpy.context.preferences.themes[0].user_interface.wcol_menu_back
    bottom = picture_bottom(pixels, left, size, numpy.array(theme.inner[:3], dtype=numpy.float32))
    if bottom is None or bottom + size // 2 > h:
        return False
    part = pixels[bottom:bottom + size // 2, left:left + size].copy()
    if part[..., :3].std() < 0.06:  # 黒い画像や、Splash が閉じた後の平らな画面
        return False
    part[..., 3] = 1.0
    image = bpy.data.images.new("workspace_launcher_splash", size, size // 2, alpha=True)
    try:
        image.pixels.foreach_set(part.ravel())
        image.filepath_raw = temporary  # 書きかけを残さないよう、書き終えてから置き換える
        image.file_format = "PNG"
        image.save()
        os.replace(temporary, path())
    except (OSError, RuntimeError) as e:
        print("Workspace Launcher: Splash の絵を保存できません:", e)
        return False
    finally:
        bpy.data.images.remove(image)
        if os.path.exists(temporary):
            os.remove(temporary)
    return True
