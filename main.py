#!/usr/bin/env python3
"""Wordless holiday gag picture, drawn with the standard library only.

Scene: Santa's reindeer is fast asleep in a hammock strung between the
chimney and the waiting sleigh, Santa's hat pulled down as a nightcap,
one harness strap on and the rein dangling unhitched. Below, Santa taps
his foot with a pocket watch out while an alarm clock rings ignored.

Renders at 2x and box-downscales for anti-aliasing, then writes a
1024x1024 PNG (encoded by hand with zlib + struct) to /output/entry.png.
An argv path or OUTPUT_PATH env var overrides the destination for tests.
"""

import math
import os
import struct
import sys
import zlib

SS = 2                      # supersample factor
SIZE = 1024                 # final image is SIZE x SIZE
W = SIZE * SS
H = SIZE * SS

# Palette (flat illustration, dark outlines)
INK = (43, 33, 53)
SKY_TOP = (18, 30, 68)
SKY_LOW = (62, 92, 140)
MOON = (250, 238, 196)
STAR = (255, 246, 214)
ROOF_FAR = (38, 48, 84)
SNOW = (238, 244, 252)
SNOW_SHADE = (196, 214, 238)
SHADOW = (90, 110, 160)
BRICK = (150, 72, 62)
BRICK_DARK = (120, 54, 48)
WOOD = (110, 72, 44)
SLEIGH_RED = (178, 34, 44)
SLEIGH_DARK = (138, 24, 36)
GOLD = (240, 184, 64)
GOLD_DARK = (196, 140, 36)
FUR = (154, 98, 56)
FUR_DARK = (122, 74, 40)
FUR_LIGHT = (222, 182, 132)
CREAM = (246, 228, 196)
ANTLER = (196, 158, 106)
NOSE_RED = (214, 40, 48)
BLUSH = (240, 160, 140)
HAMMOCK = (32, 120, 110)
HAMMOCK_DARK = (22, 92, 84)
HAMMOCK_STRIPE = (246, 220, 150)
LEATHER = (84, 52, 32)
SANTA_RED = (196, 36, 44)
SANTA_DARK = (150, 26, 36)
SKIN = (248, 196, 160)
BEARD = (250, 248, 244)
BOOT = (52, 40, 44)
WINDOW = (255, 196, 92)
ZEE = (190, 224, 255)
GREEN = (46, 128, 72)
TEAL_GIFT = (36, 140, 150)
PURPLE_GIFT = (122, 84, 168)


class Canvas:
    """Tiny RGB raster canvas; all drawing coords are in final-image units."""

    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def _span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[i:i + n * 3] = bytes(color) * n
        else:
            r, g, b = color
            inv = 255 - alpha
            buf = self.buf
            for k in range(i, i + n * 3, 3):
                buf[k] = (r * alpha + buf[k] * inv) // 255
                buf[k + 1] = (g * alpha + buf[k + 1] * inv) // 255
                buf[k + 2] = (b * alpha + buf[k + 2] * inv) // 255

    def vgradient(self, y0, y1, top, bottom):
        y0s, y1s = int(y0 * SS), int(y1 * SS)
        span = max(1, y1s - y0s)
        for y in range(y0s, min(y1s, H)):
            t = (y - y0s) / span
            color = tuple(int(top[c] + (bottom[c] - top[c]) * t)
                          for c in range(3))
            self._span(y, 0, W - 1, color)

    def rect(self, x, y, w, h, color, alpha=255):
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x0, x1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cy_s, ry_s = cy * SS, ry * SS
        for yy in range(int(cy_s - ry_s), int(cy_s + ry_s) + 1):
            t = (yy + 0.5 - cy_s) / ry_s
            if abs(t) >= 1.0:
                continue
            dx = rx * SS * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx * SS - dx), int(cx * SS + dx), color, alpha)

    def polygon(self, points, color, alpha=255):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            yc = yy + 0.5
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color, alpha)

    def rot_ellipse(self, cx, cy, rx, ry, deg, color, alpha=255):
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(56):
            t = 2 * math.pi * i / 56
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color, alpha)

    def line(self, p1, p2, width, color, alpha=255):
        x1, y1 = p1
        x2, y2 = p2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
        self.ellipse(x1, y1, width / 2, width / 2, color, alpha)
        self.ellipse(x2, y2, width / 2, width / 2, color, alpha)

    def polyline(self, points, width, color, alpha=255):
        for i in range(len(points) - 1):
            self.line(points[i], points[i + 1], width, color, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=255):
        steps = max(8, int(abs(end_deg - start_deg) / 6))
        pts = []
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def outline_poly(self, points, width, color):
        self.polyline(points + [points[0]], width, color)


def curve(p0, p1, p2, steps=24):
    """Quadratic bezier sample points."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def gift(cv, x, y, w, h, body, ribbon):
    cv.rect(x, y, w, h, INK)
    cv.rect(x + 3, y + 3, w - 6, h - 6, body)
    cv.rect(x - 4, y - 12, w + 8, 16, INK)
    cv.rect(x - 1, y - 9, w + 2, 10, body)
    cv.rect(x + w / 2 - 6, y - 12, 12, h + 12, ribbon)
    cv.ellipse(x + w / 2 - 13, y - 20, 13, 8, ribbon)
    cv.ellipse(x + w / 2 + 13, y - 20, 13, 8, ribbon)


def bell(cv, x, y, r=11):
    cv.ellipse(x, y, r + 2.5, r + 2.5, INK)
    cv.ellipse(x, y, r, r, GOLD)
    cv.ellipse(x - r * 0.35, y - r * 0.4, r * 0.32, r * 0.32, (255, 232, 160))
    cv.line((x - r * 0.6, y + r * 0.45), (x + r * 0.6, y + r * 0.45), 3.5, INK)


def draw():
    cv = Canvas()

    # --- sky, moon, stars -------------------------------------------------
    cv.vgradient(0, 1024, SKY_TOP, SKY_LOW)
    stars = [(70, 70), (180, 150), (300, 60), (430, 110), (560, 55),
             (660, 140), (760, 70), (880, 180), (960, 60), (520, 190),
             (240, 240), (60, 300), (940, 300), (700, 250), (380, 200),
             (120, 420), (980, 430), (840, 120), (40, 180), (610, 300)]
    for i, (sx, sy) in enumerate(stars):
        r = 3.2 if i % 3 else 4.6
        cv.ellipse(sx, sy, r, r, STAR)
        if i % 4 == 0:
            cv.line((sx - 11, sy), (sx + 11, sy), 2.4, STAR)
            cv.line((sx, sy - 11), (sx, sy + 11), 2.4, STAR)
    # crescent moon, top left
    cv.ellipse(128, 118, 58, 58, MOON)
    cv.ellipse(160, 100, 50, 50, (26, 42, 84))

    # --- distant rooftops --------------------------------------------------
    cv.polygon([(0, 700), (150, 640), (320, 700), (470, 648), (640, 700),
                (800, 642), (1024, 700), (1024, 1024), (0, 1024)], ROOF_FAR)
    for wx, wy in [(90, 730), (250, 742), (520, 736), (700, 744), (905, 732)]:
        cv.rect(wx, wy, 30, 40, WINDOW, alpha=200)

    # --- main rooftop snow platform ---------------------------------------
    cv.polygon([(0, 806), (1024, 776), (1024, 1024), (0, 1024)], SNOW_SHADE)
    cv.polygon([(0, 806), (1024, 776), (1024, 852), (0, 884)], SNOW)
    cv.polyline([(0, 806), (1024, 776)], 7, INK)
    # house wall strip with warm windows, bottom edge
    cv.rect(0, 884, 1024, 140, (74, 58, 78))
    for wx in (96, 812):
        cv.rect(wx, 916, 96, 84, INK)
        cv.rect(wx + 7, 923, 82, 70, WINDOW)
        cv.line((wx + 48, 923), (wx + 48, 993), 6, INK)
        cv.line((wx + 7, 958), (wx + 89, 958), 6, INK)
        cv.ellipse(wx + 48, 916, 58, 13, SNOW)
    # garland lights strung along the top of the wall, sagging wire + bulbs
    bulb_cols = [NOSE_RED, GOLD, GREEN, TEAL_GIFT]
    wire = []
    for i in range(33):
        wx = i * 32
        wire.append((wx, 892 + (14 if i % 2 else 0)))
    cv.polyline(wire, 3.5, INK)
    for i in range(16):
        bx = 32 + i * 64
        cv.ellipse(bx, 912, 8, 11, bulb_cols[i % 4])
    # footprints in the snow, wandering up to Santa
    for fx, fy in [(470, 852), (512, 838), (548, 856), (584, 842)]:
        cv.rot_ellipse(fx, fy, 15, 7, -18, SNOW_SHADE)

    # --- chimney (left hammock anchor) ------------------------------------
    cv.rect(96, 392, 118, 420, INK)
    cv.rect(103, 399, 104, 406, BRICK)
    for row in range(9):
        yy = 438 + row * 42
        cv.line((103, yy), (207, yy), 4, BRICK_DARK)
        off = 26 if row % 2 else 0
        for bx in (130 + off, 182 - off):
            cv.line((bx, yy - 40), (bx, yy), 4, BRICK_DARK)
    cv.rect(84, 362, 142, 38, INK)
    cv.rect(91, 369, 128, 24, BRICK_DARK)
    cv.ellipse(155, 362, 82, 20, SNOW)
    # (no chimney smoke: it only ever fought the Zzz for attention)

    # soft shadows on the snow
    cv.ellipse(845, 838, 190, 26, SHADOW, alpha=110)
    cv.ellipse(618, 892, 92, 18, SHADOW, alpha=110)
    cv.ellipse(352, 884, 78, 16, SHADOW, alpha=110)

    # --- sleigh (right, loaded and waiting) -------------------------------
    # runners
    cv.polyline(curve((700, 812), (820, 848), (968, 820)), 13, GOLD_DARK)
    cv.polyline(curve((700, 812), (820, 848), (968, 820)), 7, GOLD)
    cv.arc(706, 796, 26, 26, 90, 300, 11, GOLD_DARK)
    cv.line((770, 800), (786, 742), 11, GOLD_DARK)
    cv.line((920, 806), (906, 742), 11, GOLD_DARK)
    # toy sack + gifts piled high enough to clear the sleigh's back
    cv.ellipse(896, 536, 56, 44, INK)
    cv.ellipse(896, 536, 50, 38, SANTA_RED)
    cv.arc(896, 528, 36, 24, 200, 340, 7, SANTA_DARK)
    gift(cv, 822, 500, 92, 82, TEAL_GIFT, GOLD)
    gift(cv, 918, 540, 74, 68, PURPLE_GIFT, HAMMOCK_STRIPE)
    gift(cv, 752, 548, 68, 60, GREEN, NOSE_RED)
    # sleigh body with curled front (front faces left, toward reindeer)
    body = [(726, 648), (760, 716), (820, 756), (940, 756), (982, 700),
            (986, 612), (940, 580), (800, 580), (742, 606)]
    cv.polygon(body, INK)
    inner = [(738, 650), (768, 706), (824, 744), (934, 744), (970, 696),
             (973, 620), (934, 593), (806, 593), (754, 614)]
    cv.polygon(inner, SLEIGH_RED)
    cv.polyline(curve((754, 614), (860, 588), (973, 620)), 10, GOLD)
    cv.arc(858, 676, 52, 34, 0, 360, 7, GOLD)
    cv.arc(858, 676, 30, 19, 0, 360, 6, SLEIGH_DARK)
    bell(cv, 748, 640, 12)
    bell(cv, 968, 646, 12)
    # tall curled prow at the front: this is what the hammock is tied to
    cv.arc(738, 572, 34, 40, 60, 380, 15, GOLD_DARK)
    cv.arc(738, 572, 34, 40, 60, 380, 8, GOLD)
    cv.ellipse(738, 572, 10, 10, GOLD_DARK)

    # --- hammock -----------------------------------------------------------
    # Deep sagging sling so the fabric reads below the body, gathered to a
    # point at each end: chimney on the left, sleigh prow on the right.
    left_anchor = (212, 452)
    right_anchor = (738, 556)          # tied to the sleigh's curled prow
    left_gather = (242, 524)
    right_gather = (724, 538)
    for t in (-32, -11, 11, 32):
        cv.line(left_anchor, (left_gather[0] + 16, left_gather[1] + t),
                5, WOOD)
        cv.line(right_anchor, (right_gather[0] - 16, right_gather[1] + t),
                5, WOOD)
    cv.ellipse(left_anchor[0], left_anchor[1], 13, 13, GOLD_DARK)
    cv.ellipse(right_anchor[0], right_anchor[1], 12, 12, GOLD_DARK)
    # Fabric: bezier control points sit far below the visible sag (the
    # curve midpoint is halfway to the control point), so push them deep
    # to get a sling that hangs well below the belly.
    top_edge = curve(left_gather, (483, 660), right_gather, 28)
    bot_edge = curve(right_gather, (483, 930), left_gather, 28)
    cv.polygon(top_edge + bot_edge, INK)
    top_in = curve((254, 534), (483, 664), (712, 548), 28)
    bot_in = curve((712, 548), (483, 908), (254, 534), 28)
    cv.polygon(top_in + bot_in, HAMMOCK)
    # woven stripes following the sag, visible in the band below the belly
    for drop, col in [(70, HAMMOCK_STRIPE), (140, HAMMOCK_DARK),
                      (210, HAMMOCK_STRIPE)]:
        stripe = curve((286, 566 + drop * 0.3), (483, 664 + drop),
                       (680, 580 + drop * 0.3), 24)
        cv.polyline(stripe, 11, col, alpha=215)

    # --- reindeer ----------------------------------------------------------
    # far legs (darker, behind body)
    cv.line((430, 618), (414, 706), 34, FUR_DARK)
    cv.ellipse(410, 716, 24, 15, INK)
    cv.line((618, 612), (640, 700), 36, FUR_DARK)
    cv.ellipse(646, 710, 25, 15, INK)
    # tail
    cv.rot_ellipse(712, 516, 34, 20, -38, INK)
    cv.rot_ellipse(710, 514, 28, 15, -38, CREAM)
    # body, riding high in the sling so the fabric shows underneath
    cv.rot_ellipse(500, 538, 208, 96, -4, INK)
    cv.rot_ellipse(500, 538, 200, 88, -4, FUR)
    cv.rot_ellipse(512, 574, 150, 56, -4, CREAM)      # belly
    # spots on the flank
    for sx, sy, sr in [(586, 504, 15), (632, 530, 11), (548, 488, 10)]:
        cv.ellipse(sx, sy, sr, sr * 0.72, FUR_LIGHT, alpha=190)
    # puffy pillow squashed under his head, corner tufts and all
    cv.rot_ellipse(296, 544, 84, 42, -10, INK)
    cv.rot_ellipse(296, 544, 77, 36, -10, (252, 246, 232))
    cv.ellipse(222, 560, 17, 15, (252, 246, 232))
    cv.ellipse(368, 524, 17, 15, (252, 246, 232))
    cv.polyline(curve((240, 566), (296, 584), (352, 552), 16), 6,
                (226, 204, 172))
    # one hind leg kicked up over the edge, hoof in the air
    cv.polyline([(648, 566), (706, 520), (742, 548)], 36, FUR)
    cv.polyline([(648, 566), (706, 520), (742, 548)], 36, FUR)
    cv.rot_ellipse(752, 556, 27, 17, 32, INK)
    # neck + head (big, chibi)
    cv.rot_ellipse(356, 520, 78, 62, 24, FUR)
    cv.ellipse(296, 478, 92, 86, INK)
    cv.ellipse(296, 478, 85, 79, FUR)
    # far antler + near antler
    cv.polyline([(268, 412), (238, 340), (214, 282)], 15, ANTLER)
    cv.polyline([(244, 356), (196, 330)], 11, ANTLER)
    cv.polyline([(228, 308), (188, 300)], 10, ANTLER)
    cv.polyline([(336, 408), (372, 330), (404, 268)], 16, ANTLER)
    cv.polyline([(364, 348), (420, 322)], 12, ANTLER)
    cv.polyline([(388, 300), (442, 292)], 11, ANTLER)
    cv.polyline([(356, 372), (318, 336)], 11, ANTLER)
    # ear flopped sideways
    cv.rot_ellipse(384, 462, 42, 19, 38, INK)
    cv.rot_ellipse(384, 462, 36, 14, 38, FUR_DARK)
    cv.rot_ellipse(386, 464, 22, 8, 38, BLUSH)
    # muzzle + shiny red nose
    cv.rot_ellipse(240, 522, 54, 40, 10, INK)
    cv.rot_ellipse(240, 522, 48, 34, 10, FUR_LIGHT)
    cv.ellipse(198, 508, 21, 19, INK)
    cv.ellipse(198, 508, 17, 15, NOSE_RED)
    cv.ellipse(192, 501, 6, 5, (255, 190, 190))
    cv.arc(238, 536, 20, 12, 15, 130, 5, INK)          # sleepy smile
    # closed eye + relaxed brow + blush
    cv.arc(302, 478, 26, 17, 15, 165, 7, INK)
    cv.arc(304, 452, 24, 12, 195, 330, 6, FUR_DARK)
    cv.ellipse(330, 522, 21, 13, BLUSH, alpha=200)
    # Santa hat worn as a nightcap, tip flopped down beside his cheek
    cv.polygon([(230, 440), (262, 388), (318, 362), (376, 388),
                (416, 448), (432, 522), (404, 534), (374, 462),
                (336, 424), (282, 436), (244, 452)], SANTA_RED)
    cv.polyline([(230, 440), (262, 388), (318, 362), (376, 388),
                 (416, 448), (432, 522)], 7, INK)
    # fluffy brim as a band following the forehead, not a flat ellipse
    cv.polyline(curve((226, 452), (298, 420), (374, 446), 20), 34, INK)
    cv.polyline(curve((226, 452), (298, 420), (374, 446), 20), 25, BEARD)
    cv.ellipse(424, 544, 26, 26, INK)
    cv.ellipse(424, 544, 21, 21, BEARD)               # pompom by his cheek

    # hammock front lip across the lower belly (he is IN it, not on it);
    # deep control point again, so the lip hangs to about y=735 mid-span
    lip_top = curve((316, 584), (499, 668), (682, 580), 24)
    lip_bot = curve((682, 580), (499, 896), (316, 584), 24)
    cv.polygon(lip_top + lip_bot, HAMMOCK_DARK)
    cv.polyline(lip_top, 8, INK)
    cv.polyline(curve((344, 620), (499, 764), (654, 616), 24), 10,
                HAMMOCK_STRIPE, alpha=220)
    cv.polyline(curve((372, 652), (499, 836), (626, 648), 24), 10,
                HAMMOCK, alpha=220)

    # near legs dangling over the front lip, hooves swinging free
    cv.line((400, 616), (382, 726), 38, FUR)
    cv.ellipse(378, 738, 27, 16, INK)
    cv.line((542, 620), (552, 720), 40, FUR)
    cv.ellipse(558, 732, 28, 17, INK)

    # harness: one strap on (with bells), rein dangling unhitched
    cv.polygon([(448, 464), (492, 456), (542, 634), (498, 644)], LEATHER)
    cv.polyline([(448, 464), (492, 456), (542, 634), (498, 644),
                 (448, 464)], 5, INK)
    bell(cv, 480, 526, 13)
    bell(cv, 502, 584, 13)
    # dangling strap + buckle, swinging free below the hammock, left of Santa
    cv.polyline(curve((510, 642), (468, 714), (478, 778)), 15, LEATHER)
    cv.rect(456, 772, 44, 36, INK)
    cv.rect(460, 776, 36, 28, GOLD_DARK)
    cv.rect(469, 784, 18, 12, SNOW)
    # loose rein trailing across the snow toward the sleigh
    cv.polyline(curve((498, 796), (620, 830), (742, 792), 24), 7, LEATHER)

    # --- alarm clock ringing ignored, on the snow -------------------------
    cx, cy = 352, 812
    cv.line((cx - 34, cy + 52), (cx - 46, cy + 76), 9, INK)
    cv.line((cx + 34, cy + 52), (cx + 46, cy + 76), 9, INK)
    cv.ellipse(cx - 44, cy - 58, 24, 18, GOLD_DARK)   # bells
    cv.ellipse(cx + 44, cy - 58, 24, 18, GOLD_DARK)
    cv.line((cx - 30, cy - 44), (cx - 14, cy - 30), 8, INK)
    cv.line((cx + 30, cy - 44), (cx + 14, cy - 30), 8, INK)
    cv.ellipse(cx, cy, 66, 66, INK)
    cv.ellipse(cx, cy, 58, 58, SLEIGH_RED)
    cv.ellipse(cx, cy, 47, 47, (252, 248, 236))
    for k in range(12):                               # ticks, no numerals
        a = math.radians(k * 30)
        cv.line((cx + 38 * math.cos(a), cy + 38 * math.sin(a)),
                (cx + 44 * math.cos(a), cy + 44 * math.sin(a)), 4, INK)
    cv.line((cx, cy), (cx, cy - 34), 7, INK)          # minute hand up
    cv.line((cx, cy), (cx + 24, cy + 10), 8, INK)     # hour hand
    cv.ellipse(cx, cy, 7, 7, SLEIGH_RED)
    for rr in (86, 108):                              # ringing arcs
        cv.arc(cx, cy, rr, rr, 205, 255, 6, GOLD)
        cv.arc(cx, cy, rr, rr, 285, 335, 6, GOLD)

    # --- Santa, tapping his foot, pocket watch out ------------------------
    sx = 622
    # legs: one planted, one toe tapping raised
    cv.line((sx - 26, 806), (sx - 34, 872), 34, SANTA_DARK)
    cv.rot_ellipse(sx - 44, 884, 34, 15, 0, BOOT)
    cv.line((sx + 30, 806), (sx + 58, 852), 34, SANTA_DARK)
    cv.rot_ellipse(sx + 78, 856, 32, 14, -24, BOOT)   # tapping toe
    for rr in (30, 48):                               # tap motion arcs
        cv.arc(sx + 92, 884, rr, rr * 0.5, 200, 320, 5, SNOW_SHADE)
    # coat belly
    cv.ellipse(sx, 742, 76, 92, INK)
    cv.ellipse(sx, 742, 69, 85, SANTA_RED)
    cv.rect(sx - 57, 772, 114, 30, BOOT)              # belt, inside coat edge
    cv.rect(sx - 20, 768, 40, 38, GOLD)               # buckle
    cv.rect(sx - 11, 777, 22, 20, BOOT)
    cv.line((sx, 672), (sx, 772), 12, BEARD)          # coat trim
    # arm on hip (left), arm holding watch up (right)
    cv.polyline([(sx - 62, 706), (sx - 104, 756), (sx - 66, 788)], 34,
                SANTA_RED)
    cv.ellipse(sx - 62, 790, 17, 17, SKIN)
    cv.polyline([(sx + 62, 700), (sx + 112, 724), (sx + 118, 676)], 34,
                SANTA_RED)
    cv.ellipse(sx + 118, 668, 17, 17, SKIN)
    # pocket watch dangling from his hand on a chain
    cv.polyline(curve((sx + 118, 676), (sx + 128, 716), (sx + 116, 744)),
                4, GOLD_DARK)
    cv.ellipse(sx + 116, 762, 26, 26, INK)
    cv.ellipse(sx + 116, 762, 21, 21, GOLD)
    cv.ellipse(sx + 116, 762, 15, 15, (252, 248, 236))
    cv.line((sx + 116, 762), (sx + 116, 750), 4, INK)
    cv.line((sx + 116, 762), (sx + 125, 766), 4, INK)
    # head, beard, hat (he is hatless: the reindeer has it)
    cv.ellipse(sx, 648, 54, 50, INK)
    cv.ellipse(sx, 648, 48, 44, SKIN)
    cv.ellipse(sx, 700, 56, 52, BEARD)                # beard mass
    cv.polygon([(sx - 52, 664), (sx + 52, 664), (sx + 30, 752),
                (sx, 768), (sx - 30, 752)], BEARD)
    cv.ellipse(sx - 30, 640, 20, 12, BEARD)           # side hair
    cv.ellipse(sx + 30, 640, 20, 12, BEARD)
    cv.ellipse(sx, 616, 40, 22, BEARD)                # bald-top hair ring
    cv.ellipse(sx, 612, 30, 17, SKIN)
    cv.ellipse(sx, 656, 13, 11, (240, 150, 130))      # nose
    cv.ellipse(sx - 20, 638, 6, 8, INK)               # eyes glancing up-left
    cv.ellipse(sx + 18, 638, 6, 8, INK)
    cv.arc(sx - 20, 624, 14, 8, 200, 330, 6, BEARD)   # raised brows
    cv.arc(sx + 18, 624, 14, 8, 210, 340, 6, BEARD)
    cv.arc(sx, 692, 16, 9, 200, 340, 5, (170, 110, 100))  # flat unimpressed mouth
    cv.ellipse(sx - 36, 660, 12, 8, BLUSH, alpha=170)
    cv.ellipse(sx + 36, 660, 12, 8, BLUSH, alpha=170)

    # --- Zzz drifting up from the reindeer's head --------------------------
    def zee(x, y, s, width):
        cv.polyline([(x, y), (x + s, y), (x, y + s), (x + s, y + s)],
                    width, ZEE)
    zee(208, 384, 34, 11)
    zee(158, 300, 48, 14)
    zee(96, 196, 66, 18)

    # --- falling snow -------------------------------------------------------
    flakes = [(60, 520, 5), (180, 620, 4), (420, 300, 5), (540, 420, 4),
              (660, 330, 5), (800, 420, 4), (930, 500, 5), (300, 700, 4),
              (90, 740, 4), (980, 660, 4), (500, 150, 4), (740, 180, 5),
              (240, 120, 4), (880, 90, 4), (40, 640, 5), (620, 540, 4)]
    for fx, fy, fr in flakes:
        cv.ellipse(fx, fy, fr, fr, (255, 255, 255), alpha=225)

    return cv


def downscale(buf):
    """2x box downscale from W x H to SIZE x SIZE, returns raw RGB bytes."""
    out = bytearray(SIZE * SIZE * 3)
    row = W * 3
    for y in range(SIZE):
        src = y * 2 * row
        dst = y * SIZE * 3
        for x in range(SIZE):
            i = src + x * 6
            j = dst + x * 3
            out[j] = (buf[i] + buf[i + 3] + buf[i + row] +
                      buf[i + row + 3]) >> 2
            out[j + 1] = (buf[i + 1] + buf[i + 4] + buf[i + row + 1] +
                          buf[i + row + 4]) >> 2
            out[j + 2] = (buf[i + 2] + buf[i + 5] + buf[i + row + 2] +
                          buf[i + row + 5]) >> 2
    return bytes(out)


def encode_png(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            chunk(b"IEND", b""))


def main():
    out_path = (sys.argv[1] if len(sys.argv) > 1
                else os.environ.get("OUTPUT_PATH", "/output/entry.png"))
    png = encode_png(downscale(draw().buf))
    parent = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(parent, exist_ok=True)
    with open(out_path, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    main()
