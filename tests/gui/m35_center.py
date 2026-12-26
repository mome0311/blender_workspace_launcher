"""M3.5: 画面が中央に出るか。引数: 画面 (work / start) 倍率 Profile の数 (3 か 4)。WSL_REAL=1 で実行する。

画像は out/m35_center_<画面>_<倍率>_<数>.png。余白は measure.py で測る。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import harness as h
import launcher as L


def scenario():
    kind, scale, count = h.args()[:3]
    yield 1.0
    L.install(enter=())
    yield from L.started()
    yield 2.0
    if count == "4":
        model, store = L.module("model"), L.module("store")
        data = store.load()
        model.add_profile(data, model.new_profile("Grease Pencil", []))
        store.save(data)
    bpy.context.preferences.view.ui_scale = float(scale)
    yield 2.0
    h.screenshot(f"m35_before_{kind}_{scale}_{count}")
    if kind == "work":
        with bpy.context.temp_override(window=h.window()):
            bpy.ops.workspace_launcher.open_screen()
    else:  # 絵の代わりに単色を置き、帯の位置を画素で測れるようにする
        splash = L.module("splash")
        image = bpy.data.images.new("fake", splash.width(), splash.width() // 2)
        image.pixels.foreach_set([1.0, 0.0, 1.0, 1.0] * (image.size[0] * image.size[1]))
        image.filepath_raw, image.file_format = splash.path(), "PNG"
        image.save()
        bpy.data.images.remove(image)
        screen = L.module("screen")
        screen.show_start(h.window())
        h.log("帯" if screen._screen.band else "絵もパネル内 (D3)")
    yield 2.0
    h.screenshot(f"m35_center_{kind}_{scale}_{count}")
    if len(h.args()) > 3:  # 行の座標 x y0 step: 移動した行のスクショだけが明るくなり、押すと始まる
        x, y0, step = map(int, h.args()[3:6])
        screen = L.module("screen")
        for index in range(int(count)):
            h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y0 - index * step)
            yield 1.0
            h.check(screen._screen.selected == index, f"{index} 行目を強調する")
            h.screenshot(f"m35_hover_{index}")
        h.window().event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y0)
        yield 0.8
        for value in ("PRESS", "RELEASE"):
            h.window().event_simulate(type="LEFTMOUSE", value=value, x=x, y=y0)
            yield 0.3
        yield 6.0
        h.check(screen._screen is None, "閉じる")
        h.check(L.module("store").load()["active"] == L.profile_id("Maya"), "Maya で始まる")


h.run(scenario)
