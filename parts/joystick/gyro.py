"""The gyro beside the joystick (an attitude indicator): the exact integer model of what the C64
draws (gyro.s), its art and its tables. The stick's tilt is the jet's: right rolls right, pulled
back the nose goes up; the ball shows it.

The window is a circle (radius RW lines) in 13 x 13 cells: 104 lines of 13 bytes, a byte 4
multicolour pixels. A pixel's height over the horizon decides its colour. With x right and y down
from the window's centre, roll phi, the pitch P (lines the horizon goes down):

    x' = x cos - y sin,   u = - x sin - y cos + P - K x'^2     (K = .8 P / RW^2: the ball's bend, 0
    when level)

It is taken apart into a term a line (urow), one a column of cells and, for the bend of a rolled
ball, one a column and a cell row (off): u at a byte's middle = urow[line] + off[cell row][column].
The slope of u along the byte (STEP / 256 lines a hires pixel, -NS2 .. NS2 of them) picks a table of
256 bytes: the byte by u; there is one for the even and one for the odd lines (the dither), without
and with the ladder's marks: 44 tables. So a byte costs the C64 one load and one store. They are
made for a look (LOOKS) from its colours by height: 2 bits a pixel, black and the cell's three."""

import math

RW = 50  # the window's radius
TMAX = 36  # the tilt's limit (the model's TILT)
ANG = 1.15  # degrees of roll a step of the tilt
COL, ROW, CW, CH = 24, 3, 15, 18  # the instrument's cells: the first column, row; its size
WCOL, WROW = COL + 1, ROW + 2  # the window's 13 x 13 cells
CX, CY = 8 * COL + 60, 8 * ROW + 68  # the window's centre (hires pixels, lines)
BEND = 0.8


def rnd(v):
    return int(math.floor(v + 0.5))


SIN = [rnd(256 * math.sin(math.radians(ANG * t))) for t in range(TMAX + 1)]
COS = [rnd(256 * math.cos(math.radians(ANG * t))) for t in range(TMAX + 1)]
_k = BEND / RW**2
# * |P| / 256: the bend at 52 lines, by lines
FR = [rnd(256 * _k * 2704 * (s / 256) ** 2) for s in SIN]
FC = [rnd(256 * _k * 2704 * (c / 256) ** 2) for c in COS]  # by columns
# * |P| / 16: 8.8 lines a cell row and column
FG = [rnd(16 * 2 * _k * 64 * 256 * s * c / 65536) for s, c in zip(SIN, COS)]
SQR = [rnd(256 * ((j + 0.5) / 52) ** 2) for j in range(52)]  # the squares, 256ths
SQC = [rnd(256 * (8 * m / 52) ** 2) for m in range(7)]
SLM = [48 * m for m in range(7)]  # the bend's slope: 48 / 256 quarter lines a cell and line
PARR = [[(a * v + 128) >> 8 for v in SQR] for a in range(15)]
PARC = [[(a * v + 128) >> 8 for v in SQC] for a in range(32)]
SLC = [[(a * v + 128) >> 8 for v in SLM] for a in range(32)]


# ---- the looks: bands of height h over the horizon (lines, up): each its upper edge and its colours: 0 black, 1 .. 3 the cell's,
# for the pixels (x, line) even even, odd even, even odd, odd odd. The marks (every 14 lines, 10
# degrees) are bands too, in the tables of the ladder's cells only
def dith(level, a, b):  # level quarters of b over a: 2 x 2, still on the screen
    return tuple(b if v < level else a for v in (0, 2, 3, 1))


def solid(c):
    return (c,) * 4


# every second pixel, the rest as below
def DOTS(c, a):
    return tuple(c if x else a[2 * y + x] for y in (0, 1) for x in (0, 1))


def bands(ground, line, sky, ladder, mark):
    """[(upper edge, colours)] from the bottom up: the ground's (edge, colours) downwards, the
    horizon's line, the sky's upwards; ladder: with the marks (mark: colours by whole tens or the
    odd ones, over what is there)"""
    out = []
    g = ground[::-1]
    for k, (e, c) in enumerate(g):
        # ground: from the horizon down: (the band's lower edge, colours)
        up = g[k + 1][0] if k + 1 < len(g) else -line
        out.append((up, c))
    out.append((line, None))
    for e, c in sky:
        out.append((e, c))
    if ladder:
        for n in range(-6, 7):
            if n:
                a, b = 14 * n - 0.55, 14 * n + 0.55
                new, prev = [], -128.0
                for e, c in out:
                    if e <= a or prev >= b:
                        new.append((e, c))
                    else:
                        if prev < a:
                            new.append((a, c))
                        new.append((min(b, e), mark(n, c)))
                        if e > b:
                            new.append((e, c))
                    prev = e
                out = new
    return out


def jet(ladder):
    b = bands(
        [(-22.0, solid(2)), (-38.0, dith(1, 2, 0)), (-128.0, dith(2, 2, 0))],
        1.0,
        [(22.0, solid(1)), (38.0, dith(1, 1, 0)), (128.0, dith(2, 1, 0))],
        ladder,
        lambda n, c: solid(3),
    )
    return [(e, c or solid(3)) for e, c in b]


def sunset(ladder):
    g = []
    for n in (4, 9, 16, 26, 40, 58, 80):
        g += [(-n + 0.55, solid(0)), (-n - 0.55, solid(1))]
    b = bands(
        g + [(-128.0, solid(0))],
        1.0,
        [
            (8.0, solid(2)),
            (14.0, dith(1, 2, 1)),
            (20.0, dith(2, 2, 1)),
            (26.0, dith(3, 2, 1)),
            (44.0, solid(1)),
            (54.0, dith(1, 1, 0)),
            (128.0, dith(2, 1, 0)),
        ],
        ladder,
        lambda n, c: solid(3),
    )
    return [(e, c or solid(3)) for e, c in b]


def hud(ladder):
    b = bands(
        [(-128.0, solid(0))],
        1.2,
        [(128.0, solid(0))],
        ladder,
        lambda n, c: solid(1) if n > 0 else DOTS(1, c),
    )
    return [(e, c or solid(2)) for e, c in b]


LOOKS = [
    dict(name='jet', f=jet, mark=lambda n: (3, 3), cols=(14, 8, 1), tube=(5, 13), bend=1, sight=7),
    dict(
        name='sunset',
        f=sunset,
        mark=lambda n: (3, 3),
        cols=(4, 10, 7),
        tube=(4, 10),
        bend=1,
        sight=1,
    ),
    dict(
        name='hud',
        f=hud,
        mark=lambda n: (1, 1) if n > 0 else (0, 1),
        cols=(5, 13, 1),
        tube=(5, 13),
        bend=0,
        sight=13,
    ),
]
NS2 = 5  # slopes -NS2 .. NS2, STEP / 256 lines a hires pixel each
STEP = 38
# the table's entry of height 0; the lines' heights are kept as 128 + u - UB, the columns' offsets
# as off + U0 - 128 + UB: neither is ever below 0, so a pointer never crosses a page
U0, UB = 148, 40
ULO, UHI = 35, 222  # the heights (+ 128) in use (_reach)
LADW = 2  # the marks: the cells this near the ladder's axis


def edges(look, ladder):
    """the bands' upper edges in 256ths, their colours"""
    return [(rnd(256 * e), c) for e, c in LOOKS[look]['f'](ladder)]


def table(look, i, odd, ladder):
    """slope i's 256 bytes for the even or odd lines: by u + 128: pixel k at the height u + (2 k -
    3) i STEP / 256"""
    out = [0] * 256
    ed = edges(look, ladder)
    for k in range(4):
        d = (2 * k - 3) * i * STEP
        n = 0
        for u in range(ULO, UHI):
            h = (u - 128) * 256 + d
            while h >= ed[n][0]:
                n += 1  # h below the band's upper edge
            out[u] |= ed[n][1][2 * odd + (k & 1)] << (6 - 2 * k)
    return out


def geometry(tx, tz, bend=1):
    """(urow: 104 bytes, u + 128 by line; off: 13 x 13, signed; idx: 13 x 13, the slope -NS2 .. NS2;
    lad: 13, the ladder's column by cell row)"""
    t, P = abs(tx), -tz
    s = SIN[t] if tx >= 0 else -SIN[t]
    c, p = COS[t], abs(P) if bend else 0
    ar, ac = (p * FR[t] + 128) >> 8, (p * FC[t] + 128) >> 8
    g = (p * FG[t] + 8) >> 4
    sp = 1 if P >= 0 else -1
    g = g if (P >= 0) == (tx >= 0) else -g
    urow = [0] * 104
    q = (c >> 1) + 128
    for j in range(52):
        h, r = q >> 8, sp * PARR[ar][j]
        urow[51 - j], urow[52 + j] = 128 + P + h - r, 128 + P - h - r
        q += c
    off, idx, lad = [], [], []
    L = -8 * s - 6 * g  # a cell's change along the row, 8.8, by cell row
    # the ladder's axis: x = y tan phi, 8.8 cells
    a = 6 * 256 + 128 - 6 * TANS[t] * (1 if tx >= 0 else -1)
    for r in range(13):
        o, x, S4 = [0] * 13, [0] * 13, (L + 32) >> 6
        for m in range(7):
            n, b = (m * L + 128) >> 8, sp * PARC[ac][m]
            o[6 + m], o[6 - m] = n - b, -n - b
            e = sp * SLC[ac][m]
            for at, v in ((6 + m, S4 - e), (6 - m, S4 + e)):
                x[at] = SLOPE[max(-128, min(127, v)) + 128]
        o[6] = -sp * PARC[ac][0]
        off.append(o)
        idx.append(x)
        lad.append(a >> 8)
        L += g
        a += TANS[t] * (1 if tx >= 0 else -1)
    return urow, off, idx, lad


TANS = [rnd(256 * math.tan(math.radians(ANG * t))) for t in range(TMAX + 1)]
# by quarter lines a cell (8 pixels): 54 / 256 = 8 / STEP, about
SLOPE = [max(-NS2, min(NS2, (54 * v + 128) >> 8)) for v in range(-128, 128)]
_T = {}


def tab(look, i, odd, ladder):
    k = look, i, odd, ladder
    if k not in _T:
        _T[k] = table(*k)
    return _T[k]


# ---- the instrument's case: 15 x 18 cells, still; greys 11, 12, 15 (the joystick's type 0), black
B2 = [[0, 2], [3, 1]]
GREYS = (11, 12, 15)


def inside(mx, y):
    return math.hypot(2 * mx + 1 - 52, y - 51.5) <= RW  # a window pixel in the circle


"""the cells' kinds: g the case, w the window, t the slip ball's tube, l the fire lamp"""
LAMP = [(2, 16), (3, 16), (2, 17), (3, 17)]
TUBE = [(cx, cy) for cy in (15, 16) for cx in range(4, 11)]


def art():
    """(codes: 144 lines x 60 pixels, kinds: by cell, masks: by window cell (row, column) 8
    and-bytes)"""
    H = 8 * CH
    ox, oy = 4, 16  # the window's first pixel in the case
    code = [[0] * 60 for _ in range(H)]
    kind = {(x, y): 'g' for x in range(CW) for y in range(CH)}
    win = [
        [0 <= mx - ox < 52 and 0 <= y - oy < 104 and inside(mx - ox, y - oy) for mx in range(60)]
        for y in range(H)
    ]
    for y in range(H):
        for mx in range(60):
            if win[y][mx]:
                kind[mx // 4, y // 8] = 'w'
    for c in TUBE:
        assert kind[c] == 'g', c
        kind[c] = 't'
    for c in LAMP:
        assert kind[c] == 'g', c
        kind[c] = 'l'

    def box(x, y, x0, y0, x1, y1, r):
        cx, cy = min(max(x, x0 + r), x1 - r), min(max(y, y0 + r), y1 - r)
        return math.hypot(x - cx, y - cy) <= r

    wy = oy + 52
    for y in range(H):
        for mx in range(60):
            x, Y = 2 * mx + 1, y + 0.5
            X, D = x - 60, math.hypot(x - 60, Y - wy)
            k = kind[mx // 4, y // 8]
            g = 0.0
            if box(x, Y, 0, 0, 120, H, 11):
                g = 1.9 + 0.35 * (1 - (x + Y) / (120 + H) * 2)
                if not box(x, Y, 2.2, 1.6, 117.8, H - 1.6, 9.5):
                    g = 3.0 if x + Y < (120 + H) * 0.42 else 0.9
                for sx, sy in ((9, 9), (111, 9), (9, H - 9), (111, H - 9)):
                    q = math.hypot(x - sx, Y - sy)
                    if q < 5:
                        g = (
                            (2.9 if x - sx + Y - sy < 0 else 1.0)
                            if q > 3.6
                            else 0.2
                            if abs((x - sx) - (Y - sy)) < 1.6
                            else 2.3
                        )
                if D < 60.5:
                    g = 0.0
                if 58.2 < D < 60.4:
                    g = 3.0 if X + Y - wy > 0 else 1.2
            q = min(3, max(0, g))
            v = int(q) + (1 if B2[y & 1][mx & 1] < (q - int(q)) * 4 - 0.5 else 0)
            if k == 'w':  # a rim cell: black and its third colour, the marks'
                v = 3 if v >= 3 else 0
            elif k in 'tl':  # black, two colours of its own, 12
                v = 3 if v >= 2 else 0
            code[y][mx] = v
    for a, l in ((0, 8), (10, 5), (20, 5), (30, 8), (45, 5), (60, 8)):  # the bank's marks
        for sg in (1, -1) if a else (1,):
            for n in range(int(l * 2)):
                q = 51.5 + n * 0.4
                X, Y = sg * q * math.sin(math.radians(a)), -q * math.cos(math.radians(a))
                for o in (-0.7, 0.7) if a == 0 else (0,):
                    y, mx = int(math.floor(wy + Y)), int(math.floor((60 + X + o) / 2))
                    if not win[y][mx]:
                        code[y][mx] = 3
    ty = 8 * 16 + 2  # the tube: a shallow bow of glass, two marks
    for y in range(8 * 15, 8 * 17):
        for mx in range(16, 44):
            X = 2 * mx + 1 - 60
            Y = y + 0.5 - ty + X * X / 160.0
            if abs(X) < 27:
                if abs(Y) < 6.2:
                    code[y][mx] = 0
                if abs(Y) < 5 and abs(X) < 26 and mx not in (26, 33):
                    code[y][mx] = 1 if Y > 2 else 2
    for cx, cy, kd in ((24, 8 * 17, 'l'), (96, 8 * 17, 'k')):  # the lamp, the knob
        for y in range(H):
            for mx in range(60):
                X, Y = 2 * mx + 1 - cx, y + 0.5 - cy
                q = math.hypot(X, Y)
                if q < 7.4:
                    code[y][mx] = 0
                if q < 5.7:
                    code[y][mx] = (
                        (2 if X + Y < -2 else 1)
                        if kd == 'l'
                        else 3
                        if X + Y < -3
                        else 2
                        if X + Y < 4
                        else 1
                    )
    masks = {}
    for (cx, cy), k in kind.items():
        if k != 'w':
            continue
        m = []
        for j in range(8):
            v = 0
            for i in range(4):
                mx, y = (cx - 1) * 4 + i, (cy - 2) * 8 + j
                keep = inside(mx, y)
                if keep:  # the ball's shade towards the rim, more at the lower right
                    X, Y = 2 * mx + 1 - 52, y - 51.5
                    d = math.hypot(X, Y)
                    lv = (d - 43) / 7 * 2.2 + ((X + Y) / d * 0.9 if d > 44 else 0) if d > 43 else 0
                    if d > 43 and B2[y & 1][mx & 1] < lv - 0.4:
                        keep = False
                v = v << 2 | (3 if keep else 0)
            m.append(v)
        masks[cy - 2, cx - 1] = m
    return code, kind, masks


def art_bytes(code, cx, cy):
    return [sum(code[cy * 8 + j][cx * 4 + i] << (6 - 2 * i) for i in range(4)) for j in range(8)]


def window(tx, tz, look):
    """{(cell row, column): 8 bytes} of the window's cells"""
    code, kind, masks = _art()
    urow, off, idx, lad = geometry(tx, tz, LOOKS[look]['bend'])
    out = {}
    for (r, b), m in masks.items():
        ring = art_bytes(code, b + 1, r + 2)
        T = [tab(look, idx[r][b], y, abs(b - lad[r]) <= LADW) for y in (0, 1)]
        out[r, b] = [
            T[j & 1][max(0, min(255, urow[8 * r + j] + off[r][b]))] & m[j] | ring[j]
            for j in range(8)
        ]
    return out


_A = []


def _art():
    if not _A:
        _A.append(art())
    return _A[0]


def colours(kind, look, press):
    """a cell's three colours"""
    L = LOOKS[look]
    return (
        GREYS
        if kind == 'g'
        else L['cols']
        if kind == 'w'
        else L['tube'] + (12,)
        if kind == 't'
        else (10, 1, 12)
        if press >= 3
        else (2, 10, 12)
    )


# ---- the sprites: the weapon's sight on the glass and its black edge, the bank's pointer, the slip ball; the fight's two
# before them (gunsight.py)
def sight(look):
    """48 x 21 from the first of the sprites' lines on, the same from the bottom up: the gun's ring
    and dot, the laser's crosshair, the missile's small marker"""
    g = [[0] * 48 for _ in range(21)]
    for y in range(1, 20):  # its edge needs the first and the last line
        for x in range(48):
            X, Y = abs(x - 23.5), y - 10
            d = math.hypot(X, Y)
            if look == 0:
                v = abs(d - 9.2) < 0.75 or d < 1.5 or Y == 0 and 10 < X < 17
            elif look == 1:
                v = (
                    Y == 0
                    and 3 < X < 23
                    or X < 1.1
                    and abs(Y) > 2
                    or X in (10.5, 18.5)
                    and abs(Y) < 3
                )
            else:
                v = abs(d - 3.2) < 0.6 or Y == 0 and 4 < X < 9 or X < 1.1 and 3 < abs(Y) < 7
            g[y][x] = int(v)
    return g


def edge(g):
    """a shape's black edge: a pixel more all round"""
    H, W = len(g), len(g[0])

    def at(x, y):
        return 0 <= y < H and 0 <= x < W and g[y][x]

    return [
        [int(any(at(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1))) for x in range(W)]
        for y in range(H)
    ]


def pointer(n):
    """12 x 11: the triangle turned by n * 9 steps of the tilt (n > 0: the horizon's right end
    up)"""
    a = math.radians(-ANG * 9 * n)
    out = []
    for y in range(11):
        row = []
        for x in range(12):
            hit = 0
            for sy in (-0.25, 0.25):
                for sx in (-0.25, 0.25):
                    X, Y = x + sx - 5.5, y + sy - 5
                    u, v = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
                    hit += -5 <= v <= 4 and abs(u) <= (v + 5.6) * 0.56
            row.append(int(hit >= 2))
        out.append(row)
    return out


BALL = [[int(math.hypot(x - 4, y - 4) < 4.6) for x in range(9)] for y in range(9)]
PR = 43  # the pointer's distance from the centre
PTX = [(PR * s + 128) >> 8 for s in SIN]
PTY = [(PR * (c - 1) + 128) >> 8 for c in COS]
SLIPMAX = 18


def slip(sl, tx):
    """the slip ball's place after a picture: it rolls to the side the stick leans to (and stays
    while it does), 4 pixels at most"""
    w = max(-SLIPMAX, min(SLIPMAX, (tx + (tx >> 2)) >> 1))
    return sl + max(-4, min(4, w - sl))


def sprites(tx, sl, look, fight=()):
    """[(x, line of the picture, colour, rows of pixels, twice the size: 1, the height: 2)] from the
    front to the back; fight: gunsight.py's (more than two of them: the big blast, in the sight's
    place)"""
    t, sg = abs(tx), 1 if tx >= 0 else -1
    out = [s for s in fight if s]
    out.append((CX - 6 - sg * PTX[t], CY - 5 - PTY[t], 1, pointer(sg * ((t + 4) // 9)), 0))
    if len(fight) < 3:
        out += [
            (CX - 24, CY - 10, LOOKS[look]['sight'], sight(look), 0),
            (CX - 24, CY - 10, 0, edge(sight(look)), 0),
        ]
    y = 8 * (ROW + 16) + 2
    out.append((CX - 4 + sl, y - 4 - (sl * sl + 80) // 160, 0, BALL, 0))
    return out


# ---- the assembler's files (build.py): the constants, the row code, the masks, the tables
# the pattern tables: 44 pages, by (slope + 5) * 4 + 2 (the ladder's cells) + 1 (the odd lines)
TABS = 0x4000
# the sprites' images in VIC bank 0: the shot, the UFO, the pointer, the sight
BLOCKS = (255, 254, 9, 10, 11, 14, 15, 253)
# (left, right), its edge, the ball


def rows_asm(name, vals, per=16):
    vals = [v & 255 for v in vals]
    return (
        '\n'.join(
            (f'{name:8s}' if i == 0 else ' ' * 8)
            + ' .byte '
            + ', '.join(map(str, vals[i : i + per]))
            for i in range(0, len(vals), per)
        )
        + '\n'
    )


def packed(g, width):
    """a shape's rows as width bytes each"""
    out = []
    for r in g:
        r = list(r) + [0] * (8 * width - len(r))
        out += [sum(r[8 * b + i] << (7 - i) for i in range(8)) for b in range(width)]
    return out


def images():
    """the ball: block 253, right after the bitmap (build.py); 254 and 255 are the fight's"""
    return bytes((packed(BALL, 3) + [0] * 192)[:192])


def asm(out):
    """build/joystick/gyroconst.inc, gyrogen.inc (what gyro.s gygen makes the drawing's code from),
    gyromask.inc (the rim's bytes), gyroini.inc (what gy_init reads), gyroband.inc (the looks'
    bands, the pointer's images), gyrotab.inc (the rest)"""
    from pathlib import Path

    out = Path(out)
    code, kind, masks = art()
    head = '; made by parts/joystick/gyro.py: do not edit\n'
    c = dict(
        GCOL=COL, GROW=ROW, GCX=CX, GCY=CY, GTABS=TABS, GU0=U0, GUB=UB, GULO=ULO + U0 - 128,
        GUHI=UHI + U0 - 128, GNS2=NS2, GLADW=LADW, GSLIPMAX=SLIPMAX, GPAGES=(2 * NS2 + 1) * 4,
        GLOOKS=len(LOOKS), GPR=PR,
    )  # fmt: skip
    c.update({f'GBLK{i}': b for i, b in enumerate(BLOCKS)})
    mk, seen, stream = [], {}, []

    def mask(v):  # equal ones once: from 1 on
        v = tuple(v)
        if v not in seen:
            seen[v] = len(seen) + 1
            mk.append(rows_asm(f'gm{len(seen)}', v))
        return seen[v]

    gbc = 1  # how long the code is
    for r in range(13):
        cells = [b for b in range(13) if (r, b) in masks]
        gbc += 5 + 2 * len(cells) + 3 * sum(any(masks[r, b][j] for b in cells) for j in range(8))
        for b in cells:
            # by cell 0, or the mask it is anded with, + 128: and the one it is ored with
            m, ring = masks[r, b], art_bytes(code, b + 1, r + 2)
            assert any(v != 255 for v in m) or not any(ring)
            # where nothing of the glass shows nothing is drawn: the rim is there
            more = any(v and g for v, g in zip(m, ring))
            stream.append(mask(m) | 128 * more if any(v != 255 for v in m) else 0)
            if more:
                stream.append(mask(ring))
            gbc += sum(5 + 2 * (v != 255) + 2 * (g != 0) for v, g in zip(m, ring) if v)
    assert len(seen) < 128 and len(stream) < 256
    c.update(GBCLEN=gbc)
    (out / 'gyroconst.inc').write_text(head + ''.join(f'{k} = {v}\n' for k, v in c.items()))
    (out / 'gyrogen.inc').write_text(head + rows_asm('gmks', stream))
    (out / 'gyromask.inc').write_text(head + ''.join(mk))
    t = [head]
    q = [head]

    def span(f):
        return [f([b for b in range(13) if (r, b) in masks]) for r in range(13)]

    q.append(rows_asm('grow0', span(min)))  # a cell row's first window cell, how many
    q.append(rows_asm('grown', span(len)))
    for n, v in (
        ('gsin', SIN),
        ('gcos', [x - 1 for x in COS]),
        ('gfr', FR),
        ('gfc', FC),
        ('gfg', FG),
        ('gtan', TANS),
    ):
        assert max(v) < 256, n
        t.append(rows_asm(n, v))
    ini = [head] + [rows_asm(n, v) for n, v in (('gsqr', SQR), ('gsqc', SQC), ('gslm', SLM))]
    # the slopes' offsets of the four pixels: - (2 k - 3) i STEP by k = 0, and its step
    sl = range(-NS2, NS2 + 1)
    t.append(
        rows_asm('ge0l', [3 * i * STEP for i in sl])
        + rows_asm('ge0h', [(3 * i * STEP) >> 8 for i in sl])
    )
    t.append(
        rows_asm('gesl', [-2 * i * STEP for i in sl])
        + rows_asm('gesh', [(-2 * i * STEP) >> 8 for i in sl])
    )
    for l in range(len(LOOKS)):
        # the looks' bands: an edge (256ths), a byte for the even lines, the odd
        b = []
        for e, cs in edges(l, 0):
            # as a table's entry; + 255: the first one above it
            e = max(16, min(248, U0 + e / 256)) * 256
            e = int(e) + 255
            b += [e & 255, e >> 8] + [(cs[2 * y] << 2 | cs[2 * y + 1]) * 0x11 for y in (0, 1)]
        q.append(rows_asm(f'gb{l}', b))
    q.append(
        'gbl     .byte '
        + ', '.join(f'<gb{l}' for l in range(len(LOOKS)))
        + '\ngbh     .byte '
        + ', '.join(f'>gb{l}' for l in range(len(LOOKS)))
        + '\n'
    )
    for name, n in (('gmku', 1), ('gmkd', -1)):
        # the marks' code at each pixel, over and under the horizon
        q.append(
            rows_asm(
                name, [(L['mark'](n)[k & 1] or 0) << (6 - 2 * k) for L in LOOKS for k in range(4)]
            )
        )
    t.append(
        rows_asm('gcscr', [L['cols'][0] << 4 | L['cols'][1] for L in LOOKS])
        + rows_asm('gcram', [L['cols'][2] for L in LOOKS])
    )
    t.append(rows_asm('gtub', [L['tube'][0] << 4 | L['tube'][1] for L in LOOKS]))
    t.append(
        rows_asm('gbend', [L['bend'] for L in LOOKS])
        + rows_asm('gsigc', [L['sight'] for L in LOOKS])
    )
    q.append(rows_asm('gpim', [v for n in range(-4, 5) for v in packed(pointer(n), 2)], 22))
    (out / 'gyroini.inc').write_text(''.join(ini))
    (out / 'gyrotab.inc').write_text(''.join(t))
    (out / 'gyroband.inc').write_text(''.join(q))


if __name__ == '__main__':
    import sys

    asm(sys.argv[1])
