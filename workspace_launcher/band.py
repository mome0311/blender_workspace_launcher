"""起動時の画面の上の帯。Splash の絵とスクショを、エディターの上に直接描く (設計書 7.1)。"""
import bpy
import gpu
import numpy
from gpu_extras.batch import batch_for_shader

from . import thumbs

SPACES = {
    "VIEW_3D": "SpaceView3D", "OUTLINER": "SpaceOutliner", "PROPERTIES": "SpaceProperties",
    "DOPESHEET_EDITOR": "SpaceDopeSheetEditor", "GRAPH_EDITOR": "SpaceGraphEditor",
    "NLA_EDITOR": "SpaceNLA", "IMAGE_EDITOR": "SpaceImageEditor", "NODE_EDITOR": "SpaceNodeEditor",
    "SEQUENCE_EDITOR": "SpaceSequenceEditor", "CLIP_EDITOR": "SpaceClipEditor",
    "TEXT_EDITOR": "SpaceTextEditor", "CONSOLE": "SpaceConsole", "INFO": "SpaceInfo",
    "SPREADSHEET": "SpaceSpreadsheet", "FILE_BROWSER": "SpaceFileBrowser",
    "PREFERENCES": "SpacePreferences",
}
JOIN = 8  # 下のパネルの角の丸みを埋める高さ (px)


def area_for(window, x, y, width, height):
    """帯がそのまま収まるエディター。複数にまたがると、ヘッダーが絵の上に出る。"""
    for area in window.screen.areas:
        if area.type not in SPACES:
            continue
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        if (region and region.x <= x and x + width <= region.x + region.width
                and region.y <= y and y + height <= region.y + region.height):
            return area
    return None


class Band:
    """帯 1 枚。remove() で描画を外す。"""

    def __init__(self, area, rect, picture, items, selected):
        self.area = area
        self.rect = x, y, width, height = rect
        side = height
        left = thumbs._read(picture, width - side, height)
        made = thumbs.tiles(items, side, side, max(4, side // 32))
        self.textures = []
        for index in range(len(items)):
            pixels = numpy.concatenate((left, thumbs.compose(made, side, side, index)), axis=1)
            data = gpu.types.Buffer("FLOAT", pixels.size, pixels.ravel())
            self.textures.append(gpu.types.GPUTexture((width, height), format="RGBA16F", data=data))
        self.selected = selected
        theme = bpy.context.preferences.themes[0].user_interface.wcol_menu_back
        self.back = tuple(theme.inner)
        self.space = getattr(bpy.types, SPACES[area.type])
        # サイドバーなどは WINDOW の上に重なるので、同じエディターのすべての region に描く
        self.handles = [(self.space.draw_handler_add(self._draw, (), kind, "POST_PIXEL"), kind)
                        for kind in sorted({region.type for region in area.regions})]
        area.tag_redraw()

    def _draw(self):
        if bpy.context.area != self.area:
            return
        region = bpy.context.region
        x, y, width, height = self.rect
        x, y = x - region.x, y - region.y

        def quad(x0, y0, x1, y1):
            return {"pos": ((x0, y0), (x1, y0), (x1, y1), (x0, y1))}

        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
        shader.uniform_float("color", self.back)
        batch_for_shader(shader, "TRI_FAN", quad(x, y - JOIN, x + width, y)).draw(shader)
        shader = gpu.shader.from_builtin("IMAGE")
        shader.uniform_sampler("image", self.textures[self.selected])
        corners = quad(x, y, x + width, y + height)
        corners["texCoord"] = ((0, 0), (1, 0), (1, 1), (0, 1))
        batch_for_shader(shader, "TRI_FAN", corners).draw(shader)

    def select(self, index):
        self.selected = index
        self.area.tag_redraw()

    def remove(self):
        if self.handles:
            for handle, kind in self.handles:
                self.space.draw_handler_remove(handle, kind)
            self.handles = []
            try:
                self.area.tag_redraw()
            except ReferenceError:
                pass
