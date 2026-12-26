"""Dual searchlights in scene 1. Per lamp: a multicolour housing that turns with its beam, and
a white beam in two double-size sprites (the shaft from the lens, then its far end thinning out).
The colour RAM pass picks out the clouds caught in each cone.
"""

from functools import lru_cache

import fx
import numpy as np
from pictures import TOP

# Lens centres in mid-turn, and the trunnions the housings turn on (above their yokes), in
# 320 x 160 coordinates. Angles are slopes in pixels per line. Each lamp turns through 64
# half-steps. The right motor counts towards the left stop.
LAMPS = ((52, 94), (274, 94))
TRUNNIONS = ((46, 104), (280, 104))
# The housing: a drum from LB behind the trunnion to its lens LF in front, radius R, drawn in
# a multicolour sprite (not expanded: 21 lines, the fewest raster lines with sprites, which the
# streams' receiver feels) with the trunnion at (OX, OY).
LF, LB, R = 12.0, 7.0, 5.0
OX, OY = 12, 12
# Layers: the shaft (sprites 0, 1), the housing (2, 3), the far end (4, 5): in front of the jet
# (sprite 6, its lit underside 7), which flies far behind them. Each shaft pose has its housing
# pose; the far end's longer arc needs one less.
TILTS = ((0.18, 0.38, 0.58, 0.78, 0.98), (0.18, 0.38, 0.58, 0.78, 0.98), (0.21, 0.46, 0.71, 0.96))
LAYERS = ((0, 15), None, (32, 52))  # bottom above the lens, height of the pivot
COLOURS = (1, 12, 1)  # sprite colours: shaft, housing, far end
METAL = (11, 15)  # $d025, $d026: the housing's shadow and light
# After the jet and sparks, before the screen pointers and under black cells above the clouds.
PTRS = (*range(0xE7, 0xF0), 0xFD, 0xFE, *range(0x80, 0x91))
EXPAND_X = 0x73  # the beams and the jet; the housings at their own width
MULTI = 0x0C  # the housings
EXPAND_Y = 0x33  # the beams
BEHIND = 0
FIXED = 0x3F  # sprites 0-5: the engine keeps them on


def slope(lamp, step):
    return 0.14 + 0.88 * step / 62 if lamp == 0 else -1.02 + 0.88 * step / 62


def pose(lamp, step):
    """the shape for a half-step: the nearest of the layer's tilts"""
    tilt = abs(slope(lamp, step & ~1))
    return min(range(5), key=lambda n: abs(TILTS[0][n] - tilt))


def axis(lamp, k):
    d = np.array([TILTS[0][k] * (1, -1)[lamp], -1.0])
    return d / np.linalg.norm(d)


def lens(lamp, step):
    """where the beam leaves the housing"""
    x, y = np.array(TRUNNIONS[lamp]) + axis(lamp, pose(lamp, step)) * LF
    return int(round(x)), int(round(y))


def drum(lamp, k):
    """housing pose k: 12 x 21 bit pairs (0 none, 1 $d025 shadow, 2 own colour, 3 $d026 light)"""
    d = axis(lamp, k)
    n = np.array([-d[1], d[0]])
    moon = 1 if lamp == 0 else -1  # the side towards the moon, the picture's middle, is lit
    img = np.zeros((21, 12), np.uint8)
    for j in range(21):
        for i in range(12):
            q = np.array([2 * i + 1 - OX, j + 0.5 - OY])
            t, v = q @ d, q @ n
            if not (-LB <= t <= LF and abs(v) <= R):
                continue
            lit = v * n[0] * moon / R
            if t > LF - 2.2:
                img[j, i] = 3  # the lens rim
            elif t < -LB + 2.2:
                img[j, i] = 1  # the back cap
            else:
                img[j, i] = 3 if lit > 0.45 else 2 if lit > -0.35 else 1
    return img


def compose(img):
    """Pan the sky and its reflection together, keeping the roof mounts fixed."""
    sky = img.copy()
    for y in range(24, 84):
        seam = 105 + round((80 - y) * 0.12)
        img[y, :seam] = sky[y, 40 : 40 + seam]
        img[y, seam:] = sky[y, 2 : 2 + 160 - seam]
    img[:24] = 0
    img[24:32, :64] = 0
    img[97:133, 32:92] = sky[97:133, 72:132]
    img[97:133, 92:132] = sky[97:133, 41:81]
    # The drawn drums out (the sprites turn in their place): the sky and sea beside them.
    for (x0, x1), src in (((8, 32), 32), ((128, 152), 120)):
        for y in range(83, 112):
            for x in range(x0, x1):
                img[y, x] = img[y, src + (x - x0) % 8]


def pool(lamp, pairs, screen, colour):
    """The beam in the sea: from the horizon towards us a broken streak that leans as the beam does,
    white where the beam is, fading to the sides. Its strokes have a colour RAM slot of their own;
    the moon's path and the roofs stay clear of it."""
    cells = []
    x0 = LAMPS[lamp][0]
    for r in range(12, 17):
        h = (r - 12) * 10 + 10
        for q in range(7, 14) if not lamp else range(24, 33):
            peak = round(((q * 8 + 4 - x0) / h - slope(lamp, 0)) * 31 / 0.88)
            if peak < -12 or peak > 43:
                continue
            cell = 40 * r + q
            tile = pairs[8 * r : 8 * r + 8, 4 * q : 4 * q + 4]
            pixels = np.array([0, screen[cell] >> 4, screen[cell] & 15, colour[cell]])[tile]
            if not np.isin(pixels, [0, 6, 14]).all():
                continue
            tile[:] = 0
            tile[pixels == 6] = 1
            tile[pixels == 14] = 2
            for line in ((2, 5), (0, 3, 6), (1, 4, 7), (3, 6), (1, 5))[r - 12]:
                a, b = ((0, 4), (0, 3), (1, 4), (0, 4), (2, 4))[(q * 2 + line * 3 + r) % 5]
                tile[line, a:b] = 3  # strokes run on across the cells, broken here and there
            screen[cell] = 0x6E
            colour[cell] = 0
            values = [
                1
                if abs(i - peak) < 4
                else 15
                if abs(i - peak) < 8
                else 14
                if abs(i - peak) < 13
                else 0
                for i in range(32)
            ]
            cells.append((lamp, cell, values))
    return cells


def spill(pic):
    """Light the cloud ridges in the beams' paths with a moving highlight, and the sea's
    strokes under them (pool). The main sky ink goes in pair 01.
    """
    pairs, screen, colour = pic
    pairs, screen, colour = pairs.copy(), bytearray(screen), bytearray(colour)
    cells = []
    for lamp, (x0, y0) in enumerate(LAMPS):
        for r in range(4, 12):
            h = y0 - 8 * r - 3.5
            width = 10 + 0.25 * h
            for q in range(40):
                cell = 40 * r + q
                xx = 8 * q + 3.5
                dist = [abs(xx - x0 - slope(lamp, 2 * i) * h) for i in range(32)]
                if min(dist) >= width:
                    continue
                tile = pairs[8 * r : 8 * r + 8, 4 * q : 4 * q + 4]
                slots = [0, screen[cell] >> 4, screen[cell] & 15, colour[cell]]
                pixels = np.array(slots)[tile]
                inks = sorted(set(slots[1:]) - {0})
                if 6 in inks:
                    inks.remove(6)
                    inks.insert(0, 6)
                if r >= 10:
                    # the white reflector rims keep their own slot
                    if 1 in inks:
                        inks.remove(1)
                        inks += [0] * (2 - len(inks))
                        inks.append(1)
                elif 14 in inks:
                    inks.remove(14)
                    inks += [0] * (2 - len(inks))
                    inks.append(14)
                    peak = round(((xx - x0) / h - slope(lamp, 0)) * 31 / 0.88)
                    values = [
                        1 if abs(i - peak) < 7 else 15 if abs(i - peak) < 17 else 14
                        for i in range(32)
                    ]
                    cells.append((lamp, cell, values))
                inks += [0] * (3 - len(inks))
                tile[:] = 0
                for i, c in enumerate(inks, 1):
                    if c:
                        tile[pixels == c] = i
                screen[cell] = inks[0] << 4 | inks[1]
                colour[cell] = inks[2]
        cells.extend(pool(lamp, pairs, screen, colour))
    return (pairs, bytes(screen), bytes(colour)), cells


@lru_cache(None)
def masks():
    """the beams: one white cone from the lens, its far end thinning out (24 x 21 bits)"""
    y, x = np.indices((21, 24))
    shapes = {}
    for lamp, sign in enumerate((1, -1)):
        for layer in (0, 2):
            start, pivot = LAYERS[layer]
            h = start + 40 - 2 * y
            for k, angle in enumerate(TILTS[layer]):
                u = 2 * x - 23 - sign * angle * (h - pivot)
                phase = (0.754878 * x + 0.56984 * y) % 1
                a = u / (4.4 + h * 0.15)
                cone = abs(a) < 1 - 0.15 * phase
                if layer == 2:
                    # Thinner towards the end and the edges: a hashed dither.
                    noise = (
                        ((x * 73 + y * 151 + k * 37 + lamp * 101) * 2654435761 >> 13) % 1024 / 1024
                    )
                    cone &= (0.7 * noise + 0.3 * phase > (h - 36) / 38 + 0.55 * a * a) & (
                        h >= start + 2
                    )
                shapes[PTRS[index(lamp, layer, k)]] = cone
    return shapes


def index(lamp, layer, k):
    return lamp * 14 + sum(map(len, TILTS[:layer])) + k


@lru_cache(None)
def sprites():
    """every searchlight sprite: pointer to 64 bytes"""
    from sprites import mc

    out = {ptr: np.packbits(mask).tobytes() + b'\0' for ptr, mask in masks().items()}
    for lamp in range(2):
        for k in range(5):
            out[PTRS[index(lamp, 1, k)]] = mc(drum(lamp, k))
    assert sorted(out) == sorted(PTRS)
    return out


# The sky's first cells are black and hold seventeen of the sprite pictures. Where a single pixel of
# a cell has one of the two inks in the screen, that ink can be lit: a star that costs nothing.
# (line, pixel, ink)
DARK = 136
STARS = (
    (1, 95, 1), (2, 138, 15), (5, 7, 14), (5, 39, 6), (5, 112, 6), (7, 121, 14), (7, 143, 14),
    (8, 23, 6), (8, 72, 14), (9, 154, 6), (11, 41, 14), (11, 78, 6), (13, 51, 15), (15, 97, 14),
    (17, 58, 6), (19, 124, 6), (23, 32, 14), (27, 9, 6),
)  # fmt: skip


@lru_cache(None)
def stars():
    """the stars as cells: (cell, line, pixel, its bit pair, its screen byte)"""
    data = b''.join(sprites()[p] for p in range(0x80, 0x80 + DARK // 8))
    out = []
    for y, x, ink in STARS:
        cell = y // 8 * 40 + x // 4

        def pair(y, x):
            return data[8 * cell + y] >> 6 - 2 * x & 3

        k = pair(y % 8, x % 4)
        assert k in (1, 2) and sum(pair(v, u) == k for v in range(8) for u in range(4)) == 1, (y, x)
        out.append((cell, y, x, k, ink << 4 if k == 1 else ink))
    assert len({s[0] for s in out}) == len(out)
    return out


def starry(pic):
    """the picture with the stars"""
    pairs, scr = pic[0].copy(), bytearray(pic[1])
    assert not any(scr[:DARK] + pic[2][:DARK])
    for cell, y, x, k, s in stars():
        pairs[y, x], scr[cell] = k, s
    return (pairs, bytes(scr)) + tuple(pic[2:])


def pack(bm, scr, col, spr):
    """The sprites' patterns into the bitmap: unseen, as every ink they use there is black but the
    stars'."""
    lit = {s[0]: s[4] for s in stars()}
    assert not any(col[:DARK]) and all(scr[c] == lit.get(c, 0) for c in range(DARK))
    bm = bytes(8 * DARK) + bytes(bm[8 * DARK :])  # the stars' pixels are the patterns' own
    pages = {0x6000: bytearray(bm), 0x7900: bytearray(spr), 0x7C00: bytearray(scr)}
    for ptr, data in sprites().items():
        addr = 0x4000 + 64 * ptr
        start = max(a for a in pages if a <= addr)
        page, off = pages[start], addr - start
        assert off + 64 <= len(page) and not any(page[off : off + 64])
        page[off : off + 64] = data
    return tuple(bytes(pages[a]) for a in (0x6000, 0x7C00, 0x7900))


def placement(lamp, step, layer):
    """a layer's sprite at a half-step: left, top (320 x 160) and pointer"""
    k = pose(lamp, step)
    if layer == 1:
        x, y = TRUNNIONS[lamp]
        return x - OX, y - OY, PTRS[index(lamp, 1, k)]
    angles = TILTS[layer]
    tilt = abs(slope(lamp, step & ~1))
    j = min(range(len(angles)), key=lambda n: abs(angles[n] - tilt))
    lx, ly = lens(lamp, step)
    start, pivot = LAYERS[layer]
    return (
        round(lx - 23.5 + pivot * slope(lamp, step)),
        ly - start - 40,
        PTRS[index(lamp, layer, j)],
    )


def paint(out, levels, foreground):
    """Back to front: far ends, housings, shafts, over the jet and sparks (render.frame)."""
    lut = np.array([0, METAL[0], COLOURS[1], METAL[1]], np.uint8)
    for layer in (2, 1, 0):
        for lamp in range(2):
            x, y, ptr = placement(lamp, levels[lamp] >> 7, layer)
            if layer == 1:
                img = np.repeat(drum(lamp, pose(lamp, levels[lamp] >> 7)), 2, axis=1)
                box = out[y : y + 21, x : x + 24]
                box[img > 0] = lut[img[img > 0]]
                continue
            visible = np.repeat(np.repeat(masks()[ptr], 2, axis=1), 2, axis=0)
            if BEHIND & (1 << (2 * layer + lamp)):
                visible &= ~foreground[y : y + 42, x : x + 48]
            out[y : y + 42, x : x + 48][visible] = COLOURS[layer]


# the routine's tables: in the film's program, past Wulf64's resident (page-aligned, the colour
# staging at $c400 right after them)
TABLES_AT = 0xC100


def assembly(up=None):
    """Generate the post-frame routine for sprites 0..5. up: sprite -> the places that keep its x,
    its y and its pointer as well (moves.boat). Its tables are only named here (a virtual block at
    TABLES_AT): tables() is their source, which the film's program loads there."""
    up = up or {}
    code, setup, tables = [], [], []
    for lamp in range(2):
        # Use the high bit of the fractional level as a half-step: X the half-steps, which move the
        # beams sideways, Y the whole ones, which choose the shapes and with them the heights. A
        # lamp that has not turned since the last frame is left alone, and so are shapes that stay.
        code.extend(
            [
                f' ldy lev+{lamp}',
                f' lda levl+{lamp}',
                ' asl',
                ' tya',
                ' rol',
                ' tax',
                f'wv{lamp} cpx #$ff',
                f' beq wn{lamp}',
                f' stx wv{lamp}+1',
            ]
        )
        slots = [2 * layer + lamp for layer in range(3)]
        poses = [[placement(lamp, step, layer) for step in range(64)] for layer in range(3)]
        for slot, row in zip(slots, poses):  # across: by half-steps
            xs = [(x + 24) & 255 for x, _, _ in row]
            if len(set(xs)) == 1:
                setup.extend([f' lda #{xs[0]}', f' sta ${0xD000 + 2 * slot:04x}'])
                assert slot not in up
            else:
                code.extend([f' lda wx{slot},x', f' sta ${0xD000 + 2 * slot:04x}'])
                code.extend(f' sta ${up[s][0]:04x}' for s in up if s == slot)
                tables.append(f'wx{slot} .byte ' + ','.join(map(str, xs)))
        high = [
            sum(((row[i][0] + 24) >> 8) << slot for slot, row in zip(slots, poses))
            for i in range(64)
        ]
        if not lamp:
            assert not any(high)
        else:  # the right lamp's sprites cross X=255 as it turns
            code.extend(
                [' lda $d010', ' and #$c0', ' ora wh,x', ' sta $d010', ' lda wh,x', ' sta fxmsb']
            )
            tables.append('wh .byte ' + ','.join(map(str, high)))
        looks = []  # the lamp's looks: its three shapes, their heights
        look = []
        for i in range(0, 64, 2):
            now = tuple(row[i][1:] for row in poses)
            assert now == tuple(row[i + 1][1:] for row in poses)
            if now not in looks:
                looks.append(now)
            look.append(looks.index(now))
        tables.append(f'wk{lamp} .byte ' + ','.join(map(str, look)))
        code.extend(
            [f' ldx wk{lamp},y', f'wo{lamp} cpx #$ff', f' beq wn{lamp}', f' stx wo{lamp}+1']
        )
        for layer, slot in enumerate(slots):
            code.extend([f' lda wp{slot},x', f' sta ${0x7FF8 + slot:04x}'])
            code.extend(f' sta ${up[s][2]:04x}' for s in up if s == slot)
            tables.append(f'wp{slot} .byte ' + ','.join(str(l[layer][1]) for l in looks))
            ys = [l[layer][0] + TOP - 1 for l in looks]
            if len(set(ys)) == 1:
                setup.extend([f' lda #{ys[0]}', f' sta ${0xD001 + 2 * slot:04x}'])
                setup.extend(f' sta ${up[s][1]:04x}' for s in up if s == slot)
            else:
                code.extend([f' lda wy{slot},x', f' sta ${0xD001 + 2 * slot:04x}'])
                code.extend(f' sta ${up[s][1]:04x}' for s in up if s == slot)
                tables.append(f'wy{slot} .byte ' + ','.join(map(str, ys)))
            setup.extend([f' lda #{COLOURS[layer]}', f' sta ${0xD027 + slot:04x}'])
        code.append(f'wn{lamp}')
    # Between the sparks, borrow sprite 7 for the underside of the jet (sprite 6), at its actual
    # registers after the actor update, X bit 8 included. A spark sets all of sprite 7 as it starts.
    lit = [
        ' lda lev+3',
        ' beq wdark',
        ' lda $d00c',
        ' sta $d00e',
        ' lda $d00d',
        ' clc',
        ' adc #1',
        ' sta $d00f',
        ' lda $d010',
        ' and #$40',
        ' asl',
        ' ora $d010',
        ' sta $d010',
        ' lda #$e4',
        ' sta $7fff',
        ' lda #15',
        ' sta $d02e',
        ' lda $d01d',
        ' ora #$80',
        ' sta $d01d',
        ' lda #$ff',
        ' sta $d015',
        ' sta wlit+1',
        ' rts',
        'wdark',
        'wlit lda #0',
        ' beq wsetup',
        ' lda #0',
        ' sta wlit+1',
        ' lda vmask',
        f' ora #{FIXED}',
        ' sta $d015',
        ' rts',
    ]
    # Once, in the scene's first frame: what never changes.
    regs = [
        l
        for at, v in ((0xD01D, EXPAND_X), (0xD01C, MULTI), (0xD017, EXPAND_Y), (0xD01B, BEHIND))
        # sprites 6 and 7 as they are
        for l in (f' lda ${at:04x}', ' and #$c0', f' ora #{v & 63}', f' sta ${at:04x}')
    ]
    setup = (
        ['wsetup lda #0', ' bne wdone', ' inc wsetup+1']
        + setup
        + regs
        + [' lda vmask', f' ora #{FIXED}', ' sta $d015', 'wdone rts']
    )
    return '\n'.join(
        code + lit + setup + [f' .virtual ${TABLES_AT:04x}'] + tables + [' .endvirtual']
    )


def tables():
    """the routine's tables at TABLES_AT, as 64tass source"""
    src = assembly()
    body = src[src.index(' .virtual') :].splitlines()[1:-1]
    import moves

    code = moves.boat_code()
    return (
        '\n'.join(
            [fx.NAMES, f'*=${TABLES_AT:04x}']
            + body
            + [f'.cerror * > ${moves.BOAT_AT:04x}, "the tables run into the boat\'s code"', code]
        )
        + '\n'
    )
