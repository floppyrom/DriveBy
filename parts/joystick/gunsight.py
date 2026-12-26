"""The fight on the gyro's glass: the exact integer model of what the C64 does (gunsight.s), its
pictures and tables. The stick flies the jet (gyro.py): banked, a UFO slides away to the other side,
with the nose down it goes up. Steer the sight onto it, then fire.

A weapon goes with each of the gyro's looks; F1 takes the next one:

    gun      hold fire: tracers; the UFO takes a few hits         a small burst
    laser    a press: a short beam; it has to stay on the UFO     the UFO burns away
    missile  keep the UFO near the middle till the box has        a big blast
             closed on it, then a press: it homes in

A UFO flies one move after the other, each picked and mirrored by chance (MOVES), the faster the
more are down; in the sight it may break away; and it shoots: its bolt hits a jet that flies
straight. Bank, or shoot it.

Time goes in steps of two PAL frames, however many a picture takes (update's n). The UFO's place is
8.8 pixels in the horizon's own directions (x right, y down) from the nose; the roll turns it to the
glass as it turns the ball. Two sprites are for the fight: the UFO, or its blast; before it the
shot, the UFO's bolt, the missile's box or the blast's heart."""

import math

from gyro import COS, CX, CY, LOOKS, SIN, packed, rows_asm, sight

GUN, LASER, MISSILE = range(3)
FARTHEST, RIM, RIMY = 56, 34, 30  # the UFO's place: at most; from where on it comes back
MID, NEAR, DISTMAX = 32, 72, 96  # its steps so far: from these on it is bigger
# what counts as in the sight, by weapon (pixels either side, lines)
REACH = ((8, 7), (8, 8), (22, 18))
HITS, HEAT, BEAM = 12, 6, 14  # the gun's steps on it, the laser's, a beam's
LOCK, LOCKMAX, FLIGHT = 20, 24, 24  # the lock's steps, the missile's
NEXT = 40  # steps from a hit to the next UFO
# the UFO's bolt's steps; it hits below this tilt; how long that shows
BOLT, STEADY, HURT = 18, 13, 12
SHIPCOL = (0, 13, 1)


# the moves: (steps, right, down: 64ths of a pixel a step)
MOVES = [
    [(36, 12, 5)],  # it drifts
    [(26, 46, 3)],  # passes by fast
    [(9, 44, 8), (9, -40, 8), (9, 44, 8)],  # zigzags
    [(13, 14, -36), (15, 14, 36)],  # climbs and dives
    # loops
    [
        *((6, 38, 0), (6, 27, 27), (6, 0, 38), (6, -27, 27)),
        *((6, -38, 0), (6, -27, -27), (6, 0, -38), (6, 27, -27)),
    ],
    [(5, 34, 30), (5, 34, -30), (5, 34, 30), (5, 34, -30)],  # winds its way
    [(16, 3, 1), (9, 72, -18)],  # waits, then darts off
    [(20, -10, -8), (12, 50, 26)],  # turns in
]
DART = 6  # from its second line: what it does in the sight


def rows(*r):
    return [[int(c == '#') for c in s] for s in r]


SHIPS = [
    rows(
        '..........####..........',
        '........##.##.##........',
        '........########........',
        '.......##########.......',
        '....################....',
        '..####################..',
        '########################',
        '##..##..##....##..##..##',
        '..####################..',
        '......############......',
        '.........######.........',
    ),
    rows(
        '......####......',
        '.....#.##.#.....',
        '....########....',
        '..############..',
        '################',
        '#..##..##..##..#',
        '..############..',
        '.....######.....',
    ),
    rows('...##...', '..####..', '########', '#.#..#.#', '..####..'),
]


def blast(r, lobes, seed):
    """a ragged ball of fire, 24 x 21"""
    out = []
    for y in range(21):
        row = []
        for x in range(24):
            X, Y = x - 11.5, y - 10
            a = math.atan2(Y, X)
            e = r * (
                0.8
                + 0.12 * math.sin(lobes * a + seed)
                + 0.11 * math.sin((2 * lobes + 1) * a + 2.3 * seed)
            )
            row.append(int(math.hypot(X, Y) < e))
        out.append(row)
    return out


def quarter():
    """the big blast's upper left quarter, 24 x 21: the others are it mirrored; a few sparks fly
    ahead of it"""
    out = []
    for y in range(21):
        row = []
        for x in range(24):
            X, Y = 23.5 - x, (20.5 - y) * 1.08
            a = math.atan2(Y, X)
            e = 23 * (
                0.74
                + 0.11 * math.cos(10 * a)
                + 0.08 * math.cos(6 * a + 0)
                + 0.07 * math.cos(22 * a)
            )
            row.append(int(math.hypot(X, Y) < e))
        out.append(row)
    for x, y in ((3, 4), (4, 4), (3, 5), (11, 1), (0, 12), (1, 12), (8, 6), (14, 0), (5, 9)):
        out[y][x] = 1
    return out


def middle(r):
    """a row of one byte's width: r pixels in its middle, whole numbers either side"""
    return [int(4 - r <= x < 4 + r) for x in range(8)]


MISSILES = []
for body, half, lines in ((8, 2, 18), (6, 1.5, 14), (4, 1, 9)):
    g = []
    for y in range(lines):
        if y < body:
            w = half if y else 1
            if y >= body - 2 and half > 1:
                w = half + 1.5
        else:
            w = min(3, 1 + (y - body) / 5) if y > body else 0
        g.append(middle(math.ceil(w)))
    MISSILES.append(g)
BODY = (8, 6, 4)  # their own lines; what follows is smoke
# the pictures: rows of pixels, their first byte in the sprite's lines, the pixel and line that go
# to the place
IMAGES = [
    (SHIPS[0], 0, 12, 6),
    (SHIPS[1], 0, 8, 4),
    (SHIPS[2], 0, 4, 2),
    (blast(5.5, 4, 1)[5:16], 0, 12, 5),
    (blast(9.4, 5, 2.2)[1:20], 0, 12, 9),
    (MISSILES[0], 1, 12, 0),
    (MISSILES[1], 1, 12, 0),
    (MISSILES[2], 1, 12, 0),
    (rows('..###...', '.#####..', '.#####..', '.#####..', '..###...'), 0, 3, 2),
]
SHIP, BLAST, MISS, SPARK, HALO, NONE = 0, 3, 5, 8, 9, 255
QUARTER = quarter()
TRACER = []  # two streams that meet far off: 21 lines from the top
for y in range(20, -1, -1):
    x = 1 + (y * 118 + 128 >> 8)
    TRACER.append([int(i in (x, 23 - x)) for i in range(24)])
BOXW = (0, 1, 2, 2, 3, 4, 5)  # the lock's box: how far in, by hold >> 2; its half height
BOXH = (9, 9, 8, 8, 7, 7, 6)


def box(q):
    """24 x 21: four corners"""
    a, h = BOXW[q], BOXH[q]
    g = [[0] * 24 for _ in range(21)]
    for y in range(21):
        for x in range(24):
            m = min(x, 23 - x)
            if abs(y - 10) == h and a <= m < a + 5 or m == a and h - 4 <= abs(y - 10) < h:
                g[y][x] = 1
    return g


# what a hit looks like: from the first step on till (not including) the last: the UFO's sprite:
# picture, colour (HALO: the big blast, in the sight's sprites too); the other one's; how much of
# them is gone (0 .. 3 quarters; the big blast: more by every picture)
SCRIPT = [
    [
        (3, BLAST, 1, NONE, 0, 0),
        (7, BLAST + 1, 7, BLAST, 1, 0),
        (11, BLAST + 1, 8, BLAST, 7, 1),
        (17, BLAST + 1, 2, BLAST, 8, 2),
    ],
    [
        (3, SHIP, 1, NONE, 0, 0),
        (7, SHIP, 7, NONE, 0, 1),
        (12, SHIP, 10, NONE, 0, 2),
        (18, SHIP, 2, NONE, 0, 3),
    ],
    [
        (3, BLAST + 1, 1, NONE, 0, 0),
        (7, HALO, 7, BLAST + 1, 1, 0),
        (12, HALO, 8, BLAST + 1, 7, 0),
        (18, HALO, 2, BLAST + 1, 8, 1),
        (26, HALO, 11, BLAST + 1, 2, 2),
    ],
]


class Fight:
    def __init__(self):
        self.x = self.y = 0  # 8.8
        self.vx = self.vy = self.tm = self.turn = 0  # turn: bit 0 left for right, bit 1 up for down
        self.move, self.line = 0, len(MOVES[0])
        self.bolt = self.bx = self.by = self.hurt = 0
        self.dist = self.shot = self.hold = self.hit = self.score = self.count = self.phase = (
            self.last
        ) = 0
        self.blow = NEXT - 1  # 0: a UFO is there; else the steps since the hit
        self.r = [0x5A, 0x33, 0xC7, 0]  # rnd's
        self.holes = 0  # draw's last one
        self.sx = self.sy = self.near = 0
        self.seen = self.on = False
        self.weapon = GUN
        self.halo = None  # the big blast's quarters

    def rnd(self):
        a, b, c, x = self.r
        x = x + 1 & 255
        a ^= c ^ x
        b = b + a & 255
        c = (c + (b >> 1) & 255) ^ a
        self.r = [a, b, c, x]
        return c

    def select(self, w):
        self.weapon, self.halo = w, None
        self.shot = self.hold = self.hit = 0

    def pilot(self, tx, tz):
        """nobody at the stick: the bits of joy that bring the UFO into the sight, and fire"""
        if self.blow:
            return 0
        ex, ey = (self.x >> 8) - (tx >> 1), (self.y >> 8) - (tz >> 1)
        j = 8 if ex > 4 else 4 if ex < -4 else 0
        j |= 1 if ey > 3 else 2 if ey < -3 else 0
        # its bolt comes: out of the way
        if self.bolt > 8 and abs(tx) < STEADY and abs(tz) < STEADY:
            j = 8 if ex < 0 else 4
        ready = (
            self.hold >= LOCK
            if self.weapon == MISSILE
            else self.on or self.bolt > 4 and self.weapon == GUN
        )
        return j | (16 if ready and (self.weapon == GUN or not self.last) else 0)

    def update(self, n, tx, tz, joy, tap=0):
        """a picture of n steps at the tilt tx, tz (tap: fire was let go and pressed again since the
        last one). True: the next UFO comes"""
        fire = joy & 16
        press = fire and not self.last or tap
        self.last = fire
        self.count = self.count + 1 & 255

        def lim(v):
            return max(-FARTHEST * 256, min(FARTHEST * 256 + 255, v))

        for _ in range(n):
            self.x = lim(self.x + 4 * self.vx - 9 * tx)
            self.y = lim(self.y + 4 * self.vy - 8 * tz)
        level = 3 if self.score > 9 else self.score >> 2
        shoots = False
        self.tm -= n
        if self.tm < 0:
            if self.line == len(MOVES[self.move]):  # the next move
                r = self.rnd()
                self.move, self.line, self.turn = r & 7, 0, r >> 3 & 3
                shoots = r >> 5 <= 3 + level
            k, vx, vy = MOVES[self.move][self.line]
            self.line += 1
            self.tm += k
            vx += (vx >> 3) * level
            vy += (vy >> 3) * level
            self.vx, self.vy = -vx if self.turn & 1 else vx, -vy if self.turn & 2 else vy
        for v, p, r, b in (('vx', self.x >> 8, RIM, 1), ('vy', self.y >> 8, RIMY, 2)):
            u = getattr(self, v)
            if p >= r and u >= 0 or p < -r and u < 0:
                setattr(self, v, -u)
                self.turn ^= b
        self.dist = min(DISTMAX, self.dist + n)
        self.near = 0 if self.dist >= NEAR else 1 if self.dist >= MID else 2
        # to the glass
        t, sg = abs(tx), -1 if tx < 0 else 1
        x, y = self.x >> 8, self.y >> 8

        def m(v, w):
            return (abs(v) * w + 128 >> 8) * (-1 if v < 0 else 1)

        self.sx = m(x, COS[t] - 1) + sg * m(y, SIN[t])
        self.sy = m(y, COS[t] - 1) - sg * m(x, SIN[t])
        a, b = abs(self.sx), abs(self.sy)
        # it flies along the rim: no coming and going
        self.seen = max(a, b) + (min(a, b) >> 1) <= (44 if self.seen else 40)
        rx, ry = REACH[self.weapon]
        was, self.on = self.on, self.seen and not self.blow and self.near < 2 and a < rx and b < ry
        if self.on and not was:
            r = self.rnd()
            if r & 7 <= level:  # caught: away
                self.move, self.line, self.turn, self.tm = DART, 1, r >> 3 & 3, 0
        self.hurt = max(0, self.hurt - n)
        if self.blow:
            self.blow += n
            if self.blow < NEXT:
                return False
            r = self.rnd()
            self.x = (RIM if r & 1 else -RIM) << 8
            self.y = (r >> 1 & 63) - 32 << 8
            self.dist = self.blow = self.tm = 0
            self.seen = self.on = False
            return True
        if self.bolt:  # its bolt: shot down, or there
            self.bolt = 0 if self.shot else self.bolt + n
            if self.bolt >= BOLT:
                self.bolt = 0
                if abs(tx) < STEADY and abs(tz) < STEADY:
                    self.hurt, self.hold, self.hit = HURT, 0, 0
        elif shoots and self.seen and self.near < 2 and not self.shot:
            self.bolt, self.bx, self.by = 1, self.sx, self.sy
        if self.weapon == GUN:
            self.shot = int(bool(fire))
            if fire and self.on:
                self.hit += n
                if self.hit >= HITS:
                    self.kill()
        elif self.weapon == LASER:
            was = self.shot  # a press while the beam is on: as long again
            self.shot = BEAM if press else max(0, was - n)
            if not self.shot:
                self.hit = 0
            elif self.on and was:
                self.hit += n
                if self.hit >= HEAT:
                    self.kill()
        elif self.shot:
            self.shot += n
            if self.shot >= FLIGHT:
                self.kill()
        else:
            self.hold = min(LOCKMAX, self.hold + n) if self.on else max(0, self.hold - n)
            if press and self.hold >= LOCK:  # it runs from the missile
                self.shot = 1
                self.move, self.line, self.turn, self.tm = DART, 1, self.rnd() >> 3 & 3, 0
        return False

    def kill(self):
        self.blow = 1
        self.shot = self.hold = self.hit = self.bolt = 0
        self.score = (self.score + 1) % 100

    def draw(self, im, gone=0, first=0):
        """picture im in a sprite's 24 x 21 (its lines from first on: only what is left of them)"""
        g, col, hx, hy = IMAGES[im]
        out = [[0] * 24 for _ in range(21)]
        for y, row in enumerate(g):
            for b in range(0, len(row), 8):
                v = sum(p << 7 - i for i, p in enumerate(row[b : b + 8]))
                if v and gone and y >= first:
                    # what is left: by one random byte, or by it and the last
                    last, self.holes = self.holes, self.rnd()
                    v &= (
                        self.holes | last
                        if gone == 1
                        else self.holes
                        if gone == 2
                        else self.holes & last
                    )
                for i in range(8):
                    out[y][8 * col + b + i] = v >> 7 - i & 1
        return out, hx, hy

    def big(self, gone):
        """the big blast's four quarters: as they are the first time, then with gone less by every
        picture"""
        if not self.halo:
            q = [r[::-1] for r in QUARTER]
            self.halo = [QUARTER, q, QUARTER[::-1], q[::-1]]
        if gone:
            h = [[list(r) for r in q] for q in self.halo]
            for i in range(62, -1, -1):  # three of four stay, a byte of each by the same numbers
                self.rnd()
                a, b, c, _ = self.r
                for q, k in zip(h, (a | b, b | c, c | a, b ^ c | a)):
                    for x in range(8):
                        q[i // 3][i % 3 * 8 + x] &= k >> 7 - x & 1
            self.halo = h
        return self.halo

    def sprites(self):
        """[(x, line, colour, 24 x 21 pixels, twice the size: 1, twice the height: 2) or None]: the
        shot's, the UFO's, three more with the big blast (then the sight is not shown). (The C64
        draws the shot's last)"""
        px, py = CX + self.sx, CY + self.sy
        shot = ship = None
        if self.blow:
            for till, i1, c1, i0, c0, gone in SCRIPT[self.weapon]:
                if self.blow < till:
                    break
            else:
                i1 = NONE
            if not self.seen or i1 == NONE:
                self.halo = None
                return [None, None]
            if i1 == HALO:
                ship = [
                    (px + dx, py + dy, c1, q, 0)
                    for (dx, dy), q in zip(((-24, -21), (0, -21), (-24, 0), (0, 0)), self.big(gone))
                ]
            else:
                g, hx, hy = self.draw(i1 + (self.near if i1 == SHIP else 0), gone)
                ship = [(px - hx, py - hy, c1, g, 0)]
            if i0 != NONE:
                g, hx, hy = self.draw(i0, gone)
                shot = (px - hx, py - hy, c0, g, 0)
            return [shot, *ship]
        self.halo = None
        if self.seen:
            g, hx, hy = self.draw(self.near)
            ship = (
                px - hx,
                py - hy,
                (7 if self.count & 1 else 1)
                if self.weapon == LASER and self.hit
                else SHIPCOL[self.weapon],
                g,
                0,
            )
        if self.weapon == GUN and self.shot:
            self.phase = (self.phase + 2) % 5
            shot = (
                CX - 24,
                CY + 2,
                7,
                [r if (20 - y + self.phase) % 5 < 3 else [0] * 24 for y, r in enumerate(TRACER)],
                1,
            )
        elif self.weapon == LASER and self.shot:
            # it leans to the UFO: drawn to the right, or that mirrored
            lean = self.sx if self.on else 0
            g, acc = [None] * 21, 128
            for y in range(20, -1, -1):
                o, w = acc >> 8, 3 if y > 13 else 2 if y > 5 else 1
                g[y] = [int(11 - w <= x - o < 11 + w) for x in range(24)][:: -1 if lean < 0 else 1]
                acc += 12 * abs(lean)
            shot = (
                CX - (13 if lean < 0 else 11),
                (py if self.on else CY) + 2,
                1 if self.count & 1 else 3,
                g,
                2,
            )
        elif self.weapon == MISSILE and self.shot:
            k = min(2, self.shot >> 3)
            f = 10 * self.shot

            def m(v):
                return (abs(v) * f + 128 >> 8) * (-1 if v < 0 else 1)

            g, hx, hy = self.draw(MISS + k, 1, BODY[k])
            shot = (CX + m(self.sx) - hx, CY + 34 + m(self.sy - 34), 15, g, 0)
        elif self.bolt:  # from where it was to the middle, bigger and bigger, ablaze
            f = 255 - 14 * self.bolt

            def m(v):
                return (abs(v) * f + 128 >> 8) * (-1 if v < 0 else 1)

            g, hx, hy = self.draw(
                SPARK if self.bolt < 5 else BLAST if self.bolt < 10 else BLAST + 1,
                int(self.bolt > 4),
            )
            shot = (
                CX + m(self.bx) - hx,
                CY + self.bolt + m(self.by) - hy,
                7 if self.count & 1 else 10,
                g,
                0,
            )
        elif self.weapon == MISSILE and self.hold and self.seen:
            q = self.hold >> 2
            shot = (px - 12, py - 10, 10 if self.hold >= LOCK and self.count & 1 else 1, box(q), 0)
        return [shot, ship]


# ---- the assembler's file (build.py): the constants, the pictures, the tables
def asm(out):
    """build/joystick/gunconst.inc, gunsight.inc, gunpics.inc, gunbig.inc, gunsigs.inc"""
    from pathlib import Path

    c = dict(
        UFAR=FARTHEST, URIM=RIM, URIMY=RIMY, UMIDD=MID, UNEARD=NEAR, UDISTM=DISTMAX, UHITS=HITS,
        UHEAT=HEAT, UBEAM=BEAM, ULOCK=LOCK, ULOCKM=LOCKMAX, UFLIGHT=FLIGHT, UNEXT=NEXT, UMISS=MISS,
        UNONE=NONE, UBIG=HALO, UBLAST=BLAST, USPARK=SPARK, UBOLTM=BOLT, USTEADY=STEADY, UHURTM=HURT,
    )  # fmt: skip
    head = '; made by parts/joystick/gunsight.py: do not edit\n'
    Path(out, 'gunconst.inc').write_text(head + ''.join(f'{k} = {v}\n' for k, v in c.items()))
    o, k_, b_, g_ = [head], [head], [head], [head]  # the fight's tables; its pictures: three places
    o.append(
        rows_asm('ureach', [r[0] for r in REACH])
        + rows_asm('ureacy', [r[1] for r in REACH])
        + rows_asm('ushcol', SHIPCOL)
    )
    for k, (g, _, _, _) in enumerate(IMAGES):
        w = len(g[0]) // 8
        (b_ if BLAST <= k < MISS else k_).append(rows_asm(f'uim{k}', packed(g, w), 8 * w))
    b_.append(rows_asm('uq', packed(QUARTER, 3), 15))
    n = range(len(IMAGES))
    o.append(
        'uiml    .byte '
        + ', '.join(f'<uim{k}' for k in n)
        + '\nuimh    .byte '
        + ', '.join(f'>uim{k}' for k in n)
        + '\n'
    )
    for name, f in (
        ('uimn', lambda i: len(i[0])),
        ('uimw', lambda i: len(i[0][0]) // 8),
        ('uimc', lambda i: i[1]),
        ('uimx', lambda i: i[2]),
        ('uimy', lambda i: i[3]),
    ):
        o.append(rows_asm(name, [f(i) for i in IMAGES]))
    o.append(rows_asm('ubody', BODY))
    m, start = [], []  # the moves: 3 bytes a line, 0 after the last; where each begins
    for mv in MOVES:
        start.append(len(m))
        m += [v for line in mv for v in line] + [0]
    o.append(
        rows_asm('umvt', m)
        + rows_asm('umvs', start)
        + f'UDART   = {start[DART] + 3}\nUMVEND  = {len(m) - 1}\n'
    )
    k_.append(rows_asm('utr', packed(TRACER, 3), 15))
    o.append(rows_asm('uboxh', BOXH))
    b = [packed(box(q), 3) for q in range(len(BOXH))]
    corner = [r[3 * (10 - h) :][:3] for r, h in zip(b, BOXH)]
    side = [r[3 * (11 - h) :][:3] for r, h in zip(b, BOXH)]
    o.append(
        rows_asm('ubox0', [r[0] for r in corner])
        + rows_asm('ubox1', [r[1] for r in corner])
        + rows_asm('uboxs', [r[0] for r in side])
    )
    s, start = [], []  # the script: a weapon's entries, then one of nothing
    for w in SCRIPT:
        start.append(len(s))
        s += [(e[0], e[1], e[2] | e[4] << 4, e[3], e[5]) for e in w] + [(255, NONE, 0, NONE, 0)]
    o.append(
        rows_asm('uscr', start)
        + ''.join(rows_asm(f'usc{k}', [e[i] for e in s]) for i, k in enumerate('ticof'))
    )
    for l in range(len(LOOKS)):
        assert sight(l) == sight(l)[::-1]
        g_.append(rows_asm(f'usig{l}', packed([r[:24] for r in sight(l)[1:11]], 3), 15))
    o.append(
        'usigl   .byte '
        + ', '.join(f'<usig{l}' for l in range(len(LOOKS)))
        + '\nusigh   .byte '
        + ', '.join(f'>usig{l}' for l in range(len(LOOKS)))
        + '\n'
    )
    Path(out, 'gunsight.inc').write_text(''.join(o))
    Path(out, 'gunpics.inc').write_text(''.join(k_))
    Path(out, 'gunbig.inc').write_text(''.join(b_))
    Path(out, 'gunsigs.inc').write_text(''.join(g_))
