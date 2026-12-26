"""The end part (parts/end): the integer model that the drive kernel (kernel.s) follows byte for
byte, and the C64's text layout. Previews: python3 parts/end/model.py [out dir].

The screen: a vertical scroller of proportional text (font.py) in character mode, 16 pixels a text
line, and the glass jelly over it: four multicolour sprites (its body, drawn once for each of 8
squash levels) under four hires sprites, both 2 x 2 and expanded to 96 x 84 pixels, and two
multicolour sprites for its face. The hires sprites are the jelly's lens: each drive renders one
of them every picture, the text behind the jelly seen through it, magnified in the middle and
squeezed at the edge.

Coordinates: x 0-319 (screen pixels), y in raster lines. Content row Y (text line L has rows
16 L .. 16 L + 15, its glyph rows at 16 L + 2 .. 16 L + 12) shows at raster line Y - S + TOP, S
the scroll (the C64: YSCROLL = 7 - (S & 7), the first character row content row S & ~7). The
text loops: content row Y is row Y mod HT of the text (HT = 16 lines).

The jelly: its block of 96 x 84 pixels has its feet (the bottom middle) at (jx, jy); the body's
ellipse (half axes a, b by the squash level) has its middle at (jx, jy - b), between pixel rows.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font as F  # noqa: E402

TOP = 55  # raster line of content row S; the text shows on lines 55-246
LINE = 16
ROW0 = 2  # a line's first glyph row
BH = 84
# (a, b) by level
SQ = [(34, 42), (36, 40), (38, 38), (40, 36), (42, 34), (44, 32), (46, 30), (47, 28)]
ROUND = 2  # the level at rest
LENS = 0.86  # the lens: inside 0.86 of the ellipse, the rest is the body's rim
QN = 32  # q (the lens' r^2 in 1/QN of its edge's): inside below QN
M0, M1 = 0.50, 0.55  # the source's offset: m = M0 + M1 r^4 of the pixel's (2x in the middle)
NI, NJ = 24, 28  # the lens tables: i 0-23 (columns from the middle), j 0-27 (rows)
# physics: 1/16 pixel, two steps a picture (50 a second)
G = 6
FLOOR = 244 * 16  # the feet's lowest line (the text's last visible line 246)
# and highest (the block's top at line 62: the logo's sprites end at 57, then the C64 sets the
# jelly's pointers: host.s e2)
CEIL = 146 * 16
XMIN, XMAX = 52 * 16, 268 * 16
HOP = 128  # a hop's speed up
VXMAX = 48
# the input byte (the frame's third parameter): beat, hop, left, right
IN_BEAT, IN_HOP, IN_LEFT, IN_RIGHT = 1, 2, 4, 8
# the face's pictures
F_AHEAD, F_LEFT, F_RIGHT, F_UP, F_BLINK, F_HAPPY = range(6)


def m_tab():
    """m by q, 256ths"""
    return [round(256 * (M0 + M1 * ((q + 0.5) / QN) ** 2)) for q in range(QN)]


M_TAB = m_tab()
# T[k][q]: (2k + 1) m / 256, the source's offset for a pixel 2k + 1 from the middle (half pixels)
T = [[((2 * k + 1) * M_TAB[q]) >> 8 for q in range(QN)] for k in range(NI)]


def q_tabs(level):
    """qx[i] (i 0-23), qy[j] (j 0-27): the lens' terms in 1/QN, 255 = outside on its own"""
    a, b = SQ[level]
    sc = QN / (LENS * LENS)
    qx = [min(255, int(((2 * i + 1) / a) ** 2 * sc)) for i in range(NI)]
    qy = [min(255, int(((2 * j + 1) / b) ** 2 * sc)) for j in range(NJ)]
    return qx, qy


QT = [q_tabs(lv) for lv in range(8)]


def asr(v, n):
    """v >> n, toward minus infinity (Python's >> on negatives, the drive's cmp #$80 / ror)"""
    return v >> n


class Jelly:
    """the physics (kernel.s k_begin): two steps a picture, the same on every drive"""

    def __init__(self):
        self.x, self.y = 160 * 16, FLOOR
        self.vx, self.vy = 0, 0
        self.s, self.vs = 0, 0  # squash (256ths), its speed
        self.blink = 0
        self.rnd = 0x5A
        self.face = F_AHEAD

    def rand(self):
        self.rnd = (self.rnd * 5 + 1) & 255
        return self.rnd

    def step(self, inp):
        self.vy += G
        if inp & IN_LEFT:
            self.vx -= 2
        if inp & IN_RIGHT:
            self.vx += 2
        self.vx = max(-VXMAX, min(VXMAX, self.vx))
        self.x += self.vx
        self.y += self.vy
        if self.x < XMIN:
            self.x, self.vx = XMIN, -self.vx
            self.vx -= asr(self.vx, 2)
        if self.x > XMAX:
            self.x, self.vx = XMAX, -self.vx
            self.vx -= asr(self.vx, 2)
        if self.y >= FLOOR:
            self.y = FLOOR
            if self.vy > 0:
                self.vs += self.vy  # the landing squashes it
                self.vy = -(self.vy - asr(self.vy, 2)) if self.vy > 48 else 0
            if self.vy == 0:
                if inp & (IN_BEAT | IN_HOP):
                    self.vy = -HOP
                    if not inp & (IN_LEFT | IN_RIGHT):  # a random step, towards the middle
                        self.vx = (self.rand() & 31) - 16 + asr(160 * 16 - self.x, 7)
                    self.vs -= 40  # and the take-off stretches it
                elif self.vx > 0:  # on the floor it slows down to a stop
                    self.vx -= 1 + (self.vx >> 3)
                elif self.vx < 0:
                    self.vx += 1 + (-self.vx >> 3)
        if self.y < CEIL:
            self.y, self.vy = CEIL, 0
        # the squash: a damped spring
        self.vs += -asr(self.s, 3) - asr(self.vs, 3)
        self.s = max(-255, min(255, self.s + self.vs))
        self.blink = (self.blink + 1) & 255
        if self.blink < 8:
            self.face = F_BLINK
        elif self.s > 80:
            self.face = F_HAPPY
        elif self.vy < -40:
            self.face = F_UP
        elif self.vx < -8:
            self.face = F_LEFT
        elif self.vx > 8:
            self.face = F_RIGHT
        else:
            self.face = F_AHEAD

    def level(self):
        return max(0, min(7, ROUND + asr(self.s, 5)))

    def feet(self):
        return self.x >> 4, self.y >> 4

    def info(self, frame):
        """the four info bytes (byte 63 of each quarter)"""
        jx, jy = self.feet()
        return [jx & 255, jy, jx >> 8 | self.level() << 1 | self.face << 4, frame & 255]


class Text:
    """the text as the C64 holds it, [(x0, string)] a line; line L (L >= 0) is line L mod NL, the
    lines before 0 are empty. Content rows count from line 0's first (16 bits on the machines)"""

    def __init__(self, laid):
        self.lines = [(x0, t) for x0, t, kind in laid]
        self.nl = len(self.lines)
        self.ht = LINE * self.nl

    def line(self, L):
        return self.lines[L % self.nl] if L >= 0 else (0, '')

    def column(self, L, x):
        """the glyph column at pixel x of line L: rows 0-10 in bits 0-10 (0: none)"""
        x0, s = self.line(L)
        if x < x0:
            return 0
        for ch in s:
            wd = F.width(ch)
            if x < x0 + wd:
                if ch == ' ':
                    return 0
                g = F.bits(ch)
                return sum(1 << r for r in range(F.HEIGHT) if g[r] >> (7 - (x - x0)) & 1)
            x0 += wd + 1
            if x < x0:
                return 0
        return 0

    def pixel(self, x, Y):
        """content row Y (an int, may be negative), pixel x: 1 if a glyph pixel is set"""
        L, r = Y >> 4, (Y & 15) - ROW0
        if not 0 <= r < F.HEIGHT:
            return 0
        return self.column(L, x) >> r & 1


# the source offsets the lens can reach (the drives' tables are sized by them)
OXMAX = max(
    T[i][q]
    for lv in range(8)
    for i in range(NI)
    for q in range(QN)
    if QT[lv][0][i] + min(QT[lv][1]) <= q
)
OYMAX = max(
    T[j][q]
    for lv in range(8)
    for j in range(NJ)
    for q in range(QN)
    if QT[lv][1][j] + min(QT[lv][0]) <= q
)
NCOL = OXMAX + 1  # a line's columns a quarter can reach: ex + 0 .. ex + OXMAX (or mirrored)
KROWS = OYMAX + 1  # source rows by direction: ey + 0 .. ey + OYMAX, ey - 1 .. ey - 1 - OYMAX
# the content rows the lens can reach from S: the jelly's middle on lines CEIL/16 - 42 .. FLOOR/16 -
# 28
YLO = CEIL // 16 - SQ[0][1] - 1 - OYMAX - TOP
YHI = FLOOR // 16 - SQ[7][1] + OYMAX - TOP


def quarter(Q, jx, jy, level, S, text):
    """the hires sprite of quarter Q (0 top left, 1 top right, 2 bottom left, 3 bottom right):
    63 bytes"""
    a, b = SQ[level]
    qx, qy = QT[level]
    hyc = (BH - b) // 2  # the first pixel row below the middle
    ex, ey = jx, jy - b
    right = Q & 1
    out = bytearray(63)
    for hr in range(21):
        hy = 21 * (Q >> 1) + hr
        up = hy < hyc
        j = hyc - 1 - hy if up else hy - hyc
        if j >= NJ or qy[j] >= QN:
            continue
        for c in range(24):
            i = c if right else 23 - c
            q = qx[i] + qy[j]
            if q >= QN:
                continue
            ox, oy = T[i][q], T[j][q]
            assert ox <= OXMAX and oy <= OYMAX
            sx = ex + ox if right else ex - 1 - ox
            sy = ey + oy if not up else ey - 1 - oy
            if text.pixel(sx, sy - TOP + S):
                out[hr * 3 + c // 8] |= 0x80 >> (c & 7)
    return bytes(out)


def live_rows():
    """by half (0: quarters 0 and 1, 1: quarters 2 and 3) and pixel row (0-20) the bytes from the
    middle out that the lens reaches at some level (0-3, the same on both sides)"""
    out = []
    for half in range(2):
        rows = []
        for hr in range(21):
            m = 0
            for level in range(8):
                a, b = SQ[level]
                qx, qy = QT[level]
                hyc = (BH - b) // 2
                hy = 21 * half + hr
                j = hyc - 1 - hy if hy < hyc else hy - hyc
                if j >= NJ or qy[j] >= QN:
                    continue
                for i in range(NI):
                    if qx[i] + qy[j] < QN:
                        m = max(m, i // 8 + 1)
            rows.append(m)
        out.append(rows)
    return out


LIVE = live_rows()
NLIVE = [sum(r) for r in LIVE]  # a unit's bytes: quarters 0 and 1, quarters 2 and 3


def live_bytes(Q, level):
    """the bytes of quarter Q's sprite that the lens reaches at this level"""
    a, b = SQ[level]
    qx, qy = QT[level]
    hyc = (BH - b) // 2
    out = set()
    for hr in range(21):
        hy = 21 * (Q >> 1) + hr
        j = hyc - 1 - hy if hy < hyc else hy - hyc
        if j >= NJ or qy[j] >= QN:
            continue
        for c in range(24):
            i = c if Q & 1 else 23 - c
            if qx[i] + qy[j] < QN:
                out.add(hr * 3 + c // 8)
    return out


def live_offsets(Q):
    """quarter Q's unit: the sprite bytes any level reaches, in the order they are sent: those of
    the fewest levels first (the top quarters shrink as the jelly squashes: by the highest level
    that reaches them; the bottom ones grow: by the lowest, falling), so that a level's bytes are
    the last NT[Q][level] of them"""
    L = [live_bytes(Q, lv) for lv in range(8)]
    union = set().union(*L)
    if Q < 2:

        def key(o):
            return (max(lv for lv in range(8) if o in L[lv]), o)
    else:

        def key(o):
            return (-min(lv for lv in range(8) if o in L[lv]), o)

    return sorted(union, key=key)


def n_tab(Q):
    """by level: the bytes quarter Q sends (the last of live_offsets)"""
    order = live_offsets(Q)
    return [
        len(order) - next(k for k, o in enumerate(order) if o in live_bytes(Q, lv))
        for lv in range(8)
    ]


NT = [n_tab(Q) for Q in range(4)]


def unit(Q, st, S, text):
    """quarter Q's unit: of its sprite (quarter) the last NT[Q][level] bytes of live_offsets;
    st = (jx, jy, level). The rest of the sprite is 0"""
    jx, jy, level = st
    spr = quarter(Q, jx, jy, level, S, text)
    offs = live_offsets(Q)[NLIVE[Q >> 1] - NT[Q][level] :]
    assert all(spr[k] == 0 for k in range(63) if k not in offs)
    return bytes(spr[k] for k in offs)


# ---- the text to the drives: a few bytes a picture into a ring of NS lines ----
NS = 16  # the drives' ring: line L in slot L mod NS
# empty lines before the text, also between its passes (the ring starts with NS empty lines: the
# first LEAD lines are not sent)
LEAD = 16
SLOT = 48  # bytes a slot: x0, up to 46 characters, 0
# text bytes a picture (the parameters after S and the jelly): a 16-pixel line of up to 36 bytes
# takes 16 pictures (25 a second)
NTX = 5
# S's low byte (S only grows, by less than 256 a picture: the drives carry it on), jx - XMIN / 16,
# jy, level, the text bytes
NPAR = 4 + NTX
PAD = 0xFF  # no text byte


class Feeder:
    """the C64's side: the text bytes for each picture's parameters. Line L may go into its slot
    once line L - NS is above everything the lens can reach (from the picture's S on); it must be
    complete when the lens may reach it"""

    def __init__(self, text):
        self.text = text
        self.L = LEAD  # the line being sent (the lead's empty lines: the ring's start)
        self.data = self.line_bytes(self.L)
        self.k = 0

    def line_bytes(self, L):
        x0, s = self.text.line(L)
        assert len(s) <= SLOT - 2, s
        return bytes([x0]) + s.encode('ascii') + b'\0'

    def params(self, S, st):
        """the frame's parameters for a picture at scroll S (S as a 16-bit word), the jelly st =
        (jx, jy, level)"""
        ylo = S + YLO  # S grows: the lowest row only goes down the text
        out = []
        for n in range(NTX):
            if (self.L - NS) * LINE + LINE > ylo:  # line L - NS may still be reached
                out.append(PAD)
                continue
            out.append(self.data[self.k])
            self.k += 1
            if self.k == len(self.data):
                self.L += 1
                self.data, self.k = self.line_bytes(self.L), 0
        assert (S + YHI) >> 4 < self.L, f'line {(S + YHI) >> 4} not sent by S = {S}'
        jx, jy, level = st
        return [S & 255, jx - XMIN // 16, jy, level] + out


class Ring:
    """the drives' side of the text: the slots as the parameters fill them"""

    def __init__(self):
        self.slots = [bytearray([0, 0]) for _ in range(NS)]  # empty lines: the lead
        self.L, self.cur = LEAD, None

    def feed(self, tb):
        for b in tb:
            if b == PAD:
                continue
            if self.cur is None:
                self.cur = bytearray([b])
            else:
                self.cur.append(b)
                if b == 0:
                    self.slots[self.L % NS] = self.cur
                    self.L += 1
                    self.cur = None


# ---- the body (multicolour, drawn once per level) ----
def body_sprites(level):
    """the body (4 multicolour sprites, 256 bytes: TL, TR, BL, BR, 64 each) for a squash level:
    01 tint, 10 rim and shade (the sprites' colour), 11 shine"""
    import math

    a, b = SQ[level]
    BY = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    grid = [[0] * 24 for _ in range(42)]
    for my in range(42):
        for mx in range(24):
            dx = (mx - 12 + 0.5) * 4
            dy = (my + 0.5) * 2 - (BH - b)  # from the ellipse's middle
            q = (dx / a) ** 2 + (dy / b) ** 2
            if q >= 1:
                continue
            nx, ny = dx / a, dy / b
            nz = math.sqrt(max(0, 1 - q))
            lam = -0.45 * nx - 0.6 * ny + 0.66 * nz
            d = (BY[my & 3][mx & 3] + 0.5) / 16
            if q > 0.86:
                c = 2
            elif lam > 0.96:
                c = 3
            elif lam < 0.12 + 0.18 * d:
                c = 2
            else:
                c = 1
            grid[my][mx] = c
    out = bytearray()
    for sy in range(2):
        for sx in range(2):
            spr = bytearray(64)
            for r in range(21):
                for c in range(12):
                    v = grid[sy * 21 + r][sx * 12 + c]
                    spr[r * 3 + c // 4] |= v << (6 - 2 * (c & 3))
            out += spr
    return bytes(out)


# ---- the text: the C64's layout (lines, colours) ----
# a line's colours, its top row's and its bottom row's: headings, text, credits, the neon line
KIND = {'h': (7, 7), 't': (1, 1), 'c': (3, 3), 'n': (1, 1)}
NEON = 2  # the neon line's last letters glow
NEONON = 10  # host.s neon: lit, its flicker tables in build.py


def layout(lines):
    """[(text, kind)] -> [(x0, text, kind)], centred"""
    out = []
    for t, kind in lines:
        w = F.text_width(t)
        assert w <= 300, t
        x0 = (320 - w) // 2
        if kind == 'n':  # the glowing letters start a cell and fill at most two
            a = x0 + F.text_width(t[:-NEON]) + 1
            x0 += (a + 4) // 8 * 8 - a
            assert F.text_width(t[-NEON:]) <= 16, t
        out.append((x0, t, kind))
    return out


def neon(laid):
    """the neon line's index in laid and its glow's first cell column"""
    ((L, x0, t),) = [(L, x0, t) for L, (x0, t, kind) in enumerate(laid) if kind == 'n']
    a = x0 + F.text_width(t[:-NEON]) + 1
    assert a % 8 == 0
    return L, a // 8


PALETTE = [
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189), (139, 63, 150), (85, 160, 73),
    (64, 49, 141), (191, 206, 114), (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
    (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159),
]  # fmt: skip


def text_pixels(laid):
    """{content row: [(x, colour)]}"""
    pix = {}
    for L, (x0, t, kind) in enumerate(laid):
        x = x0
        for ch in t:
            gb = F.bits(ch)
            for r in range(F.HEIGHT):
                Y = L * LINE + ROW0 + r
                for k in range(8):
                    if gb[r] >> (7 - k) & 1:
                        pix.setdefault(Y, []).append((x + k, KIND[kind][0 if (Y & 15) < 8 else 1]))
            x += F.width(ch) + 1
    return pix


def preview(laid, pix, S, jel, text, frame, face=None):
    """an RGB image of the text window (320 x 192, raster lines 55-246) with the jelly"""
    from PIL import Image

    img = Image.new('RGB', (320, 192))
    ht = text.ht
    for y in range(192):
        Y = S + y
        for x, col in pix.get(Y % ht, []) if Y >= 0 else []:
            if 0 <= x < 320:
                img.putpixel((x, y), PALETTE[col])
    jx, jy = jel.feet()
    lv = jel.level()
    bx, by = jx - 48, jy - BH - TOP
    body = body_sprites(lv)
    MC = {1: 14, 2: 6, 3: 1}

    def put(x, y, c):
        if 0 <= x < 320 and 0 <= y < 192:
            img.putpixel((x, y), PALETTE[c])

    for q in range(4):
        spr = body[q * 64 : q * 64 + 64]
        for r in range(21):
            for c in range(12):
                v = spr[r * 3 + c // 4] >> (6 - 2 * (c & 3)) & 3
                if v:
                    for k in range(8):
                        put(
                            bx + (q & 1) * 48 + c * 4 + (k & 3),
                            by + (q >> 1) * 42 + r * 2 + (k >> 2),
                            MC[v],
                        )
    for q in range(4):
        ov = quarter(q, jx, jy, lv, S, text)
        for r in range(21):
            for c in range(24):
                if ov[r * 3 + c // 8] >> (7 - (c & 7)) & 1:
                    for k in range(4):
                        put(
                            bx + (q & 1) * 48 + c * 2 + (k & 1),
                            by + (q >> 1) * 42 + r * 2 + (k >> 1),
                            1,
                        )
    if face:
        face(put, jx, jy - TOP, lv, jel.face)
    return img


S0 = 0  # the scroll at the start (the text starts with LEAD empty lines)


def lead(laid):
    """the text as it scrolls: LEAD empty lines, then the laid lines"""
    return [(0, '', 't')] * LEAD + list(laid)


PERIOD = 2  # PAL frames a picture (the C64's pace)
AHEAD = 3  # frames from the parameters to the picture on the screen
SPEED = 1  # the scroll: a pixel every 2 ** SPEED PAL frames (host.s SPEED)


def predict(jel, inp, n):
    """the jelly n frames on with this input: (jx, jy, level)"""
    import copy

    j = copy.deepcopy(jel)
    for _ in range(n):
        j.step(inp & (IN_LEFT | IN_RIGHT))
    jx, jy = j.feet()
    return jx, jy, j.level()


def run(laid, pictures, joy=lambda f: 0, beat=lambda f: f % 28 == 0, check=True):
    """the part as the drives see it, picture by picture: yields (p, S, params, state, ring)
    after the drives' k_begin for picture p. The C64 steps the jelly every PAL frame (input: the
    beat, the stick by frame) and makes a picture every PERIOD frames, for the scroll and the
    jelly AHEAD frames on"""
    text = Text(lead(laid))
    feed, ring, jel = Feeder(text), Ring(), Jelly()
    f = 0
    for p in range(pictures):
        inp = 0
        for _ in range(PERIOD):
            inp = (IN_BEAT if beat(f) else 0) | joy(f)
            jel.step(inp)
            f += 1
        S = S0 + ((f + AHEAD) >> SPEED)
        st = predict(jel, inp, AHEAD)
        par = feed.params(S, st)
        ring.feed(par[4:])
        if check:  # the ring holds every line the lens can reach
            for L in range((S + YLO) >> 4, ((S + YHI) >> 4) + 1):
                assert bytes(ring.slots[L % NS]) == feed.line_bytes(L), (p, L)
        yield p, S, par, st, ring


if __name__ == '__main__':
    import text as TX
    from PIL import Image

    out = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    out.mkdir(parents=True, exist_ok=True)
    laid = layout(TX.LINES)
    pix = text_pixels(lead(laid))
    text = Text(lead(laid))
    frames = []
    for p, S, par, st, ring in run(laid, 200):
        if p >= 30:
            jel = Jelly()
            jel.x, jel.y = st[0] * 16, st[1] * 16
            jel.s = (st[2] - ROUND) * 32
            frames.append(preview(laid, pix, S, jel, text, p).resize((640, 384), Image.NEAREST))
    for k in (30, 60, 90, 120):
        frames[k].save(out / f'end{k}.png')
    frames[0].save(
        out / 'end.gif',
        save_all=True,
        append_images=frames[1:],
        duration=60,
        loop=0,
        optimize=False,
        disposal=1,
    )
    print(out / 'end.gif')
