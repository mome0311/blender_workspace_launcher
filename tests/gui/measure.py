"""画面を開いた前後の差から、パネルの余白を測る。使い方: python3 measure.py out/m35_center_*.png

開く前の画像 (m35_before_*) と違い、かつパネルの下地の色の画素が並ぶ範囲をパネルとする。
"""
import sys

from PIL import Image

for path in sys.argv[1:]:
    image = Image.open(path).convert("RGB")
    before = Image.open(path.replace("m35_center_", "m35_before_")).convert("RGB").load()
    width, height = image.size
    pixels = image.load()
    panel = [[all(abs(c - 24) <= 2 for c in pixels[x, y]) and pixels[x, y] != before[x, y]
              for y in range(height)] for x in range(width)]
    columns = [x for x in range(width) if sum(panel[x]) > 60]
    rows = [y for y in range(height) if sum(panel[x][y] for x in range(width)) > 60]
    left, right, top, bottom = min(columns), max(columns), min(rows), max(rows)
    if "_start_" in path:  # 帯か、パネル内の絵 (テストでは絵の代わりに赤紫を置く)
        magenta = [(x, y) for x in range(0, width) for y in range(height) if pixels[x, y] == (255, 0, 255)]
        band_left = min(x for x, _ in magenta)
        print(path, "帯の左と上", band_left, min(y for _, y in magenta), end=" / ")
        left, top = min(left, band_left), min(top, min(y for _, y in magenta))
    print(path, "左右", left, width - 1 - right, "上下", top, height - 1 - bottom)
