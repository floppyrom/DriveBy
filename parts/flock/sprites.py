"""First sunset's sprites: the big birds, the hawk (level, banked, in its stoop) and its catch."""

import math

from PIL import Image, ImageDraw

SIZES = [(23, True), (21, True), (13, False)]  # near (expanded) .. far: width, soft edge
BANKS = [-0.6, -0.3, 0, 0.3, 0.6]
FLAPS = [55, 18, -30, 18]


def bird_img(w, flap, bank, soft):
    """a bird silhouette w hires pixels wide in a 24 x 21 box, wings at flap, banked: 21 rows of
    12 multicolour values (3: the sprite's colour, 1: $d025)"""
    im = Image.new('L', (96, 84), 0)
    d = ImageDraw.Draw(im)
    cx, cy = 48, 44
    s = w * 4 / 2
    up = math.sin(flap)
    ca, sa = math.cos(bank), math.sin(bank)

    def rot(x, y):
        return (cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca)

    tipy = cy - up * s * 0.75
    midy = cy - up * s * 0.25 + s * 0.08
    for side in (-1, 1):
        d.polygon(
            [
                rot(cx + side * s * 0.12, cy - s * 0.06),
                rot(cx + side * s * 0.55, midy - s * 0.10),
                rot(cx + side * s, tipy),
                rot(cx + side * s * 0.62, midy + s * 0.07),
                rot(cx + side * s * 0.12, cy + s * 0.12),
            ],
            fill=255,
        )
    d.ellipse([cx - s * 0.16, cy - s * 0.10, cx + s * 0.16, cy + s * 0.14], fill=255)
    d.polygon(
        [
            rot(cx - s * 0.08, cy + s * 0.1),
            rot(cx + s * 0.08, cy + s * 0.1),
            rot(cx, cy + s * 0.34),
        ],
        fill=255,
    )
    d.ellipse([cx - s * 0.07, cy - s * 0.2, cx + s * 0.07, cy - s * 0.06], fill=255)
    small = im.resize((24, 21), Image.BOX)
    spr = []
    for y in range(21):
        row = []
        for x in range(12):
            v = max(small.getpixel((2 * x, y)), small.getpixel((2 * x + 1, y)))
            row.append(3 if v > 140 else (1 if (v > 55 and soft) else 0))
        spr.append(row)
    return spr


def mc_bytes(spr):
    out = []
    for row in spr:
        for k in range(3):
            v = 0
            for x in row[4 * k : 4 * k + 4]:
                v = v << 2 | x
            out.append(v)
    return out + [0]


def birds():
    """63 images: size * 20 + bank * 4 + flap (0-59), then the hawk's catch (60-62, hires): the
    stoop in a burst of feathers growing"""
    out = []
    for s, (w, soft) in enumerate(SIZES):
        for b in BANKS:
            for f in FLAPS:
                out += mc_bytes(bird_img(w, math.radians(f), b, soft))
    for f in range(3):
        img = hawk_img(0, 0, 1)
        r = 6 + 2.5 * f
        for k in range(9):
            a = math.radians(40 * k + 17 * f)
            x, y = round(12 + r * math.cos(a)), round(10 + 0.85 * r * math.sin(a))
            for dx in range(2 if k % 3 else 1):
                if 0 <= x + dx < 24 and 0 <= y < 21:
                    img[3 * y + (x + dx) // 8] |= 0x80 >> ((x + dx) & 7)
        out += img
    return bytes(out)


def hawk_img(flap, bank, dive=0.0):
    """the hawk seen from below, 24 x 21 hires: broad wings with 3 finger feathers at each tip, a
    fanned tail, a hooked beak; flap in radians (+: wings up), bank in radians, dive 0-1 (the wings
    swept back into a stoop)"""
    S, W, H = 4, 96, 84
    im = Image.new('L', (W * S, H * S), 0)
    d = ImageDraw.Draw(im)
    cx, cy = W / 2, 40
    up = math.sin(flap)
    span = (0.80 + 0.20 * math.cos(flap)) * (1 - 0.45 * dive)
    ca, sa = math.cos(bank), math.sin(bank)

    def P(x, y):
        return ((cx + x * ca - y * sa) * S, (cy + x * sa + y * ca) * S)

    def wing(side):
        tipdy = -up * 18 + dive * 24
        wristdy = -up * 8 + dive * 12

        def sx(v):
            return side * v * span

        pts = [
            (sx(5), -6),
            (sx(16), -9 + wristdy * 0.6),
            (sx(27), -9 + wristdy),
            (sx(36), -6 + tipdy * 0.7),
        ]
        for k in range(3):
            a = k / 2
            by = -6 + tipdy * (0.9 - 0.4 * a) + 13 * a
            pts += [
                (sx(37 - 2 * a), by),
                (sx(47.5 - 4 * a), by + 0.5),
                (sx(47.5 - 4 * a), by + 4.5),
                (sx(37 - 3 * a), by + 5.5),
            ]
            if k < 2:
                pts += [(sx(35 - 2 * a), by + 7.5)]
        return pts + [
            (sx(33), 13 + wristdy * 0.5),
            (sx(24), 17 + wristdy * 0.3),
            (sx(14), 16),
            (sx(5), 11),
        ]

    for side in (-1, 1):
        d.polygon([P(*p) for p in wing(side)], fill=255)
    d.polygon([P(*p) for p in [(-5, -8), (5, -8), (6, 6), (4, 16), (-4, 16), (-6, 6)]], fill=255)
    tl = 1 - 0.3 * dive
    d.polygon(
        [
            P(*p)
            for p in [
                (-4, 12), (4, 12), (11, 13 + 14 * tl), (6, 16 + 15 * tl), (0, 17 + 15 * tl),
                (-6, 16 + 15 * tl), (-11, 13 + 14 * tl),
            ]
        ],
        fill=255,
    )  # fmt: skip
    d.ellipse([*P(-4.5, -15), *P(4.5, -6)], fill=255)
    d.polygon([P(*p) for p in [(-2, -14), (2, -14), (0, -19)]], fill=255)
    small = im.resize((W, H), Image.LANCZOS).resize((24, 21), Image.BOX)
    out = []
    for y in range(21):
        v = 0
        for x in range(24):
            v = v << 1 | (small.getpixel((x, y)) > 110)
        out += [v >> 16, v >> 8 & 255, v & 255]
    return out + [0]


STOOP = [
    """
#...#......##......#...#
....##.....##.....##....
#..###....####....###..#
...###...######...###...
#..####.########.####..#
...####.########.####...
...####.########.####...
....###.########.###....
....###.########.###....
.....##.########.##.....
.....##..######..##.....
......##.######.##......
......##..####..##......
.......##.####.##.......
........#.####.#........
..........####..........
.........######.........
.........######.........
..........####..........
...........##...........
...........##...........""",
    """
....#......##......#....
#...##.....##.....##...#
...###....####....###...
#...###..######..###...#
....###.########.###....
#...###.########.###...#
....###.########.###....
....###.########.###....
.....##.########.##.....
.....##.########.##.....
......#..######..#......
......##.######.##......
.......#..####..#.......
.......##.####.##.......
........#.####.#........
..........####..........
.........######.........
.........######.........
..........####..........
...........##...........
...........##...........""",
]


def stoop_img(k):
    """the hawk in a stoop (STOOP: hand drawn, 24 x 21 hires), seen from behind as it dives down
    the screen: the head first (at the bottom), the wings folded back beside the body with their
    tips trailing, speed streaks at the sides; k = 0, 1: the wings apart and tucked tight"""
    rows = STOOP[k].strip('\n').split('\n')
    assert len(rows) == 21 and all(len(r) == 24 for r in rows)
    out = []
    for r in rows:
        v = int(r.replace('#', '1').replace('.', '0'), 2)
        out += [v >> 16, v >> 8 & 255, v & 255]
    return out + [0]


def hawk():
    """14 hires images (host.s HAWKP): bank (left, level, right) * 4 + flap, then the stoop"""
    out = []
    for b in (-0.35, 0, 0.35):
        for f in (40, 12, -25, 12):
            out += hawk_img(math.radians(f), b)
    out += stoop_img(0) + stoop_img(1)
    return bytes(out)
