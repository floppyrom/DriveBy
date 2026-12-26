"""The pilot's visor (HEY): its shape on the picture's 160 x 160 fat pixels, the phoenix in its
glass, and what the C64 needs of both (plan)."""

import math
import random
from functools import lru_cache

import numpy as np


def top(x):
    """under the helmet's rim"""
    return 42.5 + 0.0092 * (x - 39.5) ** 2


def bottom(x):
    """its lower edge: two lobes round the mask's bridge; -1 beside the glass"""
    u = abs(x - 39) / 33
    if u >= 1:
        return -1
    if u > 0.56:
        return int(86 + 25 * (1 - (u - 0.56) ** 2.2 / 0.44**2.2))
    return int(89 + 22 * math.sin(u / 0.56 * math.pi / 2) ** 1.25)


FINE = 4  # drawn four times finer, then averaged


@lru_cache(None)
def heat():
    """the phoenix as fire, 0-1 a fat pixel: feathers as strokes, bent as the glass bends them"""
    size = 160 * FINE
    h = np.zeros((size, size), np.float32)

    def dab(x, y, r, v):  # x in fat pixels, y and r in lines
        for Y in range(max(0, int((y - r) * FINE)), min(size, int((y + r) * FINE) + 1)):
            for X in range(max(0, int((x - r / 2) * FINE)), min(size, int((x + r / 2) * FINE) + 1)):
                d = math.hypot((X / FINE - x) * 2, Y / FINE - y) / r
                if d < 1:
                    h[Y, X] = max(h[Y, X], v * (1 - 0.35 * d * d))

    def curve(p, t):
        a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
        return tuple(a * p[0][i] + b * p[1][i] + c * p[2][i] for i in (0, 1))

    def stroke(p, r0, r1, v0, v1):
        for i in range(61):
            t = i / 60
            dab(*curve(p, t), max(0.55, r0 + (r1 - r0) * t), v0 + (v1 - v0) * t)

    rnd = random.Random(4)
    for side in (-1, 1):

        def at(x, y):
            return (39 + side * x, 67 + y)

        arm = [(2.5, 1), (9, -3), (13, -20)]
        for i in range(15):  # the feathers off the wing's arm, every other one darker
            t = i / 14
            x, y = curve(arm, t)
            hot = i & 1 == 0
            a = math.radians(78 - 96 * t)
            n = (
                15
                + 17 * math.sin(math.pi * min(1, 0.1 + t * 0.72)) ** 0.9
                + (1 if hot else -2.5)
                + rnd.uniform(-1, 1)
            )
            stroke(
                [
                    at(x, y),
                    at(x + n * 0.55 * math.cos(a) + 1, y + n * 0.5 * math.sin(a) - 4),
                    at(x + n * math.cos(a) * 0.98, y + n * math.sin(a) * 1.05 + 2 + 3 * t),
                ],
                2.3 if hot else 1.6,
                0.6,
                1 if hot else 0.74,
                0.22 if hot else 0.15,
            )
        stroke([at(*p) for p in arm], 3.2, 1.8, 1.12, 0.95)
    stroke([(39, 74), (36.5, 64), (39.6, 57)], 3.6, 2, 1.15, 1.1)  # the body, the neck
    stroke([(39.6, 57), (40.6, 51), (37.6, 51)], 2, 1.5, 1.1, 1.05)  # the head
    stroke([(38, 51), (36.6, 51), (35.4, 53)], 1.3, 0.6, 1, 0.9)  # the beak
    for k in range(3):
        stroke(
            [(39.5, 51.5), (41.5 + k * 0.6, 49 + k * 1.6), (43 + k * 0.8, 48 + k * 2.4)],
            1,
            0.5,
            0.85,
            0.4,
        )
    for dx, n in ((-7, 17), (-3, 20), (0, 22), (3, 20), (7, 17)):
        # the tail, down behind the bridge
        stroke([(39, 73), (39 + dx * 0.25, 81), (39 + dx * 1.2, 73 + n)], 2.6, 0.8, 1, 0.4)
    return h.reshape(160, FINE, 160, FINE).mean((1, 3))


@lru_cache(None)
def glass():
    """the glass at full fire: inks, 0 black, -1 outside"""
    h, out = heat(), np.full((160, 160), -1)
    for x in range(160):
        b, u = bottom(x), abs(x - 39) / 33
        for y in range(math.ceil(top(x)), b + 1):
            q = h[y, x] * (1 - 0.9 * max(0, (u - 0.8) / 0.2) ** 1.5)
            out[y, x] = (
                14
                if y == b
                else 6
                if y == b - 1
                else 1
                if q > 0.84
                else 7
                if q > 0.6
                else 8
                if q > 0.36
                else 2
                if q > 0.17
                else 0
            )
    return out


# the fire's stages: dark; its heart first, then out into the feathers; full; a flare
STAGES = [
    {1: 0, 7: 0, 8: 0, 2: 0},
    {1: 8, 7: 2, 8: 0, 2: 0},
    {1: 7, 7: 8, 8: 2, 2: 0},
    {1: 1, 7: 8, 8: 2, 2: 9},
    {},
    {1: 1, 7: 1, 8: 7, 2: 8},
]
UPS = (54, 48, 42, 35, 28, 19, 10, 0)  # the lower edge's way still to go, a frame each
ORDER = (8, 7, 1, 2, 14, 6)
COLUMNS = range(2, 18)  # the columns of cells all in the glass


def wipe(pairs, up, before):
    """the glass's lower edge, up lines above its place, takes all above it with it: the picture's
    pixels out, from where it was the frame before on (moves.visor does this)"""
    for q in COLUMNS:
        e = [bottom(x) for x in range(4 * q, 4 * q + 4)]
        first = max(math.ceil(top(x)) for x in range(4 * q, 4 * q + 4))
        for y in range(max(first, min(e) - before + 1), min(e) - up + 1):
            pairs[y, 4 * q : 4 * q + 4] = 0
        for y in range(max(first, min(e) - up + 1), max(e) - up + 1):
            for i in range(4):
                if y <= e[i] - up:
                    pairs[y, 4 * q + i] = 0


def edge(i):
    """its lower edge as light on the move (three sprites at double size, a fat pixel by two lines;
    the first line is 86)"""
    img = np.zeros((21, 24), np.uint8)
    for u in range(24):
        x = 3 + 24 * i + u
        if 10 <= x <= 68:
            e = bottom(x)
            for y in range(min(e, bottom(x - 1), bottom(x + 1)) - 1, e + 1):
                img[(y - 86) // 2, u] = 1
    return img


def plan(pic, busy):
    """the glass over the picture: (cells: (cell, its screen bytes and colours, for index 0 the
    picture's own, then the six stages'), the patches after the wipe, in their order). busy: the
    cells whose colours are others'"""
    pairs, scr, col = pic
    g = glass()
    lut = np.zeros((20, 40, 4), np.uint8)
    lut[..., 1:] = np.stack(
        [
            np.frombuffer(bytes(scr), np.uint8).reshape(20, 40) >> 4,
            np.frombuffer(bytes(scr), np.uint8).reshape(20, 40) & 15,
            np.frombuffer(bytes(col), np.uint8).reshape(20, 40) & 15,
        ],
        -1,
    )
    old = np.take_along_axis(
        lut[np.arange(160)[:, None] // 8, np.arange(160)[None, :] // 4],
        pairs[..., None].astype(int),
        2,
    )[..., 0]
    new = np.where(g >= 0, np.maximum(g, 0), old)
    # what is left of the old picture between the rim and the glass goes
    dark, seen = np.where(np.isin(g, (1, 7, 8, 2)), 0, new), set()
    for y in range(40, 80):
        for x in range(8, 74):
            if dark[y, x] and (y, x) not in seen:
                todo, part = [(y, x)], []
                seen.add((y, x))
                while todo:
                    a, b = todo.pop()
                    part.append((a, b))
                    for p in ((a + i, b + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                        if dark[p] and p not in seen:
                            seen.add(p)
                            todo.append(p)
                under = [a - top(b) + 2 for a, b in part]
                if len(part) < 12 or max(under) < 9 and min(under) > 1.5:
                    for p in part:
                        new[p] = 0
    wiped = pairs.copy()
    for up, before in zip(UPS, (100, *UPS)):
        wipe(wiped, up, before)
    cells, patches = [], []
    for cell in range(800):
        r, q = divmod(cell, 40)
        box = np.s_[r * 8 : r * 8 + 8, q * 4 : q * 4 + 4]
        inside, t = g[box] >= 0, new[box].copy()
        if (t == old[box]).all():
            continue
        out = {int(v) for v in t[~inside]} - {0}
        have = [scr[cell] >> 4, scr[cell] & 15, col[cell] & 15]
        assert out <= set(have)
        fire = [v for v in (1, 7, 8, 2) if (t[inside] == v).any()]
        for v in fire:  # an ink that something outside the glass has, too, stays theirs
            if v in out:
                t[inside & (t == v)] = 0
        want = sorted(
            {int(v) for v in t[inside]} - {0} - out,
            key=lambda v: (-(v in (6, 14)), -int((t[inside] == v).sum())),
        )
        keep = want[: 0 if cell in busy else 3 - len(out)]
        for v in want[len(keep) :]:  # no place for it: the next darker one that has
            heat = (1, 7, 8, 2)
            dim = (
                [w for w in heat[1:] if w in keep and heat.index(w) > heat.index(v)]
                if v in (1, 7, 8)
                else []
            )
            lit = (
                [w for w in heat[::-1] if w in keep and heat.index(w) < heat.index(v)]
                if v in heat
                else []
            )
            for a, b in np.argwhere(inside & (t == v)):
                # or the next brighter one, with nothing darker beside it: no speck
                y, x = r * 8 + a, q * 4 + b
                bright = lit and all(
                    new[n] in heat[: heat.index(v) + 1]
                    for n in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                )
                t[a, b] = lit[0] if bright else dim[0] if dim else 0
        keep = [v for v in keep if (t[inside] == v).any()]
        slot = {v: have.index(v) for v in out}
        free = [s for s in range(3) if s not in slot.values()]
        for v in sorted(keep, key=ORDER.index):
            # always in the same places: the cells share their tables
            slot[v] = free.pop(0)
        code = np.zeros((8, 4), np.uint8)
        for v, s in slot.items():
            code[t == v] = s + 1
        data = [int(a) << 6 | int(b) << 4 | int(c) << 2 | int(d) for a, b, c, d in code]
        if (code != wiped[box]).any():
            patches.append((cell, bytes(data)))
        if keep:
            rows = [[*have]]
            for stage in STAGES:
                c = [slot_ink for slot_ink in have]
                for v in keep:
                    c[slot[v]] = stage.get(v, v)
                rows.append(c)
            cells.append((cell, [c[0] << 4 | c[1] for c in rows], [c[2] for c in rows]))
    patches.sort(key=lambda p: (p[0] // 40 < 10, p[0]))  # the edge first
    return cells, patches
