#!/usr/bin/env python3
"""Generate floorplan.svg from the room measurements (all values in cm).

Corners, clockwise from the top-left:  A --- B
                                        |     C --- D
                                        F --------- E
"""
import math

# ---- measurements ---------------------------------------------------------
LEFT = 518.0            # A-F, confirmed
DOOR_LEFT = 55.0        # corner A to outer edge of door frame
DOOR_FRAME = 110.0      # door incl. frame
DOOR_RIGHT = 229.0      # outer edge of door frame to corner B
DOOR_OPENING = 90.0     # assumed centred in the frame
TOP = DOOR_LEFT + DOOR_FRAME + DOOR_RIGHT   # A-B = 394
NOTCH_DEPTH = 129.0     # B-C, confirmed
NOTCH_WIDTH = 267.0     # C-D
RIGHT = 400.0           # D-E, +/- 3
BOTTOM = 661.0          # F-E
C_TO_BOTTOM = 385.0     # from C straight to the long wall, freehand
CEILING = 279.0
LAMP = (197, 259)                   # ceiling light point: estimated from photos, centre of the main part
WIN1_LEFT, WIN1_W = 16.0, 122.5     # from corner F
WIN2_RIGHT, WIN2_W = 117.0, 130.0   # from corner E
WIN_GAP = 279.5                     # measured between the two long-wall windows (drawn ~4 cm shorter)
WIN3_TOP, WIN3_W = 59.5, 129.5      # right wall, from corner D

# ---- geometry -------------------------------------------------------------
A, B, C, F = (0.0, 0.0), (TOP, 0.0), (TOP, NOTCH_DEPTH), (0.0, LEFT)


def sub(p, q): return (p[0] - q[0], p[1] - q[1])
def add(p, q): return (p[0] + q[0], p[1] + q[1])
def mul(p, k): return (p[0] * k, p[1] * k)
def dist(p, q): return math.hypot(*sub(p, q))
def unit(p, q): return mul(sub(q, p), 1 / dist(p, q))
def along(p, q, d): return add(p, mul(unit(p, q), d))
def outward(p, q):
    """Outward normal of wall p->q for a clockwise outline (y points down)."""
    u = unit(p, q)
    return (u[1], -u[0])


# Drawn like a conventional floor plan: every corner square. The real room is
# slightly off (right wall measures ~400, long wall is ~385 from C), which is noted
# on the drawing but not drawn.
tilt = 0.0
D, E = (BOTTOM, NOTCH_DEPTH), (BOTTOM, LEFT)

corners = [A, B, C, D, E, F]
area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(corners, corners[1:] + corners[:1]))) / 2

# ---- drawing --------------------------------------------------------------
INK, GREY, DOOR, WIN, DIAG = "#1f2933", "#7b8794", "#b3541e", "#0f766e", "#2b6cb0"
YELLOW, FIX = "#e5a700", "#6b46c1"
out = []


def f(v): return f"{v:.1f}"
def xy(p): return f"{f(p[0])},{f(p[1])}"


def dim(p, q, off, label, color=INK, dashed=False, size=14, weight=600, italic=False):
    """Dimension line parallel to p-q, shifted `off` along the outward normal."""
    n = outward(p, q)
    p2, q2 = add(p, mul(n, off)), add(q, mul(n, off))
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    out.append(f'<line x1="{f(p2[0])}" y1="{f(p2[1])}" x2="{f(q2[0])}" y2="{f(q2[1])}" stroke="{color}" '
               f'stroke-width="1.2"{dash} marker-start="url(#tick)" marker-end="url(#tick)"/>')
    mid = add(mul(add(p, q), 0.5), mul(n, off + math.copysign(10, off)))
    ang = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
    while ang >= 90: ang -= 180
    while ang < -90: ang += 180
    style = ' font-style="italic"' if italic else ""
    out.append(f'<text transform="translate({xy(mid).replace(",", " ")}) rotate({f(ang)})" font-size="{size}" '
               f'font-weight="{weight}"{style} fill="{color}" text-anchor="middle" dominant-baseline="central">{label}</text>')


def opening(p, q, color, wall_gap="#ffffff"):
    """Break the wall between p and q and mark the jambs."""
    n = outward(p, q)
    out.append(f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{wall_gap}" stroke-width="8"/>')
    for e in (p, q):
        j1, j2 = add(e, mul(n, 5)), add(e, mul(n, -5))
        out.append(f'<line x1="{f(j1[0])}" y1="{f(j1[1])}" x2="{f(j2[0])}" y2="{f(j2[1])}" stroke="{INK}" stroke-width="3"/>')


def swing(hinge, free, wall_p, wall_q, color, width):
    """Leaf drawn fully open into the room, plus its swing arc."""
    r = dist(hinge, free)
    tip = add(hinge, mul(outward(wall_p, wall_q), -r))
    v1, v2 = sub(free, hinge), sub(tip, hinge)
    sweep = 1 if v1[0] * v2[1] - v1[1] * v2[0] > 0 else 0
    out.append(f'<path d="M{xy(free)}A{f(r)} {f(r)} 0 0 {sweep} {xy(tip)}" fill="none" stroke="{color}" '
               f'stroke-width="1.2" stroke-dasharray="5 4"/>')
    out.append(f'<line x1="{f(hinge[0])}" y1="{f(hinge[1])}" x2="{f(tip[0])}" y2="{f(tip[1])}" stroke="{color}" stroke-width="{width}"/>')


def label(p, text, color, size=12, anchor="middle", extra=""):
    out.append(f'<text x="{f(p[0])}" y="{f(p[1])}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{extra}>{text}</text>')


def num(v): return f"{v:g}"


pts = " ".join(xy(p) for p in corners)
out.append(f'<polygon points="{pts}" fill="#f7f4ee"/>')
out.append(f'<polygon points="{pts}" fill="url(#grid)"/>')
out.append(f'<polygon points="{pts}" fill="none" stroke="{INK}" stroke-width="7" stroke-linejoin="miter"/>')

# walls currently painted yellow: long wall and notch wall
for p_, q_ in ((E, F), (C, D)):
    n_ = outward(p_, q_)
    a_, b_ = add(along(p_, q_, 6), mul(n_, -6.5)), add(along(q_, p_, 6), mul(n_, -6.5))
    out.append(f'<line x1="{f(a_[0])}" y1="{f(a_[1])}" x2="{f(b_[0])}" y2="{f(b_[1])}" stroke="{YELLOW}" stroke-width="5"/>')


def furn(x, y, w, h, text, rot=0):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="#ffffff" fill-opacity="0.7" stroke="{GREY}" stroke-width="1" stroke-dasharray="4 3"/>')
    tr = f' transform="rotate({rot} {x + w / 2} {y + h / 2})"' if rot else ""
    out.append(f'<text x="{x + w / 2}" y="{y + h / 2}" font-size="11" fill="#52606d" text-anchor="middle" dominant-baseline="central"{tr}>{text}</text>')


def wall_y(x): return F[1] + (E[1] - F[1]) * x / BOTTOM


# current furniture, sizes and positions estimated from photos
furn(190, 5, 200, 80, "desk 200×80")
furn(398, 133, 39, 182, "KALLAX 5×5 · 182×39", -90)
furn(487, 133, 170, 216, "bed 170×216")
furn(200, wall_y(290) - 96, 185, 90, "sofa")
furn(5, 200, 36, 100, "VITTSJÖ 100×36", -90)
furn(445, 432, 160, 48, "MALM 160×48 + TV")
furn(612, 353, 45, 110, "clothes rail", -90)

# fixtures, positions estimated from photos
def fixture(x, y, w, h, text, tx, ty, anchor="start"):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{FIX}"/>')
    out.append(f'<text x="{tx}" y="{ty}" font-size="10" fill="{FIX}" text-anchor="{anchor}">{text}</text>')


out.append(f'<circle cx="{LAMP[0]}" cy="{LAMP[1]}" r="9" fill="none" stroke="{FIX}" stroke-width="1.5"/><path d="M{LAMP[0]-13} {LAMP[1]}h26M{LAMP[0]} {LAMP[1]-13}v26" stroke="{FIX}" stroke-width="1"/>')
out.append(f'<text x="{LAMP[0]}" y="{LAMP[1]+26}" font-size="10" fill="{FIX}" text-anchor="middle">ceiling light (approx.)</text>')
fixture(22, 4, 30, 12, "radiator", 8, 28)
fixture(170, 4, 7, 7, "switch + outlet", 170, 22)
fixture(4, 84, 7, 14, "outlet", 15, 95)
fixture(157, wall_y(160) - 11, 14, 7, "outlet", 164, wall_y(160) - 16, "middle")
fixture(388, wall_y(395) - 11, 14, 7, "outlet", 395, wall_y(395) - 16, "middle")
fixture(432, wall_y(475) - 17, 92, 12, "radiator", 478, wall_y(475) - 22, "middle")

# door (top wall): frame, 90 cm opening, hinged left, opens inward
d0, d1 = along(A, B, DOOR_LEFT), along(A, B, DOOR_LEFT + DOOR_FRAME)
trim = (DOOR_FRAME - DOOR_OPENING) / 2
o0, o1 = along(A, B, DOOR_LEFT + trim), along(A, B, DOOR_LEFT + trim + DOOR_OPENING)
opening(o0, o1, DOOR, "#f7f4ee")
for p, q in ((d0, o0), (o1, d1)):
    out.append(f'<rect x="{f(p[0])}" y="-5.5" width="{f(q[0] - p[0])}" height="11" fill="#f7f4ee" stroke="{DOOR}" stroke-width="1.5"/>')
swing(o0, o1, A, B, DOOR, 3.5)
label(add(o0, (28, 56)), "Door", DOOR)
label(add(o0, (28, 68)), f"{num(DOOR_OPENING)} opening", DOOR, 10)

# windows (long wall)
w1a, w1b = along(F, E, WIN1_LEFT), along(F, E, WIN1_LEFT + WIN1_W)
w2b, w2a = along(E, F, WIN2_RIGHT), along(E, F, WIN2_RIGHT + WIN2_W)
w3a, w3b = along(D, E, WIN3_TOP), along(D, E, WIN3_TOP + WIN3_W)
for p, q in ((w1a, w1b), (w2a, w2b), (w3a, w3b)):
    opening(p, q, WIN)
    out.append(f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{WIN}" stroke-width="2.5"/>')

# C straight down to the long wall
foot = along(F, E, (C[0] - F[0]) * math.cos(tilt) + (C[1] - F[1]) * math.sin(tilt))

# dimensions
dim(A, d0, 32, f"{num(DOOR_LEFT)} cm", size=13)
dim(d0, d1, 32, f"{num(DOOR_FRAME)} cm door", DOOR, size=13)
dim(d1, B, 32, f"≈ {num(DOOR_RIGHT)} cm", size=13)
dim(A, B, 72, f"{num(TOP)} cm")
dim(F, A, 40, f"{num(LEFT)} cm")
dim(B, C, 27, f"{num(NOTCH_DEPTH)} cm")
dim(C, D, 20, f"{num(NOTCH_WIDTH)} cm")
dim(D, w3a, 27, f"{num(WIN3_TOP)} cm", size=13)
dim(w3a, w3b, 27, f"{num(WIN3_W)} cm window", WIN, size=13)
dim(w3b, E, 27, f"≈ {round(dist(w3b, E))}–{round(RIGHT - WIN3_TOP - WIN3_W)} cm (calculated)", GREY, dashed=True, size=13, weight=400, italic=True)
dim(D, E, 67, f"≈ {num(RIGHT)} cm")
dim(w1a, F, 27, num(WIN1_LEFT), size=12)
dim(w1b, w1a, 27, f"{num(WIN1_W)} cm window", WIN, size=13)
dim(w2a, w1b, 27, f"{num(WIN_GAP)} cm", size=13)
dim(w2b, w2a, 27, f"{num(WIN2_W)} cm window", WIN, size=13)
dim(E, w2b, 27, f"{num(WIN2_RIGHT)} cm", size=13)
dim(E, F, 67, f"{num(BOTTOM)} cm")

label((120, 395), f"≈ {area / 1e4:.0f} m²", "#52606d", 20)
label((120, 415), f"ceiling {num(CEILING)} cm", "#52606d", 12)

X0, Y0, W, H = -120, -125, 890, 810
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{X0} {Y0} {W} {H}" width="{W * 2}" height="{H * 2}" font-family="Helvetica, Arial, sans-serif">
  <defs>
    <pattern id="grid" width="50" height="50" patternUnits="userSpaceOnUse">
      <path d="M50 0H0V50" fill="none" stroke="#e3e8ee" stroke-width="0.6"/>
    </pattern>
    <marker id="tick" viewBox="-5 -5 10 10" markerWidth="10" markerHeight="10" orient="auto" markerUnits="userSpaceOnUse">
      <path d="M0 -5V5" stroke="context-stroke" stroke-width="1.2"/>
    </marker>
  </defs>
  <rect x="{X0}" y="{Y0}" width="{W}" height="{H}" fill="#ffffff"/>
  {chr(10).join("  " + line for line in out).strip()}
  <g font-size="12" fill="#52606d">
    <line x1="-100" y1="642" x2="-60" y2="642" stroke="{INK}" stroke-width="1.2"/>
    <text x="-52" y="646">measured</text>
    <line x1="30" y1="642" x2="70" y2="642" stroke="{YELLOW}" stroke-width="5"/>
    <text x="78" y="646">wall painted yellow today</text>
    <rect x="240" y="636" width="14" height="12" fill="{FIX}"/>
    <text x="262" y="646">radiator / outlet / switch</text>
    <rect x="420" y="634" width="40" height="16" rx="2" fill="none" stroke="{GREY}" stroke-dasharray="4 3"/>
    <text x="468" y="646">current furniture</text>
    <text x="-100" y="668" font-style="italic">Drawn with square corners; the right wall measures about 400 cm in reality. Fixtures and furniture are placed by eye from photos.</text>
    <path d="M643 638V646M643 642H743M743 638V646" stroke="{INK}" stroke-width="1.5" fill="none"/>
    <text x="693" y="633" text-anchor="middle">1 m</text>
    <text x="693" y="660" text-anchor="middle">grid: 50 cm</text>
  </g>
</svg>
'''
open(__file__.rsplit("/", 1)[0] + "/floorplan.svg", "w").write(svg)

# ---- 3D room data (shared by the web walkthrough and the Blender renders) ----
import json

SILL, HEAD = 90.0, 225.0      # window sill / head height: estimated from photos
DOOR_HEAD = 210.0             # door opening height: estimated from photos
room = {
    "units": "cm",
    "ceiling": CEILING,
    "corners": dict(zip("ABCDEF", [[round(v, 1) for v in p] for p in corners])),
    # openings are measured along the wall from its "from" corner
    "walls": [
        {"from": "A", "to": "B", "exterior": False, "color": "white", "openings": [
            {"type": "door", "start": DOOR_LEFT + trim, "end": DOOR_LEFT + trim + DOOR_OPENING, "sill": 0, "head": DOOR_HEAD,
             "frameStart": DOOR_LEFT, "frameEnd": DOOR_LEFT + DOOR_FRAME}]},
        {"from": "B", "to": "C", "exterior": False, "color": "white", "openings": []},
        {"from": "C", "to": "D", "exterior": False, "color": "yellow", "openings": []},
        {"from": "D", "to": "E", "exterior": True, "color": "white", "openings": [
            {"type": "window", "start": WIN3_TOP, "end": WIN3_TOP + WIN3_W, "sill": SILL, "head": HEAD, "frame": "white"}]},
        {"from": "E", "to": "F", "exterior": True, "color": "yellow", "openings": [
            {"type": "window", "start": WIN2_RIGHT, "end": WIN2_RIGHT + WIN2_W, "sill": SILL, "head": HEAD, "frame": "white"},
            {"type": "window", "start": BOTTOM - WIN1_LEFT - WIN1_W, "end": BOTTOM - WIN1_LEFT, "sill": SILL, "head": HEAD, "frame": "brown"}]},
        {"from": "F", "to": "A", "exterior": False, "color": "white", "openings": []},
    ],
    # fixed things that cannot move; positions estimated from photos. x/y = plan position of the
    # centre on the wall face, "wall" = which wall it sits on, w = width along the wall.
    "ceilingLight": list(LAMP),
    "fixtures": [
        {"type": "radiator", "wall": "AB", "along": 37, "w": 32, "h": 100, "d": 16, "z": 12},
        {"type": "radiator", "wall": "EF", "along": 183, "w": 92, "h": 58, "d": 14, "z": 12},
        {"type": "switch", "wall": "AB", "along": 174, "w": 8, "h": 16, "d": 1.5, "z": 100},
        {"type": "outlet", "wall": "FA", "along": 427, "w": 15, "h": 8, "d": 1.5, "z": 22},
        {"type": "outlet", "wall": "EF", "along": 497, "w": 8, "h": 8, "d": 1.5, "z": 22},
        {"type": "outlet", "wall": "EF", "along": 266, "w": 8, "h": 8, "d": 1.5, "z": 22},
    ],
}
json.dump(room, open(__file__.rsplit("/", 1)[0] + "/docs/room.json", "w"), indent=1)

# ---- report ---------------------------------------------------------------
if __name__ == "__main__":
    for name, p in zip("ABCDEF", corners):
        print(f"{name}  x={p[0]:7.1f}  y={p[1]:7.1f}")
    names = "ABCDEF"
    for i in range(6):
        p, q, r = corners[i - 1], corners[i], corners[(i + 1) % 6]
        v1, v2 = sub(p, q), sub(r, q)
        ang = math.degrees(math.atan2(v1[0] * v2[1] - v1[1] * v2[0], v1[0] * v2[0] + v1[1] * v2[1])) % 360
        print(f"angle at {names[i]}: {360 - ang if names[i] != 'C' else 360 - ang:6.1f}  wall {names[i]}{names[(i + 1) % 6]}: {dist(q, r):6.1f}")
    print(f"C to long wall: {dist(C, foot):.1f}   area: {area / 1e4:.2f} m2")
    print(f"diagonals AC {dist(A, C):.0f}  FC {dist(F, C):.0f}  CE {dist(C, E):.0f}  between windows {dist(w1b, w2a):.1f}")
