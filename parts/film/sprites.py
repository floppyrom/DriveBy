"""The film's sprite art: images to the VIC's 64-byte sprites, and the generators (sparks, embers,
the 3D jet)."""

import math
import random

import numpy as np


def mc(img):
    """12 x 21 bit pairs (0 transparent, 1 $d025, 2 own, 3 $d026) -> 64 bytes"""
    img = np.asarray(img, np.uint8)
    out = bytearray(64)
    for y in range(21):
        for x in range(12):
            out[y * 3 + x // 4] |= (int(img[y, x]) & 3) << (6 - 2 * (x % 4))
    return bytes(out)


def hires(img):
    """24 x 21 bits -> 64 bytes"""
    img = np.asarray(img, np.uint8)
    out = bytearray(64)
    for y in range(21):
        for x in range(24):
            if img[y, x]:
                out[y * 3 + x // 8] |= 0x80 >> (x % 8)
    return bytes(out)


def blank():
    return np.zeros((21, 12), np.uint8)


def spark(size):
    """a hot spark (multicolour): own colour core, $d025 glow; size 0-2"""
    img = blank()
    pat = {0: ['2'], 1: ['.1.', '121', '.1.'], 2: ['..1..', '.121.', '12221', '.121.', '..1..']}[
        size
    ]
    h, w = len(pat), len(pat[0])
    for y, row in enumerate(pat):
        for x, ch in enumerate(row):
            if ch != '.':
                img[10 - h // 2 + y, 6 - w // 2 + x] = int(ch)
    return img


def ember(k):
    """an ember rising: a small flame shape, frame k of 4"""
    img = blank()
    shapes = [
        ['.2.', '212', '131', '.1.'],
        ['.2.', '.21', '131', '.1.'],
        ['..2', '.22', '131', '.1.'],
        ['.2.', '12.', '131', '.1.'],
    ]
    for y, row in enumerate(shapes[k % 4]):
        for x, ch in enumerate(row):
            if ch != '.':
                img[8 + y, 5 + x] = int(ch)
    return img


def star(k):
    """a star twinkling (hires): frame k of 4, small to a four-pointed glint"""
    img = np.zeros((21, 24), np.uint8)
    pts = [
        [(0, 0)],
        [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)],
        [
            (0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0), (0, -2), (0, 2), (-3, 0),
            (3, 0),
        ],
        [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)],
    ][k % 4]  # fmt: skip
    for dx, dy in pts:
        img[10 + dy, 12 + dx] = 1
    return img


def comet(k):
    """a comet of light (hires, shown X expanded) flying up and right, its head at (11, 3): the
    tail along the HEY picture's speed streaks (0.72 rows a column), thinning to dots, frame k of
    2 (the dots at its end shift)"""
    img = np.zeros((21, 24), np.uint8)
    for i in range(16):
        x, y = 11 - i, int(round(3 + i * 0.72))
        if x < 0 or y > 20:
            break
        if i < 9 or (i + k) % 2 == 0:
            img[y, x] = 1
        if i < 6:
            img[y - 1, x] = 1
        if i < 3:
            img[y + 1, x] = img[y - 2, x] = 1
    return img


def meteor(k):
    """a shooting star (hires, shown X expanded) falling right: the comet upside down, its head at
    (11, 17)"""
    return comet(k)[::-1]


def jet():
    """the attacking jet's silhouette from below, nose left (hires, 24 x 21)"""
    rows = [
        '........................',
        '...............##.......',
        '..............###.......',
        '.............####.......',
        '............#####.......',
        '...........#####........',
        '..........######......##',
        '.....###############.###',
        '..######################',
        '########################',
        '..######################',
        '.....###############.###',
        '..........######......##',
        '...........#####........',
        '............#####.......',
        '.............####.......',
        '..............###.......',
        '...............##.......',
        '........................',
        '........................',
        '........................',
    ]
    return np.array([[ch == '#' for ch in r] for r in rows], np.uint8)


def beacon(k):
    """an aviation beacon (hires) at (12, 10): frame 0 lit with a small glow, frame 1 the lamp
    alone"""
    img = np.zeros((21, 24), np.uint8)
    pts = [(0, 0), (1, 0), (0, 1), (1, 1)]
    if k == 0:
        pts += [(-1, 0), (2, 0), (-1, 1), (2, 1), (0, -1), (1, -1), (0, 2), (1, 2)]
    for dx, dy in pts:
        img[10 + dy, 11 + dx] = 1
    return img


def wave(k):
    """sound waves leaving the siren (hires, shown expanded): two arcs round a centre left of the
    sprite, the full height tall, frame k of 4 further out (the inner one fading to dots last)"""
    img = np.zeros((21, 24), np.uint8)
    for j, r in enumerate((11 + 2 * k, 17 + 2 * k)):
        for a in np.linspace(-1.2, 1.2, 160):
            x, y = int(round(-4 + r * np.cos(a))), int(round(10 + r * 1.05 * np.sin(a)))
            if 0 <= x < 24 and 0 <= y < 21 and (k < 3 or j == 1 or (x + y) % 2):
                img[y, x] = 1
    return img


def rows(art, wide=1, x0=0, y0=0, size=24, ch='#'):
    """a drawing in text (ch: set) as hires pixels, each wide pixels across, at x0, y0"""
    img = np.zeros((21, size), np.uint8)
    for y, row in enumerate(art):
        for x, c in enumerate(row):
            if c in ch:
                img[y0 + y, x0 + x * wide : x0 + (x + 1) * wide] = ch.index(c) + 1
    return img


def watchman(k):
    """the dome's watchman, seen small (hires): 0 standing, 1 and 2 his steps"""
    legs = [
        ['..##..', '..##..', '..##..', '..##..'],
        ['.####.', '.#..#.', '##..#.', '#....#'],
        ['..##..', '..###.', '.##.#.', '.#..#.'],
    ][k]
    return rows(['..##..', '..##..', '.####.', '######', '######', '.####.', '.####.'] + legs)


def lantern(k):
    """his lantern's light (multicolour: own colour the flame, $d025 the glow, $d026 its rays): two
    flickers, the second a line lower, as he steps"""
    art = [
        [
            '..o.o...',
            '...o..o.',
            '.o.gg...',
            '..gwwg.o',
            '.ogwwg..',
            '..gwwg..',
            '...gg.o.',
            '.o.o....',
            '....o...',
        ],
        [
            '...o....',
            '..o.o.o.',
            '...gg...',
            '.ogwwg..',
            'o.gwwg.o',
            '..gwwg..',
            '.o.gg.o.',
            '...o.o..',
            '..o.....',
        ],
    ][k]
    return rows(art, x0=2, y0=6 + k, size=12, ch='gwo')


def glass(k):
    """splinters of the dome's glass falling (hires), five steps: they turn and drift apart"""
    img = np.zeros((21, 24), np.uint8)
    cut = [
        ['####', '.##.'],
        ['#...', '##..', '###.'],
        ['.#.', '##.', '##.'],
        ['####', '#...'],
        ['..#', '.##', '###'],
    ]
    for i in range(6):
        a = i * 1.05 + 0.4
        d = 2.5 + 1.9 * k
        x, y = 11 + d * math.cos(a) * 1.1, 9 + d * 0.75 * math.sin(a) + k
        for v, row in enumerate(cut[(i + k) % 5]):
            for u, c in enumerate(row):
                X, Y = int(x + u - 1), int(y + v - 1)
                if c == '#' and 0 <= X < 24 and 0 <= Y < 21:
                    img[Y, X] = 1
    return img


def blast(radius, sky):
    """fire rising behind a skyline, two multicolour sprites side by side: own colour the core,
    $d025 round it. sky (21 x 24 fat pixels): where it shows"""
    img = np.zeros((21, 24), np.uint8)
    for y in range(21):
        for x in range(24):
            d = math.hypot(x - 11.5, (y - 20) * 0.62) + ((x * 7 + y * 13) % 5) * 0.35
            if sky[y, x] and d < radius:
                img[y, x] = 2 if d < radius * 0.55 else 1
    return img[:, :12], img[:, 12:]


def cinder(k):
    """two embers swaying up together (hires): 0 bright and round, 1 burnt down"""
    one = ['.#.', '###', '###', '.#.'] if not k else ['...', '.#.', '.#.']
    return rows(one) | rows(one, x0=17, y0=13)


def mote(k):
    """a particle round the control room's beam (hires), its middle at (12, 10): far, passing,
    near"""
    d = [
        ['.#.', '###', '.#.'],
        ['.##.', '####', '####', '.##.'],
        ['..##..', '.####.', '######', '######', '.####.', '..##..'],
    ][k]
    return rows(d, x0=12 - len(d[0]) // 2, y0=10 - len(d) // 2)


# ---- the watch's patrol boat, from its cruise to its end (hires, but for the smoke)
BOAT = [
    '...........#............',
    '...........#............',
    '..........###...........',
    '...........#............',
    '.........####...........',
    '.........####...........',
    '........######..........',
    '....#...########........',
    '....##..#########.......',
    '########################',
    '.######################.',
    '..####################..',
]


def boat():
    return rows(BOAT, y0=1)


def wake(light):
    """the water at its bow and along it; light: with the lamp on its mast, a line above it"""
    return rows(
        (['.', '...........#'][light : light + 1])
        + [''] * 12
        + ['#####..######..####..###', '..######....#####..###..']
    )


def tracer():
    """shots on their way up to the right"""
    return rows(
        [
            '......................##', '....................##..', '', '..............##........',
            '............##..........', '', '......##................', '....##..................',
        ]
    )  # fmt: skip


def muzzle():
    return rows(['...#.', '#.##.', '.####', '####.', '.#...'])


def bomb():
    return rows(['..##....', '.####.##', '######.#', '######.#', '.####.##', '..##....'])


def fireball(k):
    """an explosion on the water (shown expanded), five steps: tongues at its edge, sparks round it,
    the last steps torn"""
    r = random.Random(3)
    img = np.zeros((21, 24), np.uint8)
    size, n = (4.2, 6.6, 8.6, 10.0, 10.4)[k], 19
    tip = [r.uniform(0.86, 1.12) if i & 1 else r.uniform(0.56, 0.74) for i in range(n)]
    hole = [(r.uniform(-8, 8), r.uniform(-8, 7), r.uniform(1.4, 2.8)) for _ in range(11)]
    for y in range(21):
        for x in range(24):
            dx, dy = x - 11.5, y - 11.5
            dy *= 0.92 if dy < 0 else 1.25
            a = (math.atan2(dy, dx) / 6.2832 + 0.5) * n
            i = int(a) % n
            q = a - int(a)
            if math.hypot(dx, dy) < size * (tip[i] * (1 - q) + tip[(i + 1) % n] * q):
                img[y, x] = 1
            if k >= 3 and any(
                math.hypot(dx - hx, dy - hy) < hr * (0.7 if k == 3 else 1.6) for hx, hy, hr in hole
            ):
                img[y, x] = 0
    if 1 <= k <= 3:
        for _ in range(7):
            a, d = r.uniform(3.5, 5.95), size * r.uniform(1.08, 1.25)
            x, y = int(12 + d * math.cos(a)), int(11 + d * math.sin(a))
            if 0 <= x < 24 and 0 <= y < 21:
                img[y, x] = 1
    img[16:] = 0  # the water
    return img


def smoke(k):
    """the wreck's flames (own colour) and its smoke ($d025), twice as high as drawn: four steps, a
    loop"""
    img = np.zeros((21, 12), np.uint8)
    for i in range(6):
        age = i * 4 + k
        y0, x0, r = (
            16 - age * 0.76,
            4 + 0.026 * age**1.75 / 2 + 0.8 * math.sin(i * 2.4 + 1),
            1.3 + age * 0.085,
        )
        r *= 1 if age < 14 else max(0, 1 - (age - 13) * 0.115)
        for y in range(21):
            for x in range(12):
                if math.hypot(x + 0.5 - x0, y + 0.5 - y0) < r:
                    img[y, x] = 1
    for i, h in enumerate(
        (
            (2, 4, 3, 5, 4, 2, 3, 1),
            (1, 3, 5, 4, 6, 3, 2, 2),
            (2, 3, 4, 6, 4, 4, 2, 1),
            (1, 4, 3, 4, 5, 3, 4, 1),
        )[k]
    ):
        img[19 - h : 19, 1 + i] = 2
    return img


def flames(k):
    """the hot heart of the wreck's fire: four steps, a loop"""
    img = np.zeros((21, 24), np.uint8)
    for i, h in enumerate(
        (
            (0, 2, 4, 2, 5, 7, 4, 2, 5, 3, 1, 0),
            (0, 1, 3, 5, 3, 5, 8, 4, 2, 4, 2, 0),
            (1, 3, 2, 5, 7, 4, 3, 5, 3, 2, 1, 0),
            (0, 2, 5, 3, 4, 6, 3, 6, 4, 1, 2, 0),
        )[k]
    ):
        img[8 - h : 8, i] = 1
    return img


def wreck(k):
    """the boat going down by the stern, four steps; the water (line 13) hides what is under it"""
    hull = rows(BOAT)
    img = np.zeros((21, 24), np.uint8)
    a, down = ((0.12, 0), (0.24, 1), (0.4, 3), (0.55, 5))[k]
    for y in range(14):
        for x in range(24):
            X, Y = x - 13, y - 13 - down
            u, v = X * math.cos(a) + Y * math.sin(a) + 13, -X * math.sin(a) + Y * math.cos(a) + 12
            if 0 <= int(u) < 24 and 0 <= int(v) < 21:
                img[y, x] = hull[int(v), int(u)]
    return img


def sheen():
    """light running over the pilot's visor (hires, twice as high): two slanted bands"""
    img = np.zeros((21, 24), np.uint8)
    for y in range(18):
        for x in range(24):
            d = x - (18 - y * 0.62)
            img[y, x] = -2.6 < d < 1.4 or 2.8 < d < 4.2
    return img


def blast_ring(step, steps=10):
    """the ship's end: tongues of fire flying out (four sprites at double size, 48 x 42 pixels
    together)"""
    r = random.Random(5)
    u = (2 * step + 0.5) / (2 * steps - 1)
    rays = [
        (
            i / 26 * 6.2832 + r.uniform(-0.1, 0.1),
            r.uniform(0.62, 1),
            r.uniform(1.3, 2.6),
            r.uniform(0, 0.35),
        )
        for i in range(26)
    ]
    img = np.zeros((42, 48), np.uint8)
    for y in range(42):
        for x in range(48):
            dx, dy = x - 23.5, (y - 20.5) * 1.06
            d, a = math.hypot(dx, dy), math.atan2(dy, dx)
            if d < 15 * (1 - 1.9 * u):
                img[y, x] = 1
                continue
            for way, v, w, late in rays:
                head = 5 + 19 * v * u**0.5
                tail = head * max(0, u - late * 0.5) ** 0.8 * 0.98
                q = (a - way + 3.1416) % 6.2832 - 3.1416
                if (
                    tail < d < head
                    and abs(q) * d
                    < w
                    * (1 - 0.75 * u)
                    * (1 + d * 0.02)
                    * math.sin(math.pi * min(1, 0.15 + 0.85 * (head - d) / (head - tail + 0.01)))
                    ** 0.7
                ):
                    img[y, x] = 1
                    break
    return [img[y : y + 21, x : x + 24] for y in (0, 21) for x in (0, 24)]


# torn pieces of the ship: a wing, a tail fin, a plate, a strut (corners in fat pixels and lines);
# each its place and speed as the blast starts, and its turn a frame
PIECES = [
    ([(-6, -4), (5, -7), (2, -1), (5.6, 1), (0, 2), (-1, 6), (-3, 1)], 110, 60, -0.2, -0.8, 0.075),
    ([(-5, 5), (-2, -6), (1, -3), (4, -4), (3, 4), (0, 2)], 140, 58, 0.52, -1, -0.09),
    ([(-4, -3), (0, -5), (1, -2), (4, 0), (1, 1), (2, 5), (-3, 2)], 126, 70, 0.1, -0.35, 0.11),
    ([(-6, -1), (6, -4), (3, 0), (4, 3), (0, 1), (-5, 3)], 118, 52, -0.12, -1.25, -0.06),
]
FALL = 0.026  # lines a frame a frame, halved


def debris(i, t):
    """piece i, t frames after the blast (multicolour: own colour the silhouette, $d026 the edge the
    sun lights)"""
    shape, x, y, vx, vy, turn = PIECES[i]
    a = round((t * turn + i) * 16 / 6.2832) / 16 * 6.2832
    c, s = math.cos(a), math.sin(a)
    p = [(u * 2 * c - v * s, u * 2 * s + v * c) for u, v in shape]
    m = np.zeros((21, 12), bool)
    for row in range(21):
        for col in range(12):
            X, Y = 2 * col + 1 - 12, row - 10
            for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
                if (ay > Y) != (by > Y) and X < (bx - ax) * (Y - ay) / (by - ay) + ax:
                    m[row, col] ^= True
    lx, ly = 124 - (x + vx * t), 96 - (y + vy * t + FALL * t * t)
    n = math.hypot(lx, ly) or 1
    dx, dy = ((v > 0.4) - (v < -0.4) for v in (lx / n, ly / n))
    img = np.where(m, 2, 0)
    for row, col in zip(*np.nonzero(m)):
        r, q = row + dy, col + dx
        if not (0 <= r < 21 and 0 <= q < 12 and m[r, q]):
            img[row, col] = 3
    return img
