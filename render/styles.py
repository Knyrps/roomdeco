"""Style proposals for the room, rendered with Cycles.

Usage: python3 styles.py <style> <view> <out.jpg> [samples] [width] [board|wall] [a|b|c]
   or: blender -b -P styles.py -- <style> <view> <out.jpg> [samples] [width]
Styles: nordic, japandi, retro.  Views: lounge, media, nook, hifi.
The last argument picks the media furniture on the left wall: "board" (low TV unit)
or "wall" (long cube shelving for records, with hi-fi and TV on top).

All three use the same furniture layout and the same white walls, so only
materials, textiles and accessories differ. Existing pieces (green sofa, KALLAX, MALM, bed, desk) are kept.
"""
import sys, os, math, random
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb
from rb import W, lbox, cyl, sphere, soft, empty, place, paint, textured, Frame, CEIL

LAMP = rb.ROOM["ceilingLight"]

WHITE = "#f4f1ea"      # one warm white on every wall, in all three styles

STYLES = {
    "nordic": dict(
        title="Nordic light",
        wall=WHITE, accent=WHITE,
        wood="white_oak_veneer", wood_value=1.0,
        curtain="#f4f1ea", rug=("wool_boucle", "#e9e3d6", 0.55),
        duvet="#f4f2ee", pillow="#e4dccb", throw="#a9b59b",
        cushions=["#e8dfcd", "#a9b59b", "#d9c7a6"],
        box="#b9c2ae", table="modern_coffee_table_01",
        pendant="drum", lamp_shade="#f5efe2", metal="#2b2b2b",
        art=["#cbd3c0", "#e9dfc9", "#8a9a80", "#f3efe7"], wardrobe="#f4f2ee",
    ),
    "japandi": dict(
        title="Japandi calm",
        wall=WHITE, accent=WHITE,
        wood="oak_veneer_01", wood_value=1.0,
        curtain="#efe6d6", rug=("rough_linen", "#cdb894", 0.45),
        duvet="#e9e1d2", pillow="#cfc0a8", throw="#6f6558",
        cushions=["#d9cbb4", "#3b3835", "#b8a488"],
        box="#8d8272", table="modern_coffee_table_01",
        pendant="paper", lamp_shade="#f6ecd8", metal="#1f1f1f",
        art=["#d8c8b2", "#3b3835", "#efe6d6", "#a08c70"], wardrobe="#e6dccb",
    ),
    "retro": dict(
        title="Soft mid-century",
        wall=WHITE, accent=WHITE,
        wood="mocha_oak_veneer", wood_value=1.15,
        curtain="#f3ead8", rug=("poly_wool_herringbone", "#d9b48a", 0.45),
        duvet="#f1e8d8", pillow="#d9a066", throw="#3f5f5a",
        cushions=["#d9a066", "#e9dcc3", "#3f5f5a"],
        box="#c98f5a", table="round",
        pendant="globe", lamp_shade="#f4e6cb", metal="#b08d3c",
        art=["#d9a066", "#3f5f5a", "#f2eadb", "#b5533c"], wardrobe="#f2eadb",
    ),
}

# The chosen plan: the mid-century look, with the rectangular coffee table from the Japandi set.
STYLES["plan"] = dict(STYLES["retro"], title="The plan", table="modern_coffee_table_01", kallax_box="#7d8da0")

VIEWS = {
    #         camera x, y, z        target x, y, z     lens
    "lounge": ((38, 105, 152), (430, 395, 85), 15.5),
    "media": ((392, 468, 150), (60, 190, 90), 15.5),
    "nook": ((432, 496, 150), (575, 175, 75), 15.5),
    "hifi": ((305, 148, 150), (15, 285, 75), 15.5),
}

# Camera positions that differ in a layout (the default spot would sit inside furniture there).
VIEWS_FOR = {
    "d": {"media": ((397, 418, 150), (55, 170, 90), 15.5), "hifi": ((292, 128, 150), (15, 285, 75), 15.5), "nook": ((408, 428, 150), (600, 215, 75), 15.5)},
    "c": {"media": ((397, 418, 150), (55, 170, 90), 15.5), "hifi": ((292, 128, 150), (15, 285, 75), 15.5), "nook": ((408, 428, 150), (600, 215, 75), 15.5)},
}


def fabric(name, color, asset="rough_linen", mix=0.8, scale=0.5):
    return textured(name, asset, scale=scale, tint=color, tint_mix=mix, rough_mul=1.2, bump=1.2)


# ---- furniture (local metres; origin = centre of the footprint; front faces -y) ----
def sofa(mat, cushions):
    e = empty("sofa")
    leg = paint("sofaleg", "#2a2522", 0.5)
    lbox("base", (0, 0, 0.24), (1.85, 0.90, 0.24), mat, e, 0.035)
    for sx in (-1, 1):
        lbox("arm", (sx * 0.855, 0, 0.40), (0.14, 0.90, 0.56), mat, e, 0.05)
        soft("seat", (sx * 0.39, -0.07, 0.44), (0.775, 0.72, 0.17), mat, e, 0.5)
        soft("backc", (sx * 0.39, 0.22, 0.68), (0.76, 0.17, 0.44), mat, e, 0.4, rot=(-0.16, 0, 0))
        for sy in (-1, 1):
            cyl("leg", (sx * 0.82, sy * 0.38, 0.06), 0.022, 0.12, leg, e)
    lbox("back", (0, 0.37, 0.50), (1.57, 0.16, 0.60), mat, e, 0.05)
    for i, (x, rz) in enumerate([(-0.62, 0.25), (0.60, -0.3), (0.34, 0.15)]):
        soft("pillow", (x, 0.02, 0.69), (0.42, 0.13, 0.42), fabric("cush%d" % i, cushions[i % len(cushions)], "wool_boucle" if i == 1 else "rough_linen"), e, 0.9, rot=(-0.35, 0, rz))
    return e


def bed(frame, sheet, duvet, pillow, throw):
    e = empty("bed")
    lbox("frame", (0, 0, 0.17), (1.70, 2.16, 0.26), frame, e, 0.035)
    lbox("head", (0, 1.03, 0.55), (1.70, 0.10, 1.00), frame, e, 0.048)
    lbox("mattress", (0, -0.03, 0.41), (1.60, 2.00, 0.22), sheet, e, 0.06)
    soft("duvet", (0, -0.36, 0.565), (1.72, 1.42, 0.13), duvet, e, 0.9, seed=1, wrinkle=0.035)
    soft("fold", (0, 0.40, 0.60), (1.72, 0.24, 0.11), duvet, e, 0.9, wrinkle=0.02)
    for sx, rz in ((-1, 0.06), (1, -0.05)):
        soft("pillow", (sx * 0.40, 0.72, 0.61), (0.70, 0.44, 0.17), sheet, e, 1.0, rot=(0.12, 0, rz))
    soft("pillow2", (0.05, 0.60, 0.66), (0.50, 0.14, 0.32), pillow, e, 0.9, rot=(0.5, 0, 0.1))
    soft("throw", (0, -0.86, 0.64), (1.76, 0.42, 0.045), throw, e, 0.6, wrinkle=0.02)
    return e


def kallax(mat, box_mat, book_mats, wood):
    e = empty("kallax")
    S, D, T, t = 1.82, 0.39, 0.04, 0.016
    cell = (S - 2 * T - 4 * t) / 5
    lbox("top", (0, 0, S - T / 2), (S, D, T), mat, e, 0.002)
    lbox("bottom", (0, 0, T / 2), (S, D, T), mat, e, 0.002)
    for sx in (-1, 1):
        lbox("side", (sx * (S - T) / 2, 0, S / 2), (T, D, S - 2 * T), mat, e, 0.002)
    for k in range(1, 5):
        off = -S / 2 + T + k * cell + (k - 0.5) * t
        lbox("v", (off, 0, S / 2), (t, D, S - 2 * T), mat, e, 0.001)
        lbox("h", (0, 0, off + S / 2), (S - 2 * T, D, t), mat, e, 0.001)
    rnd = random.Random(4)
    centre = lambda c, r: (-S / 2 + T + (c + 0.5) * cell + c * t, T + (r + 0.5) * cell + r * t)
    for r in range(5):
        for c in range(5):
            x, z = centre(c, r)
            if r in (1, 2) or (r == 0 and c not in (4,)):            # fabric boxes low down, as today
                lbox("box", (x, 0, z - 0.005), (cell - 0.01, D - 0.03, cell - 0.012), box_mat, e, 0.012)
            elif r == 3 and c in (0, 1, 3):                            # books
                bx = x - cell / 2 + 0.02
                while bx < x + cell / 2 - 0.05:
                    w = rnd.uniform(0.018, 0.042)
                    h = rnd.uniform(0.20, 0.29)
                    lbox("book", (bx + w / 2, rnd.uniform(-0.05, 0.02), z - cell / 2 + h / 2), (w - 0.002, 0.19, h), rnd.choice(book_mats), e, 0.002)
                    bx += w
                    if rnd.random() < 0.12:
                        break
            elif r == 4 and c == 1:
                cyl("vase", (x, 0, z - cell / 2 + 0.11), 0.055, 0.22, paint("vase", "#efe9df", 0.35), e, r2=0.035)
            elif r == 4 and c == 3:
                lbox("stack", (x, 0, z - cell / 2 + 0.035), (0.22, 0.28, 0.07), rnd.choice(book_mats), e, 0.003)
                lbox("bowl", (x, 0, z - cell / 2 + 0.10), (0.16, 0.16, 0.05), wood, e, 0.02)
    return e


def desk():
    e = empty("desk")
    top = paint("desktop", "#3b3634", 0.45)
    black = paint("deskblack", "#1c1c1d", 0.4)
    lbox("top", (0, 0, 0.735), (2.00, 0.80, 0.03), top, e, 0.004)
    for sx in (-1, 1):
        lbox("leg", (sx * 0.93, 0, 0.36), (0.06, 0.70, 0.72), black, e, 0.004)
    screen = paint("screen", "#0c0d10", 0.12)
    for sx, rz in ((-1, 0.22), (1, -0.22)):
        lbox("monitor", (sx * 0.33, 0.20 - 0.03, 1.07), (0.62, 0.025, 0.36), screen, e, 0.004, rot=(0, 0, rz))
        cyl("stand", (sx * 0.33, 0.24, 0.84), 0.015, 0.20, black, e)
        cyl("foot", (sx * 0.33, 0.24, 0.755), 0.10, 0.01, black, e)
    lbox("keyboard", (0, -0.14, 0.76), (0.42, 0.14, 0.015), black, e, 0.004)
    lbox("mat", (0, -0.14, 0.752), (0.80, 0.34, 0.003), paint("deskmat", "#55504b", 0.9), e, 0)
    return e


def office_chair():
    e = empty("chair")
    f = fabric("chairfab", "#1d1d1f", mix=0.9)
    black = paint("chairblack", "#161616", 0.4)
    soft("seat", (0, 0, 0.48), (0.50, 0.48, 0.09), f, e, 0.6)
    soft("back", (0, 0.24, 0.84), (0.46, 0.07, 0.58), f, e, 0.5, rot=(-0.12, 0, 0))
    cyl("col", (0, 0, 0.26), 0.025, 0.36, black, e)
    for k in range(5):
        a = k * 2 * math.pi / 5
        lbox("spoke", (0.15 * math.cos(a), 0.15 * math.sin(a), 0.07), (0.30, 0.04, 0.03), black, e, 0.008, rot=(0, 0, a))
        cyl("wheel", (0.30 * math.cos(a), 0.30 * math.sin(a), 0.03), 0.03, 0.03, black, e, rot=(math.pi / 2, 0, a))
    for sx in (-1, 1):
        lbox("armrest", (sx * 0.28, 0.02, 0.68), (0.06, 0.26, 0.03), black, e, 0.008)
        lbox("armpost", (sx * 0.28, 0.08, 0.58), (0.03, 0.04, 0.20), black, e, 0.004)
    return e


def wing_chair(mat, leg):
    """The existing wing chair, under its herringbone throw (soft, draped shapes)."""
    e = empty("wingchair")
    lbox("skirt", (0, 0, 0.25), (0.78, 0.76, 0.40), mat, e, 0.07)
    soft("seat", (0, -0.06, 0.50), (0.60, 0.62, 0.15), mat, e, 0.7)
    soft("back", (0, 0.29, 0.86), (0.74, 0.20, 0.94), mat, e, 0.5, rot=(-0.14, 0, 0))
    for sx in (-1, 1):
        soft("wing", (sx * 0.36, 0.11, 0.99), (0.15, 0.42, 0.58), mat, e, 0.5, rot=(-0.12, 0, sx * 0.26))
        soft("arm", (sx * 0.36, -0.05, 0.57), (0.19, 0.68, 0.34), mat, e, 0.5)
        for sy in (-1, 1):
            cyl("leg", (sx * 0.30, sy * 0.28, 0.03), 0.025, 0.06, leg, e)
    return e


def music_stand():
    """Orchestra stand with a solid desk and an accessory tray, as in the photos."""
    e = empty("musicstand")
    black = paint("standblack", "#151517", 0.4, metal=0.7)
    cyl("lower", (0, 0, 0.42), 0.014, 0.74, black, e)
    cyl("upper", (0, 0, 0.93), 0.009, 0.40, black, e)
    cyl("clamp", (0, 0, 0.78), 0.02, 0.05, black, e)
    for k in range(3):
        a = k * 2 * math.pi / 3 + 0.5
        lbox("foot", (0.17 * math.cos(a), 0.17 * math.sin(a), 0.085), (0.38, 0.016, 0.016), black, e, 0.004, rot=(0, 0.42, a))
    tilt = -0.42
    lbox("desk", (0, 0.03, 1.24), (0.50, 0.008, 0.34), black, e, 0.003, rot=(tilt, 0, 0))
    lbox("lip", (0, -0.068, 1.088), (0.50, 0.055, 0.008), black, e, 0.003, rot=(tilt, 0, 0))
    lbox("tray", (0, -0.03, 0.86), (0.36, 0.11, 0.008), black, e, 0.003)
    lbox("trayedge", (0, -0.085, 0.868), (0.36, 0.006, 0.02), black, e, 0.002)
    for sx in (-1, 1):
        lbox("sheet", (sx * 0.108, 0.018, 1.255), (0.21, 0.002, 0.295), paint("paper", "#f6f3ea", 0.8), e, 0, rot=(tilt, 0, 0))
    return e


def stool():
    """X-frame keyboard bench with a padded rectangular seat, as in the photos."""
    e = empty("bench")
    black = paint("benchblack", "#151517", 0.45, metal=0.6)
    vinyl = paint("benchseat", "#1b1b1d", 0.5, bump=0.3, bump_scale=600)
    lbox("seat", (0, 0, 0.50), (0.58, 0.30, 0.07), vinyl, e, 0.025)
    for sy in (-1, 1):
        for rz in (0.83, -0.83):
            lbox("bar", (0, sy * 0.12, 0.25), (0.66, 0.022, 0.03), black, e, 0.006, rot=(0, rz, 0))
    for sx in (-1, 1):
        cyl("tube", (sx * 0.225, 0, 0.018), 0.018, 0.36, black, e, rot=(math.pi / 2, 0, 0))
        cyl("top", (sx * 0.225, 0, 0.465), 0.012, 0.26, black, e, rot=(math.pi / 2, 0, 0))
    return e


def drying_rack(wood, rope, metal, drop=0.12):
    """Ceiling-hung drying frame (Hangbird 70 x 150: 71 x 157 cm), origin at the ceiling above its centre."""
    e = empty("rack")
    Lx, Ly, t = 1.57, 0.71, 0.033
    z = -drop - t / 2
    for sy in (-1, 1):
        lbox("rail", (0, sy * (Ly - t) / 2, z), (Lx, t, t), wood, e, 0.004)
    for sx in (-1, 1):
        lbox("end", (sx * (Lx - t) / 2, 0, z), (t, Ly - 2 * t, t), wood, e, 0.004)
        for sy in (-1, 1):                                   # four ropes up to ceiling hooks
            cyl("rope", (sx * (Lx / 2 - 0.06), sy * (Ly - t) / 2, -drop / 2), 0.003, drop, rope, e, segs=8)
            cyl("hook", (sx * (Lx / 2 - 0.06), sy * (Ly - t) / 2, -0.012), 0.012, 0.024, metal, e, segs=12)
    for k in range(9):                                       # nine lines
        y = -Ly / 2 + t + (k + 0.5) * (Ly - 2 * t) / 9
        cyl("line", (0, y, z), 0.0022, Lx - 2 * t, rope, e, segs=6, rot=(0, math.pi / 2, 0))
    return e


def malm(mat):
    e = empty("malm")
    lbox("body", (0, 0.01, 0.39), (1.60, 0.46, 0.78), mat, e, 0.002)
    for c in (-1, 1):
        for r in range(3):
            lbox("front", (c * 0.3985, -0.228, 0.135 + r * 0.255), (0.789, 0.018, 0.248), mat, e, 0.0025)
    return e


def wardrobe(mat, handle, w=1.50, h=2.36, d=0.58, doors=3, sliding=False):
    e = empty("wardrobe")
    if sliding:                      # PAX with HASVIK sliding doors: two flat overlapping panels, no handles
        edge = paint("slideedge", "#c9cbcc", 0.4, metal=0.7)
        lbox("body", (0, 0.04, h / 2), (w, d - 0.08, h), mat, e, 0.002)
        lbox("rail", (0, -d / 2 + 0.0375, h - 0.015), (w, 0.075, 0.03), edge, e, 0.002)
        lbox("rail", (0, -d / 2 + 0.0375, 0.01), (w, 0.075, 0.02), edge, e, 0.002)
        for x, y in ((-w / 4 + 0.008, -d / 2 + 0.054), (w / 4 - 0.008, -d / 2 + 0.021)):
            lbox("door", (x, y, h / 2 - 0.005), (w / 2 + 0.015, 0.022, h - 0.054), mat, e, 0.002)
            for sx in (-1, 1):
                lbox("edge", (x + sx * (w / 4 + 0.0015), y, h / 2 - 0.005), (0.012, 0.026, h - 0.054), edge, e, 0)
        return e
    lbox("body", (0, 0.01, h / 2), (w, d - 0.02, h), mat, e, 0.002)
    dw = w / doors
    for k in range(doors):
        x = -w / 2 + (k + 0.5) * dw
        lbox("door", (x, -d / 2 + 0.001, h / 2 + 0.03), (dw - 0.006, 0.018, h - 0.07), mat, e, 0.002)
        hx = x + (dw / 2 - 0.05) * (1 if k % 2 == 0 else -1)
        lbox("handle", (hx, -d / 2 - 0.02, 1.05), (0.012, 0.022, 0.26), handle, e, 0.004)
    return e


def lowboard(body, top, legs, w=2.0, d=0.45, h=0.50, doors=4, slatted=False):
    e = empty("lowboard")
    lbox("body", (0, 0.01, 0.15 + (h - 0.15) / 2), (w, d - 0.02, h - 0.15), body, e, 0.004)
    lbox("top", (0, 0, h - 0.011), (w + 0.02, d + 0.01, 0.022), top, e, 0.004)
    dw = (w - 0.02) / doors
    for k in range(doors):
        x = -w / 2 + 0.01 + (k + 0.5) * dw
        if k in (1, 2) and not slatted:
            lbox("niche", (x, -d / 2 + 0.012, 0.15 + (h - 0.19) / 2), (dw - 0.02, 0.02, h - 0.23), paint("niche", "#2a2725", 0.8), e, 0)
        else:
            lbox("door", (x, -d / 2 + 0.002, 0.15 + (h - 0.172) / 2), (dw - 0.006, 0.018, h - 0.19), top if slatted else body, e, 0.003)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("leg", (sx * (w / 2 - 0.08), sy * (d / 2 - 0.07), 0.075), 0.016, 0.15, legs, e, r2=0.022)
    return e


def cube_unit(mat, cols=4, rows=2):
    """A cube shelf laid on its side (KALLAX proportions: 33.5 cm cells, which take LPs upright)."""
    e = empty("cubeunit")
    T, t, cell, D = 0.04, 0.016, 0.335, 0.39
    Wd = 2 * T + cols * cell + (cols - 1) * t
    Hh = 2 * T + rows * cell + (rows - 1) * t
    lbox("top", (0, 0, Hh - T / 2), (Wd, D, T), mat, e, 0.002)
    lbox("bottom", (0, 0, T / 2), (Wd, D, T), mat, e, 0.002)
    for sx in (-1, 1):
        lbox("side", (sx * (Wd - T) / 2, 0, Hh / 2), (T, D, Hh - 2 * T), mat, e, 0.002)
    for k in range(1, cols):
        lbox("v", (-Wd / 2 + T + k * cell + (k - 0.5) * t, 0, Hh / 2), (t, D, Hh - 2 * T), mat, e, 0.001)
    for k in range(1, rows):
        lbox("h", (0, 0, T + k * cell + (k - 0.5) * t), (Wd - 2 * T, D, t), mat, e, 0.001)
    return e, (lambda c, r: (-Wd / 2 + T + (c + 0.5) * cell + c * t, T + r * (cell + t))), Wd, Hh


def hifi_wall(mat, box_mat, covers, books, wood, board, board_w=1.40, board_h=0.45):
    """Two 2x2 cube towers (8 cubes) either side of a low TV board; hi-fi on the tower tops."""
    e = empty("hifiwall")
    rnd = random.Random(7)
    black = paint("hifiblack", "#161617", 0.4)
    silver = paint("hifisilver", "#b9bbbe", 0.3, metal=1.0)
    board.parent = e                                              # 1.40 m wide, between the towers
    for half in (-1, 1):
        u, cell_at, Wd, Hh = cube_unit(mat, 2, 2)
        u.parent = e
        u.location = (half * (board_w / 2 + Wd / 2 + 0.01), 0, 0)
        for r in range(2):
            for c in range(2):
                x, z = cell_at(c, r)
                kind = {(-1, 0, 0): "lp", (-1, 1, 0): "lp", (-1, 0, 1): "lp", (-1, 1, 1): "cd",
                        (1, 0, 0): "lp", (1, 1, 0): "box", (1, 0, 1): "lp", (1, 1, 1): "box"}[(half, c, r)]
                if kind == "lp":                                   # LPs standing upright
                    bx = x - 0.155
                    stop = x + 0.155 - (0.07 if rnd.random() < 0.5 else 0)
                    while bx < stop:
                        w = rnd.uniform(0.004, 0.009)
                        lbox("lp", (bx + w / 2, -0.02, z + 0.158), (w, 0.315, 0.315), rnd.choice(covers), u, 0, rot=(0, rnd.uniform(-0.02, 0.02), 0))
                        bx += w + 0.0012
                elif kind == "box":
                    lbox("box", (x, -0.005, z + 0.163), (0.325, 0.36, 0.32), box_mat, u, 0.012)
                else:                                              # CDs in two rows
                    for row in range(2):
                        bx = x - 0.15
                        while bx < x + 0.14:
                            w = rnd.uniform(0.009, 0.011)
                            lbox("cd", (bx + w / 2, -0.09, z + 0.063 + row * 0.126), (w - 0.001, 0.142, 0.125), rnd.choice(covers), u, 0)
                            bx += w
    top = 0.766
    put = lambda o, x, z=top: (setattr(o, "parent", e), setattr(o, "location", (x, 0, z)))
    # hi-fi separates are 43 cm wide, wider than a cube, so they go on the tower tops
    off = board_w / 2 - 0.70
    put(turntable(), -1.20 - off)
    put(speaker(), -0.86 - off)
    lbox("amp", (1.19 + off, 0.0, top + 0.065), (0.43, 0.32, 0.12), black, e, 0.005)
    lbox("cdplayer", (1.19 + off, 0.0, top + 0.175), (0.43, 0.30, 0.085), black, e, 0.005)
    cyl("knob", (1.30 + off, -0.165, top + 0.065), 0.028, 0.02, silver, e, rot=(math.pi / 2, 0, 0))
    lbox("tray", (1.15 + off, -0.151, top + 0.185), (0.16, 0.004, 0.018), silver, e, 0)
    put(speaker(), 0.85 + off)
    put(tv(), 0.0, board_h)
    return e


def records(mats):
    e = empty("records")
    rnd = random.Random(2)
    x = -0.2
    while x < 0.2:
        w = rnd.uniform(0.004, 0.008)
        lbox("lp", (x, 0, 0.158), (w, 0.315, 0.315), rnd.choice(mats), e, 0, rot=(0, rnd.uniform(-0.03, 0.03), 0))
        x += w + 0.001
    return e


def tv():
    e = empty("tv")
    black = paint("tvblack", "#141416", 0.35)
    lbox("panel", (0, 0, 0.42), (1.23, 0.03, 0.71), black, e, 0.004)
    lbox("screen", (0, -0.016, 0.42), (1.21, 0.002, 0.69), paint("tvscreen", "#07080a", 0.08), e, 0)
    for sx in (-1, 1):
        lbox("foot", (sx * 0.42, 0, 0.035), (0.04, 0.24, 0.07), black, e, 0.006)
    return e


def turntable():
    e = empty("turntable")
    lbox("plinth", (0, 0, 0.04), (0.44, 0.36, 0.08), paint("ttbody", "#55585c", 0.4), e, 0.006)
    cyl("platter", (-0.04, 0, 0.09), 0.15, 0.02, paint("ttplatter", "#b9bcc0", 0.25, metal=1.0), e)
    cyl("record", (-0.04, 0, 0.102), 0.148, 0.003, paint("vinyl", "#101010", 0.2), e)
    lbox("arm", (0.16, 0.02, 0.11), (0.012, 0.22, 0.012), paint("ttarm", "#c8c8c8", 0.3, metal=1.0), e, 0.003)
    return e


def speaker():
    e = empty("speaker")
    lbox("cab", (0, 0, 0.19), (0.24, 0.28, 0.38), paint("spk", "#1a1a1b", 0.55), e, 0.008)
    cyl("cone", (0, -0.141, 0.15), 0.075, 0.004, paint("spkcone", "#0c0c0c", 0.3), e, rot=(math.pi / 2, 0, 0))
    cyl("tweeter", (0, -0.141, 0.30), 0.025, 0.004, paint("spkcone", "#0c0c0c", 0.3), e, rot=(math.pi / 2, 0, 0))
    return e


def round_table(wood, legs):
    e = empty("roundtable")
    cyl("top", (0, 0, 0.40), 0.42, 0.03, wood, e, segs=72)
    for k in range(3):
        a = k * 2 * math.pi / 3 + 0.4
        cyl("leg", (0.27 * math.cos(a), 0.27 * math.sin(a), 0.195), 0.018, 0.39, legs, e, r2=0.012)
    return e


def side_table(wood, legs, r=0.2, h=0.5):
    e = empty("sidetable")
    cyl("top", (0, 0, h), r, 0.02, wood, e, segs=64)
    cyl("stem", (0, 0, h / 2), 0.014, h, legs, e)
    cyl("foot", (0, 0, 0.008), r * 0.75, 0.016, legs, e, segs=64)
    return e


def shade_mat(color, strength=6.0):
    key = ("shade", color, strength)
    if key in rb._mats:
        return rb._mats[key]
    if rb.EXPORT:
        return paint("shade", color, 0.9, emit=1.6)
    m = rb.sheer("shade", color, 0.5)
    n, l = m.node_tree.nodes, m.node_tree.links
    out = next(x for x in n if x.type == 'OUTPUT_MATERIAL')
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.72, 0.42, 1)
    em.inputs["Strength"].default_value = strength * 0.45
    add = n.new("ShaderNodeAddShader")
    src = out.inputs["Surface"].links[0].from_socket
    l.new(src, add.inputs[0])
    l.new(em.outputs["Emission"], add.inputs[1])
    l.new(add.outputs["Shader"], out.inputs["Surface"])
    rb._mats[key] = m
    return m


def floor_lamp(x, y, shade, metal, h=1.52):
    e = empty("floorlamp")
    cyl("base", (0, 0, 0.012), 0.14, 0.024, metal, e, segs=64)
    cyl("pole", (0, 0, h / 2), 0.011, h, metal, e)
    cyl("shade", (0, 0, h - 0.02), 0.20, 0.27, shade_mat(shade), e, segs=64, r2=0.15)
    place(e, x, y)
    rb.lamp_light(x, y, (h - 0.05) * 100, 9)
    return e


def table_lamp(x, y, z, shade, base_mat, s=1.0):
    e = empty("tablelamp")
    cyl("base", (0, 0, 0.09 * s), 0.055 * s, 0.18 * s, base_mat, e, r2=0.03 * s)
    cyl("shade", (0, 0, 0.29 * s), 0.13 * s, 0.17 * s, shade_mat(shade), e, segs=48, r2=0.09 * s)
    place(e, x, y, z=z)
    rb.lamp_light(x, y, z + 27 * s, 3.5)
    return e


def pendant(kind, shade, metal):
    x, y = LAMP
    e = empty("pendant")
    if kind == "paper":
        drop, r = 0.62, 0.27
        sphere("globe", (0, 0, -drop - r * 0.85), r, shade_mat(shade, 3.0), e, scale=(1, 1, 0.85))
    elif kind == "globe":
        drop, r = 0.55, 0.17
        sphere("globe", (0, 0, -drop - r), r, shade_mat("#fbf3e2", 4.0), e)
        cyl("cap", (0, 0, -drop + 0.01), 0.05, 0.05, metal, e)
    else:
        drop, r = 0.50, 0.25
        cyl("drum", (0, 0, -drop - 0.13), r, 0.26, shade_mat(shade, 3.0), e, segs=72)
    cyl("cord", (0, 0, -drop / 2), 0.003, drop, paint("cord", "#f0f0f0", 0.6), e)
    cyl("rose", (0, 0, -0.015), 0.045, 0.03, paint("cord", "#f0f0f0", 0.6), e)
    place(e, x, y, z=CEIL)
    rb.lamp_light(x, y, CEIL - drop * 100 - 22, 12, radius=0.12)


def curtains(mat, rod):
    """Light curtains pushed to both sides of each window, hung just below the ceiling."""
    for wall in rb.ROOM["walls"]:
        f = Frame(wall["from"], wall["to"])
        for o in wall["openings"]:
            if o["type"] != "window":
                continue
            a, b = o["start"], o["end"]
            top = CEIL - 14
            lim = lambda u: max(2.0, min(f.L - 2.0, u))          # a window near a corner: stop at the side wall
            f.slab("rod", lim(a - 34), lim(b + 34), -11.2, -9.2, top + 1, top + 3, rod, bev=0.008)
            for u0, u1 in ((lim(a - 30), a + 24), (b - 24, lim(b + 30))):
                n = 120
                verts, faces = [], []
                for i in range(n + 1):
                    u = u0 + (u1 - u0) * i / n
                    ph = 2 * math.pi * (u - u0) / 9.5
                    for z, amp in ((2.0, 3.6), (top, 2.6)):
                        verts.append(f.pt(u, -10.2 + amp * math.sin(ph), z))
                for i in range(n):
                    faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
                o_ = rb._obj("curtain", verts, faces, [mat], smooth=True)
                o_.modifiers.new("solid", 'SOLIDIFY').thickness = 0.002


def art(frame, u, z, w, h, frame_mat, colors, seed=0):
    """A framed abstract print on a wall (u = centre along the wall, z = centre height, cm)."""
    rnd = random.Random(seed)
    frame.slab("artframe", u - w / 2, u + w / 2, -3.0, -0.3, z - h / 2, z + h / 2, frame_mat, bev=0.004)
    frame.slab("mount", u - w / 2 + 2, u + w / 2 - 2, -3.2, -3.0, z - h / 2 + 2, z + h / 2 - 2, paint("mount", "#f4f1ea", 0.9))
    iw, ih = w - 16, h - 16
    frame.slab("print", u - iw / 2, u + iw / 2, -3.3, -3.2, z - ih / 2, z + ih / 2, paint("print%d" % seed, colors[3], 0.9))
    for k in range(3):
        cw, ch = iw * rnd.uniform(0.35, 0.7), ih * rnd.uniform(0.25, 0.5)
        cu = u + rnd.uniform(-1, 1) * (iw - cw) / 2
        cz = z + rnd.uniform(-1, 1) * (ih - ch) / 2
        frame.slab("shape", cu - cw / 2, cu + cw / 2, -3.4 - 0.05 * k, -3.3, cz - ch / 2, cz + ch / 2, paint("artc%d%d" % (seed, k), colors[k], 0.9))


# ---- scene ----------------------------------------------------------------------
RACK = (112, 232, 90)     # centre of the drying frame on the plan: over the free floor between the TV wall
                          # and the coffee table, long side parallel to the TV wall. Nothing may stand under
                          # it, because it is lowered to hip height with the laundry hanging from it.

# Furniture layouts (plan cm; rot: 0 = facing the long window wall, 90 = facing the left wall,
# 180 = facing the door wall, -90 = facing the right wall).
LAYOUTS = {
    # A: sofa backs onto the cube shelf and faces the TV on the left wall; desk by the door.
    "a": dict(sofa=(349, 258, 90), wing=(190, 408, 160), rug=(198, 258), table=(208, 258, 0),
              desk=(290, 45, 0), chair=(300, 112, 195), desk_lamp=(205, 30, 200),
              malm=(318, 494, 180), malm_decor=True, media_at=(24, 242), tv_on_malm=False,
              wardrobe=(632, 440, 90, 1.50, 3), plant1=(190, 490), plant2=(582, 488), art_x=(296, 352)),
    # B: sofa stays on the window wall, open floor in the middle; the dresser carries the TV.
    "b": dict(sofa=(276, 470, 180), wing=(345, 225, 90), rug=(228, 345), table=(232, 362, 90),
              desk=(290, 45, 0), chair=(300, 112, 195), desk_lamp=(205, 30, 200),
              malm=None, malm_decor=False, media_at=(24.5, 221), tv_on_malm=True,
              wardrobe=(632, 440, 90, 1.50, 3), plant1=(396, 480), plant2=(582, 488), art_x=(250, 306)),
    # C: desk moves to the window wall, wardrobe to the door wall, dresser and wing chair into the nook.
    "c": dict(sofa=(349, 232, 90), wing=(481, 448, 150), rug=(198, 232), table=(208, 232, 0),
              desk=(276, 478, 180), chair=(272, 408, -8), desk_lamp=(355, 500, 20),
              malm=(637, 436, 90), malm_decor=False, media_at=(24, 242), tv_on_malm=False,
              wardrobe=(286, 29, 0, 2.00, 4), plant1=(402, 482), plant2=(582, 488), art_x=(250, 306)),
    # D (chosen): as C, but the wardrobe stands in the bed nook and the dresser by the door.
    "d": dict(sofa=(349, 232, 90), wing=(481, 448, 150), rug=(198, 232), table=(208, 232, 0),
              desk=(276, 478, 180), chair=(272, 408, -8), desk_lamp=(355, 500, 20),
              malm=(268, 25, 0), malm_decor=False, media_at=(24, 242), tv_on_malm=False,
              wardrobe=(628, 440, 90, 1.50, 2), sliding=True, plant1=(402, 482), plant2=(582, 488), art_x=(250, 306)),
}


def build(style, media="board", layout="c"):
    s = STYLES[style]
    L = LAYOUTS[layout]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rb._mats.clear()
    floor = textured("floor", "laminate_floor_02", scale=1.6, rough_mul=0.9, value=1.6, tint="#dcc8a6", tint_mix=0.5)     # pale wood, as in the real room
    rb.build_shell({"white": s["wall"], "yellow": s["accent"]}, floor, frame_override="#f2f0ea")
    rb.setup_world(1.0)

    wood = textured("wood", s["wood"], scale=0.9, value=s["wood_value"], rough_mul=0.9)
    white = paint("lacquer", "#f3f1ec", 0.35)
    metal = paint("metal", s["metal"], 0.35, metal=1.0)
    books = [paint("book%d" % i, c, 0.7) for i, c in enumerate(["#e9e2d0", "#3b3835", "#a9856a", "#7f8f86", "#c9b79a", "#5b6b73", "#d7cdbd"])]
    covers = [paint("lp%d" % i, c, 0.6) for i, c in enumerate(["#e9e2d0", "#22201f", "#b5533c", "#3f5f5a", "#d9a066", "#f4f1ea", "#5b6b73"])]

    # kept pieces
    place(kallax(white, fabric("drona", s.get("kallax_box", s["box"]), mix=0.85), books, wood), 413.5, 224, 90)
    place(sofa(fabric("sofa", "#2f3d2b", "rough_linen", 0.92), s["cushions"]), *L["sofa"])
    place(bed(fabric("bedframe", "#3a3836", mix=0.92), fabric("sheet", "#f5f3ef", mix=0.85), fabric("duvet", s["duvet"], mix=0.85),
              fabric("bedpillow", s["pillow"], "wool_boucle", 0.8), fabric("throw", s["throw"], "poly_wool_herringbone", 0.75, 0.25)), 562, 241, 0)
    place(desk(), *L["desk"])
    place(office_chair(), *L["chair"])
    if L["malm"]:
        place(malm(white), *L["malm"])

    # media furniture on the left wall.
    # "board": a low unit with TV, turntable and a few records.
    # "wall": two 2x2 cube towers (8 cubes) for LPs and CDs, hi-fi on top, TV board between.
    # With tv_on_malm the existing dresser is that TV board.
    body = white if style == "nordic" else wood
    mx, my = L["media_at"]
    if L["tv_on_malm"]:
        e = hifi_wall(body, fabric("hifibox", s["box"], mix=0.85), covers, books, wood, malm(white), 1.60, 0.78)
        e.rotation_euler = (0, 0, math.pi / 2)
        e.location = W(mx, my)
    elif media == "wall":
        board = lowboard(body, wood, metal if style != "nordic" else wood, w=1.40, h=0.45, doors=3, slatted=(style == "retro"))
        e = hifi_wall(body, fabric("hifibox", s["box"], mix=0.85), covers, books, wood, board)
        e.rotation_euler = (0, 0, math.pi / 2)
        e.location = W(mx, my)
    else:
        place(lowboard(body, wood, metal if style != "nordic" else wood, slatted=(style == "retro")), 23, 258, -90)
        place(tv(), 20, 268, -90, z=50)
        place(turntable(), 24, 182, -90, z=50)
        place(records(covers), 24, 340, 0, z=50)
        place(speaker(), 22, 138, -90)
        place(speaker(), 22, 380, -90)

    # new: closed wardrobe instead of the clothes rail
    wx, wy, wrot, ww, wdoors = L["wardrobe"]
    slide = L.get("sliding", False)                 # PAX / HASVIK: 66 cm deep, 236.4 cm high
    place(wardrobe(paint("wardrobe", s["wardrobe"], 0.4), metal, w=ww, doors=wdoors, sliding=slide, **(dict(d=0.66, h=2.364) if slide else {})), wx, wy, wrot)

    # lounge
    rug_asset, rug_col, rug_mix = s["rug"]
    e = empty("rug")
    lbox("rug", (0, 0, 0.007), (2.40, 1.70, 0.014), textured("rug", rug_asset, scale=0.6, tint=rug_col, tint_mix=rug_mix, rough_mul=1.3, bump=1.5), e, 0.005)
    place(e, *L["rug"])
    if s["table"] == "round":
        place(round_table(wood, metal), L["table"][0], L["table"][1])
    else:
        rb.model(s["table"], *L["table"])
    # the wing chair stays
    place(wing_chair(textured("wingchair", "poly_wool_herringbone", scale=0.22, tint="#d8ccb4", tint_mix=0.35, rough_mul=1.3, bump=1.8, value=1.15), paint("chairleg", "#3a2a1f", 0.5)), *L["wing"])
    # music corner by the left window: stand, stool, and floor kept free around them
    place(music_stand(), 66, 420, -30)
    place(stool(), 98, 470, 60)
    floor_lamp(34, 490, s["lamp_shade"], metal)
    rb.model("potted_plant_01", L["plant1"][0], L["plant1"][1], 40)
    rb.model("potted_plant_02", L["plant2"][0], L["plant2"][1], 120, scale=0.85)

    # on the dresser (only where it stands free as a sideboard)
    if L["malm_decor"]:
        table_lamp(262, 494, 78, s["lamp_shade"], paint("lampbase", "#e8e1d4", 0.4) if style != "retro" else metal)
        rb.model("ceramic_vase_01", 376, 494, 0, z=78, scale=0.8)
        rb.model("potted_plant_04", 350, 500, 0, z=78)
        e = empty("bookstack")
        for k, (w, d) in enumerate([(0.26, 0.20), (0.24, 0.18), (0.21, 0.16)]):
            lbox("b", (0, 0, 0.015 + k * 0.03), (w, d, 0.028), books[(k * 2 + 1) % len(books)], e, 0.003, rot=(0, 0, 0.1 * k))
        place(e, 316, 496, 10, z=78)
    elif L["malm"]:
        table_lamp(L["malm"][0], L["malm"][1] - 45, 78, s["lamp_shade"], paint("lampbase", "#e8e1d4", 0.4) if style != "retro" else metal)
        rb.model("ceramic_vase_01", L["malm"][0], L["malm"][1] + 40, 0, z=78, scale=0.8)
    long_wall, notch_wall = Frame("E", "F"), Frame("C", "D")
    art(long_wall, 661 - L["art_x"][0], 170, 50, 70, wood, s["art"], 1)
    art(long_wall, 661 - L["art_x"][1], 170, 50, 70, wood, s["art"][::-1], 2)

    # bed nook
    place(side_table(wood, metal, 0.19, 0.48), 453, 158)
    table_lamp(453, 158, 49, s["lamp_shade"], metal, 0.85)
    art(notch_wall, 562 - 394 - 32, 172, 50, 70, wood, s["art"], 3)
    art(notch_wall, 562 - 394 + 32, 172, 50, 70, wood, s["art"][1:] + s["art"][:1], 4)

    rb.model("desk_lamp_arm_01", L["desk_lamp"][0], L["desk_lamp"][1], L["desk_lamp"][2], z=75)
    if layout == "d":       # drying frame under the ceiling, over clear floor in front of the TV wall
        place(drying_rack(textured("rackwood", "white_oak_veneer", scale=0.9), paint("rackrope", "#f1efe9", 0.8), metal), *RACK, z=CEIL)
    curtains(rb.sheer("curtain", s["curtain"], 0.42), metal if style != "nordic" else white)
    pendant(s["pendant"], s["lamp_shade"], metal)


if __name__ == "__main__":
    args = rb.argv()
    style, view, out = args[0], args[1], args[2]
    samples = int(args[3]) if len(args) > 3 else 64
    width = int(args[4]) if len(args) > 4 else 960
    layout = args[6] if len(args) > 6 else "c"
    build(style, args[5] if len(args) > 5 else "board", layout)
    (cx, cy, cz), (tx, ty, tz), lens = VIEWS_FOR.get(layout, {}).get(view, VIEWS[view])
    rb.camera(cx, cy, cz, tx, ty, tz, lens)
    rb.render(out, (width, width * 9 // 16), samples)
