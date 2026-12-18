"""World's Worst Alarm Clock: Wake the Cat.

One caption-free picture, drawn with the standard library only.
The gag is a single instantly readable contrast: a tiny alarm
clock is being used as a pillow by a giant orange cat. The clock
rings, sweats, screams and shoves with both arms; the cat, one
paw draped over a bell to muffle it, sleeps on in total bliss.

The scene is rendered at twice its final size and box-downscaled
for smooth edges, then encoded as a 1024x1024 PNG by hand with
zlib -- no imaging library is available in the grading sandbox.
There is deliberately no text, letter or numeral anywhere in the
picture: the clock face carries hands and a face, never digits.
"""

import math
import struct
import zlib
from pathlib import Path

# Final size is fixed by the gate; SS is the supersampling factor
# that buys anti-aliased edges without any external renderer.
SIZE = 1024
SS = 2
W = SIZE * SS

# A warm, limited palette keeps silhouettes readable at a glance:
# cream wall, teal rug, blue blanket, orange cat, red clock.
CREAM_TOP = (250, 233, 199)
CREAM_LOW = (244, 211, 160)
FLOOR = (214, 154, 92)
RUG = (42, 157, 143)
RUG_EDGE = (27, 110, 100)
BLANKET = (91, 127, 184)
BLANKET_DARK = (65, 95, 146)
CAT = (245, 141, 44)
CAT_DARK = (199, 98, 24)
CAT_CREAM = (255, 224, 178)
PINK = (244, 143, 160)
INK = (58, 38, 30)
CLOCK_RED = (214, 48, 49)
CLOCK_DARK = (158, 28, 32)
FACE = (255, 248, 230)
GOLD = (250, 190, 60)
GOLD_DARK = (205, 142, 28)
SWEAT = (84, 172, 224)
WHITE = (255, 255, 255)

# The framebuffer is a flat RGB bytearray at supersampled size.
buf = bytearray(W * W * 3)


def put(x, y, color):
    """Write one supersampled pixel, clipping outside the canvas."""
    if 0 <= x < W and 0 <= y < W:
        i = (y * W + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = color


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    """Fill a possibly rotated ellipse given in final-size units.

    Each row solves the ellipse equation as a quadratic in x and
    fills the whole span with one slice assignment, which keeps
    the big shapes fast enough in pure Python.
    """
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    reach = int(max(rx, ry)) + 2
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    # u = (dx*c + dy*s)/rx, v = (-dx*s + dy*c)/ry, u^2 + v^2 <= 1
    # expands to a*dx^2 + b*dx + c <= 0 for each row's dy.
    a = (cos_r / rx) ** 2 + (sin_r / ry) ** 2
    pixel = bytes(color)
    for y in range(max(0, int(cy) - reach), min(W, int(cy) + reach + 1)):
        dy = y - cy
        b = 2 * dy * cos_r * sin_r * (1 / rx ** 2 - 1 / ry ** 2)
        c = (dy * sin_r / rx) ** 2 + (dy * cos_r / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        x_lo = max(0, int(cx + (-b - root) / (2 * a)))
        x_hi = min(W - 1, int(cx + (-b + root) / (2 * a)))
        if x_hi >= x_lo:
            start = (y * W + x_lo) * 3
            buf[start:start + (x_hi - x_lo + 1) * 3] = pixel * (x_hi - x_lo + 1)


def ring_ellipse(cx, cy, rx, ry, width, color, rot=0.0,
                 start=0.0, end=2 * math.pi):
    """Stroke an elliptical arc -- closed eyes, smiles, motion."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    width *= SS
    reach = int(max(rx, ry) + width) + 2
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    for y in range(int(cy) - reach, int(cy) + reach + 1):
        for x in range(int(cx) - reach, int(cx) + reach + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cos_r + dy * sin_r) / rx
            v = (-dx * sin_r + dy * cos_r) / ry
            d = math.sqrt(u * u + v * v)
            if abs(d - 1.0) * min(rx, ry) <= width / 2:
                angle = math.atan2(v, u) % (2 * math.pi)
                if start <= angle <= end:
                    put(x, y, color)


def capsule(x1, y1, x2, y2, width, color):
    """Draw a thick round-ended line: limbs, whiskers, stripes."""
    x1, y1, x2, y2 = x1 * SS, y1 * SS, x2 * SS, y2 * SS
    r = width * SS / 2
    min_x, max_x = int(min(x1, x2) - r - 2), int(max(x1, x2) + r + 2)
    min_y, max_y = int(min(y1, y2) - r - 2), int(max(y1, y2) + r + 2)
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy or 1.0
    for y in range(min_y, max_y + 1):
        for x in range(min_x, max_x + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length_sq))
            px, py = x1 + t * dx, y1 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                put(x, y, color)


def polygon(points, color):
    """Fill a polygon by scanline parity: ears, nose, shoes."""
    pts = [(x * SS, y * SS) for x, y in points]
    min_y = int(min(p[1] for p in pts))
    max_y = int(max(p[1] for p in pts))
    for y in range(min_y, max_y + 1):
        nodes = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            for x in range(int(a), int(b) + 1):
                put(x, y, color)


def outlined_ellipse(cx, cy, rx, ry, color, rot=0.0, edge=INK, grow=7):
    """An ellipse with a dark rim, drawn as a larger shape behind."""
    ellipse(cx, cy, rx + grow, ry + grow, edge, rot)
    ellipse(cx, cy, rx, ry, color, rot)


def draw_room():
    """Warm wall, floorboards and a rug: a stage, not clutter."""
    for y in range(W):
        t = y / W
        row = tuple(int(CREAM_TOP[i] + (CREAM_LOW[i] - CREAM_TOP[i]) * t)
                    for i in range(3))
        start = y * W * 3
        buf[start:start + W * 3] = bytes(row) * W
    # Floor band across the bottom, then the rug the pair sits on.
    for y in range(int(790 * SS), W):
        start = y * W * 3
        buf[start:start + W * 3] = bytes(FLOOR) * W
    outlined_ellipse(512, 845, 445, 118, RUG, edge=RUG_EDGE, grow=10)
    ring_ellipse(512, 845, 380, 88, 7, RUG_EDGE)
    # The blanket is the cat's bed; its fold line sells softness.
    outlined_ellipse(575, 735, 405, 165, BLANKET, edge=BLANKET_DARK, grow=9)
    ring_ellipse(575, 745, 330, 118, 8, BLANKET_DARK,
                 start=0.15 * math.pi, end=0.85 * math.pi)


def draw_clock():
    """The hopeless hero, drawn before the cat squashes it.

    Everything about it strains: bells shaking with motion arcs,
    bulging eyes fixed on the cat, an open screaming mouth, sweat
    flying, arms shoving, legs kicking at empty air.
    """
    cx, cy = 262, 648
    # Legs first, kicking out from under the body, shoes flailing.
    capsule(cx - 70, cy + 105, cx - 128, cy + 168, 26, INK)
    capsule(cx + 62, cy + 108, cx + 118, cy + 160, 26, INK)
    outlined_ellipse(cx - 142, cy + 176, 42, 24, CLOCK_RED, rot=0.5)
    outlined_ellipse(cx + 132, cy + 168, 42, 24, CLOCK_RED, rot=-0.4)
    # Bells on stalks, tilted as if rattling; the right bell is
    # the one the cat's paw will shortly muffle.
    capsule(cx - 62, cy - 108, cx - 108, cy - 158, 20, INK)
    capsule(cx + 62, cy - 108, cx + 112, cy - 152, 20, INK)
    outlined_ellipse(cx - 128, cy - 172, 62, 44, GOLD, rot=-0.55, edge=GOLD_DARK)
    outlined_ellipse(cx + 134, cy - 166, 62, 44, GOLD, rot=0.55, edge=GOLD_DARK)
    # The hammer between the bells, caught mid-swing.
    capsule(cx, cy - 118, cx + 34, cy - 186, 16, INK)
    ellipse(cx + 40, cy - 192, 20, 20, CLOCK_DARK)
    # Motion arcs around both bells: ringing you can see.
    for r in (86, 112):
        ring_ellipse(cx - 128, cy - 172, r, r * 0.78, 9, CLOCK_DARK,
                     start=0.65 * math.pi, end=1.35 * math.pi)
        ring_ellipse(cx + 134, cy - 166, r, r * 0.78, 9, CLOCK_DARK,
                     start=-0.35 * math.pi, end=0.35 * math.pi)
    # Body and face; the rim is thick so the clock reads as an
    # object being crushed, not a flat circle.
    outlined_ellipse(cx, cy, 138, 138, CLOCK_RED, edge=CLOCK_DARK, grow=8)
    ellipse(cx, cy, 112, 112, FACE)
    ring_ellipse(cx, cy, 112, 112, 6, INK)
    # Hands point at a hopeless hour; no numerals, by design.
    capsule(cx, cy + 6, cx - 8, cy - 62, 15, INK)
    capsule(cx, cy + 6, cx + 58, cy + 34, 15, INK)
    ellipse(cx, cy + 6, 13, 13, CLOCK_RED)
    # Bulging eyes stare up-right at the cat; brows are pure panic.
    for ex in (cx - 44, cx + 40):
        outlined_ellipse(ex, cy - 38, 27, 32, WHITE, grow=5)
        ellipse(ex + 9, cy - 46, 11, 13, INK)
        ellipse(ex + 13, cy - 51, 4, 5, WHITE)
    capsule(cx - 72, cy - 82, cx - 22, cy - 66, 11, INK)
    capsule(cx + 68, cy - 84, cx + 20, cy - 66, 11, INK)
    # Open screaming mouth below the hands, tongue and all.
    outlined_ellipse(cx - 2, cy + 66, 34, 42, (120, 30, 40), grow=5)
    ellipse(cx - 2, cy + 84, 22, 20, PINK)
    # Sweat drops flying off in every direction it can manage.
    for sx, sy, tilt in ((cx - 168, cy - 60, -0.6), (cx - 150, cy + 30, -0.9),
                         (cx + 160, cy - 96, 0.6), (cx - 96, cy - 150, -0.3)):
        ellipse(sx, sy, 15, 24, SWEAT, rot=tilt)
        ellipse(sx - 4, sy - 7, 5, 8, WHITE, rot=tilt)
    # Left arm waves for help; right arm shoves at the cat. The
    # shove is drawn now and the cat's cheek will overlap its hand,
    # which is exactly how well the shoving is going.
    capsule(cx - 128, cy + 30, cx - 196, cy - 42, 24, INK)
    outlined_ellipse(cx - 204, cy - 58, 30, 30, WHITE, grow=5)
    capsule(cx + 126, cy + 6, cx + 212, cy - 66, 24, INK)
    outlined_ellipse(cx + 222, cy - 76, 30, 30, WHITE, grow=5)


def draw_cat():
    """The immovable object: a giant orange cat, deeply asleep.

    Its head rests on the clock, one paw muffles a bell, and its
    whole body says the ringing is somebody else's problem.
    """
    # Tail curls around the right side, tip twitching in a dream.
    capsule(880, 700, 948, 560, 74, INK)
    capsule(880, 700, 948, 560, 58, CAT)
    capsule(948, 560, 918, 452, 74, INK)
    capsule(948, 560, 918, 452, 58, CAT)
    for tx, ty in ((936, 600), (946, 520), (930, 462)):
        capsule(tx - 26, ty, tx + 26, ty - 12, 15, CAT_DARK)
    # Body: one huge contented loaf, belly rising in slow sleep.
    outlined_ellipse(648, 612, 318, 224, CAT, rot=-0.06, grow=8)
    ellipse(672, 688, 205, 132, CAT_CREAM, rot=-0.05)
    # Back stripes, curved with the loaf rather than pasted on.
    for sx, sy, tilt in ((700, 428, 0.2), (790, 452, 0.45), (862, 512, 0.7)):
        capsule(sx, sy, sx + 34, sy + 62, 20, CAT_DARK)
    # A hind paw pokes out of the blanket, toes relaxed.
    outlined_ellipse(838, 782, 86, 48, CAT, rot=-0.15, grow=7)
    for toe in (-38, 0, 38):
        capsule(838 + toe, 758, 838 + toe, 788, 8, CAT_DARK)
    # Head, heavy as a sandbag, parked on top of the clock.
    hx, hy = 492, 460
    # Ears first so the head overlaps their bases; one ear flops.
    polygon([(hx - 128, hy - 96), (hx - 168, hy - 212), (hx - 42, hy - 148)], INK)
    polygon([(hx - 122, hy - 104), (hx - 154, hy - 196), (hx - 52, hy - 142)], CAT)
    polygon([(hx - 118, hy - 118), (hx - 138, hy - 176), (hx - 70, hy - 140)], PINK)
    polygon([(hx + 66, hy - 140), (hx + 176, hy - 196), (hx + 150, hy - 76)], INK)
    polygon([(hx + 72, hy - 134), (hx + 162, hy - 182), (hx + 142, hy - 84)], CAT)
    polygon([(hx + 92, hy - 128), (hx + 146, hy - 162), (hx + 132, hy - 100)], PINK)
    outlined_ellipse(hx, hy, 196, 168, CAT, rot=-0.07, grow=8)
    # Forehead stripes and a cream muzzle patch.
    for sx in (-52, 0, 52):
        capsule(hx + sx, hy - 158, hx + sx, hy - 104, 17, CAT_DARK)
    ellipse(hx - 18, hy + 74, 104, 72, CAT_CREAM, rot=-0.05)
    # Closed eyes: two serene downward arcs. This cat is not
    # waking up for anyone, and certainly not for this clock.
    ring_ellipse(hx - 84, hy - 28, 42, 30, 11, INK,
                 start=0.08 * math.pi, end=0.92 * math.pi)
    ring_ellipse(hx + 66, hy - 34, 42, 30, 11, INK,
                 start=0.08 * math.pi, end=0.92 * math.pi)
    # Blush cheeks, a pink nose, and a small satisfied smile with
    # one fang and a bead of drool escaping in deep sleep.
    ellipse(hx - 138, hy + 42, 36, 22, PINK)
    ellipse(hx + 118, hy + 30, 36, 22, PINK)
    polygon([(hx - 34, hy + 34), (hx + 2, hy + 34), (hx - 16, hy + 58)], INK)
    polygon([(hx - 29, hy + 37), (hx - 3, hy + 37), (hx - 16, hy + 54)], PINK)
    ring_ellipse(hx - 40, hy + 52, 26, 20, 9, INK,
                 start=0.05 * math.pi, end=0.95 * math.pi)
    ring_ellipse(hx + 10, hy + 52, 26, 20, 9, INK,
                 start=0.05 * math.pi, end=0.95 * math.pi)
    polygon([(hx + 22, hy + 66), (hx + 40, hy + 62), (hx + 30, hy + 92)], WHITE)
    ellipse(hx - 58, hy + 104, 11, 19, SWEAT, rot=0.25)
    ellipse(hx - 61, hy + 98, 4, 6, WHITE)
    # Whiskers droop, unbothered, on both sides.
    for wy, tilt in ((18, -16), (44, 4), (70, 24)):
        capsule(hx - 120, hy + wy, hx - 228, hy + wy + tilt, 7, INK)
        capsule(hx + 104, hy + wy - 8, hx + 212, hy + wy + tilt - 10, 7, INK)
    # The muffling paw: draped from the body straight over the
    # clock's right bell, toes spread, silencing it by upholstery.
    capsule(600, 652, 432, 542, 96, INK)
    capsule(600, 652, 432, 542, 80, CAT)
    outlined_ellipse(396, 512, 64, 46, CAT, rot=0.5, grow=7)
    for toe in (-34, 0, 34):
        capsule(396 + toe, 482, 386 + toe, 512, 8, CAT_DARK)
    # Sleep bubbles drift up from the nose -- circles, not letters,
    # so the picture stays completely free of text.
    for bx, by, br in ((300, 356, 20), (252, 288, 30), (188, 204, 44)):
        ring_ellipse(bx, by, br, br, 8, SWEAT)
        ellipse(bx - br * 0.35, by - br * 0.35, br * 0.22, br * 0.22, WHITE)


def downscale():
    """Box-average the supersampled buffer to the final 1024 size."""
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            o = (y * SIZE + x) * 3
            n = SS * SS
            out[o], out[o + 1], out[o + 2] = (acc[0] // n, acc[1] // n, acc[2] // n)
    return bytes(out)


def encode_png(rgb):
    """Encode raw RGB rows as a PNG using only zlib and struct."""
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))
    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    draw_room()
    draw_clock()
    draw_cat()
    png = encode_png(downscale())
    if len(png) > 1024 * 1024:
        raise ValueError(f"entry.png is {len(png)} bytes, limit is 1 MiB")
    destination = Path("/output/entry.png")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(png)
    return 0


raise SystemExit(main())
