"""The jellies' physics, exactly, in the integers the drives use (one blob a drive).

A blob is a ring of N = 8 points held by edge constraints and an area constraint (position based
dynamics), SUB = 3 substeps of one pass a frame. Its drive knows the other blobs only by their
outlines as exchanged once a frame, from the end of the frame before. Each drive pushes its own
points out of the others, by the whole depth, so no other exchange is needed.

Positions are in 1/64 pixel (x 0-20479, y 0-12799). A frame has two parameters: the tilt, a signed
angle (256 a turn), and the jumps (bit k: blob k). Distances in whole pixels come from a table
(dist), angles from a 16 x 16 table.

Each substep, for each blob:

  1. Verlet: v = p - q; v -= v >> 5 (on the first substep of three frames in four); q = p;
     p += v + g(tilt), and on the first substep a jump's push.
  2. The edges from point i to i + 1: d = p[i+1] - p[i]; e = clamp(d >> 5), in half pixels;
     f = FT[(ex^2 + ey^2) >> 7], which is S / 2 (1 - l0 / length) in 1/256; c = (e f) >> 3;
     p[i] += c; p[i+1] -= c.
  3. The area (on the substeps in AREA_SUBS): r = clamp((p - centre) >> 6), in pixels, the centre
     the mean of points 0, 2, 4, 6;
     A2 = sum rx[i] clamp(ry[i+1] - ry[i-1]); e = clamp((A2rest - A2) KA >> 11);
     p[i] += (e g[i]) >> 4, where g[i] = (ry[i+1] - ry[i-1], rx[i-1] - rx[i+1]).
     On the last of them, before that, the dents: a point more than DENT nearer to the centre than
     the middle between its neighbours goes to that middle. Springs and area alone would leave it
     there, a crease in the side.
  4. The cores (CORE_SUBS): from a blob whose centre is closer than CORE / 16 of the two radii, the
     whole blob moves away by half of what is missing, so two that jump at each other bounce and
     never change places. The contacts (the last substep): a point inside another's outline moves
     out along its angle from that one's centre, by its depth there, at most PUSH pixels.
  5. The walls and the ground (a table by pixel column); on the ground, friction.
"""

import math

N = 8
SUB = 3  # 50 substeps a second: a picture is three PAL frames; the contacts on the last one
AREA_SUBS = (0, 2)  # the substeps with the area step
DENT = 0  # pixels: a flatter dent stays
DAMP0 = 5  # v -= v >> DAMP0 on a frame's first substep, 3 frames in 4 (damped: 12.5 times a second)
U = 64  # units a hires pixel
W, H = 320, 200
# colour RAM, radius (pixels): a physics drive's two blobs one size (one FT)
BLOBS = [(2, 45), (7, 45), (3, 39), (5, 39)]
S_EDGE = 0.9
S_AREA = 0.6
MARGIN = 1  # pixels between two blobs' outlines
PUSH = 8  # at most this depth (pixels) is pushed a substep
CORE = 13  # the cores' distance: 16ths of the two radii
CPUSH = 24  # at most this much of it (pixels) is made up a substep
CORE_SUBS = (1, 2)  # the substeps with the cores
GQ = 23  # gravity (units a substep^2: 900 pixels / s^2)
JUMP_UP, JUMP_SIDE = 672, 240  # a jump's push (units, once)


def core(r, s):
    """how close (pixels) the centres of two blobs, radii r and s, may come"""
    return (r + s) * CORE >> 4


def ground_px(x):
    u = (x - 160) / 160.0
    return 192 - 120 * u * u - 7 * math.sin(x / 17.0) * (1 - abs(u))


# ---- the tables (the drives get the same) ----
# pixels, by 2 columns: y <= GROUND[x >> 7] * U
GROUND = [round(ground_px(2 * x + 1)) for x in range(W // 2)]
ATQ = [
    [round(math.atan2(y, x) * 128 / math.pi) if x or y else 0 for x in range(16)] for y in range(16)
]
COS = [round(127 * math.cos(a * math.pi / 128)) for a in range(256)]
SIN = [round(127 * math.sin(a * math.pi / 128)) for a in range(256)]
DT = [round(math.sqrt(i * 128 + 64)) for i in range(256)]  # a distance from its square >> 7


def dist(dx, dy):
    """|(dx, dy)| in whole pixels from the table (|dx|, |dy| <= 127)"""
    return DT[(dx * dx + dy * dy) >> 7]


def clamp8(v):
    return -127 if v < -127 else 127 if v > 127 else v


def angle8(dx, dy):
    """the angle of (dx, dy), 256 a turn, y down (0: +x, 64: +y)"""
    ax, ay = abs(dx), abs(dy)
    while ax >= 16 or ay >= 16:
        ax >>= 1
        ay >>= 1
    q = ATQ[ay][ax]
    if dx >= 0:
        return q if dy >= 0 else (256 - q) & 255
    return 128 - q if dy >= 0 else 128 + q


class Blob:
    def __init__(self, k):
        self.k = k
        self.col, self.r = BLOBS[k]
        cx, cy = 60 + 68 * k, 30 + 20 * (k & 1)
        self.x = [round((cx + self.r * math.cos(2 * math.pi * i / N)) * U) for i in range(N)]
        self.y = [round((cy + self.r * math.sin(2 * math.pi * i / N)) * U) for i in range(N)]
        self.qx, self.qy = self.x[:], self.y[:]
        l0 = 2 * self.r * math.sin(math.pi / N) * 2  # the rest edge, 1/2 pixels
        self.FT = [
            clamp8(round(256 * 0.5 * S_EDGE * (1 - l0 / math.sqrt(i * 128 + 64))))
            for i in range(256)
        ]
        rx, ry = self.rel()
        self.a2rest = self.area2(rx, ry)
        w = sum(
            clamp8(ry[(i + 1) % N] - ry[i - 1]) ** 2 + clamp8(rx[i - 1] - rx[(i + 1) % N]) ** 2
            for i in range(N)
        )
        self.ka = round(S_AREA * U * 32768 / w)  # at most 127: a signed byte
        assert self.ka < 128, 'KA'

    def rel(self):
        cx, cy = self.centre()
        return [clamp8((v - cx) >> 6) for v in self.x], [clamp8((v - cy) >> 6) for v in self.y]

    def centre(self):
        """a point near the middle: the mean of 4 points a quarter turn apart (units)"""
        q = N >> 2
        return (
            (self.x[0] + self.x[q] + self.x[2 * q] + self.x[3 * q]) >> 2,
            (self.y[0] + self.y[q] + self.y[2 * q] + self.y[3 * q]) >> 2,
        )

    @staticmethod
    def area2(rx, ry):
        return sum(rx[i] * clamp8(ry[(i + 1) % N] - ry[i - 1]) for i in range(N))

    def outline(self):
        """the exchanged outline: N x (x >> 1, y) in pixels, y at least 0 (a byte: a blob may start
        above the screen)"""
        return [((self.x[i] >> 6) >> 1, max(0, self.y[i] >> 6)) for i in range(N)]

    # ---- a substep ----
    def verlet(self, gx, gy, jump, damp=True):
        for i in range(N):
            vx, vy = self.x[i] - self.qx[i], self.y[i] - self.qy[i]
            if damp:
                vx -= vx >> DAMP0
                vy -= vy >> DAMP0
            if jump:
                vy -= JUMP_UP
                vx += jump
            self.qx[i], self.qy[i] = self.x[i], self.y[i]
            self.x[i] += vx + gx
            self.y[i] += vy + gy

    def edges(self):
        x, y = self.x, self.y
        for i in range(N):
            j = (i + 1) % N
            ex, ey = clamp8((x[j] - x[i]) >> 5), clamp8((y[j] - y[i]) >> 5)
            f = self.FT[(ex * ex + ey * ey) >> 7]
            cx, cy = (ex * f) >> 3, (ey * f) >> 3
            x[i] += cx
            y[i] += cy
            x[j] -= cx
            y[j] -= cy

    def dents(self, rx, ry):
        lx, ly = rx[-1], ry[-1]  # point 0's neighbour as it was
        for i in reversed(range(N)):
            mx = ((rx[i - 1] if i else lx) + rx[(i + 1) % N]) >> 1
            my = ((ry[i - 1] if i else ly) + ry[(i + 1) % N]) >> 1
            if dist(mx, my) > dist(rx[i], ry[i]) + DENT:
                self.x[i] += (mx - rx[i]) * U
                self.y[i] += (my - ry[i]) * U
                rx[i], ry[i] = mx, my

    def area(self, dents=False):
        rx, ry = self.rel()
        if dents:
            self.dents(rx, ry)
        da = max(-32767, min(32767, self.a2rest - self.area2(rx, ry)))
        e = clamp8((da * self.ka) >> 11)
        for i in range(N):
            gx, gy = clamp8(ry[(i + 1) % N] - ry[i - 1]), clamp8(rx[i - 1] - rx[(i + 1) % N])
            self.x[i] += (e * gx) >> 4
            self.y[i] += (e * gy) >> 4

    def cores(self, others):
        cx, cy = self.centre()
        cx, cy = cx >> 6, cy >> 6
        for o in others:
            dx, dy = cx - o['cx'], cy - o['cy']
            least = core(self.r, o['r'])
            if abs(dx) < least and abs(dy) < least:
                d = dist(dx, dy)
                if d < least:
                    a = angle8(dx, dy)
                    move = min(least - d, CPUSH) * (U // 2)
                    mx, my = (move * COS[a]) >> 7, (move * SIN[a]) >> 7
                    for i in range(N):
                        self.x[i] += mx
                        self.y[i] += my

    def contacts(self, others):
        for o in others:
            for i in range(N):
                px, py = self.x[i] >> 6, self.y[i] >> 6
                if py < 0:
                    continue
                if not (o['x0'] - 2 <= px <= o['x1'] + 2 and o['y0'] - 2 <= py <= o['y1'] + 2):
                    continue
                dx, dy = px - o['cx'], py - o['cy']
                if abs(dx) > 127 or abs(dy) > 127:
                    continue
                a = angle8(dx, dy)
                rb = o['radius'](a)
                if rb is None:
                    continue
                d = dist(dx, dy)
                if d < rb + MARGIN:
                    move = min(rb + MARGIN - d, PUSH) * U
                    mx, my = (move * COS[a]) >> 7, (move * SIN[a]) >> 7
                    self.x[i] += mx
                    self.y[i] += my

    def bounds(self):
        for i in range(N):
            if self.x[i] < 2 * U:
                self.x[i] = 2 * U
            if self.x[i] > (W - 3) * U:
                self.x[i] = (W - 3) * U
            if self.y[i] < 2 * U:
                self.y[i] = 2 * U
            g = GROUND[self.x[i] >> 7] * U
            if self.y[i] > g:
                self.y[i] = g
                self.qx[i] += ((self.x[i] - self.qx[i]) * 77) >> 8


def prep(outline, r):
    """another blob, from its exchanged outline: centre, bounding box, each point's angle and
    radius from the centre, and the radius at an angle (interpolated; None where the outline
    does not go round the centre in order)"""
    xs = [2 * xb + 1 for xb, _ in outline]
    ys = [yb for _, yb in outline]
    q = N >> 2
    cx, cy = (
        (xs[0] + xs[q] + xs[2 * q] + xs[3 * q]) >> 2,
        (ys[0] + ys[q] + ys[2 * q] + ys[3 * q]) >> 2,
    )
    rel = [(clamp8(x - cx), clamp8(y - cy)) for x, y in zip(xs, ys)]
    ang = [angle8(dx, dy) for dx, dy in rel]
    rad = [dist(dx, dy) for dx, dy in rel]

    def radius(a):
        for i in range(N):
            j = (i + 1) % N
            da = (ang[j] - ang[i]) & 255
            t = (a - ang[i]) & 255
            if t < da:
                frac = (t << 8) // da  # t < da: below 256
                return rad[i] + ((clamp8(rad[j] - rad[i]) * frac) >> 8)
        return None

    return {
        'r': r, 'cx': cx, 'cy': cy, 'x0': min(xs), 'x1': max(xs), 'y0': min(ys), 'y1': max(ys),
        'radius': radius,
    }  # fmt: skip


def damped(f):
    """the frames whose first substep damps"""
    return f & 3 != 0


# the script from frame 40: a swing of 133 frames (8 s),
SCRIPT_F0, SCRIPT_P, SCRIPT_J = 40, 133, 16
STILT = [round(29 * math.sin(2 * math.pi * i / SCRIPT_P)) for i in range(SCRIPT_P)]  # a jump in 16


def script(f):
    """frame f's parameters without a player: (tilt, jumps); from SCRIPT_F0 on, the tilt swings
    (STILT) and every SCRIPT_J frames one blob jumps, in turn, every eighth time all four (the
    checks' player: check_phys.py, check_render.py; the part's own is volcano.py's pilot)"""
    if f < SCRIPT_F0:
        return 0, 0
    g = f - SCRIPT_F0
    k = g // SCRIPT_J
    if g % SCRIPT_J != SCRIPT_J // 2:
        return STILT[g % SCRIPT_P], 0
    return STILT[g % SCRIPT_P], 15 if k % 8 == 7 else 1 << (k % len(BLOBS))


TILT_MAX, TILT_STEP, IDLEF = 29, 2, 167  # the tilt's step: TILT_STEP or, every other frame, 1 less


class Pad:
    """the checks' player, the stick as the part takes it (volcano.py params) without the game: the
    stick (bits 0-4 up, down, left, right, fire; 1 pressed) read once a frame gives the next frame's
    parameters. Left and right tilt the world (to TILT_MAX), centred it levels; the tilt moves at
    most TILT_STEP, or 1 less on odd frames, towards its aim. Fire (pressed, not held) makes the
    next blob jump, in turn; up all four. Without input for IDLEF frames (and at the start) the
    script plays: its tilt as the aim, its jumps"""

    def __init__(self):
        self.tilt, self.idle, self.prev, self.next = 0, 255, 0, 0

    def step(self, f, stick):
        """frame f's parameters (f >= 2) from the stick read before frame f - 1 starts"""
        s = stick & 0x1F
        self.idle = 0 if s else min(self.idle + 1, 255)
        auto = self.idle >= IDLEF
        st, sj = script(f)
        aim = -TILT_MAX if s & 4 else TILT_MAX if s & 8 else st if auto else 0
        step = TILT_STEP - (f & 1)
        self.tilt += max(-step, min(step, aim - self.tilt))
        press, self.prev = s & ~self.prev, s
        jumps = sj if auto else 0
        if press & 16:
            jumps |= 1 << self.next
            self.next = (self.next + 1) & 3
        if press & 1:
            jumps = 15
        return self.tilt, jumps


class World:
    def __init__(self):
        self.blobs = [Blob(k) for k in range(len(BLOBS))]
        self.outlines = [b.outline() for b in self.blobs]  # as exchanged (frame 0: the start)

    def frame(self, f, params=None):
        tilt, jumps = params or script(f)
        gx, gy = (SIN[tilt & 255] * GQ) >> 7, (COS[tilt & 255] * GQ) >> 7
        side = JUMP_SIDE if tilt <= 0 else -JUMP_SIDE
        for b in self.blobs:  # each on its own drive
            others = [prep(o, BLOBS[k][1]) for k, o in enumerate(self.outlines) if k != b.k]
            for s in range(SUB):
                b.verlet(gx, gy, side if (jumps >> b.k & 1) and s == 0 else 0, s == 0 and damped(f))
                b.edges()
                if s in AREA_SUBS:
                    b.area(s == AREA_SUBS[-1])
                if s in CORE_SUBS:
                    b.cores(others)
                if s == SUB - 1:
                    b.contacts(others)
                b.bounds()
        self.outlines = [b.outline() for b in self.blobs]  # the exchange
        return tilt, jumps
