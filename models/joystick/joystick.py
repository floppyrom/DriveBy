"""The live 3D joystick's exact integer model: what the C64 sends the drives, and what they send
back. kernel.s is checked against it packet for packet (check_kernel.py).

The view is fixed. The screen is a multicolour bitmap of 160 x 192 pixels, each two wide, in
40 x 24 cells of 4 x 8; a cell shows black and three colours of its own. Coordinates across the
screen (px) are in hires pixels, so a multicolour pixel mx samples px = 2 mx.

sprite.py renders two layers once: the static one (the base, its collar and feet) and the stick
upright, a sprite whose pixels hold a class of surface normal. For a tilt (tx, tz) of the stick:

- a screen pixel's offset (dx, dy) from the stick's foot goes to the sprite pixel
  (A dx - B dy, E dx + D dy): the stick turned and foreshortened,
- every class gets a shade, lit for the tilt: a nibble, a quarter step along its colour ramp,
- the stick's shadow on the base's top is a capsule on that plane.

A pixel takes the stick where the sprite covers it, else the static layer, darker in the shadow.
A cell is red or grey by its majority, takes three neighbouring colours of that ramp, and dithers
between them with a 4 x 4 Bayer matrix.
"""

import math
import pickle
from math import isqrt
from pathlib import Path

import numpy as np
import sprite as S

OUT = S.OUT
W, H = 160, 192
CW, CH = 40, 24
FX, FY = 160, 124  # the foot: the stick's pivot on the screen
NGREY, NCLASS = S.NGREY, S.NCLASS
SL = 96  # the stick's length, of which tx and tz are the tip's offsets
TILT = 36  # the most of either
CYAW, SYAW = 202, -158  # the view's yaw (-38 degrees): cos and sin, * 256
CEL, SEL = 237, 96  # its elevation (22 degrees): cos and sin, * 256
AY0 = (CEL * SL) >> 8  # the upright stick's height on the screen
GREY = (0, 11, 12, 15, 1)  # the ramps, black first
RED = (0, 9, 2, 10, 1)
BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
SHR = 15  # the shadow's half width on the base's top
MAXB = 250  # a drive's packet: at most this many bytes after its count
BOXW = 51  # the most the tip moves on the screen's plane, |wx| and |wz|


# ---- the stick follows the joystick ----
def advance(state, joy, reset=False):
    """the next state (tx, tz, vx, vz, press): the tilt and its speed, a damped spring towards the
    joystick's direction on each axis, and how far fire is pressed in, 0 to 6"""
    tx, tz, vx, vz, press = (0, 0, 0, 0, 0) if reset else state
    wx = (bool(joy & 8) - bool(joy & 4)) * 30  # right, left
    wz = (bool(joy & 1) - bool(joy & 2)) * 30  # up, down (up is forward)
    vx = vx + ((wx - tx) >> 2) - (vx >> 1)
    vz = vz + ((wz - tz) >> 2) - (vz >> 1)
    tx = max(-TILT, min(TILT, tx + vx))
    tz = max(-TILT, min(TILT, tz + vz))
    press = min(6, press + 3) if joy & 16 else max(0, press - 2)
    return tx, tz, vx, vz, press


# ---- the C64's parameters ----
def tip_plane(tx, tz):
    """the tip's offset turned into the view: across the screen, and into it"""
    return (CYAW * tx - SYAW * tz) >> 8, (SYAW * tx + CYAW * tz) >> 8


def drawn(tx, tz):
    """a tilt's map A, B, D, E, its shadow's run sx, sz, and the tip's offset wx, wz in the view"""
    ty = isqrt(max(SL * SL - tx * tx - tz * tz, 0))
    wx, wz = tip_plane(tx, tz)
    ay = (CEL * ty - SEL * wz) >> 8
    n2 = wx * wx + ay * ay
    n = isqrt(n2)
    # the light's run per unit of height is 10/16 right and 7/16 away from the viewer
    sx = wx + ((10 * (ty + 104)) >> 4)
    sz = wz - ((7 * (ty + 104)) >> 4)
    sx, sz = max(-127, min(127, sx)), max(-127, min(127, sz))
    return (
        (ay << 7) // n, (wx << 7) // n, (ay * AY0 << 7) // n2, (wx * AY0 << 7) // n2, sx, sz, wx,
        wz,
    )  # fmt: skip


def tilt_class(tx, tz):
    """the tilt's entry in the table of shades"""
    return (tx + TILT) // 4, (tz + TILT) // 4


def params(tx, tz, press, Tb):
    """a picture's 16 parameter bytes: the map A, B, D, E (* 128; B and E signed), the 14 classes'
    shades as nibbles, the shadow's run, and the cells to draw (the first and last column, the
    first row)"""
    A, B, D, E, sx, sz, wx, wz = drawn(tx, tz)
    lum = list(Tb['lumt'][tilt_class(tx, tz)])
    if press >= 3:
        lum = lum[: NGREY + 1] + [max(1, (v * 11) >> 4) for v in lum[NGREY + 1 :]]
    shades = [lum[1 + 2 * i] | lum[2 + 2 * i] << 4 for i in range(7)]
    left, right, top = boxes(Tb)
    box = [left[wx + BOXW], right[wx + BOXW], top[wz + BOXW]]
    return [int(v) for v in [A, B & 255, D, E & 255, *shades, sx & 255, sz & 255, *box]]


def boxes(Tb):
    """the cells the stick and its shadow may touch, by the tip's place in the view: from column
    left[wx + BOXW] to right[wx + BOXW], from row top[wz + BOXW] down"""
    if 'boxes' not in Tb:
        left, right, top = [CW - 1] * (2 * BOXW), [0] * (2 * BOXW), [CH - 1] * (2 * BOXW)
        for tx in range(-TILT, TILT + 1):
            for tz in range(-TILT, TILT + 1):
                i, j = (BOXW + w for w in tip_plane(tx, tz))
                cx0, cx1, cy0 = tilt_box(tx, tz, Tb)
                left[i], right[i], top[j] = min(left[i], cx0), max(right[i], cx1), min(top[j], cy0)
        Tb['boxes'] = left, right, top
    return Tb['boxes']


def tilt_box(tx, tz, Tb):
    """one tilt's first and last column and first row: the sprite's corners mapped back to the
    screen and the shadow's two ends, with a pixel of margin"""
    A, B, D, E, sx, sz, *_ = drawn(tx, tz)
    det = A * D + B * E
    xs, ys = [], []
    for ex in (Tb['exmin'], Tb['exmax']):
        for ey in (Tb['eymin'], Tb['eymax']):
            xs.append(FX + ((D * ex + B * ey) << 7) // det)
            ys.append(FY - ((A * ey - E * ex) << 7) // det)
    p0x, p0z = Tb['p0']
    x0, x1, y0, y1 = Tb['topbox']  # the shadow falls on the base's top only
    for wx, wz in ((p0x, p0z), (p0x + sx, p0z + sz)):
        for r in (-SHR, SHR):
            xs.append(max(x0, min(x1, FX + wx + r)))
            ys.append(max(y0, min(y1, zrow(wz + r, Tb))))
    cx0 = max(0, (min(xs) - 2) // 8)
    cx1 = min(CW - 1, (max(xs) + 2) // 8)
    return int(cx0), int(cx1), int(max(0, (min(ys) - 2) // 8))


def zrow(z, Tb):
    """the first screen row where the plane of the base's top reaches z"""
    return next((py for py in range(H) if Tb['planez'][py] >= z), H - 1)


# ---- a pixel, a cell: what each drive computes ----
def signed(v):
    return v - 256 if v & 128 else v


def unpack(pb):
    """the parameter bytes as the drives read them"""
    lum = [0]
    for i in range(7):
        lum += [pb[4 + i] & 15, pb[4 + i] >> 4]
    return dict(
        A=pb[0], B=signed(pb[1]), D=pb[2], E=signed(pb[3]), lum=lum,
        sx=signed(pb[11]), sz=signed(pb[12]),
    )  # fmt: skip


def shadow_fn(P, Tb):
    """whether a pixel of the base's top is in the stick's shadow: within SHR of the run from p0 by
    (sx, sz) on the top's plane"""
    sx, sz = P['sx'], P['sz']
    n2 = sx * sx + sz * sz
    limit = SHR * isqrt(n2)
    p0x, p0z = Tb['p0']

    def shaded(px, py):
        qx, qz = px - FX - p0x, Tb['planez'][py] - p0z
        t = qx * sx + qz * sz
        if t < 0:
            return qx * qx + qz * qz <= SHR * SHR
        if t > n2:
            ux, uz = qx - sx, qz - sz
            return ux * ux + uz * uz <= SHR * SHR
        return -limit <= qx * sz - qz * sx <= limit

    return shaded


def texel(mx, py, P, Tb):
    """the sprite's class at a screen pixel, or None outside it"""
    dx, dy = 2 * mx - FX, FY - py
    ex = signed(((P['A'] * dx - P['B'] * dy) >> 8) & 255)
    ey = signed(((2 * (P['E'] * dx + P['D'] * dy)) >> 8) & 255)
    first, row = Tb['rows'].get(ey, (0, ()))
    return row[ex - first] if 0 <= ex - first < len(row) else None


def pixel(mx, py, P, Tb, shaded):
    """(shaded, red, shade); not shaded: empty or ink, both black"""
    c = texel(mx, py, P, Tb)
    if c is not None:
        return c != 0, c > NGREY, P['lum'][c]
    if Tb['sstate'][py][mx] != 2:
        return False, False, 0
    shade = Tb['snib'][py][mx]
    if Tb['top'][py][mx] and shaded(2 * mx, py):
        shade = max(1, (shade * 5) >> 4)
    return True, False, shade


def levels(b):
    """by shade 0 to 15 (the level below, the Bayer limit): a pixel takes the level above when its
    Bayer value is below the limit. The levels: 0, 4 b, 4 b + 4, 4 b + 8"""
    steps = [0, 4 * b, 4 * b + 4, 4 * b + 8]
    out = []
    for p in range(16):
        if p >= steps[3]:
            out.append((3, 0))
            continue
        i = max(j for j in range(3) if steps[j] <= p)
        out.append((i, -(-16 * (p - steps[i]) // (steps[i + 1] - steps[i]))))
    return out


# the drives keep one table: a shade at b = 2 is looked up as a shade at b = 1, so the odd ones
# below 8 take the next half step
Q2 = [(p + 1) // 2 if p < 8 else p - 4 for p in range(16)]
LEV = {1: levels(1)}
LEV[2] = [LEV[1][q] for q in Q2]
assert all(LEV[2][p] == levels(2)[p] for p in range(16) if p % 2 == 0 or p > 7)


def cell(cx, cy, P, Tb, shaded):
    """a cell's type (bit 1: red; bit 0: the ramp a step brighter) and its 8 bitmap bytes"""
    pix = [[pixel(cx * 4 + i, cy * 8 + j, P, Tb, shaded) for i in range(4)] for j in range(8)]
    lit = [(red, shade) for row in pix for is_lit, red, shade in row if is_lit]
    if not lit:
        return 0, [0] * 8
    is_red = 2 * sum(red for red, _ in lit) > len(lit)
    b = 2 if max(shade for _, shade in lit) >= 14 else 1
    out = []
    for j, row in enumerate(pix):
        v = 0
        for i, (is_lit, _, shade) in enumerate(row):
            code = 0
            if is_lit:
                low, limit = LEV[b][shade]
                code = min(3, low + (BAYER[(j & 3) * 4 + (cx * 4 + i & 3)] < limit))
            v = v << 2 | code
        out.append(v)
    return is_red * 2 + b - 1, out


def colours(t):
    """a type's screen byte (01: its high nibble, 10: its low one) and colour RAM (11)"""
    ramp = RED if t & 2 else GREY
    b = (t & 1) + 1
    return ramp[b] << 4 | ramp[b + 1], ramp[b + 2]


# ---- which drive draws what ----
def dynamic_cells(Tb):
    """the cells the stick or its shadow can reach, row by row: every tilt on a grid of 6, with a
    cell of margin for the tilts between"""
    cached = OUT / 'cells.txt'
    if cached.exists():
        return [tuple(map(int, line.split())) for line in cached.read_text().splitlines()]
    reached = set()
    for tx in range(-TILT, TILT + 1, 6):
        for tz in range(-TILT, TILT + 1, 6):
            P = unpack(params(tx, tz, 0, Tb))
            shaded = shadow_fn(P, Tb)
            for cy in range(CH):
                for cx in range(CW):
                    if (cx, cy) not in reached and touches(cx, cy, P, Tb, shaded):
                        reached.add((cx, cy))
    columns = {}
    for cx, cy in reached:
        for y in range(max(0, cy - 1), min(CH, cy + 2)):
            columns.setdefault(y, set()).update((max(0, cx - 1), cx, min(CW - 1, cx + 1)))
    out = [(cx, cy) for cy, xs in sorted(columns.items()) for cx in range(min(xs), max(xs) + 1)]
    cached.write_text(''.join(f'{cx} {cy}\n' for cx, cy in out))
    return out


def touches(cx, cy, P, Tb, shaded):
    """whether the stick or its shadow covers a pixel of the cell"""
    for py in range(cy * 8, cy * 8 + 8):
        for mx in range(cx * 4, cx * 4 + 4):
            if texel(mx, py, P, Tb) is not None or (Tb['top'][py][mx] and shaded(2 * mx, py)):
                return True
    return False


def owners():
    """the drive that draws each dynamic cell (owners.txt: shared out by measured cycles)"""
    lines = Path(__file__).with_name('owners.txt').read_text().splitlines()
    rows = [tuple(map(int, line.split())) for line in lines if line and line[0] != '#']
    return {(cx, cy): drive for cx, cy, drive in rows}


OWNERS = owners()


def owner(cx, cy):
    return OWNERS.get((cx, cy), (cx + cy) % 4)


# ---- the packets ----
_SENT = {}  # by drive and cell, what the drive sent last


def reset_packets():
    _SENT.clear()


def static_cell(cx, cy, Tb):
    """a cell without the stick: its type and its bitmap bytes"""
    P = dict(A=128, B=0, D=128, E=0, lum=[0] * 16)
    t, rows = cell(cx, cy, P, {**Tb, 'rows': {}}, lambda px, py: False)
    return [t, *rows]


def packet(tx, tz, press, drive, Tb, dyn):
    """a drive's packet: its length, then a record per changed cell. A record is a head (bits 2-4
    the first changed row, 5-7 how many more; bits 0-1 the cell's index less the last record's, 1
    to 3, or 0: the index follows, with bit 7 and then the type when that changed), then the
    changed rows"""
    P = unpack(params(tx, tz, press, Tb))
    shaded = shadow_fn(P, Tb)
    mine = [c for c in dyn if owner(*c) == drive]
    body, last = [], -1
    for k, (cx, cy) in enumerate(mine):
        old = _SENT.setdefault((drive, k), static_cell(cx, cy, Tb))
        t, rows = cell(cx, cy, P, Tb, shaded)
        if [t, *rows] == old:
            continue
        changed = [j for j in range(8) if rows[j] != old[1 + j]] or [0]
        a, b = changed[0], changed[-1]
        head, new, step = (b - a) << 5 | a << 2, t != old[0], k - last
        if step < 4 and not new:
            record = [head | step]
        else:
            record = [head, k | new << 7] + [t] * new
        if len(body) + 4 + b - a > MAXB:  # the longest head's bytes: the cell waits
            break
        last = k
        body += record + rows[a : b + 1]
        _SENT[drive, k] = [t, *rows]
    return [len(body), *body]


# ---- whole pictures ----
def picture(tx, tz, press, Tb):
    """every cell, by its place: its type and its bitmap bytes"""
    P = unpack(params(tx, tz, press, Tb))
    shaded = shadow_fn(P, Tb)
    return {(cx, cy): cell(cx, cy, P, Tb, shaded) for cy in range(CH) for cx in range(CW)}


PAL = [
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189),
    (139, 63, 150), (85, 160, 73), (64, 49, 141), (191, 206, 114),
    (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
    (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159),
]  # fmt: skip


def image(pic):
    """a picture as an image, four times as wide and twice as high"""
    from PIL import Image

    img = np.zeros((H, W * 2, 3), np.uint8)
    for (cx, cy), (t, rows) in pic.items():
        screen, cram = colours(t)
        inks = [0, screen >> 4, screen & 15, cram]
        for j in range(8):
            for i in range(4):
                x = cx * 8 + 2 * i
                img[cy * 8 + j, x : x + 2] = PAL[inks[rows[j] >> (6 - 2 * i) & 3]]
    return Image.fromarray(img).resize((W * 4, H * 2), Image.NEAREST)


# ---- the tables, from sprite.py's layers ----
def tilt_rot(tx, tz):
    """the stick's rotation for the tip's offset (tx, tz), in the view's frame: the shortest turn
    from upright"""
    ty = math.sqrt(max(SL * SL - tx * tx - tz * tz, 0))
    d = np.array([tx, ty, tz]) / SL
    up = np.array([0, 1.0, 0])
    v = np.cross(up, d)
    skew = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    turn = np.eye(3) + skew + skew @ skew / (1 + up @ d)
    c, s = math.cos(S.YAW), math.sin(S.YAW)
    yaw = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
    return yaw @ turn @ yaw.T


def shades(lum, ramp):
    """brightnesses as nibbles: quarter steps along a ramp, 1 to 15"""
    position = np.interp(lum * S.DARK, np.array([v for _, v in ramp]), np.arange(5))
    return np.clip(np.round(position * 4), 1, 15)


def sprite_rows(covered, cls):
    """the sprite by its rows above the foot: the first pixel from the foot, and the classes"""
    ys, xs = np.nonzero(covered)
    rows = {}
    for py in range(ys.min(), ys.max() + 1):
        c = xs[ys == py]
        if len(c):
            row = [int(cls[py, x]) if covered[py, x] else 0 for x in range(c.min(), c.max() + 1)]
            rows[FY - py] = (c.min() - FX // 2, row)
    return rows


def tilt_shades(normals):
    """by the tilt's class, every normal class's shade"""
    out = {}
    for qx in range(19):
        for qz in range(19):
            turned = tilt_rot(qx * 4 - TILT + 2, qz * 4 - TILT + 2) @ normals.T
            lum = S.lum_of(turned.T)
            ramps = [S.RRAMP if c > NGREY else S.GRAMP for c in range(NCLASS)]
            out[qx, qz] = [0] + [int(shades(lum[c], ramps[c])) for c in range(1, NCLASS)]
    return out


def tables():
    T = dict(np.load(OUT / 'sprite.npz'))
    rows = sprite_rows(T['gcov'], T['gcls'])
    solid, ink, top = T['sobj'] != 0, T['sink'], T['top']
    snib = np.where(solid & ~ink, shades(T['slum'], S.GRAMP), 0).astype(int)
    sstate = np.where(solid, np.where(ink, 1, 2), 0)  # 0 empty, 1 ink, 2 shaded

    # the plane of the base's top: its z at each screen row, and where the pivot's shadow falls
    ytop = float(T['ytop'])
    planez = []
    for py in range(H):
        up = H / 2 - py - 0.5
        z = ((ytop - S.CENTRE[1]) * math.cos(S.EL) - up) / math.sin(S.EL)
        planez.append(int(math.floor(z)))
    k = (S.PIVOT[1] - ytop) / S.LIGHT[1]
    p0 = tuple(int(round(S.PIVOT[i] - S.LIGHT[i] * k)) for i in (0, 2))

    ys, xs = np.nonzero(top)
    first = min(r[0] for r in rows.values())
    last = max(r[0] + len(r[1]) - 1 for r in rows.values())
    return dict(
        rows=rows,
        snib=snib.tolist(),
        sstate=sstate.tolist(),
        top=top.tolist(),
        planez=planez,
        p0=p0,
        lumt=tilt_shades(T['normals']),
        topbox=(2 * int(xs.min()), 2 * int(xs.max()) + 1, int(ys.min()), int(ys.max())),
        eymin=min(rows),
        eymax=max(rows),
        exmin=2 * first,
        exmax=2 * last + 1,
        exmin2=first,
        exmax2=last,
    )


def load():
    """the tables, kept in build/joystick/model.pkl"""
    cached = OUT / 'model.pkl'
    if not cached.exists():
        cached.write_bytes(pickle.dumps(tables()))
    return pickle.loads(cached.read_bytes())
