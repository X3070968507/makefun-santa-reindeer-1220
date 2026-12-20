#!/usr/bin/env python3
"""Draw one wordless picture: Santa's reindeer caught napping on the job.

Pure standard library. Renders at 2x and box-downsamples for smooth
edges, then writes a 1024x1024 PNG to /output/entry.png
(or $OUTPUT_DIR/entry.png when that is set, for local testing).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS
px = bytearray(CW * CH * 3)

# palette
INK = (38, 30, 58)          # deep plum outline
SKY_TOP = (16, 24, 68)
SKY_BOT = (62, 78, 140)
MOON = (255, 240, 196)
SNOW = (240, 246, 255)
SNOW_SH = (188, 208, 240)
PINE = (24, 84, 66)
PINE_D = (16, 58, 50)
BROWN = (166, 106, 62)
BROWN_D = (128, 76, 42)
CREAM = (246, 222, 182)
ANTLER = (214, 178, 128)
RED = (208, 38, 52)
RED_D = (160, 24, 42)
GOLD = (250, 190, 60)
TEAL = (28, 150, 150)
PINK = (248, 150, 150)
NOSE = (238, 44, 54)


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    base = (y * CW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        px[base:base + n * 3] = bytes(color) * n
    else:
        r, g, b = color
        ia = 255 - alpha
        for i in range(base, base + n * 3, 3):
            px[i] = (r * alpha + px[i] * ia) // 255
            px[i + 1] = (g * alpha + px[i + 1] * ia) // 255
            px[i + 2] = (b * alpha + px[i + 2] * ia) // 255


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, int(cx - dx), int(cx + dx), color, alpha)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]), color, alpha)


def ellipse_poly(cx, cy, rx, ry, rot=0.0, steps=48):
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    return pts


def blob(cx, cy, rx, ry, color, rot=0.0, outline=7, alpha=255):
    """Filled rotated ellipse with a cartoon outline."""
    if outline:
        polygon(ellipse_poly(cx, cy, rx + outline, ry + outline, rot), INK, alpha)
    polygon(ellipse_poly(cx, cy, rx, ry, rot), color, alpha)


def stamp(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def stroke(points, width, color, alpha=255):
    """Thick polyline through points (round joins via stamps)."""
    r = width / 2
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(2.0, r * 0.55)))
        for i in range(steps + 1):
            t = i / steps
            stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=255, outline=0):
    pts = []
    for i in range(41):
        t = i / 40
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    if outline:
        stroke(pts, width + outline * 2, INK, alpha)
    stroke(pts, width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=255):
    pts = []
    steps = 36
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    stroke(pts, width, color, alpha)


def rrect(x, y, w, h, r, color, alpha=255, outline=0):
    if outline:
        rrect(x - outline, y - outline, w + 2 * outline, h + 2 * outline,
              r + outline, INK, alpha)
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
             (x + w - r, y + h), (x + r, y + h), (x, y + h - r),
             (x, y + r)], color, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        stamp(cx, cy, r, color, alpha)


def pine(x, base, h, color=PINE):
    w = h * 0.34
    polygon([(x - 12, base), (x + 12, base), (x + 8, base - h * 0.16),
             (x - 8, base - h * 0.16)], (96, 58, 34))
    for i, (fy, fw) in enumerate(((0.10, 1.0), (0.38, 0.78), (0.64, 0.52))):
        yb = base - h * fy
        yt = base - h * (fy + 0.42)
        polygon([(x - w * fw, yb), (x + w * fw, yb), (x, yt)],
                color if i % 2 == 0 else PINE_D)
        # snow dusting on each tier: a thin cap near the tip only
        polygon([(x - w * fw * 0.30, yb - h * 0.24),
                 (x + w * fw * 0.30, yb - h * 0.24), (x, yt + h * 0.04)],
                SNOW, 170)


def star_field():
    seed = 20261224
    for _ in range(170):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 620
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.6 + (seed % 3)
        stamp(x, y, r, (255, 252, 230), 150 + seed % 100)


def draw():
    # ---- sky ----
    for y in range(H):
        t = y / H
        c = tuple(int(SKY_TOP[i] + (SKY_BOT[i] - SKY_TOP[i]) * t) for i in range(3))
        _span(y * SS, 0, CW - 1, c)
        _span(y * SS + 1, 0, CW - 1, c)
    star_field()
    # moon + feathered glow (concentric rings, fading out)
    for rr, aa in ((142, 10), (128, 14), (116, 20), (104, 28), (94, 36)):
        ellipse(848, 148, rr, rr, (255, 230, 165), aa)
    blob(848, 148, 84, 84, MOON, outline=0)
    for cx, cy, r in ((818, 120, 15), (876, 176, 11), (862, 112, 8)):
        ellipse(cx, cy, r, r, (238, 216, 160))
    # distant hills + snowfield
    polygon([(0, 700), (220, 622), (470, 682), (720, 618), (1024, 688),
             (1024, 1024), (0, 1024)], (150, 178, 226))
    polygon([(0, 772), (300, 716), (640, 762), (1024, 724),
             (1024, 1024), (0, 1024)], SNOW)
    ellipse(512, 1010, 620, 130, SNOW_SH, 90)
    # pines
    pine(66, 790, 430)
    pine(168, 806, 300, PINE_D)
    pine(962, 800, 380)
    pine(884, 812, 250, PINE_D)
    # coloured baubles + warm lights on the left pine
    for x, y, c in ((52, 520, RED), (84, 580, GOLD), (44, 640, TEAL),
                    (92, 680, RED), (60, 720, GOLD)):
        stamp(x, y, 10, c)
        stamp(x - 3, y - 3, 3.5, (255, 255, 255), 220)

    # ---- sleigh (right, waiting): tall and unmistakable ----
    # runner with the classic upturned curl at the front (left)
    bezier((676, 806), (700, 884), (820, 906), (1004, 892), 15, GOLD, outline=5)
    arc(682, 790, 36, 36, 60, 330, 15, GOLD)
    stroke([(824, 834), (818, 894)], 13, GOLD)
    stroke([(934, 828), (946, 888)], 13, GOLD)
    # hull: high prow at the front, sweeping back to a flattish bottom
    polygon([(706, 612), (752, 776), (806, 840), (944, 838), (1002, 748),
             (1000, 612), (962, 574), (780, 584), (722, 588)], INK)
    polygon([(720, 616), (762, 768), (812, 826), (936, 824), (988, 744),
             (986, 620), (956, 588), (786, 598), (734, 600)], RED)
    polygon([(720, 616), (762, 768), (812, 826), (856, 826), (836, 596),
             (734, 600)], RED_D)
    # gold top trim + a gold star painted on the side
    bezier((726, 602), (830, 578), (934, 580), (990, 614), 15, GOLD)
    star = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        rr = 44 if i % 2 == 0 else 19
        star.append((906 + rr * math.cos(a), 716 + rr * math.sin(a)))
    polygon(star, GOLD)
    arc(792, 720, 26, 26, 160, 430, 10, GOLD)   # painted swirl
    arc(792, 720, 13, 13, 160, 430, 8, GOLD)
    # tall seat back + cushion, empty
    rrect(898, 452, 104, 156, 38, RED_D, outline=7)
    rrect(916, 472, 68, 116, 28, (178, 44, 60))
    for bx, by in ((950, 508), (950, 548)):
        stamp(bx, by, 7, GOLD)
    rrect(756, 584, 216, 46, 20, (122, 30, 52), outline=6)
    # Santa's hat left on the empty seat: he is waiting too
    polygon([(812, 590), (884, 590), (862, 500), (832, 494)], INK)
    polygon([(820, 588), (876, 588), (856, 510), (838, 506)], RED)
    rrect(806, 578, 84, 26, 13, (255, 255, 255), outline=5)
    stamp(868, 498, 19, (255, 255, 255))
    arc(868, 498, 19, 19, 0, 360, 5, INK)
    # presents piled high where everyone can see them
    rrect(716, 500, 92, 86, 9, TEAL, outline=6)
    stroke([(762, 500), (762, 586)], 14, GOLD)
    stroke([(716, 542), (808, 542)], 14, GOLD)
    arc(740, 494, 22, 15, 180, 360, 10, GOLD)
    arc(784, 494, 22, 15, 180, 360, 10, GOLD)
    rrect(796, 456, 76, 68, 9, (146, 84, 190), outline=6)
    stroke([(834, 456), (834, 524)], 13, PINK)
    stroke([(796, 490), (872, 490)], 13, PINK)
    # lantern on the prow, warm feathered glow
    for rr, aa in ((88, 12), (74, 18), (60, 26), (48, 36)):
        ellipse(700, 540, rr, rr, (255, 202, 92), aa)
    stroke([(716, 640), (704, 578)], 11, INK)
    rrect(674, 506, 54, 70, 12, (255, 214, 110), outline=7)
    stamp(701, 541, 16, (255, 248, 214))
    polygon([(668, 510), (734, 510), (701, 476)], INK)

    # ---- reindeer, sprawled asleep (centre-left, big) ----
    ellipse(452, 884, 330, 52, SNOW_SH, 170)          # soft shadow
    # tail
    blob(726, 724, 40, 26, CREAM, rot=-30)
    # folded hind leg + hoof
    blob(620, 830, 118, 44, BROWN_D, rot=-6)
    blob(726, 848, 40, 30, INK, rot=-6, outline=0)
    # body
    blob(492, 742, 252, 138, BROWN, rot=-4)
    blob(470, 792, 188, 88, CREAM, rot=-4, outline=0)  # belly
    blob(640, 742, 104, 108, BROWN, rot=0, outline=0)  # haunch blend
    arc(596, 716, 78, 84, -50, 110, 7, BROWN_D, 150)   # haunch crease
    # spots
    for x, y, r in ((560, 668, 15), (618, 700, 11), (520, 700, 10)):
        ellipse(x, y, r, r * 0.7, CREAM, 190)
    # folded front legs stretched out under the chin
    blob(330, 856, 150, 40, BROWN, rot=3)
    blob(196, 868, 44, 30, INK, rot=3, outline=0)      # hoof
    blob(392, 886, 132, 36, BROWN_D, rot=-2)
    blob(272, 894, 42, 28, INK, rot=-2, outline=0)

    # harness strap that IS on: red band round the chest, gold bells
    bezier((372, 622), (420, 700), (428, 796), (402, 868), 34, RED, outline=6)
    for x, y in ((398, 668), (416, 736), (416, 806)):
        stamp(x, y, 17, GOLD)
        stamp(x - 5, y - 5, 5, (255, 255, 255), 230)
        stroke([(x - 9, y + 8), (x + 9, y + 8)], 5, INK)
    # the other strap: unbuckled, dangling off the neck onto the snow
    bezier((330, 640), (268, 742), (252, 842), (322, 892), 26, RED, outline=6)
    bezier((322, 892), (384, 924), (452, 918), (486, 884), 26, RED_D, outline=6)
    # open buckle lying in the snow at the loose end
    rrect(478, 856, 58, 44, 10, GOLD, outline=6)
    rrect(492, 868, 30, 20, 6, SNOW)
    stamp(300, 806, 16, GOLD)
    stamp(295, 801, 5, (255, 255, 255), 230)
    # reins from the buckled-on strap back to the sleigh, gone slack:
    # one draped over his back, one sagging nearly to the snow
    bezier((404, 656), (520, 606), (636, 606), (722, 630), 11, RED_D, outline=4)
    bezier((416, 800), (540, 884), (648, 876), (742, 772), 11, RED, outline=4)
    stamp(722, 630, 13, GOLD)

    # neck + head resting low, chin near the hooves
    blob(352, 640, 104, 96, BROWN, rot=24)
    # antlers (behind head)
    for pts in ([(268, 452), (216, 356), (196, 268)],
                [(216, 356), (146, 330), (104, 282)],
                [(206, 306), (150, 268)],
                [(196, 268), (214, 196)],
                [(368, 438), (392, 330), (430, 252)],
                [(392, 330), (462, 306), (500, 262)],
                [(404, 292), (452, 240)],
                [(430, 252), (420, 180)]):
        stroke(pts, 21, INK)
        stroke(pts, 13, ANTLER)
    # bauble dangling from one antler
    stroke([(104, 282), (104, 322)], 5, GOLD)
    stamp(104, 344, 23, RED)
    stamp(96, 336, 7, (255, 255, 255), 230)
    # ear, drooping sleepily out to the side
    blob(442, 538, 64, 30, BROWN_D, rot=42)
    blob(442, 542, 42, 17, PINK, rot=42, outline=0)
    # head
    blob(300, 566, 148, 126, BROWN, rot=-8)
    # muzzle
    blob(196, 626, 92, 66, CREAM, rot=-8)
    # glowing red nose
    ellipse(118, 600, 66, 66, (255, 90, 90), 80)
    blob(118, 600, 40, 36, NOSE)
    stamp(104, 586, 12, (255, 255, 255), 235)
    # closed sleeping eye: a happy downward curve + lashes
    arc(292, 548, 40, 30, 15, 165, 11, INK)
    for x, y, x2, y2 in ((258, 562, 246, 576), (292, 574, 292, 590),
                         (326, 562, 338, 576)):
        stroke([(x, y), (x2, y2)], 8, INK)
    # brow, cheek, sleepy smile, drool bubble at the mouth corner
    arc(292, 512, 42, 26, 200, 330, 9, BROWN_D)
    ellipse(352, 622, 34, 24, PINK, 200)
    arc(196, 656, 44, 30, 20, 140, 9, INK)
    ellipse(240, 684, 17, 21, (190, 226, 255), 210)
    stamp(234, 676, 5, (255, 255, 255), 240)
    # Santa hat slipped sideways over one ear
    polygon([(300, 462), (428, 500), (470, 410), (398, 372), (330, 420)], INK)
    polygon([(312, 458), (420, 492), (456, 416), (398, 386), (340, 424)], RED)
    bezier((306, 452), (360, 478), (420, 492), (452, 478), 34,
           (255, 255, 255), outline=5)
    stamp(462, 404, 26, (255, 255, 255))
    arc(462, 404, 26, 26, 0, 360, 6, INK)

    # sleep bubbles rising from the nose (no letters, just bubbles)
    for cx, cy, r in ((150, 486, 16), (196, 420, 24), (262, 340, 34)):
        ellipse(cx, cy, r, r, (210, 236, 255), 120)
        arc(cx, cy, r, r, 0, 360, 6, (235, 248, 255))
        stamp(cx - r * 0.35, cy - r * 0.35, r * 0.22, (255, 255, 255), 235)

    # a present used as a pillow, tucked right under the chin
    rrect(104, 716, 176, 104, 14, TEAL, outline=7)
    stroke([(192, 716), (192, 820)], 20, GOLD)
    stroke([(104, 768), (280, 768)], 20, GOLD)
    arc(162, 710, 30, 20, 180, 360, 12, GOLD)
    arc(222, 710, 30, 20, 180, 360, 12, GOLD)
    # the alarm clock he is sleeping straight through, tipped in the snow
    stroke([(596, 958), (582, 986)], 10, INK)
    stroke([(652, 958), (666, 986)], 10, INK)
    blob(592, 884, 26, 18, GOLD, rot=-32)          # bells
    blob(656, 884, 26, 18, GOLD, rot=32)
    blob(624, 926, 46, 46, RED)
    blob(624, 926, 36, 36, (255, 248, 230), outline=0)
    for a in (0, 90, 180, 270):                    # hour dots, no numerals
        t = math.radians(a)
        stamp(624 + 27 * math.cos(t), 926 + 27 * math.sin(t), 4, INK)
    stroke([(624, 926), (624, 900)], 8, INK)       # hands: nearly midnight
    stroke([(624, 926), (644, 938)], 8, INK)
    stamp(624, 926, 6, RED)
    rrect(120, 892, 66, 54, 12, RED, outline=6)
    arc(196, 918, 20, 18, -80, 80, 10, RED)
    ellipse(153, 892, 33, 10, (122, 72, 40))
    stamp(140, 910, 9, (255, 255, 255))
    stamp(166, 926, 9, (255, 255, 255))

    # falling snow, a few big soft flakes in front
    seed = 777
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 1024
        stamp(x, y, 3 + seed % 4, (255, 255, 255), 170)


def downsample():
    out = bytearray(W * H * 3)
    src = px
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = r0 + CW * 3
        o = y * W * 3
        for x in range(W):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2
            o += 3
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
