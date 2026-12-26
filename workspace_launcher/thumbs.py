"""ワークスペースのスクショを 1 枚の画像に並べる。強調中のものだけ明るくする (設計書 7.1)。

画像は読んですぐ bpy.data から消す (.blend に残さない)。同梱のないプロファイルは名前の板にする。
"""
import math
import os

import blf
import bpy
import gpu
import numpy
from mathutils import Matrix

FOLDER = os.path.join(os.path.dirname(__file__), "thumbnails")
BACK = 0.17  # 帯の下地
DIM, DIM_OPACITY = 0.06, 0.68  # 強調していない画像に重ねる色


def layout(count, width, height, margin):
    """列数を 1 から増やし、1 枚が最も大きくなる並べ方。[(x, y, w, h)] (左下が原点)。"""
    best = (0, 1)
    for columns in range(1, count + 1):
        rows = math.ceil(count / columns)
        w = min((width - margin * (columns + 1)) / columns,
                (height - margin * (rows + 1)) / rows * 16 / 9)
        if w > best[0]:
            best = (w, columns)
    w, columns = best
    rows = math.ceil(count / columns)
    w, h = int(w), int(w * 9 / 16)
    top = (height + rows * h + (rows - 1) * margin) // 2
    left = (width - columns * w - (columns - 1) * margin) // 2
    return [(left + (i % columns) * (w + margin), top - (i // columns) * (h + margin) - h, w, h)
            for i in range(count)]


def _read(path, width, height):
    image = bpy.data.images.load(path, check_existing=False)
    try:
        image.scale(width, height)
        pixels = numpy.empty(width * height * 4, dtype=numpy.float32)
        image.pixels.foreach_get(pixels)
    finally:
        bpy.data.images.remove(image)
    return pixels.reshape(height, width, 4)


def _name_board(name, width, height):
    """画面の形のアイコンと名前だけの板。利用者の画面は撮らない。"""
    offscreen = gpu.types.GPUOffScreen(width, height)
    try:
        with offscreen.bind():
            buffer = gpu.state.active_framebuffer_get()
            buffer.clear(color=(0.11, 0.11, 0.11, 1.0))
            with gpu.matrix.push_pop():
                gpu.matrix.load_matrix(Matrix.Identity(4))
                gpu.matrix.load_projection_matrix(
                    Matrix.Translation((-1, -1, 0)) @ Matrix.Diagonal((2 / width, 2 / height, 1, 1)))
                _icon(width / 2, height * 0.62, height * 0.3)
                blf.size(0, height * 0.13)
                blf.color(0, 0.8, 0.8, 0.8, 1.0)
                blf.position(0, (width - blf.dimensions(0, name)[0]) / 2, height * 0.22, 0)
                blf.draw(0, name)
            data = buffer.read_color(0, 0, width, height, 4, 0, "UBYTE")
    finally:
        offscreen.free()
    data.dimensions = width * height * 4
    return (numpy.array(data, dtype=numpy.float32) / 255).reshape(height, width, 4)


def _icon(x, y, size):
    from gpu_extras.batch import batch_for_shader
    w, h = size * 0.8, size * 0.5
    points = [(x - w, y - h), (x + w, y - h), (x + w, y + h), (x - w, y + h), (x - w, y - h)]
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    shader.uniform_float("color", (0.6, 0.6, 0.6, 1.0))
    batch_for_shader(shader, "LINE_STRIP", {"pos": points}).draw(shader)
    batch_for_shader(shader, "LINES", {"pos": [(x - w / 2, y - h * 1.6), (x + w / 2, y - h * 1.6)]}).draw(shader)


def tiles(items, width, height, margin):
    """items = [(名前, 同梱の画像名)]。並べる位置と画像の組の一覧。"""
    result = []
    for (name, shot), rect in zip(items, layout(len(items), width, height, margin)):
        path = os.path.join(FOLDER, shot + ".png")
        w, h = rect[2:]
        result.append((rect, _read(path, w, h) if shot and os.path.exists(path) else _name_board(name, w, h)))
    return result


def compose(made, width, height, selected):
    canvas = numpy.full((height, width, 4), BACK, dtype=numpy.float32)
    canvas[..., 3] = 1.0
    for index, ((x, y, w, h), pixels) in enumerate(made):
        part = pixels[..., :3]
        if index != selected:
            part = part * (1 - DIM_OPACITY) + DIM * DIM_OPACITY
        canvas[y:y + h, x:x + w, :3] = part
    return canvas
