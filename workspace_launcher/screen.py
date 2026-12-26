"""ワークスペースを画像と一覧で選ぶ画面 (設計書 7.1)。"""
import os

import blf
import bpy
import bpy.utils.previews

from . import band, engine, known, model, splash, startup_file, store, thumbs

PANEL = "WORKSPACELAUNCHER_PT_screen"
START_PANEL = "WORKSPACELAUNCHER_PT_start"
SIDE_PANEL = "WORKSPACELAUNCHER_PT_side"
SIDE_WIDTH = 13  # 標準の Splash の横に置くパネルの幅 (単位)
START_WIDTH = 36  # 起動時のパネルの幅 (単位)
WIDTH = 17  # パネルの幅 (単位)
PICTURE = 16.4  # 画像の一辺 (単位)
SIZE = 512  # 画像の一辺 (px)
INTERVAL = 0.05  # 強調中の行を読む間隔 (秒)
ROW = 1.095  # 行の間隔 (単位、実測)
PLACE = 0.31  # 作業中の画面で、指定した位置と最初の行の差 (単位、実測)
PANEL_MARGIN = 0.9  # パネルの下地の幅は (単位数 + これ) 単位 (実測)
START_TOP = 2.03  # 起動時のパネルの上端は、指定した位置のこれだけ上 (単位、実測)
START_EXTRA = 5.47  # 起動時のパネルの高さは (行数 + これ) 行 (実測)
PICTURES = 12.4  # 絵もパネルに入れるときに増える高さ
PICTURES_ROW = 12.27  # そのとき最初の行が上端から下がる量の増分

_screen = None  # 開いている間だけ持つ


def _rows(data):
    rows = []
    for profile in (*model.profiles(data), model.find(data, model.BLENDER)):
        shot, icon = known.look(profile)
        rows.append((profile.id, profile.name, shot, icon))
    return rows


class Pictures:
    """スクショの列の画像。選んでいる行が変わったら、同じアイコンの画素を書き換える。

    ポップアップは外から描き直せない (ui_scale の再代入では draw が呼ばれない) ため、
    アイコンは差し替えない。
    """

    def __init__(self, rows, selected):
        made = thumbs.tiles([(name, shot) for _, name, shot, _ in rows], SIZE, SIZE, 16)
        self.frames = [thumbs.compose(made, SIZE, SIZE, i).ravel() for i in range(len(rows))]
        self.previews = bpy.utils.previews.new()
        picture = self.previews.new("now")
        picture.image_size = (SIZE, SIZE)
        self.select(selected)

    @property
    def icon_id(self):
        return self.previews["now"].icon_id

    def select(self, index):
        self.previews["now"].image_pixels_float.foreach_set(self.frames[index])

    def free(self):
        bpy.utils.previews.remove(self.previews)


class Screen:
    def __init__(self, window, data, start=False):
        try:  # 開くたびに、起動ファイルの上書きを確かめる
            if startup_file.check(data):
                store.save(data)
        except OSError as e:
            print("Workspace Launcher: startup.blend を確認できません:", e)
        self.window = window
        self.start = start
        self.rows = _rows(data)
        self.current = data["last"] if start else data["active"]
        ids = [r[0] for r in self.rows]
        self.selected = ids.index(self.current) if self.current in ids else len(ids) - 1
        self.restore = bool(data["startup_changed"]) and startup_file.source(data) is not None
        self.pictures = None
        self.band = None
        self.splash = None  # パネル内に並べる絵の左右 (帯が収まらないとき)
        self.panel = ""  # 開いているパネル
        self.anchor = 0, 0  # パネルを出すときのポインタの位置
        self.reopen = False  # 閉じたら出し直す
        self.first_y = 0  # 最初の行の中心 (ウィンドウの座標)
        self.center_x = 0  # 行の中央の x
        self.half = 0  # 行の幅の半分

    def free(self):
        if self.pictures:
            self.pictures.free()
            self.pictures = None
        if self.splash:
            bpy.utils.previews.remove(self.splash)
            self.splash = None
        if self.band:
            self.band.remove()
            self.band = None

    def select(self, index):
        self.selected = index
        if self.band:
            self.band.select(index)
        elif self.pictures:
            self.pictures.select(index)
            engine.redraw()


def _unit():
    """Blender の 1 単位 (px)。20 * 倍率とは端数が合わない。"""
    system = bpy.context.preferences.system
    return int(18 * system.ui_scale + 0.5) + 2 * int(system.pixel_size)


def row(layout, operator, text, icon="NONE", width=WIDTH):
    """左寄せで、パネルの右端まで押せる行。文字の右を空白で埋めてボタンを広げる。"""
    preferences = bpy.context.preferences
    blf.size(0, preferences.ui_styles[0].widget.points * preferences.system.ui_scale)
    space = blf.dimensions(0, "\u2003")[0]
    free = (width - 1.8) * _unit() - blf.dimensions(0, text)[0]
    line = layout.row()
    line.alignment = "LEFT"
    return line.operator(operator, text=text + "\u2003" * max(int(free / space), 0), icon=icon)


def close():
    """タイマーと画像を片付ける。どの閉じ方でも呼ぶ。"""
    global _screen
    if bpy.app.timers.is_registered(_track):
        bpy.app.timers.unregister(_track)
    if _screen:
        _screen.free()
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


def _call_panel(screen):
    """anchor の位置にパネルを出し、閉じたことを知る見張り役を置く。"""
    with bpy.context.temp_override(window=screen.window):
        screen.window.cursor_warp(*screen.anchor)
        bpy.ops.workspace_launcher.screen_watch("INVOKE_DEFAULT")
        bpy.ops.wm.call_panel(name=screen.panel, keep_open=False)


def _warp_to_row(screen):
    """今の行にポインタを置く。置かないと New File などの行が強調される。"""
    screen.window.cursor_warp(screen.center_x, int(screen.first_y - screen.selected * ROW * _unit()))


def _open(screen, panel, x, y):
    """パネルを出し、ポインタを今の行へ動かして見張りを始める。"""
    global _screen
    _screen = screen
    screen.panel, screen.anchor = panel, (int(x), int(y))
    try:
        bpy.context.window_manager.workspace_launcher_always = False
        _call_panel(screen)
        _warp_to_row(screen)
        bpy.app.timers.register(_track, first_interval=INTERVAL, persistent=True)
    except BaseException:  # 帯や画像を残さない
        close()
        raise


def show(window, start=False):
    """一覧とスクショの画面を中央に出す。作業中と、起動時に帯も横並びも使えないとき。"""
    close()
    screen = Screen(window, store.load(), start)
    screen.pictures = Pictures(screen.rows, screen.selected)
    unit = _unit()
    x, y = window.width // 2, window.height // 2
    # パネルは開いたときのポインタで位置が決まり、最初の行はそれより PLACE 下に出る
    below = (len(screen.rows) - 1 + screen.restore + start) * ROW
    anchor = int(y + (below - 16.3) / 2 * unit)
    screen.first_y = anchor - PLACE * unit
    screen.center_x, screen.half = x, WIDTH * unit / 2
    _open(screen, PANEL, x, anchor)


def show_beside_splash(window):
    """標準の Splash を出したまま、右隣に一覧を置く (絵がまだない回)。"""
    close()
    screen = Screen(window, store.load(), start=True)
    unit = _unit()
    width = (SIDE_WIDTH + PANEL_MARGIN) * unit
    x = window.width // 2 + splash.width() / 2 + 0.4 * unit + width / 2
    if x + width / 2 > window.width:  # 右に入らなければ中央に重ねる
        x = window.width // 2
    height = (len(screen.rows) + screen.restore + START_EXTRA) * ROW * unit
    anchor = int(window.height / 2 + height / 2 - START_TOP * unit)
    screen.first_y, screen.center_x, screen.half = anchor, int(x), width / 2
    _open(screen, SIDE_PANEL, x, anchor)


def _splash_pictures(side):
    """絵の左右を正方形 2 枚にする (パネルに置ける画像は正方形だけ)。"""
    whole = thumbs._read(splash.path(), side * 2, side)
    pictures = bpy.utils.previews.new()
    for name, part in (("left", whole[:, :side]), ("right", whole[:, side:])):
        picture = pictures.new(name)
        picture.image_size = (side, side)
        picture.image_pixels_float.foreach_set(part.ravel())
    return pictures


def show_start(window):
    """起動時の画面を出す。保存した絵が使えないなどで出せなければ、中央の一覧にする。"""
    close()
    screen = Screen(window, store.load(), start=True)
    try:
        _show_start(screen, window)
    except Exception as e:  # 何が失敗しても、選べないままにしない
        print("Workspace Launcher: 起動時の画面を出せません:", e)
        screen.free()
        close()
        try:
            os.remove(splash.path())  # 次の起動で撮り直す
        except OSError as error:  # ない、使用中など。消せなくても選べるようにする
            print("Workspace Launcher: Splash の絵を消せません:", error)
        show(window, start=True)


def _show_start(screen, window):
    """絵の帯がエディターに収まらなければ、絵もパネルに入れる。"""
    unit = _unit()
    width = int((START_WIDTH + PANEL_MARGIN) * unit)
    count = max(_new_file_rows(), len(screen.rows)) + screen.restore
    panel = (count + START_EXTRA) * ROW * unit
    height = round(width / 3)
    top = int(window.height / 2 + (panel - height) / 2)  # 帯とパネルを合わせて中央に
    anchor = int(top - START_TOP * unit)
    rect = (window.width // 2 - width // 2, top, width, height)
    area = band.area_for(window, *rect)
    if area and anchor >= 0:
        screen.band = band.Band(area, rect, splash.path(),
                                [(name, shot) for _, name, shot, _ in screen.rows], screen.selected)
    else:
        screen.splash = _splash_pictures(SIZE // 2)
        screen.pictures = Pictures(screen.rows, screen.selected)
        total = panel + PICTURES * unit
        anchor = int(window.height / 2 + total / 2 - (START_TOP + PICTURES_ROW) * unit)
    screen.first_y = anchor
    screen.center_x = window.width // 2 - width // 2 + width * 5 // 6  # 右の列の中央
    screen.half = width / 6
    _open(screen, START_PANEL, window.width // 2, anchor)


def _reopen(screen):
    """ポインタを戻してから、次の回でパネルを出す (同じ回では位置が反映されない)。"""
    steps = iter((0, 1))

    def step():
        if screen is not _screen:
            return None
        if next(steps) == 0:
            screen.window.cursor_warp(*screen.anchor)
            return 0.05
        try:
            _call_panel(screen)
            _warp_to_row(screen)
        except BaseException:
            close()
            raise
        return None

    bpy.app.timers.register(step, first_interval=0.01)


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
        # 別のアプリへ切り替えただけでは、パネルは閉じない
        if event.type.startswith("TIMER") or event.type in {"NONE", "WINDOW_DEACTIVATE"}:
            return {"PASS_THROUGH"}
        if self.screen is _screen and _screen.reopen:
            _screen.reopen = False
            _reopen(_screen)
        elif self.screen is _screen:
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
        inside = abs(event.mouse_x - _screen.center_x) < _screen.half
        if inside and 0 <= index < len(_screen.rows) and index != _screen.selected:
            _screen.select(index)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_toggle_always(bpy.types.Operator):
    """プロパティのチェックボックスは、出し直すときに位置がずれるので operator にする。"""
    bl_idname = "workspace_launcher.toggle_always"
    bl_label = "Always Start with This"
    bl_description = "次の起動から、この画面を出さずに選んだプロファイルで始めます"

    def execute(self, context):
        manager = context.window_manager
        manager.workspace_launcher_always = not manager.workspace_launcher_always
        if _screen and _screen.start:
            _screen.reopen = True  # パネルは閉じる。閉じたら見張り役が出し直す (帯は出たまま)
        return {"FINISHED"}


class WORKSPACELAUNCHER_OT_pick(bpy.types.Operator):
    bl_idname = "workspace_launcher.pick"
    bl_label = "Choose Workspace"
    bl_description = "このプロファイルに切り替えます"

    profile: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        start = bool(_screen) and _screen.start
        informed = bool(_screen) and _screen.restore
        close()
        if informed or (start and context.window_manager.workspace_launcher_always):
            data = store.load()
            if informed:
                data["startup_changed"] = False  # 知らせたので、次の起動からは出さない
            if start and context.window_manager.workspace_launcher_always:
                data["on_startup"] = self.profile
            store.save(data)
        # 起動時は選んだものを "Last Used" に残す。作業中の使用中の行は閉じるだけ
        if start or self.profile != store.summary()["active"]:
            engine.request(self.profile)
        return {"FINISHED"}


def _splash_draw():
    """標準の Splash の中身。ほかのアドオンが足した項目は含めない。"""
    draw = bpy.types.WM_MT_splash.draw
    funcs = getattr(draw, "_draw_funcs", None)
    return next((f for f in funcs if f.__module__.startswith("bl_")), None) if funcs else draw


def _recent_files(count):
    path = os.path.join(bpy.utils.user_resource("CONFIG"), "recent-files.txt")
    try:
        with open(path, encoding="utf-8", errors="surrogateescape") as f:
            lines = [line.rstrip("\n") for line in f]
    except OSError:
        return []
    found = []
    for line in lines:  # ネットワーク上のファイルもあるので、そろったら調べるのをやめる
        if len(found) == count:
            break
        if line and os.path.exists(line):
            found.append(line)
    return found


class _LeftLayout:
    """UILayout の代わりに標準の Splash の描画へ渡し、項目を左寄せの行にする。

    パネルではボタンの文字が中央寄せになるため。ほかの呼び出しはそのまま本物に渡す。
    """

    def __init__(self, layout, width):
        object.__setattr__(self, "_layout", layout)
        object.__setattr__(self, "_width", width)

    def __getattr__(self, name):
        return getattr(self._layout, name)

    def __setattr__(self, name, value):
        setattr(self._layout, name, value)

    def split(self, **options):
        return _LeftLayout(self._layout.split(**options), self._width)

    def column(self, **options):
        return _LeftLayout(self._layout.column(**options), self._width)

    def row(self, **options):
        return _LeftLayout(self._layout.row(**options), self._width)

    def operator(self, idname, text=None, icon="NONE", **options):
        if text is None:
            category, name = idname.split(".")
            text = getattr(getattr(bpy.ops, category), name).get_rna_type().name
        return row(self._layout, idname, text, icon, self._width - 0.7)

    def template_recent_files(self, rows=5, filter=None, **options):
        if filter == "PROJECT":  # 5.3 の Project Files は分けず、下の一覧にまとめる
            return 0
        found = _recent_files(rows)
        self._layout.operator_context = "INVOKE_DEFAULT"  # 未保存なら確認する
        for path in found:
            props = row(self._layout, "wm.open_mainfile", os.path.basename(path), "FILE_BLEND", self._width - 0.7)
            props.filepath = path
            props.display_file_selector = False
        self._layout.operator_context = "EXEC_DEFAULT"
        return len(found)


def _new_file_rows():
    """標準の Splash の New File の行数 (テンプレートが多いと 4 つと "More...")。"""
    count = len(bpy.types.TOPBAR_MT_file_new.app_template_paths())
    return 1 + min(count, 5)


class _Menu:
    def __init__(self, layout):
        self.layout = layout


def _draw_rows(layout, width):
    """Workspace の見出しとプロファイルの行。"""
    layout.label(text="Workspace")
    for profile_id, name, _, icon in _screen.rows:
        note = ""
        if profile_id == _screen.current:
            note = "  (Last Used)" if _screen.start else "  (Current)"
        row(layout, "workspace_launcher.pick", name + note, icon, width).profile = profile_id


def _draw_options(layout, width, context):
    """区切り線の下の項目。"""
    if _screen.start:
        checked = context.window_manager.workspace_launcher_always
        row(layout, "workspace_launcher.toggle_always", "Always Start with This",
            "CHECKBOX_HLT" if checked else "CHECKBOX_DEHLT", width)
    layout.operator_context = "INVOKE_DEFAULT"
    row(layout, "preferences.addon_show", "Launcher Preferences…", "PREFERENCES", width).module = __package__
    if _screen.restore:
        row(layout, "workspace_launcher.restore_startup", "Restore Startup File…", "ERROR", width)


def _draw_list(layout, width, context):
    column = layout.column()
    column.emboss = "PULLDOWN_MENU"
    _draw_rows(column, width)
    layout.separator(type="LINE")
    column = layout.column()
    column.emboss = "PULLDOWN_MENU"
    _draw_options(column, width, context)


class WORKSPACELAUNCHER_PT_start(bpy.types.Panel):
    """起動時の画面の下半分。左と中央は標準の Splash と同じ描画を使う。"""
    bl_label = "Choose Workspace"
    bl_space_type = "TOPBAR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = START_WIDTH

    def draw(self, context):
        if not _screen:
            return
        layout = self.layout
        if _screen.splash:  # 帯が収まらないときは、絵もパネルに並べる
            pictures = layout.row(align=True)
            scale = START_WIDTH / 3
            pictures.template_icon(_screen.splash["left"].icon_id, scale=scale)
            pictures.template_icon(_screen.splash["right"].icon_id, scale=scale)
            pictures.template_icon(_screen.pictures.icon_id, scale=scale)
        split = layout.split(factor=2 / 3)
        # 2 列を含む描画なので、片方の列の幅を渡す
        _splash_draw()(_Menu(_LeftLayout(split.column(), START_WIDTH / 3)), context)
        column = split.column()
        rows = column.column()
        rows.emboss = "PULLDOWN_MENU"
        _draw_rows(rows, START_WIDTH / 3)
        for _ in range(_new_file_rows() - len(_screen.rows)):  # 区切り線の高さをそろえる
            rows.label(text="")
        rows.separator()
        rows.separator(type="LINE")
        rows.separator()
        options = column.column()
        options.emboss = "PULLDOWN_MENU"
        _draw_options(options, START_WIDTH / 3, context)


class WORKSPACELAUNCHER_PT_screen(bpy.types.Panel):
    """一覧とスクショ。作業中と、起動時に帯も横並びも使えないとき。"""
    bl_label = "Choose Workspace"
    bl_space_type = "TOPBAR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = WIDTH

    def draw(self, context):
        if _screen:
            self.layout.template_icon(_screen.pictures.icon_id, scale=PICTURE)
            _draw_list(self.layout, WIDTH, context)


class WORKSPACELAUNCHER_PT_side(bpy.types.Panel):
    """標準の Splash の横に置く一覧。"""
    bl_label = "Choose Workspace"
    bl_space_type = "TOPBAR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = SIDE_WIDTH

    def draw(self, context):
        if _screen:
            _draw_list(self.layout, SIDE_WIDTH, context)


CLASSES = (WORKSPACELAUNCHER_OT_toggle_always, WORKSPACELAUNCHER_OT_open_screen, WORKSPACELAUNCHER_OT_screen_watch,
           WORKSPACELAUNCHER_OT_screen_track, WORKSPACELAUNCHER_OT_pick,
           WORKSPACELAUNCHER_PT_screen, WORKSPACELAUNCHER_PT_start,
           WORKSPACELAUNCHER_PT_side)


@bpy.app.handlers.persistent
def _on_load_pre(_):
    close()


def register():
    bpy.types.WindowManager.workspace_launcher_always = bpy.props.BoolProperty(
        name="Always Start with This")
    bpy.app.handlers.load_pre.append(_on_load_pre)


def unregister():
    close()
    bpy.app.handlers.load_pre.remove(_on_load_pre)
    del bpy.types.WindowManager.workspace_launcher_always
