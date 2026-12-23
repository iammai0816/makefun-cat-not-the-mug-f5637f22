#!/usr/bin/env python3
"""Draw one square picture: a very innocent cat beside a tipped coffee mug.

Pure standard library. The scene is rasterised at twice its final size for
smooth edges, box-downsampled to 1024x1024, and written as a PNG to
/output/entry.png (or ./entry.png when /output is not writable).
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS
pixels = bytearray(W * W * 3)


def blend(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < W:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            pixels[i:i + 3] = bytes(color)
        else:
            for c in range(3):
                pixels[i + c] = int(pixels[i + c] * (1 - alpha) + color[c] * alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    reach = max(rx, ry) + 2
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    for y in range(int(cy - reach), int(cy + reach) + 1):
        for x in range(int(cx - reach), int(cx + reach) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cos_r + dy * sin_r) / rx
            v = (-dx * sin_r + dy * cos_r) / ry
            if u * u + v * v <= 1.0:
                blend(x, y, color, alpha)


def ring(cx, cy, rx, ry, width, color, alpha=1.0, rot=0.0,
         start=0.0, end=math.tau):
    steps = max(24, int(max(rx, ry) * abs(end - start)))
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    for i in range(steps + 1):
        a = start + (end - start) * i / steps
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        ellipse(cx + ex * cos_r - ey * sin_r,
                cy + ex * sin_r + ey * cos_r,
                width / 2, width / 2, color, alpha)


def polygon(points, color, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            for x in range(int(a), int(b) + 1):
                blend(x, y, color, alpha)


def rounded_rect(x, y, w, h, r, color, alpha=1.0):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
             (x + w - r, y + h), (x + r, y + h), (x, y + h - r),
             (x, y + r)], color, alpha)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        ellipse(cx, cy, r, r, color, alpha)


def line(x1, y1, x2, y2, width, color, alpha=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, color, alpha)


def curve(points, width, color, alpha=1.0):
    """Quadratic/cubic Bezier through 3 or 4 control points."""
    steps = 90
    for i in range(steps + 1):
        t = i / steps
        if len(points) == 3:
            (ax, ay), (bx, by), (cx, cy) = points
            x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * bx + t * t * cx
            y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * by + t * t * cy
        else:
            (ax, ay), (bx, by), (cx, cy), (dx, dy) = points
            x = ((1 - t) ** 3 * ax + 3 * (1 - t) ** 2 * t * bx
                 + 3 * (1 - t) * t * t * cx + t ** 3 * dx)
            y = ((1 - t) ** 3 * ay + 3 * (1 - t) ** 2 * t * by
                 + 3 * (1 - t) * t * t * cy + t ** 3 * dy)
        ellipse(x, y, width / 2, width / 2, color, alpha)


def blob(cx, cy, rx, ry, wobble, color, alpha=1.0, phase=0.0):
    pts = []
    for i in range(72):
        a = math.tau * i / 72
        r = 1 + wobble * math.sin(3 * a + phase) + wobble * 0.6 * math.sin(5 * a)
        pts.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)))
    polygon(pts, color, alpha)


# A tiny 5x7 bitmap font, only the letters the sticky note needs.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    " ": ["....."] * 7,
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
}


def text(s, cx, cy, scale, color, rot=0.0):
    width = len(s) * 6 * scale - scale
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    for n, ch in enumerate(s):
        for row, line_bits in enumerate(FONT[ch]):
            for col, bit in enumerate(line_bits):
                if bit == "#":
                    lx = -width / 2 + (n * 6 + col) * scale
                    ly = -3.5 * scale + row * scale
                    ellipse(cx + lx * cos_r - ly * sin_r,
                            cy + lx * sin_r + ly * cos_r,
                            scale * 0.62, scale * 0.62, color)


# Palette
CREAM = (250, 238, 214)
WALL_DARK = (238, 214, 178)
WOOD = (176, 116, 72)
WOOD_DARK = (146, 90, 54)
ORANGE = (243, 156, 66)
ORANGE_DARK = (214, 116, 38)
ORANGE_LIGHT = (252, 196, 116)
WHITE = (255, 250, 240)
PINK = (244, 150, 150)
TEAL = (24, 130, 128)
TEAL_DARK = (16, 96, 98)
RED = (205, 52, 48)
RED_DARK = (158, 34, 36)
COFFEE = (74, 40, 20)
COFFEE_LIGHT = (122, 74, 38)
INK = (52, 38, 30)
GOLD = (250, 196, 64)
GREEN = (58, 148, 82)


def background():
    for y in range(W):
        t = y / W
        color = tuple(int(CREAM[c] * (1 - t) + WALL_DARK[c] * t)
                      for c in range(3))
        pixels[y * W * 3:(y + 1) * W * 3] = bytes(color) * W
    # Sunlit window, top left.
    rounded_rect(48, 52, 252, 300, 18, (255, 252, 238))
    rounded_rect(68, 72, 212, 260, 12, (174, 220, 226))
    ellipse(150, 150, 44, 44, (255, 224, 110))
    blob(205, 150, 58, 24, 0.18, WHITE, 0.9)
    blob(120, 250, 72, 26, 0.18, WHITE, 0.75)
    line(174, 72, 174, 332, 12, (255, 252, 238))
    line(68, 202, 280, 202, 12, (255, 252, 238))
    polygon([(48, 352), (330, 352), (356, 382), (30, 382)], (232, 204, 166))
    # Crooked picture of a fish, knocked askew by... nobody.
    polygon([(742, 84), (946, 58), (968, 238), (762, 268)], (120, 82, 52))
    polygon([(758, 102), (932, 80), (950, 224), (776, 248)], (206, 232, 222))
    ellipse(856, 162, 62, 30, TEAL, rot=-0.12)
    polygon([(908, 160), (942, 132), (940, 196)], TEAL_DARK)
    ellipse(818, 154, 7, 7, WHITE)
    curve([(812, 176), (838, 190), (866, 178)], 5, TEAL_DARK)
    # Table.
    polygon([(0, 692), (1024, 692), (1024, 1024), (0, 1024)], WOOD)
    polygon([(0, 692), (1024, 692), (1024, 722), (0, 722)], (196, 138, 88))
    for y in (790, 880, 968):
        line(0, y, 1024, y - 18, 5, WOOD_DARK, 0.55)
    for x in (150, 430, 700, 920):
        line(x, 726, x - 90, 1024, 4, WOOD_DARK, 0.35)


def sticky_note():
    rot = -0.07
    cx, cy = 700, 150
    pts = []
    for dx, dy in [(-118, -78), (118, -78), (118, 78), (-118, 78)]:
        pts.append((cx + dx * math.cos(rot) - dy * math.sin(rot),
                    cy + dx * math.sin(rot) + dy * math.cos(rot)))
    polygon([(x + 8, y + 10) for x, y in pts], INK, 0.18)
    polygon(pts, (255, 226, 92))
    ellipse(cx, cy - 74, 13, 13, RED)
    ellipse(cx - 4, cy - 78, 4, 4, WHITE, 0.8)
    text("I WAS", cx, cy - 26, 5.5, INK, rot)
    text("ASLEEP!", cx, cy + 34, 5.5, INK, rot)


def coffee_spill():
    # The evidence: a glossy puddle, a stream, droplets, paw prints.
    blob(760, 884, 238, 76, 0.16, COFFEE, phase=0.7)
    blob(742, 872, 196, 54, 0.14, COFFEE_LIGHT, 0.85, phase=2.0)
    blob(700, 862, 120, 30, 0.12, COFFEE, 0.9, phase=4.0)
    curve([(672, 756), (620, 812), (588, 866)], 26, COFFEE)
    curve([(672, 756), (632, 806), (606, 850)], 10, COFFEE_LIGHT)
    for x, y, r in [(548, 902, 13), (512, 856, 9), (958, 812, 12),
                    (986, 884, 16), (884, 958, 11), (620, 946, 10),
                    (470, 930, 8), (1010, 760, 8)]:
        ellipse(x, y, r, r * 0.62, COFFEE)
    ellipse(700, 850, 74, 13, WHITE, 0.28, rot=-0.08)
    ellipse(850, 900, 46, 9, WHITE, 0.22, rot=0.1)
    # Paw prints walking away from the scene, toward one particular cat.
    for x, y, s, rot in [(540, 872, 1.0, 0.5), (492, 916, 0.92, 0.4),
                         (580, 928, 0.85, 0.55), (448, 864, 0.8, 0.35)]:
        ellipse(x, y, 15 * s, 12 * s, COFFEE, 0.92, rot=rot)
        for dx, dy in [(-17, -13), (-6, -19), (6, -19), (17, -12)]:
            ellipse(x + dx * s, y + dy * s, 6 * s, 8 * s, COFFEE, 0.92)


def cat():
    # Soft shadow, then the tail curling round with a coffee-wet tip.
    ellipse(392, 872, 272, 58, INK, 0.20)
    curve([(560, 806), (700, 846), (724, 742), (640, 700)], 62, ORANGE)
    curve([(648, 706), (676, 726), (700, 764)], 58, ORANGE_DARK)
    ellipse(642, 702, 34, 30, COFFEE)
    # Sitting body: a plump pear, haunches, prim front leg.
    blob(392, 660, 196, 218, 0.03, ORANGE, phase=1.2)
    ellipse(252, 790, 104, 92, ORANGE)
    ellipse(532, 790, 104, 92, ORANGE)
    ellipse(392, 690, 118, 168, WHITE)
    for x, y in [(238, 742), (546, 742), (224, 800), (560, 800)]:
        curve([(x - 34, y), (x, y + 18), (x + 34, y)], 13, ORANGE_DARK, 0.8)
    rounded_rect(300, 660, 62, 196, 30, ORANGE)
    ellipse(331, 862, 52, 26, ORANGE_LIGHT)
    for dx in (-18, 0, 18):
        line(331 + dx, 846, 331 + dx, 866, 5, ORANGE_DARK)
    # A coffee paw-print on the white chest. Pure coincidence.
    ellipse(430, 690, 17, 14, COFFEE, 0.9, rot=0.4)
    for dx, dy in [(-19, -15), (-7, -21), (7, -21), (19, -14)]:
        ellipse(430 + dx, 690 + dy, 7, 9, COFFEE, 0.9)
    # Raised right paw, swearing an oath. The pad is brown. Also coincidence.
    curve([(478, 640), (600, 540), (646, 442)], 64, ORANGE)
    curve([(548, 574), (606, 520), (634, 466)], 15, ORANGE_DARK, 0.75)
    ellipse(652, 392, 56, 64, ORANGE_LIGHT, rot=0.25)
    ellipse(652, 410, 27, 31, COFFEE, rot=0.25)
    for dx, dy in [(-35, -35), (-12, -48), (12, -48), (35, -33)]:
        ellipse(652 + dx, 392 + dy, 12, 15, PINK)
    ellipse(652, 408, 17, 20, PINK)
    # Head.
    polygon([(258, 300), (282, 150), (392, 238)], ORANGE)
    polygon([(526, 300), (502, 150), (392, 238)], ORANGE)
    polygon([(286, 272), (300, 190), (362, 240)], PINK)
    polygon([(498, 272), (484, 190), (422, 240)], PINK)
    ellipse(392, 372, 196, 176, ORANGE)
    ellipse(392, 452, 118, 82, WHITE)
    # Forehead and cheek stripes.
    for x, tilt in [(330, -14), (392, 0), (454, 14)]:
        curve([(x, 216), (x + tilt, 252), (x + tilt, 282)], 15, ORANGE_DARK)
    for side in (-1, 1):
        curve([(392 + side * 168, 380), (392 + side * 138, 396),
               (392 + side * 112, 392)], 12, ORANGE_DARK, 0.85)
        curve([(392 + side * 160, 432), (392 + side * 132, 442),
               (392 + side * 110, 436)], 11, ORANGE_DARK, 0.8)
    # Enormous innocent eyes, looking anywhere but at the mug.
    for cx in (318, 466):
        ellipse(cx, 364, 52, 62, WHITE)
        ellipse(cx - 13, 350, 31, 40, GREEN)
        ellipse(cx - 16, 350, 16, 27, INK)
        ellipse(cx - 24, 332, 10, 13, WHITE)
        ellipse(cx - 4, 372, 5, 6, WHITE, 0.9)
        ring(cx, 364, 52, 62, 7, INK, start=math.pi * 1.08, end=math.pi * 1.92)
    # Raised brows, blush, tiny shocked mouth.
    curve([(272, 282), (318, 262), (364, 280)], 10, ORANGE_DARK)
    curve([(420, 280), (466, 262), (512, 282)], 10, ORANGE_DARK)
    ellipse(262, 446, 34, 18, PINK, 0.55)
    ellipse(522, 446, 34, 18, PINK, 0.55)
    polygon([(374, 438), (410, 438), (392, 458)], (226, 96, 104))
    ellipse(392, 486, 17, 21, INK)
    ellipse(392, 494, 10, 10, (226, 96, 104))
    # Whiskers; one has a coffee drop hanging off it.
    for side in (-1, 1):
        for dy, bend in [(-16, -26), (2, -4), (20, 20)]:
            curve([(392 + side * 74, 452 + dy),
                   (392 + side * 150, 448 + dy + bend // 2),
                   (392 + side * 216, 452 + dy + bend)], 5, WHITE, 0.95)
    ellipse(612, 486, 9, 13, COFFEE)
    ellipse(250, 500, 7, 10, COFFEE, 0.9)
    # Collar and bell.
    curve([(292, 532), (392, 572), (492, 532)], 30, TEAL)
    ellipse(392, 574, 25, 25, GOLD)
    line(374, 584, 410, 584, 6, (196, 138, 30))
    ellipse(392, 594, 6, 6, (196, 138, 30))
    # A halo, slightly slipped. It proves nothing.
    ring(398, 138, 104, 30, 17, GOLD, rot=-0.13)
    ring(398, 138, 104, 30, 6, (255, 232, 150), rot=-0.13)


def mug():
    ellipse(806, 842, 178, 38, INK, 0.22)
    # Handle poking up behind the tipped body.
    ring(884, 668, 72, 62, 30, RED_DARK, start=math.pi * 0.95,
         end=math.pi * 2.15)
    # Body lying on its side, mouth facing the cat.
    polygon([(676, 664), (884, 628), (934, 700), (918, 806),
             (700, 824)], RED)
    polygon([(676, 664), (884, 628), (902, 668), (690, 700)], (232, 92, 84))
    polygon([(700, 788), (918, 772), (918, 806), (700, 824)], RED_DARK)
    ellipse(682, 744, 58, 84, (255, 244, 226), rot=0.10)
    ellipse(686, 744, 44, 68, COFFEE, rot=0.10)
    ellipse(672, 716, 18, 30, COFFEE_LIGHT, 0.8, rot=0.2)
    # White paw emblem on the mug. The cat has never seen this mug.
    ellipse(812, 726, 27, 22, WHITE, 0.95, rot=0.3)
    for dx, dy in [(-32, -26), (-11, -36), (12, -36), (32, -24)]:
        ellipse(812 + dx, 726 + dy, 11, 14, WHITE, 0.95)
    # Splashes still in the air.
    for x, y, r in [(628, 646, 10), (596, 694, 8), (654, 600, 7),
                    (934, 596, 9), (968, 656, 7)]:
        ellipse(x, y, r, r * 1.35, COFFEE)
    curve([(760, 560), (726, 516), (762, 472)], 9, WHITE, 0.55)
    curve([(838, 548), (806, 506), (840, 464)], 9, WHITE, 0.45)
    # A spoon, also down. Nobody knows anything.
    curve([(612, 952), (716, 918), (800, 902)], 13, (196, 200, 204))
    ellipse(828, 898, 42, 20, (214, 218, 222), rot=-0.12)
    ellipse(828, 896, 30, 12, COFFEE_LIGHT, 0.75, rot=-0.12)


def finish():
    # Gentle vignette so the eye stays on the accused.
    for y in range(SIZE):
        for x in range(SIZE):
            d = math.hypot(x - 512, y - 512) / 724
            if d > 0.72:
                f = 1 - 0.16 * (d - 0.72) / 0.28
                i = (y * SS * W + x * SS) * 3
                for c in range(3):
                    pixels[i + c] = int(pixels[i + c] * f)
    # Box-downsample SS x SS blocks to the final image.
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            for c in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + c
                    for dx in range(SS):
                        total += pixels[base + dx * 3]
                out[(y * SIZE + x) * 3 + c] = total // (SS * SS)
    return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    background()
    sticky_note()
    coffee_spill()
    cat()
    mug()
    rgb = finish()
    target = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png(target, rgb)
    except OSError:
        target = "entry.png"
        size = write_png(target, rgb)
    print(f"wrote {target}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
