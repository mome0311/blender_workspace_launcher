"""ワークスペースを画像と一覧で選ぶ画面 (設計書 7.1)。"""
import blf
import bpy
import bpy.utils.previews

from . import engine, known, model, startup_file, store, thumbs

PANEL = "WORKSPACELAUNCHER_PT_screen"
WIDTH = 17  # パネルの幅 (単位)
PICTURE = 16.4  # 画像の一辺 (単位)
SIZE = 512  # 画像の一辺 (px)
INTERVAL = 0.05  # 強調中の行を読む間隔 (秒)
ROW = 1.15  # 行の間隔 (単位)
PLACE = 0.33  # 指定した位置と最初の行の差 (単位、実測)

_screen = None  # 開いている間だけ持つ


def _rows(data):
    rows = []
    for profile in (*model.profiles(data), model.find(data, model.BLENDER)):
        shot, icon = known.look(profile)
        rows.append((profile.id, profile.name, shot, icon))
    return rows


def _pictures(rows):
    """選んでいる行ごとの画像を作る。"""
    made = thumbs.tiles([(name, shot) for _, name, shot, _ in rows], SIZE, SIZE, 16)
    pictures = bpy.utils.previews.new()
    for index in range(len(rows)):
        picture = pictures.new(str(index))
        picture.image_size = (SIZE, SIZE)
        picture.image_pixels_float.foreach_set(thumbs.compose(made, SIZE, SIZE, index).ravel())
    return pictures


class Screen:
    def __init__(self, window, data):
        self.window = window
        self.rows = _rows(data)
        self.active = data["active"]
        ids = [r[0] for r in self.rows]
        self.selected = ids.index(self.active) if self.active in ids else len(ids) - 1
        self.restore = data["startup_changed"] and startup_file.source(data) is not None
        self.pictures = _pictures(self.rows)
        self.first_y = 0  # 最初の行の中心 (ウィンドウの座標)
        self.center_x = 0


def _unit():
    """Blender の 1 単位 (px)。20 * 倍率とは端数が合わない (1.5 では 29)。"""
    system = bpy.context.preferences.system
    return int(18 * system.ui_scale + 0.5) + 2 * int(system.pixel_size)


def row(layout, operator, text, icon):
    """左寄せで、パネルの右端まで押せる行。文字の右を空白で埋めてボタンを広げる。"""
    preferences = bpy.context.preferences
    blf.size(0, preferences.ui_styles[0].widget.points * preferences.system.ui_scale)
    space = blf.dimensions(0, "\u2003")[0]
    free = (WIDTH - 1.8) * _unit() - blf.dimensions(0, text)[0]
    line = layout.row()
    line.alignment = "LEFT"
    return line.operator(operator, text=text + "\u2003" * max(int(free / space), 0), icon=icon)


def close():
    """タイマーと画像を片付ける。どの閉じ方でも呼ぶ。"""
    global _screen
    if bpy.app.timers.is_registered(_track):
        bpy.app.timers.unregister(_track)
    if _screen:
        bpy.utils.previews.remove(_screen.pictures)
        _screen = None


def _track():
    if not _screen:
        return None
    try:
        with bpy.context.temp_override(window=_screen.window):
            bpy.ops.workspace_launcher.screen_track("INVOKE_DEFAULT")
    except (ReferenceError, RuntimeError, TypeError):  # ウィンドウが閉じた
        close()
        return None
    return INTERVAL


def show(window):
    """画面をウィンドウの中央に出す。"""
    global _screen
    close()
    _screen = Screen(window, store.load())
    unit = _unit()
    x, y = window.width // 2, window.height // 2
    # パネルは開いたときのポインタで位置が決まり、最初の行はそれより PLACE 下に出る
    below = (len(_screen.rows) - 1) * ROW + (ROW if _screen.restore else 0)
    anchor = int(y + (below - 16.3) / 2 * unit)
    _screen.first_y = anchor - PLACE * unit
    _screen.center_x = x
    with bpy.context.temp_override(window=window):
        window.cursor_warp(x, anchor)
        bpy.ops.workspace_launcher.screen_watch("INVOKE_DEFAULT")
        bpy.ops.wm.call_panel(name=PANEL, keep_open=False)
    window.cursor_warp(x, int(_screen.first_y - _screen.selected * ROW * unit))
    bpy.app.timers.register(_track, first_interval=INTERVAL, persistent=True)




class WORKSPACELAUNCHER_OT_open_screen(bpy.types.Operator):
    bl_idname = "workspace_launcher.open_screen"
    bl_label = "Choose Workspace"
    bl_description = "画像を見ながらプロファイルを切り替えます。シーンは閉じません"

    @classmethod
    def poll(cls, context):
        return not engine.busy_switching()

    def execute(self, context):
        window = context.window

        def later():  # メニューや F3 が閉じてから出す
            show(window)
            return None

        bpy.app.timers.register(later, first_interval=0.05)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_screen_watch(bpy.types.Operator):
    """パネルが開いている間はイベントが届かない。最初に届いたら閉じたとみなす。"""
    bl_idname = "workspace_launcher.screen_watch"
    bl_label = "Watch Workspace Screen"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        self.screen = _screen
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type.startswith("TIMER") or event.type == "NONE":
            return {"PASS_THROUGH"}
        if self.screen is _screen:
            close()
        return {"FINISHED", "PASS_THROUGH"}


class WORKSPACELAUNCHER_OT_screen_track(bpy.types.Operator):
    bl_idname = "workspace_launcher.screen_track"
    bl_label = "Track Workspace Screen"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if not _screen:
            return {"CANCELLED"}
        unit = _unit()
        index = round((_screen.first_y - event.mouse_y) / (ROW * unit))
        inside = abs(event.mouse_x - _screen.center_x) < WIDTH * unit / 2
        if inside and 0 <= index < len(_screen.rows) and index != _screen.selected:
            _screen.selected = index
            engine.redraw()
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_pick(bpy.types.Operator):
    bl_idname = "workspace_launcher.pick"
    bl_label = "Choose Workspace"
    bl_description = "このプロファイルに切り替えます"

    profile: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        close()
        if self.profile != store.summary()["active"]:  # 使用中の行は閉じるだけ
            engine.request(self.profile)
        return {"FINISHED"}


class WORKSPACELAUNCHER_PT_screen(bpy.types.Panel):
    bl_label = "Choose Workspace"
    bl_space_type = "TOPBAR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = WIDTH

    def draw(self, context):
        layout = self.layout
        if not _screen:
            return
        layout.template_icon(_screen.pictures[str(_screen.selected)].icon_id, scale=PICTURE)
        layout.label(text="Workspace")
        column = layout.column()
        column.emboss = "PULLDOWN_MENU"
        for profile_id, name, _, icon in _screen.rows:
            note = "  (Current)" if profile_id == _screen.active else ""
            row(column, "workspace_launcher.pick", name + note, icon).profile = profile_id
        layout.separator(type="LINE")
        column = layout.column()
        column.emboss = "PULLDOWN_MENU"
        column.operator_context = "INVOKE_DEFAULT"
        if _screen.restore:
            row(column, "workspace_launcher.restore_startup", "Restore Startup File…", "ERROR")
        row(column, "preferences.addon_show", "Launcher Preferences…", "PREFERENCES").module = __package__


CLASSES = (WORKSPACELAUNCHER_OT_open_screen, WORKSPACELAUNCHER_OT_screen_watch,
           WORKSPACELAUNCHER_OT_screen_track, WORKSPACELAUNCHER_OT_pick,
           WORKSPACELAUNCHER_PT_screen)


@bpy.app.handlers.persistent
def _on_load_pre(_):
    close()


def register():
    bpy.app.handlers.load_pre.append(_on_load_pre)


def unregister():
    close()
    bpy.app.handlers.load_pre.remove(_on_load_pre)
