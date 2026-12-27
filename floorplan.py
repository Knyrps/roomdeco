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
WIN1_LEFT, WIN1_W = 16.0, 122.5     # from corner F
WIN2_RIGHT, WIN2_W = 117.0, 130.0   # from corner E
WIN_GAP = 279.5                     # measured between the two long-wall windows (drawn ~4 cm shorter)
WIN3_TOP, WIN3_W = 59.5, 129.5      # right wall, from corner D

# ---- geometry -------------------------------------------------------------
# Assumed square: corner A and corner B. Everything else follows from lengths.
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


# Long wall leaves F at the angle that puts it C_TO_BOTTOM away from C.
tilt = 0.0
for _ in range(50):
    u = (math.cos(tilt), math.sin(tilt))
    gap = (C[0] - F[0]) * -u[1] + (C[1] - F[1]) * u[0]      # distance C to line, negative = above
    tilt += (abs(gap) - C_TO_BOTTOM) / dist(F, C) * -1
E = add(F, mul((math.cos(tilt), math.sin(tilt)), BOTTOM))

# D is NOTCH_WIDTH from C and RIGHT from E (the solution above the C-E line).
ce = dist(C, E)
a = (NOTCH_WIDTH**2 - RIGHT**2 + ce**2) / (2 * ce)
h = math.sqrt(NOTCH_WIDTH**2 - a**2)
u = unit(C, E)
D = add(add(C, mul(u, a)), mul((u[1], -u[0]), h))

corners = [A, B, C, D, E, F]
area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(corners, corners[1:] + corners[:1]))) / 2

# ---- drawing --------------------------------------------------------------
INK, GREY, DOOR, WIN, DIAG = "#1f2933", "#7b8794", "#b3541e", "#0f766e", "#2b6cb0"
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

# diagonals worth checking, with the length this drawing predicts
for i, (p, q) in enumerate([(A, C), (F, C), (C, E)]):
    out.append(f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{DIAG}" stroke-width="1" stroke-dasharray="2 5"/>')
    ang = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
    while ang >= 90: ang -= 180
    while ang < -90: ang += 180
    r = math.radians(ang)
    mid = add(along(p, q, dist(p, q) * (0.62 if i == 0 else 0.5)), (11 * math.sin(r), -11 * math.cos(r)))
    out.append(f'<text transform="translate({xy(mid).replace(",", " ")}) rotate({f(ang)})" font-size="12" fill="{DIAG}" '
               f'text-anchor="middle">{"①②③"[i]} ≈ {round(dist(p, q))} ?</text>')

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
label(add(mul(add(w1a, w1b), 0.5), (0, -14)), "Window", WIN)
label(add(mul(add(w3a, w3b), 0.5), (-14, 4)), "Window", WIN, anchor="end")
label(add(mul(add(w2a, w2b), 0.5), (0, -14)), "Window", WIN)

# C straight down to the long wall
foot = along(F, E, (C[0] - F[0]) * math.cos(tilt) + (C[1] - F[1]) * math.sin(tilt))
out.append(f'<line x1="{f(C[0])}" y1="{f(C[1] + 4)}" x2="{f(foot[0])}" y2="{f(foot[1])}" stroke="{GREY}" stroke-width="0.9"/>')
out.append(f'<text transform="translate({f(C[0] + 13)} {f((C[1] + foot[1]) / 2 + 70)}) rotate(-90)" font-size="12" fill="#52606d" '
           f'text-anchor="middle">≈ {num(C_TO_BOTTOM)} cm</text>')

# dimensions
dim(A, d0, 32, f"{num(DOOR_LEFT)} cm", size=13)
dim(d0, d1, 32, f"{num(DOOR_FRAME)} cm door", DOOR, size=13)
dim(d1, B, 32, f"≈ {num(DOOR_RIGHT)} cm", size=13)
dim(A, B, 72, f"{num(TOP)} cm")
dim(F, A, 40, f"{num(LEFT)} cm")
dim(B, C, 27, f"{num(NOTCH_DEPTH)} cm")
dim(C, D, -30, f"{num(NOTCH_WIDTH)} cm")
dim(D, w3a, 27, f"{num(WIN3_TOP)} cm", size=13)
dim(w3a, w3b, 27, f"{num(WIN3_W)} cm window", WIN, size=13)
dim(w3b, E, 27, f"≈ {round(dist(w3b, E))} cm (calculated)", GREY, dashed=True, size=13, weight=400, italic=True)
dim(D, E, 67, f"≈ {num(RIGHT)} cm")
dim(w1a, F, 27, num(WIN1_LEFT), size=12)
dim(w1b, w1a, 27, f"{num(WIN1_W)} cm window", WIN, size=13)
dim(w2a, w1b, 27, f"{num(WIN_GAP)} cm", size=13)
dim(w2b, w2a, 27, f"{num(WIN2_W)} cm window", WIN, size=13)
dim(E, w2b, 27, f"{num(WIN2_RIGHT)} cm", size=13)
dim(E, F, 67, f"{num(BOTTOM)} cm")

label((265, 430), f"≈ {area / 1e4:.0f} m²", "#52606d", 20)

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
    <line x1="30" y1="642" x2="70" y2="642" stroke="{DIAG}" stroke-width="1" stroke-dasharray="2 5"/>
    <text x="78" y="646" fill="{DIAG}">diagonal to check, with predicted length</text>
    <text x="-100" y="668" font-style="italic">Wall lengths are measured. The slight slant of the notch wall and long wall is a best guess.</text>
    <path d="M543 638V646M543 642H643M643 638V646" stroke="{INK}" stroke-width="1.5" fill="none"/>
    <text x="593" y="633" text-anchor="middle">1 m</text>
    <text x="593" y="660" text-anchor="middle">grid: 50 cm</text>
  </g>
</svg>
'''
open(__file__.rsplit("/", 1)[0] + "/floorplan.svg", "w").write(svg)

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
