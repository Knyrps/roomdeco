"""Draws wall lengths and labels onto the straight-down render of the room.

    python3 render/beauty.py top /tmp/top_raw.jpg 64 1600
    python3 render/floorplan.py /tmp/top_raw.jpg docs/renders/floorplan.jpg
"""
import sys
from PIL import Image, ImageDraw, ImageFont

src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert('RGB'); W, H = im.size; k = W / 750           # the picture is 7.5 m across, centred on plan (330, 259)
P = lambda x, y: (W / 2 + (x - 330) * k, H / 2 + (y - 259) * k)
d = ImageDraw.Draw(im)
def font(sz):
    for f in ('DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        try: return ImageFont.truetype(f, int(sz * W / 1600))
        except Exception: pass
    return ImageFont.load_default()
F, FS, INK = font(24), font(22), (28, 32, 36)
wall = im.getpixel(tuple(int(v) for v in P(400, 100)))
d.rectangle([*P(392, 112), *P(411, 129.5)], fill=wall)                     # the open wall end at the inner corner, capped
def dim(a, b, text):
    (x1, y1), (x2, y2) = P(*a), P(*b)
    d.line([x1, y1, x2, y2], fill=INK, width=2)
    for (x, y) in ((x1, y1), (x2, y2)):
        d.line([x, y - 9, x, y + 9] if abs(y2 - y1) < 1 else [x - 9, y, x + 9, y], fill=INK, width=2)
    tw = d.textlength(text, font=F); mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    px = min(max(mx - tw / 2, 8), W - tw - 8); py = min(max(my - 15, 4), H - 34)
    d.rectangle([px - 6, py - 2, px + tw + 6, py + 30], fill=(250, 248, 244)); d.text((px, py), text, font=F, fill=INK)
dim((0, -22), (394, -22), '3.94 m'); dim((394, 105), (661, 105), '2.67 m'); dim((686, 129), (686, 518), '3.89 m')
dim((0, 542), (661, 542), '6.61 m'); dim((-24, 0), (-24, 518), '5.18 m')
def label(x, y, text, light=False):
    tw = d.textlength(text, font=FS); px, py = P(x, y)
    d.text((px - tw / 2, py - 13), text, font=FS, fill=(255, 255, 255) if light else INK, stroke_width=3, stroke_fill=(30, 30, 30) if light else (250, 248, 244))
for x, y, t, light in [(110, -8, 'Door', 0), (270, 66, 'Dresser, bike on the wall above', 0), (160, 100, 'TV wall: towers and lowboard', 0), (335, 238, 'Sofa', 1),
                       (214, 238, 'Coffee table', 0), (520, 262, 'Bed', 0), (626, 443, 'Wardrobe', 0), (476, 470, 'Wing chair', 0), (272, 474, 'Desk', 1),
                       (130, 372, 'Practice corner', 0), (392, 352, '5 × 5 shelf', 0), (78, 531, 'Window', 0), (478, 531, 'Window', 0)]:
    label(x, y, t, bool(light))
d.text(P(410, 20), 'Ceiling height 2.79 m', font=FS, fill=(240, 240, 240))
im.save(out, quality=88)
