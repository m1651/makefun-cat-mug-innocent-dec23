#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Original procedural artwork, drawn from scratch with a tiny scanline
rasterizer (stdlib only) at 2x supersampling, then box-downsampled to
exactly 1024x1024 and written as a PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W = H = 1024
CW, CH = W * SS, H * SS
rows = [bytearray(CW * 3) for _ in range(CH)]


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def fill_span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0); x1 = min(CW, x1)
    if x1 <= x0:
        return
    row = rows[y]
    if alpha >= 255:
        row[x0 * 3:x1 * 3] = bytes(col) * (x1 - x0)
    else:
        ia = 255 - alpha
        r, g, b = col
        for x in range(x0, x1):
            i = x * 3
            row[i] = (r * alpha + row[i] * ia) // 255
            row[i + 1] = (g * alpha + row[i + 1] * ia) // 255
            row[i + 2] = (b * alpha + row[i + 2] * ia) // 255


def poly(points, col, alpha=255):
    """Scanline polygon fill. Points in 1024-space."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(CH - 1, int(math.ceil(max(ys))))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            fill_span(y, int(round(xs[i])), int(round(xs[i + 1])), col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255, rot=0.0, seg=72):
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(seg):
        t = 2 * math.pi * i / seg
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    poly(pts, col, alpha)


def rect(x0, y0, x1, y1, col, alpha=255):
    poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col, alpha)


def rrect(x0, y0, x1, y1, r, col, alpha=255):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(9):
            a = math.radians(a0 + i * 11.25)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, col, alpha)


def stamp(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha, seg=28)


def stroke(points, width, col, alpha=255):
    """Thick polyline via stamped circles."""
    r = width / 2.0
    for i in range(len(points) - 1):
        x1, y1 = points[i]; x2, y2 = points[i + 1]
        d = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(d / max(1.5, r * 0.55)))
        for s in range(steps + 1):
            t = s / steps
            stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, alpha)


def bez(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def curve(p0, p1, p2, p3, width, col, alpha=255):
    stroke(bez(p0, p1, p2, p3), width, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=255, rot=0.0):
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    steps = max(8, int(abs(a1 - a0) * 40))
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    stroke(pts, width, col, alpha)


def blob(cx, cy, rx, ry, wobbles, col, alpha=255):
    pts = []
    for i in range(90):
        t = 2 * math.pi * i / 90
        f = 1.0
        for k, amp, ph in wobbles:
            f += amp * math.sin(k * t + ph)
        pts.append((cx + rx * f * math.cos(t), cy + ry * f * math.sin(t)))
    poly(pts, col, alpha)


# ---------------------------------------------------------------- palette
WALL_TOP, WALL_BOT = C('#f8e7c8'), C('#eecfa5')
TILE = C('#e3c491')
WOOD, WOOD_D, WOOD_L = C('#b07a45'), C('#8a5a30'), C('#c98f57')
FUR, FUR_D, FUR_DD = C('#e8973f'), C('#c96f22'), C('#a85418')
CREAM = C('#fff3df')
PINK = C('#e88a8a')
INK = C('#3a2413')
TEAL, TEAL_D, TEAL_L = C('#1f8a8c'), C('#14676b'), C('#3fb3b0')
COFFEE, COFFEE_L = C('#4a2a14'), C('#7a4a22')
SHADOW = C('#7a4a26')

# ---------------------------------------------------------------- background
for y in range(CH):
    t = y / CH
    col = mix(WALL_TOP, WALL_BOT, min(1.0, t * 1.35))
    rows[y][:] = bytes(col) * CW

# subtle kitchen tiles on the wall
for gy in range(70, 640, 92):
    stroke([(0, gy), (1024, gy)], 3, TILE, 120)
for gx in range(46, 1024, 92):
    off = 46 if (gx // 92) % 2 else 0
    for gy in range(70 + off, 640, 184):
        stroke([(gx, gy), (gx, gy + 92)], 3, TILE, 120)

# window, upper left, with warm daylight
rrect(58, 52, 330, 372, 18, C('#a9743f'))
rrect(74, 68, 314, 356, 12, C('#ffeec9'))
rrect(74, 68, 314, 240, 12, C('#fff7e0'))
rect(186, 68, 202, 356, C('#a9743f'))
rect(74, 204, 314, 220, C('#a9743f'))
ellipse(258, 128, 34, 34, C('#ffd66e'))            # sun
blob(128, 140, 52, 20, [(3, 0.18, 1.0)], C('#ffffff'), 200)
blob(140, 300, 60, 22, [(3, 0.15, 0.4)], C('#ffffff'), 170)
# curtain
poly([(58, 52), (128, 52), (112, 372), (58, 372)], C('#d96b5a'))
for i in range(4):
    curve((76 + i * 14, 60), (70 + i * 14, 180), (84 + i * 13, 280), (76 + i * 12, 366),
          5, C('#b94f3f'), 160)

# shelf with jars, upper right
rect(688, 238, 986, 258, C('#9c6836'))
rect(688, 258, 986, 266, C('#7d5227'))
for jx, jw, jh, jc in ((716, 62, 96, '#e8b04b'), (798, 54, 76, '#c95f43'),
                       (872, 66, 108, '#7fae6d')):
    rrect(jx, 238 - jh, jx + jw, 238, 10, C(jc))
    rrect(jx + 6, 238 - jh + 14, jx + 18, 230, 6, C('#ffffff'), 90)
    rect(jx - 3, 238 - jh - 14, jx + jw + 3, 238 - jh + 2, C('#6e4520'))
# hanging plant
stroke([(640, 0), (640, 92)], 4, C('#8a6a45'))
poly([(596, 92), (684, 92), (668, 152), (612, 152)], C('#c95f43'))
for a in (-0.9, -0.45, 0.0, 0.45, 0.9):
    ex = 640 + 66 * math.sin(a)
    curve((640, 96), (640 + 40 * math.sin(a), 60), (ex, 44), (ex + 12 * math.sin(a), 96 + 40 * abs(a)),
          7, C('#5d9c52'))
    ellipse(ex + 12 * math.sin(a), 100 + 40 * abs(a), 13, 8, C('#6fb45f'), rot=a)

# soft daylight wash from the window
poly([(330, 90), (1024, 300), (1024, 700), (330, 420)], C('#fff2cf'), 46)

# ---------------------------------------------------------------- table
poly([(0, 648), (1024, 648), (1024, 1024), (0, 1024)], WOOD)
for i, gy in enumerate(range(648, 1024, 76)):
    rect(0, gy, 1024, gy + 5, WOOD_D, 150)
    rect(0, gy + 5, 1024, gy + 34, WOOD_L, 60)
for gx in range(120, 1024, 260):                    # plank seams
    stroke([(gx, 648), (gx - 70, 1024)], 4, WOOD_D, 110)
for i in range(26):                                  # wood grain
    gy = 672 + i * 14 + (i * 37) % 9
    gx = (i * 173) % 820
    curve((gx, gy), (gx + 60, gy - 4), (gx + 130, gy + 4), (gx + 190, gy),
          3, WOOD_D, 70)
rect(0, 648, 1024, 660, C('#d9a566'))               # table back edge light
poly([(0, 648), (1024, 648), (1024, 700), (0, 700)], C('#000000'), 26)

# ---------------------------------------------------------------- shadows
ellipse(392, 872, 240, 48, SHADOW, 85)              # cat shadow
ellipse(392, 866, 195, 36, SHADOW, 70)
ellipse(822, 888, 140, 30, SHADOW, 80)              # mug shadow

# framed fish picture filling the right wall (the cat has taste)
rrect(752, 352, 958, 524, 10, C('#8a5a30'))
rrect(768, 368, 942, 508, 6, C('#fdf3da'))
ellipse(855, 438, 78, 40, C('#3fb3b0'))
poly([(912, 438), (940, 408), (940, 468)], C('#1f8a8c'))
ellipse(818, 428, 8, 8, C('#1d1208'))
arc(838, 438, 30, 34, math.radians(110), math.radians(250), 6, C('#14676b'))
for bx, by, br in ((786, 404, 7), (800, 388, 5), (776, 424, 5)):
    arc(bx, by, br, br, 0, math.radians(360), 3, C('#b9d9d4'))

# ---------------------------------------------------------------- coffee spill
# main puddle spreading from the mug mouth toward the viewer
blob(690, 930, 230, 60, [(3, 0.10, 0.7), (5, 0.07, 2.1), (2, 0.06, 4.0)], COFFEE)
blob(684, 922, 196, 46, [(3, 0.09, 1.9), (4, 0.06, 0.3)], COFFEE_L, 200)
blob(660, 914, 136, 30, [(3, 0.08, 3.4)], C('#96682f'), 170)
# stream from mug mouth into the puddle
poly([(706, 852), (736, 862), (700, 922), (652, 918)], COFFEE)
curve((714, 858), (700, 890), (684, 906), (668, 916), 9, COFFEE_L)
# glossy highlights + droplets
arc(660, 918, 130, 30, math.radians(195), math.radians(300), 9, C('#e8c9a0'), 170)
arc(740, 944, 95, 22, math.radians(20), math.radians(120), 7, C('#e8c9a0'), 130)
for dx, dy, dr in ((408, 952, 13), (462, 976, 9), (884, 962, 11), (934, 922, 8),
                   (372, 906, 8), (512, 856, 7), (946, 866, 6), (430, 880, 6)):
    ellipse(dx, dy, dr, dr * 0.55, COFFEE)
    ellipse(dx - dr * 0.3, dy - dr * 0.18, dr * 0.35, dr * 0.2, COFFEE_L)
# coffee paw-print trail: the evidence, leading straight to the cat
for px, py, ang in ((428, 962, -0.5), (368, 938, -0.4), (318, 962, -0.55)):
    ellipse(px, py, 13, 10, COFFEE, 210, rot=ang)
    for k in (-1, 0, 1):
        ellipse(px + 15 * math.cos(ang) - k * 11 * math.sin(ang) - 4,
                py + 15 * math.sin(ang) + k * 11 * math.cos(ang) - 8,
                5.5, 4.5, COFFEE, 210, rot=ang)

# ---------------------------------------------------------------- cat tail
# curled around the right side, tip flicking toward the mug
tail = bez((540, 800), (660, 840), (668, 918), (556, 926)) + \
       bez((556, 926), (486, 930), (452, 906), (470, 884))[1:]
stroke(tail, 56, FUR_DD)
stroke(tail, 46, FUR)
for t in (0.16, 0.34, 0.52, 0.70, 0.84):
    i = int(t * (len(tail) - 1))
    x, y = tail[i]
    x2, y2 = tail[min(i + 3, len(tail) - 1)]
    dx, dy = x2 - x, y2 - y
    d = math.hypot(dx, dy) or 1.0
    px, py = -dy / d, dx / d                        # across the tail
    stroke([(x - px * 21, y - py * 21), (x + px * 21, y + py * 21)], 13, FUR_D, 210)
stroke(tail[-9:], 38, CREAM)                        # pale tail tip

# ---------------------------------------------------------------- cat body
# sitting loaf: haunches, chest, front legs planted neatly together
body = (bez((392, 512), (268, 540), (206, 660), (214, 792)) +
        bez((214, 792), (218, 862), (300, 884), (392, 884))[1:] +
        bez((392, 884), (484, 884), (566, 862), (570, 792))[1:] +
        bez((570, 792), (578, 660), (516, 540), (392, 512))[1:])
poly(body, FUR_DD)
inner = [(392 + (x - 392) * 0.965, 700 + (y - 700) * 0.97) for x, y in body]
poly(inner, FUR)
# side shading + belly
ellipse(258, 720, 52, 150, FUR_D, 120, rot=0.18)
ellipse(530, 720, 48, 146, FUR_D, 140, rot=-0.18)
ellipse(392, 778, 102, 116, CREAM)
ellipse(392, 766, 82, 98, C('#fffaf0'))
# haunch stripes
for sx, sy, ex, ey in ((238, 640, 292, 668), (232, 706, 290, 728), (240, 772, 294, 786),
                       (548, 640, 496, 668), (554, 706, 498, 728), (546, 772, 494, 786)):
    curve((sx, sy), ((sx + ex) / 2, sy + 16), ((sx + ex) / 2, ey - 8), (ex, ey), 13, FUR_D, 190)
# front legs, side by side, very proper
for lx in (344, 440):
    leg = (bez((lx, 678), (lx - 38, 686), (lx - 42, 770), (lx - 34, 850)) +
           bez((lx - 34, 850), (lx - 30, 868), (lx + 30, 868), (lx + 34, 850))[1:] +
           bez((lx + 34, 850), (lx + 42, 770), (lx + 38, 686), (lx, 678))[1:])
    poly(leg, FUR_D, 160)
    leg2 = [(lx + (x - lx) * 0.9, 775 + (y - 775) * 0.96) for x, y in leg]
    poly(leg2, FUR)
    ellipse(lx, 858, 38, 20, CREAM)                 # paw
    for tx in (-14, 0, 14):                          # toe lines
        stroke([(lx + tx, 846), (lx + tx, 866)], 4, FUR_D, 200)
    curve((lx - 26, 742), (lx, 752), (lx, 752), (lx + 26, 742), 10, FUR_D, 170)
    curve((lx - 27, 786), (lx, 796), (lx, 796), (lx + 27, 786), 10, FUR_D, 170)
stroke([(392, 700), (392, 850)], 5, FUR_D, 130)     # leg divide
ellipse(452, 850, 10, 7, COFFEE, 220, rot=-0.4)     # coffee on the paw. evidence.
ellipse(436, 864, 6, 4, COFFEE, 200, rot=0.3)
# one hind paw peeking out at the side
ellipse(238, 862, 52, 24, FUR)
ellipse(228, 860, 40, 18, CREAM)
for tx in (-16, 0, 16):
    stroke([(228 + tx, 848), (228 + tx, 866)], 4, FUR_D, 200)

ellipse(392, 548, 128, 36, FUR_D, 110)              # neck shadow under chin

# ---------------------------------------------------------------- cat head
# ears first (behind head)
for sgn in (-1, 1):
    bx = 392 + sgn * 108
    ear = [(bx - sgn * 78, 330), (bx + sgn * 6, 168), (bx + sgn * 84, 306),
           (bx + sgn * 30, 356), (bx - sgn * 40, 358)]
    poly(ear, FUR_DD)
    ear2 = [(bx - sgn * 66, 322), (bx + sgn * 4, 186), (bx + sgn * 70, 302),
            (bx + sgn * 24, 342), (bx - sgn * 32, 344)]
    poly(ear2, FUR)
    inner_ear = [(bx - sgn * 34, 316), (bx + sgn * 2, 222), (bx + sgn * 38, 300),
                 (bx + sgn * 10, 330), (bx - sgn * 16, 330)]
    poly(inner_ear, PINK)
    curve((bx - sgn * 20, 318), (bx, 272), (bx + sgn * 8, 250), (bx + sgn * 18, 306),
          6, C('#ffffff'), 170)                      # ear fluff
ellipse(392, 392, 188, 164, FUR_DD)                 # head outline
ellipse(392, 390, 180, 157, FUR)
# cheek fluff tufts
for sgn in (-1, 1):
    for k in range(3):
        y = 452 + k * 34
        poly([(392 + sgn * 166, y - 16), (392 + sgn * 200, y + 6),
              (392 + sgn * 160, y + 24)], FUR)
# forehead + cheek stripes
for dx, ln in ((-72, 44), (-36, 56), (0, 62), (36, 56), (72, 44)):
    curve((392 + dx, 238), (392 + dx * 0.94, 268), (392 + dx * 0.9, 292),
          (392 + dx * 0.86, 238 + ln), 13, FUR_D, 210)
for sgn in (-1, 1):
    curve((392 + sgn * 168, 420), (392 + sgn * 132, 432), (392 + sgn * 116, 436),
          (392 + sgn * 96, 438), 11, FUR_D, 190)
    curve((392 + sgn * 160, 472), (392 + sgn * 128, 478), (392 + sgn * 112, 480),
          (392 + sgn * 96, 480), 11, FUR_D, 170)
# muzzle
ellipse(392, 478, 104, 66, CREAM)
ellipse(392, 466, 84, 52, C('#fffaf0'))
ellipse(392, 528, 52, 30, CREAM)                    # chin / chest ruff merge
# blush of innocence
ellipse(282, 462, 34, 18, PINK, 110)
ellipse(502, 462, 34, 18, PINK, 110)

# --- the face: huge wide eyes, raised brows, level stare at the viewer
for sgn in (-1, 1):
    ex = 392 + sgn * 78
    ellipse(ex, 392, 52, 60, C('#ffffff'))          # sclera
    ellipse(ex, 396, 42, 51, C('#7fae3f'))          # iris
    ellipse(ex, 398, 34, 43, C('#a8cc5a'))
    ellipse(ex, 400, 21, 30, C('#1d1208'))          # big round pupil
    ellipse(ex - 13, 372, 12, 12, C('#ffffff'))     # highlights
    ellipse(ex + 12, 418, 6, 6, C('#ffffff'), 220)
    arc(ex, 392, 54, 62, math.radians(180), math.radians(360), 7, INK)   # upper lid
    arc(ex, 392, 54, 62, math.radians(25), math.radians(155), 4, INK, 130)
    # raised, pleading eyebrow
    curve((ex - 44, 312), (ex - 16, 292), (ex + 20, 290), (ex + 46, 306), 9, FUR_DD)
# nose + tiny flat mouth (saying nothing, your honour)
poly([(372, 452), (412, 452), (392, 476)], C('#d96a6a'))
ellipse(392, 456, 15, 7, C('#eda0a0'))
stroke([(392, 476), (392, 490)], 5, INK)
curve((392, 490), (378, 500), (364, 500), (354, 492), 5, INK)
curve((392, 490), (406, 500), (420, 500), (430, 492), 5, INK)
# whiskers
for sgn in (-1, 1):
    for k, (dy, droop) in enumerate(((-16, -26), (2, -4), (20, 20))):
        curve((392 + sgn * 62, 472 + dy), (392 + sgn * 140, 466 + dy + droop // 2),
              (392 + sgn * 210, 462 + dy + droop), (392 + sgn * 262, 460 + dy + droop * 2),
              4, C('#ffffff'), 230)

# ---------------------------------------------------------------- the mug
# toppled on its side, mouth toward the cat, handle up
# handle behind body
arc(838, 742, 62, 58, math.radians(180), math.radians(392), 30, TEAL_D)
arc(838, 742, 62, 58, math.radians(190), math.radians(382), 17, TEAL)
# body: horizontal cylinder, opening at left, base at right
mug = (bez((716, 712), (800, 696), (872, 700), (906, 726)) +
       bez((906, 726), (932, 756), (932, 838), (904, 868))[1:] +
       bez((904, 868), (868, 892), (792, 894), (716, 880))[1:])
poly(mug, TEAL_D)
mug2 = [(812 + (x - 812) * 0.97, 796 + (y - 796) * 0.95) for x, y in mug]
poly(mug2, TEAL)
# sheen band + painted stripes and dots
curve((748, 726), (820, 712), (876, 718), (902, 742), 20, TEAL_L, 200)
curve((730, 856), (806, 874), (868, 870), (898, 846), 14, TEAL_D, 170)
for dx, dy in ((790, 772), (842, 762), (878, 792), (812, 820), (862, 832)):
    ellipse(dx, dy, 11, 11, C('#fff3df'), 235)
ellipse(826, 796, 17, 17, C('#f2b84b'))             # sunny spot motif
ellipse(826, 796, 8, 8, C('#e08a2e'))
# base rim at right
arc(902, 797, 26, 70, math.radians(-72), math.radians(72), 9, TEAL_D)
# opening: cream rim, dark coffee still inside
ellipse(716, 796, 50, 88, C('#fff3df'))
ellipse(716, 796, 50, 88, TEAL_D, 0)                # (keeps rim crisp order)
ellipse(712, 796, 40, 77, C('#e8dcc4'))
ellipse(710, 800, 34, 68, COFFEE)
ellipse(704, 786, 20, 44, COFFEE_L, 200)
arc(706, 800, 30, 60, math.radians(150), math.radians(235), 5, C('#c98f57'), 170)
# last drip escaping the mouth
curve((712, 862), (716, 884), (714, 900), (708, 916), 10, COFFEE)
ellipse(708, 922, 8, 11, COFFEE)
# tiny splash crown where the last drip lands
for sx, sy in ((688, 910), (708, 902), (728, 910)):
    ellipse(sx, sy, 5, 8, COFFEE_L)
arc(708, 924, 34, 10, math.radians(15), math.radians(165), 5, C('#e8c9a0'), 160)

# ---------------------------------------------------------------- finish
# box downsample 2x with a gentle vignette
out = bytearray(W * H * 3)
for y in range(H):
    r0, r1 = rows[2 * y], rows[2 * y + 1]
    dy = (y - 512) / 512.0
    base = y * W * 3
    for x in range(W):
        i = x * 6
        dx = (x - 512) / 512.0
        v = 1.0 - 0.13 * max(0.0, dx * dx + dy * dy - 0.55)
        o = base + x * 3
        out[o] = int(((r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2) * v)
        out[o + 1] = int(((r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2) * v)
        out[o + 2] = int(((r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2) * v)

raw = b''.join(b'\x00' + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))


def chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data +
            struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))


png = (b'\x89PNG\r\n\x1a\n' +
       chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) +
       chunk(b'IDAT', zlib.compress(raw, 9)) +
       chunk(b'IEND', b''))

os.makedirs('/output', exist_ok=True)
with open('/output/entry.png', 'wb') as f:
    f.write(png)
print('wrote /output/entry.png', len(png), 'bytes')
