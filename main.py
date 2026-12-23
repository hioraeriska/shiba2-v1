"""Shiba Barista Latte Art Sprint — one original picture, drawn fresh.

Pure standard library, deterministic: a tiny supersampled rasteriser paints
a focused Shiba Inu barista pouring latte art into a big ceramic cup, then
writes a 1024x1024 PNG to MAKEFUN_OUTPUT_DIR/entry.png (fallback /output).
"""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = 1024                   # logical size
RW = W * S                 # raster size
buf = bytearray(RW * RW * 3)


def C(hexs):
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16))


def blend(x, y, col, a):
    if 0 <= x < RW and 0 <= y < RW:
        i = (y * RW + x) * 3
        if a >= 255:
            buf[i], buf[i + 1], buf[i + 2] = col
        elif a > 0:
            ia = 255 - a
            buf[i] = (col[0] * a + buf[i] * ia) // 255
            buf[i + 1] = (col[1] * a + buf[i + 1] * ia) // 255
            buf[i + 2] = (col[2] * a + buf[i + 2] * ia) // 255


def span(y, x0, x1, col, a=255):
    if y < 0 or y >= RW:
        return
    x0 = max(0, x0)
    x1 = min(RW - 1, x1)
    if a >= 255:
        row = bytes(col) * (x1 - x0 + 1)
        i = (y * RW + x0) * 3
        buf[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, col, a)


def rect(x, y, w, h, col, a=255):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy, int(x * S), int((x + w) * S) - 1, col, a)


def ellipse(cx, cy, rx, ry, col, a=255):
    y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
    for yy in range(y0, y1 + 1):
        t = ((yy / S - cy) / ry) ** 2
        if t > 1:
            continue
        dx = rx * math.sqrt(1 - t)
        span(yy, int((cx - dx) * S), int((cx + dx) * S), col, a)


def rrect(x, y, w, h, r, col, a=255):
    rect(x + r, y, w - 2 * r, h, col, a)
    rect(x, y + r, w, h - 2 * r, col, a)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, col, a)


def poly(pts, col, a=255):
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys) * S), int(max(ys) * S)
    n = len(pts)
    for yy in range(y0, y1 + 1):
        y = yy / S
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i] * S), int(xs[i + 1] * S), col, a)


def capsule(x1, y1, x2, y2, r, col, a=255):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * S / 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col, a)


def arc(cx, cy, rx, ry, a0, a1, r, col, alpha=255):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, col, alpha)
        prev = p


def ring(cx, cy, rx, ry, r, col, a=255):
    arc(cx, cy, rx, ry, 0, math.tau, r, col, a)


FONT = {
    "S": ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    " ": ["00000"] * 7,
}


def text(x, y, s, px, col, a=255):
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * px, y + gy * px, px * 0.92, px * 0.92, col, a)
        x += px * 6.2


# ---------------------------------------------------------------- palette
CREAM = C("fff3dd"); PAPER = C("f7e3c2"); WALL2 = C("eec394")
TEAL = C("14666b"); TEALD = C("0d474d"); TEALL = C("2a8a8f")
WOOD = C("7a4a2b"); WOODD = C("5d3720"); WOODL = C("a06a3c")
ORANGE = C("d9822b"); ORANGEL = C("eda24e"); ORANGED = C("b9661d")
INK = C("33241a"); PINK = C("f2a18f"); CORAL = C("c94f3d")
STEEL = C("c9d2d6"); STEELD = C("8fa0a8"); COFFEE = C("6b3a1e")
COFFEEL = C("8a5527"); WHITE = C("ffffff"); GOLD = C("f4b942")

# ---------------------------------------------------------------- background
for yy in range(RW):
    t = yy / RW
    col = tuple(int(PAPER[i] + (WALL2[i] - PAPER[i]) * t) for i in range(3))
    span(yy, 0, RW - 1, col)
# warm wall panels
for x in range(0, 1024, 128):
    rect(x, 0, 3, 760, WOODL, 60)
rect(0, 700, 1024, 14, WOODL, 120)

# arched window, left, morning light
rrect(36, 70, 300, 520, 90, WOODD)
rrect(52, 86, 268, 488, 76, C("bfe3e8"))
ellipse(150, 210, 62, 62, GOLD, 200)
ellipse(150, 210, 44, 44, C("ffd873"))
for cx, cy, r in ((250, 170, 34), (286, 186, 26), (96, 330, 30), (140, 346, 24)):
    ellipse(cx, cy, r, r * 0.55, WHITE, 215)
rect(178, 86, 10, 488, WOODD)
rect(52, 300, 268, 10, WOODD)
rect(52, 470, 268, 10, WOODD)
poly([(52, 574), (320, 574), (300, 520), (90, 520)], C("8fc7a8"))
for gx in range(80, 310, 34):
    capsule(gx, 560, gx + 8, 528, 4, C("5d9c72"))
# plant on the sill
rrect(120, 548, 64, 46, 8, CORAL)
for ang in (-0.9, -0.45, 0, 0.45, 0.9):
    capsule(152, 552, 152 + 46 * math.sin(ang), 552 - 52 * math.cos(ang), 6, C("4e8f5a"))

# menu board, right
rrect(664, 56, 324, 252, 16, WOODD)
rrect(680, 72, 292, 220, 10, TEALD)
text(700, 92, "CAFE", 6, CREAM)
for i, wline in enumerate((210, 150, 190, 120)):
    rect(700, 168 + i * 34, wline, 9, CREAM, 170)
    ellipse(940, 172 + i * 34, 7, 7, GOLD)
# little chalk cup on the board
arc(908, 118, 26, 18, 0, math.pi, 4, CREAM)
rect(882, 100, 52, 6, CREAM)
arc(940, 108, 12, 12, -1.2, 1.2, 4, CREAM)
capsule(898, 92, 904, 78, 3, CREAM, 200)
capsule(916, 92, 922, 78, 3, CREAM, 200)

# shelves with jars and cups, right
for sy in (372, 478):
    rect(648, sy + 62, 340, 14, WOOD)
    rect(648, sy + 76, 340, 6, WOODD)
for i, (jx, jc) in enumerate(((672, COFFEE), (736, GOLD), (800, CORAL))):
    rrect(jx, 372, 52, 62, 8, jc)
    rect(jx - 3, 362, 58, 14, WOODD)
    ellipse(jx + 26, 404, 15, 19, CREAM, 160)
for i, cc in enumerate((CORAL, TEALL, GOLD, CREAM)):
    cx = 684 + i * 78
    poly([(cx, 478), (cx + 52, 478), (cx + 46, 528), (cx + 6, 528)], cc)
    arc(cx + 56, 500, 13, 15, -1.3, 1.3, 5, cc)
rrect(906, 452, 66, 88, 10, STEEL)
rect(906, 452, 66, 18, STEELD)
ellipse(939, 506, 16, 16, TEALD)

# hanging sign, top centre
capsule(420, 0, 420, 34, 3, WOODD)
capsule(612, 0, 612, 34, 3, WOODD)
rrect(352, 34, 328, 64, 14, WOODD)
rrect(362, 43, 308, 46, 10, WOOD)
text(396, 56, "SHIBA CAFE", 4.6, CREAM)

# pendant lamps
for lx in (196,):
    capsule(lx, 0, lx, 96, 3, INK)
    ellipse(lx, 150, 86, 66, GOLD, 52)
    poly([(lx - 46, 140), (lx + 46, 140), (lx + 18, 96), (lx - 18, 96)], TEALD)
    ellipse(lx, 146, 20, 15, C("ffe6a3"))

# bunting across the top corners
for i in range(7):
    bx = 20 + i * 52
    by = 18 + int(16 * math.sin(i / 6 * math.pi))
    poly([(bx, by), (bx + 40, by + 4), (bx + 20, by + 44)],
         (CORAL, GOLD, TEALL)[i % 3])
for i in range(5):
    bx = 700 + i * 62
    by = 330 + int(10 * math.sin(i / 4 * math.pi))
    poly([(bx, by), (bx + 44, by + 3), (bx + 22, by + 40)],
         (TEALL, CORAL, GOLD)[i % 3])

# ---------------------------------------------------------------- counter
rect(0, 756, 1024, 268, WOOD)
rect(0, 736, 1024, 34, WOODL)
rect(0, 736, 1024, 8, C("c08b52"))
for x in range(40, 1024, 118):
    rect(x, 776, 5, 248, WOODD, 130)
for i in range(9):
    capsule(30 + i * 116, 812 + (i % 3) * 58, 110 + i * 116,
            806 + (i % 3) * 58, 3, WOODD, 90)
ellipse(500, 770, 330, 30, INK, 46)          # soft shadow under the dog
ellipse(806, 952, 216, 34, INK, 70)          # shadow under the cup

# ---------------------------------------------------------------- the Shiba
# tail curl peeking out, left
arc(196, 690, 66, 78, -2.4, 1.6, 30, ORANGE)
arc(196, 690, 66, 78, -2.4, 1.6, 15, CREAM)
# body: cream shirt, then teal apron (torso ends at the counter)
ellipse(452, 730, 224, 188, CREAM)
ellipse(452, 730, 224, 188, ORANGEL, 60)
poly([(306, 566), (600, 566), (640, 812), (266, 812)], TEAL)
poly([(306, 566), (600, 566), (612, 652), (294, 652)], TEALL, 110)
capsule(356, 520, 340, 600, 17, TEALD)       # apron straps
capsule(552, 520, 568, 600, 17, TEALD)
ellipse(356, 528, 13, 13, GOLD)
ellipse(552, 528, 13, 13, GOLD)
rrect(392, 686, 122, 88, 14, TEALD)          # apron pocket
rect(392, 686, 122, 16, TEALL)
capsule(453, 686, 453, 716, 5, CREAM, 200)   # thermometer / spoon in pocket
ellipse(453, 680, 10, 13, STEEL)
# counter front overlays the torso bottom: the dog stands behind it
rect(0, 812, 1024, 212, WOOD)
rect(0, 812, 1024, 10, WOODL)
for x in range(40, 1024, 118):
    rect(x, 830, 5, 194, WOODD, 130)
ellipse(806, 952, 216, 34, INK, 70)
# paw name badge
ellipse(336, 726, 29, 29, CREAM)
ellipse(336, 734, 12, 10, CORAL)
for dx, dy in ((-15, -8), (-5, -14), (5, -14), (15, -8)):
    ellipse(336 + dx, 726 + dy, 6, 8, CORAL)
# neckerchief
poly([(378, 528), (530, 528), (454, 612)], CORAL)
ellipse(454, 540, 17, 15, C("a93e2e"))

# ears
poly([(268, 300), (292, 128), (404, 224)], ORANGED)
poly([(636, 300), (612, 128), (500, 224)], ORANGED)
poly([(296, 272), (308, 168), (378, 228)], PINK)
poly([(608, 272), (596, 168), (526, 228)], PINK)
poly([(300, 258), (312, 188), (362, 230)], ORANGEL)
poly([(604, 258), (592, 188), (542, 230)], ORANGEL)

# head
ellipse(452, 368, 216, 192, ORANGE)
ellipse(452, 330, 196, 160, ORANGEL, 120)
ellipse(452, 452, 168, 118, CREAM)           # cream cheeks / muzzle mask
ellipse(452, 300, 74, 96, CREAM, 235)        # forehead blaze
ellipse(452, 486, 112, 74, WHITE)            # muzzle
# fur strokes, deterministic
rng = random.Random(20261223)
for _ in range(220):
    ang = rng.uniform(0, math.tau)
    rad = rng.uniform(0.8, 0.97)
    fx = 452 + 210 * rad * math.cos(ang)
    fy = 368 + 186 * rad * math.sin(ang)
    if fy > 430 or abs(fx - 452) < 120:
        continue
    ln = rng.uniform(14, 26)
    col = ORANGEL if rng.random() < 0.55 else ORANGED
    capsule(fx, fy, fx + ln * math.cos(ang + 1.2), fy + ln * math.sin(ang + 1.2),
            2.6, col, 80)
# cheek blush
ellipse(292, 452, 40, 24, PINK, 130)
ellipse(612, 452, 40, 24, PINK, 130)

# focused eyes, pupils dropped toward the cup (down-right)
for ex in (366, 538):
    ellipse(ex, 368, 34, 40, WHITE)
    ellipse(ex + 9, 380, 21, 27, INK)
    ellipse(ex + 16, 368, 8, 10, WHITE)
    ellipse(ex + 2, 392, 5, 6, WHITE, 220)
    arc(ex, 362, 36, 42, math.pi * 1.08, math.pi * 1.92, 7, INK)
# determined brows, angled down toward the nose
capsule(318, 312, 402, 336, 11, ORANGED)
capsule(586, 312, 502, 336, 11, ORANGED)
ellipse(366, 300, 17, 11, CREAM)             # shiba brow spots
ellipse(538, 300, 17, 11, CREAM)
# nose and mouth, tongue tip of concentration
ellipse(452, 462, 34, 24, INK)
ellipse(440, 452, 12, 8, WHITE, 190)
capsule(452, 484, 452, 502, 5, INK)
arc(428, 496, 26, 18, 0.15, math.pi * 0.85, 5, INK)
arc(476, 496, 26, 18, math.pi * 0.15, math.pi * 0.85, 5, INK)
rrect(438, 506, 30, 34, 13, PINK)            # tongue tip
capsule(453, 514, 453, 534, 3, C("d97f6e"))
for wx in (-1, 1):                           # whiskers
    for i, dy in enumerate((-8, 6, 20)):
        capsule(452 + wx * 66, 478 + dy, 452 + wx * 138, 466 + dy * 2, 2.6,
                WHITE, 200)
# tiny barista cap, tilted
arc(452, 208, 104, 52, math.pi, math.tau, 27, TEAL)
rect(352, 200, 200, 17, TEALD)
ellipse(452, 168, 22, 13, CORAL)
ellipse(452, 190, 11, 9, CREAM)
for dx, dy in ((-11, -5), (-4, -10), (4, -10), (11, -5)):
    ellipse(452 + dx, 190 + dy, 4, 5, CREAM)

# left arm + paw resting on the counter beside the cup
capsule(318, 636, 548, 788, 33, ORANGE)
capsule(318, 636, 392, 688, 37, CREAM)
capsule(470, 748, 520, 780, 34, CREAM)
ellipse(566, 796, 46, 32, ORANGEL)
for i in range(3):
    capsule(590 + i * 3, 778 + i * 15, 618 + i * 3, 774 + i * 15, 3, ORANGED)
# right arm reaching to the pitcher
capsule(592, 632, 698, 572, 33, ORANGE)
capsule(592, 632, 640, 604, 37, CREAM)
ellipse(704, 564, 42, 33, ORANGEL)
for i in range(3):
    capsule(722, 542 + i * 17, 750, 538 + i * 17, 3, ORANGED)

# ---------------------------------------------------------------- the cup
# saucer
ellipse(800, 946, 214, 36, TEALD)
ellipse(800, 938, 214, 36, CREAM)
ellipse(800, 936, 150, 24, C("e8d9bd"))
# handle, behind the body edge
arc(962, 836, 52, 64, -1.25, 1.25, 21, CORAL)
arc(962, 836, 52, 64, -1.25, 1.25, 10, C("e8d9bd"))
# cup body, big in the foreground
poly([(632, 748), (968, 748), (928, 922), (672, 922)], CORAL)
ellipse(800, 922, 128, 26, CORAL)
poly([(632, 748), (700, 748), (692, 922), (672, 922)], C("e0684f"), 150)
poly([(900, 748), (968, 748), (928, 922), (896, 922)], C("a93e2e"), 160)
rect(646, 838, 308, 20, CREAM, 235)          # cream band (clipped by eye)
poly([(646, 838), (954, 838), (946, 862), (654, 862)], CREAM)
ellipse(800, 850, 17, 13, TEAL)              # paw print on the band
for dx, dy in ((-20, -9), (-8, -16), (8, -16), (20, -9)):
    ellipse(800 + dx, 850 + dy, 7, 9, TEAL)
# coffee surface
ellipse(800, 748, 168, 52, CREAM)
ellipse(800, 748, 154, 45, COFFEE)
ellipse(800, 744, 154, 45, COFFEEL, 90)
ellipse(716, 730, 58, 15, C("a9743f"), 120)

# latte art: a cream heart with rosetta wings, squashed by perspective
def heart(cx, cy, s, col, a=255):
    pts = []
    for i in range(41):
        t = i / 40 * math.tau
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * s, cy - hy * s * 0.42))
    poly(pts, col, a)


heart(800, 760, 4.3, CREAM)
heart(800, 760, 3.1, COFFEEL)
heart(800, 760, 2.0, CREAM)
for side in (-1, 1):                         # rosetta leaves
    for i in range(3):
        lx = 800 + side * (88 + i * 24)
        ly = 736 + i * 9
        ellipse(lx, ly, 20 - i * 3, 7, CREAM, 235)
        capsule(lx - side * 16, ly, lx + side * 16, ly, 2.6, COFFEEL, 160)
ellipse(800, 712, 10, 6, CREAM)              # art crown dot
# tiny shiba ears on the heart — the joke in the foam
poly([(766, 722), (776, 700), (792, 720)], CREAM)
poly([(834, 722), (824, 700), (808, 720)], CREAM)

# ---------------------------------------------------------------- pitcher
# steel milk pitcher, tilted, spout over the cup
poly([(656, 498), (802, 540), (774, 660), (680, 636)], STEEL)
poly([(656, 498), (802, 540), (794, 574), (666, 536)], STEELD)
poly([(802, 540), (850, 566), (794, 596)], STEEL)     # spout lip
poly([(680, 636), (774, 660), (766, 676), (688, 652)], STEELD)
capsule(686, 540, 700, 630, 10, WHITE, 170)           # steel highlight
arc(660, 562, 36, 50, math.pi * 0.55, math.pi * 1.55, 12, STEELD)  # handle
ellipse(728, 520, 66, 17, WHITE)                      # milk surface
ellipse(728, 520, 52, 12, CREAM)
# the pour: a fine, steady white stream into the heart of the art
for i in range(26):
    t = i / 25
    sx = 826 + 12 * math.sin(t * 5.2) * (1 - t) - 26 * t
    sy = 566 + 170 * t
    ellipse(sx, sy, 5.5 - 2.4 * t, 9, WHITE, 245)
ellipse(800, 742, 17, 6, WHITE, 235)                  # splash ring
for dx, dy, r in ((-30, -14, 5), (28, -18, 6), (-44, 2, 4), (44, -2, 4),
                  (-16, -28, 4), (14, -32, 5)):
    ellipse(800 + dx, 740 + dy, r, r * 0.8, WHITE, 230)
# steam curls, kept clear of the stream
for sx, ph in ((672, 0.0), (916, 0.8)):
    prev = None
    for i in range(21):
        t = i / 20
        p = (sx + 17 * math.sin(ph + t * 6.0), 712 - 118 * t)
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], 6.5 - 3 * t, WHITE,
                    int(165 - 105 * t))
        prev = p

# ---------------------------------------------------------------- props
# croissant on a plate, bottom left
ellipse(176, 930, 128, 30, TEALD)
ellipse(176, 922, 128, 30, CREAM)
for i, (cx, cy, rx, ry) in enumerate(((104, 896, 40, 30), (150, 876, 48, 38),
                                      (204, 876, 48, 38), (250, 898, 38, 28))):
    ellipse(cx, cy, rx, ry, C("d99a4e"))
    ellipse(cx - 8, cy - 10, rx * 0.55, ry * 0.5, C("eebd7d"))
    arc(cx, cy, rx * 0.72, ry * 0.72, 0.4, 2.6, 4, C("a96f2e"), 170)
# scattered coffee beans with centre crease
rng2 = random.Random(77)
for _ in range(26):
    bx = rng2.uniform(40, 620)
    by = rng2.uniform(806, 996)
    if 250 < bx < 650 and by < 900:
        continue
    ang = rng2.uniform(0, math.pi)
    ellipse(bx, by, 13, 9, COFFEE)
    capsule(bx - 9 * math.cos(ang), by - 6 * math.sin(ang),
            bx + 9 * math.cos(ang), by + 6 * math.sin(ang), 2.4, C("3f2412"))
# sugar cubes + spoon near the saucer
for sx, sy in ((560, 946), (596, 958), (578, 922)):
    rrect(sx, sy, 34, 30, 7, WHITE)
    rect(sx, sy, 34, 9, C("e8d9bd"))
capsule(470, 962, 556, 946, 6, STEELD)
ellipse(462, 964, 20, 12, STEEL)
# sparkle accents around the pour
for sx, sy, r in ((640, 470, 15), (918, 640, 13), (612, 700, 11), (956, 470, 11)):
    poly([(sx, sy - r), (sx + r * 0.28, sy - r * 0.28), (sx + r, sy),
          (sx + r * 0.28, sy + r * 0.28), (sx, sy + r),
          (sx - r * 0.28, sy + r * 0.28), (sx - r, sy),
          (sx - r * 0.28, sy - r * 0.28)], GOLD, 235)
# (no vignette: flat warm light reads cleaner at thumbnail size)


def write_png(path):
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        r0 = (2 * y) * RW * 3
        r1 = (2 * y + 1) * RW * 3
        for x in range(W):
            i0 = r0 + 2 * x * 3
            i1 = r1 + 2 * x * 3
            for ch in range(3):
                raw.append((buf[i0 + ch] + buf[i0 + 3 + ch]
                            + buf[i1 + ch] + buf[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out, exist_ok=True)
    size = write_png(os.path.join(out, "entry.png"))
    assert 0 < size <= 1048576, size
    print("entry.png", W, "x", W, size, "bytes")


if __name__ == "__main__":
    main()
