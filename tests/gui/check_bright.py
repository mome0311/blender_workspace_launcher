"""スクショの列で、強調中の 1 枚だけが明るいことを画素で確かめる。

引数: 絵の下端の y (これより下の行の強調は見ない)、続けて行 0, 1, 2… を強調して撮った画像を順に。画像どうしを比べるので、絵の中身に左右されない。
i 番目の画像で変わって見える画素は、i 番目のスクショの所だけが他の画像より明るい。
"""
import sys

from PIL import Image, ImageChops, ImageStat

bottom, paths = int(sys.argv[1]), sys.argv[2:]
images = [Image.open(path).convert("L") for path in paths]
images = [image.crop((0, 0, image.width, bottom)) for image in images]
boxes = []
for index, image in enumerate(images):
    # 他のすべての画像より 8 以上明るい画素の範囲
    mask = None
    for other_index, other in enumerate(images):
        if other_index == index:
            continue
        brighter = ImageChops.subtract(image, other).point(lambda v: 255 if v > 8 else 0)
        mask = brighter if mask is None else ImageChops.darker(mask, brighter)
    box = mask.getbbox()
    count = ImageStat.Stat(mask).sum[0] / 255
    print(paths[index], "明るい範囲", box, int(count), "画素")
    boxes.append(box if count > 200 else None)  # 名前の板は文字とアイコンだけが変わる
# 縦横のどちらかで重ならない範囲が、画像ごとに 1 つずつある
def apart(a, b):
    return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
ok = all(boxes) and all(apart(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
print("OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
