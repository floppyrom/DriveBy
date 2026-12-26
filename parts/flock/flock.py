"""Exact integer model of the 2.5D flock (what every drive computes), 10 steps a second.

The field: x 0..255 (the screen's width), y 0..235 (the open top border's 36 lines, then the
picture's 200), z 0..127 (depth: 0 nearest). NODES drives, BPN birds each (bird b on slot b // BPN).

Every drive knows every bird's place px, py and the move that brought it there (dx, dy): at a
frame's start the drives give each other the last step's moves (the framework's in-frame exchange),
so a step sees every bird where it is. The depths they give each other every other step: pz is a
bird's depth then, dz its change since the time before; tz an own bird's depth now. Own birds:
sub-pixels fx, fy (0..15), heading a (0..255), depth speed vz.

A step for an own bird (one of depth class ZALT on, only on alternate steps: (t + b) even; on the
others it flies on with its heading and depth speed):
  neighbours: from the 3 x 3 cells of 16 px around it (x, y), at most KMAX, within R on x and y and
  RZ on z, cells in a fixed order; sums of offsets (s), moves (a) and, within the separation box
  (RSEP by depth class on x and y, RSEPZ on z), negated offsets (q); near the hawk (FLEER on x and
  y, any depth) it flees: away from it by up to FLEETURN at the nearest speed, then flies on for
  FLEES steps (before a formation, before flocking); D (x, y) = s + 4 a + 8 q + 4 (roost - p) + 12
  (p - hawk) near the hawk + the walls; the heading turns towards D by at most TURN; the move is
  (VX, VY)[depth class][a] sixteenths; Dz = s + 4 a + 8 q + (roost - z) / 4 + 4 (z - hawk) near the
  hawk: vz goes one towards its sign (dead zone ZDEAD), at most VZMAX; z moves by vz.
Its bytes for the C64: dx + 8 | (dy + 8) << 4 per bird, then 4 of the flock's sprite birds (SPN):
each drive's SPN nearest (depth at the step's start, then index) are projected from (128, CY) by
PKX, PKY of their depth (the place at the step's start; unprojected the centre is x 24 + x * 5 / 4,
line y + 15); the drives give each other these too, and each puts the 16 in line order (equal lines:
the lower drive, the nearer first) and leaves out those off the screen and those that would sit well
inside one already in the list (cull): drive s sends entries 4 s .. 4 s + 3 of the list. An entry:
the bird, 15 row + 5 size + bank (the bank from the step's turn; the row: the depth's step of the
projection, ZROW, for the C64's projected move), (x + 64) / 2 and the top line of the sprite (255:
no entry). In a formation the sprites are not projected (as if at NEARK: they stay on the shape's
dots) but sized by their depth. The birds a drive's hawk caught this step (at most 15): bit k of the
count in bit 7 of its entry k's second byte.

The frame's parameters (PARAMS bytes): the hawk's x, y, depth, the roost's x, y, depth, the mode
(bit 7: formation; bits 0-5: the strike's age, 0 none), the formation's depth offset (signed) and
the shape's stream: k (0 .. N / 2 - 1), then point k's x, y offsets from the roost (signed) and
depth, then point k + N / 2's. Each bird keeps its point (bird b: point b; all are in after N / 2
steps). In a formation a bird flies to its point (the roost + its offset): its move is a quarter of
the way there, at most the nearest speed; its heading turns towards it as usual; its depth speed is
half the way to the point's depth + the offset (within 0 .. 127), at most VZMAX. A strike (age 1 on)
sends a wave from where the hawk was at age 1: a bird in the ring (radius age * WAVEV, WAVEB wide)
panics: it turns away from the centre by up to PTURN and flies at the nearest speed, then flies on
with that heading for SCARE steps (no formation); one that reaches the field's edge meanwhile turns
back, its heading mirrored, and is scared no more. While the age is at most CATCHG a bird close to
the hawk is caught: it tumbles down (FALLN steps: down FALLV a step, its heading spinning) and then
flies on."""

import math

NODES, BPN = 4, 48
N = NODES * BPN
W, H, DEPTH = 256, 236, 128
TOP = 36  # the picture's first line in the field
GW, GH = 16, 15
R = 15
RZ = 9
KMAX = 7
SCANMAX = 16  # grid entries a bird examines at most
ZALT = 0  # depth classes from this on steer on alternate steps only
TURN = 12
ALI = 4
SEP = 8
RSEPT = [15, 12, 6, 3]  # the separation box on x, y by depth class (z >> 5): wider near
RSEPZ = 8
SPEED = 112  # sixteenths of a pixel a step, nearest; farther: 3/4 and 1/2 (shifts)
HAWKR = 48  # the hawk's pull away (every depth: what the eye sees near it is near)
HAWKRZ = 127
FLEER = 30  # closer than this (|e|max + |e|min / 2, x and y, any depth): flee
FLEETURN = 48  # a scared bird turns away from the hawk by at most this a step
FLEES = 4  # and flies on scared for this many steps
HAWKW = 12
WALLM = 24  # x walls and the top
WALLB = 196  # the bottom wall (the hills)
WALLW = 16
ZDEAD = 4
VZMAX = 3
ROOSTZS = 3  # the roost's pull on depth: (roost z - z) >> ROOSTZS
SPN = 4  # each drive's nearest birds, projected for the C64's sprites
NEARK = 40  # depths under this are projected nearer (spread from the centre)
CY = 118  # the projection's centre line (field)
BLOCK = BPN + 4 * SPN  # a drive's bytes a step for the C64
PARAMS = 15
FZ = 52  # the hawk's depth in a formation (the C64's)
WAVEV = 6  # the panic wave: its speed (pixels a step), its width
WAVEB = 10
GMAX = 20  # a strike's last age
PTURN = 32
# the hawk catches in the strike's first steps, this close on x and y and in depth
CATCHG, CATCHR, CATCHRZ = 4, 10, 32
FALLN = 16
FALLV = 96  # sixteenths a step
FALLSPIN = 40
SCARE = 10

V0X = [int(round(math.cos(2 * math.pi * a / 256) * SPEED)) for a in range(256)]
V0Y = [int(round(math.sin(2 * math.pi * a / 256) * SPEED)) for a in range(256)]
scale = [lambda v: v, lambda v: v - (v >> 2), lambda v: v >> 1, lambda v: v >> 1]  # by depth class
VX = [[scale[c](v) for v in V0X] for c in range(4)]
VY = [[scale[c](v) for v in V0Y] for c in range(4)]
KF = [(40 + NEARK) / (40 + z) if z < NEARK else 1.0 for z in range(DEPTH)]
PKX = [min(255, round(160 * k)) for k in KF]  # hires pixels per field pixel, 1/128
PKY = [min(255, round(128 * k)) for k in KF]  # lines per field line, 1/128
ATN = [
    [int(round(math.atan2(m, M) * 128 / math.pi)) if M else 0 for M in range(16)] for m in range(16)
]


def s8(v):
    v &= 255
    return v - 256 if v > 127 else v


def angle(dx, dy):
    ax, ay = abs(dx), abs(dy)
    if ay > ax:
        m, M, swap = ax, ay, True
    else:
        m, M, swap = ay, ax, False
    while M >= 16:
        m >>= 1
        M >>= 1
    t = ATN[m][M]
    if swap:
        t = 64 - t
    if dx < 0:
        t = 128 - t
    if dy < 0:
        t = -t
    return t & 255


# the projection in 8 steps
ZROW = [z >> 2 if z < 16 else (z >> 3) + 2 if z < NEARK else 7 for z in range(NEARK + 1)]
ZREP = [2, 6, 10, 14, 20, 28, 36, NEARK]  # and a depth for each
SIZEZ = [0 if z < 20 else 1 if z < 42 else 2 for z in range(DEPTH)]  # the C64's sprite sizes
HWID = [24, 12, 12]  # by size: half width (hires), half height
HHGT = [21, 10, 10]
# by sizes: centres closer
LX = [[int(0.6 * (HWID[a] // 2 + HWID[b] // 2)) for a in range(3)] for b in range(3)]
# than this on x (half pixels) and y: a pile
LY = [[int(0.6 * (HHGT[a] + HHGT[b])) for a in range(3)] for b in range(3)]


def proj(d, k):
    """d * k / 128, the magnitude rounded down"""
    return (abs(d) * k >> 7) * (1 if d >= 0 else -1)


def bank(d):
    """the sprite's bank (0..4) from the step's turn (256ths)"""
    return 0 if d <= -9 else 1 if d <= -3 else 2 if d < 3 else 3 if d < 9 else 4


def rnd_init(seed):
    s = seed
    out = []
    for _ in range(N * 4):
        s ^= (s << 7) & 0xFFFF
        s ^= s >> 9
        s ^= (s << 8) & 0xFFFF
        out.append(s & 255)
    return out


class World:
    def __init__(self, seed=0x1234):
        r = rnd_init(seed)
        self.px = [64 + (r[4 * b] >> 1) for b in range(N)]  # 64..191
        self.py = [70 + (r[4 * b + 1] * 100 >> 8) for b in range(N)]  # 70..169
        self.pz = [64 + (r[4 * b + 2] >> 2) for b in range(N)]  # 64..127: far
        self.a = [r[4 * b + 3] for b in range(N)]
        self.tz = self.pz[:]  # every drive's own birds' now
        self.dx = [0] * N
        self.dy = [0] * N
        self.dz = [0] * N
        self.fx = [8] * N
        self.fy = [8] * N
        self.vz = [0] * N
        self.t = 0  # steps so far: far birds steer on alternate steps
        self.ox = [0] * N  # each bird's point in a formation (offsets from the roost)
        self.oy = [0] * N
        self.oz = [0] * N
        self.fall = [0] * N  # steps left tumbling
        self.scare = [0] * N  # steps left flying on after a panic
        self.scx = self.scy = 0  # the strike's centre
        self.caught = [0] * NODES

    def grid(self):
        g = {}
        for b in range(N):
            g.setdefault((self.px[b] >> 4, self.py[b] >> 4), []).append(b)
        return g

    def bird(self, b, g, P):
        hawk, roost, mode = P[0:3], P[3:6], P[6]
        xi, yi, zi = self.px[b], self.py[b], self.tz[b]
        zc = zi >> 5
        age = mode & 63
        if (
            not self.fall[b]
            and 1 <= age <= CATCHG
            and abs(xi - hawk[0]) < CATCHR
            and abs(yi - hawk[1]) < CATCHR
            and abs(zi - hawk[2]) < CATCHRZ
        ):
            self.fall[b] = FALLN
            self.scare[b] = 0
            self.caught[b // BPN] += 1
        if self.fall[b]:
            self.fall[b] -= 1
            Y = min(H * 16 - 1, (yi << 4 | self.fy[b]) + FALLV)
            return (self.a[b] + FALLSPIN) & 255, xi << 4 | self.fx[b], Y, zi, 0
        if 1 <= age <= GMAX:
            ex, ey = xi - self.scx, yi - self.scy
            if abs(ex) < 128 and abs(ey) < 128:
                m, M = sorted((abs(ex), abs(ey)))
                d = M + (m >> 1)
                r = age * WAVEV
                if r - WAVEB < d <= r:
                    a = self.a[b]
                    if ex or ey:
                        t = s8(angle(ex, ey) - a)
                        a = (a + max(-PTURN, min(PTURN, t))) & 255
                    self.scare[b] = SCARE
                    return self.fly(b, xi, yi, zi, 0, a, self.vz[b])
        hx, hy = hawk[0], hawk[1]
        ex, ey = xi - hx, yi - hy
        if abs(ex) < FLEER and abs(ey) < FLEER:
            m, M = sorted((abs(ex), abs(ey)))
            if M + (m >> 1) < FLEER:  # near the hawk: away at once, whatever it did
                a = self.a[b]
                if ex or ey:
                    t = s8(angle(ex, ey) - a)
                    a = (a + max(-FLEETURN, min(FLEETURN, t))) & 255
                self.scare[b] = FLEES
                return self.fly(b, xi, yi, zi, 0, a, self.vz[b])
        if self.scare[b]:
            self.scare[b] -= 1
            return self.fly(b, xi, yi, zi, 0, self.a[b], self.vz[b])
        if mode & 128:
            tx = max(0, min(W - 1, roost[0] + s8(self.ox[b])))
            ty = max(0, min(H - 1, roost[1] + s8(self.oy[b])))
            tz = max(0, min(DEPTH - 1, self.oz[b] + s8(P[7])))
            mx = max(-SPEED, min(SPEED, ((tx << 4 | 8) - (xi << 4 | self.fx[b])) >> 2))
            my = max(-SPEED, min(SPEED, ((ty << 4 | 8) - (yi << 4 | self.fy[b])) >> 2))
            vz = max(-VZMAX, min(VZMAX, (tz - zi) >> 1))
            a = self.a[b]
            if mx or my:
                d = s8(angle(mx, my) - a)
                a = (a + max(-TURN, min(TURN, d))) & 255
            return self.fly(b, xi, yi, zi, zc, a, vz, 0, (mx, my))
        if zc >= ZALT and (self.t + b) & 1:
            return self.fly(b, xi, yi, zi, zc, self.a[b], self.vz[b])
        rsep = RSEPT[zc]
        cx, cy = xi >> 4, yi >> 4
        sx = sy = sz = ax = ay = az = qx = qy = qz = 0
        k = 0
        n = 0  # entries examined (the bird itself too): at most SCANMAX
        for gy in (cy - 1, cy, cy + 1):
            for gx in (cx - 1, cx, cx + 1):
                if k >= KMAX or n >= SCANMAX:
                    break
                for j in g.get((gx, gy), ()):
                    n += 1
                    if n > SCANMAX:
                        break
                    if j == b:
                        continue
                    ddx, ddy, ddz = self.px[j] - xi, self.py[j] - yi, self.pz[j] - zi
                    if abs(ddx) > R or abs(ddy) > R or abs(ddz) > RZ:
                        continue
                    sx += ddx
                    sy += ddy
                    sz += ddz
                    ax += self.dx[j]
                    ay += self.dy[j]
                    az += self.dz[j]
                    if abs(ddx) <= rsep and abs(ddy) <= rsep and abs(ddz) <= RSEPZ:
                        qx -= ddx
                        qy -= ddy
                    if abs(ddz) <= RSEPZ:
                        qz -= ddz  # depth: apart from every neighbour
                    k += 1
                    if k >= KMAX:
                        break
        Dx = sx + ALI * ax + SEP * qx + 4 * (roost[0] - xi)
        Dy = sy + ALI * ay + SEP * qy + 4 * (roost[1] - yi)
        Dz = sz + ALI * az + SEP * qz + ((roost[2] - zi) >> ROOSTZS)
        hx, hy, hz = hawk
        fx, fy, fz = xi - hx, yi - hy, zi - hz
        if abs(fx) < HAWKR and abs(fy) < HAWKR and abs(fz) < HAWKRZ:
            Dx += fx * HAWKW
            Dy += fy * HAWKW
            Dz += fz * 4
        if xi < WALLM:
            Dx += (WALLM - xi) * WALLW
        if xi > W - 1 - WALLM:
            Dx -= (xi - (W - 1 - WALLM)) * WALLW
        if yi < WALLM:
            Dy += (WALLM - yi) * WALLW
        if yi > WALLB:
            Dy -= (yi - WALLB) * WALLW
        a = self.a[b]
        if Dx or Dy:
            d = s8(angle(Dx, Dy) - a)
            d = max(-TURN, min(TURN, d))
            a = (a + d) & 255
        return self.fly(b, xi, yi, zi, zc, a, self.vz[b], Dz)

    def fly(self, b, xi, yi, zi, zc, a, vz, Dz=0, mv=None):
        """the depth speed (steered by Dz past the dead zone), then the move"""
        if Dz > ZDEAD:
            vz = min(VZMAX, vz + 1)
        elif Dz < -ZDEAD:
            vz = max(-VZMAX, vz - 1)
        z = zi + vz
        if z < 0 or z > DEPTH - 1:
            z = max(0, min(DEPTH - 1, z))
            vz = 0
        mx, my = mv or (VX[zc][a], VY[zc][a])
        X = (xi << 4 | self.fx[b]) + mx
        Y = (yi << 4 | self.fy[b]) + my
        cX, cY = max(0, min(W * 16 - 1, X)), max(0, min(H * 16 - 1, Y))
        for out, axis in ((X != cX, 128), (Y != cY, 0)):
            if out and self.scare[b]:  # scared, at the edge: it turns back and flocks again
                a, self.scare[b] = axis - a & 255, 0
        return a, cX, cY, z, vz

    def step(self, P):
        """P: the frame's PARAMS bytes; the drives' blocks for the C64 (by slot)"""
        P = list(P) + [0] * (PARAMS - len(P))
        for i, b in enumerate((P[8], P[8] + N // 2)):  # the shape's stream: points k, k + N / 2
            self.ox[b], self.oy[b], self.oz[b] = P[9 + 3 * i : 12 + 3 * i]
        if P[6] & 63 == 1:
            self.scx, self.scy = P[0], P[1]
        self.caught = [0] * NODES
        g = self.grid()
        new = [self.bird(b, g, P) for b in range(N)]
        moves = []
        for b, (a, X, Y, z, vz) in enumerate(new):
            ndx, ndy = (X >> 4) - self.px[b], (Y >> 4) - self.py[b]
            assert -8 <= ndx <= 7 and -8 <= ndy <= 7
            moves.append((ndx, ndy))
        recs = []
        for s in range(NODES):
            own = range(s * BPN, (s + 1) * BPN)
            for b in sorted(own, key=lambda b: (self.tz[b], b))[:SPN]:
                # its nearest, at the step's start
                z = self.tz[b]
                sz = SIZEZ[z]
                zp = NEARK if P[6] & 128 else min(z, NEARK)  # a formation: unprojected
                px = 184 + proj(self.px[b] - 128, PKX[zp]) - HWID[sz]  # the sprite's x and top line
                py = CY + 15 + proj(self.py[b] - CY, PKY[zp]) - HHGT[sz]
                recs.append(
                    (
                        b,
                        15 * ZROW[zp] + 5 * sz + bank(s8(new[b][0] - self.a[b])),
                        max(0, min(255, (px + 64) >> 1)),
                        max(0, min(255, py)),
                    )
                )
        list_ = self.cull(sorted(recs, key=lambda r: r[3]))  # stable: the lower drive, the nearer
        self.nspr = len(list_)
        list_ += [(255, 0, 255, 255)] * (NODES * SPN - len(list_))
        blocks = {}
        for s in range(NODES):
            out = [dx + 8 | dy + 8 << 4 for dx, dy in moves[s * BPN : (s + 1) * BPN]]
            c = min(15, self.caught[s])
            for k, (b, code, x, y) in enumerate(list_[4 * s : 4 * s + 4]):
                out += [b, code | (c >> k & 1) << 7, x, y]  # the catches, a bit an entry
            blocks[s] = out
        self.t += 1
        for b, (a, X, Y, z, vz) in enumerate(new):
            self.a[b], self.vz[b] = a, vz
            self.fx[b], self.fy[b] = X & 15, Y & 15
            self.dx[b], self.dy[b] = moves[b]
            self.px[b], self.py[b], self.tz[b] = X >> 4, Y >> 4, z
            if self.t & 1 == 0:  # their time: 2 steps' moves
                self.dz[b] = z - self.pz[b]
                self.pz[b] = z
                assert -8 <= self.dz[b] <= 7
        return blocks

    @staticmethod
    def cull(recs):
        """of the sprite birds in line order those on the screen and not piled up on one before"""
        out, held = [], []  # held: top line, centre x (half pixels), centre line, size
        for r in recs:
            _, code, x, y = r
            sz = code // 5 % 3
            if not (2 <= y < 235 and 4 <= x < 204):  # a centre below 256
                continue
            cx, cy = x + HWID[sz] // 2, y + HHGT[sz]
            pile = False
            for ty, ox, oy, os in reversed(held):
                if ty < y - 46:  # in line order: one far above ends the search
                    break
                if abs(cx - ox) < LX[sz][os] and abs(cy - oy) < LY[sz][os]:
                    pile = True
                    break
            if not pile:
                held.append((y, cx, cy, sz))
                out.append(r)
        return out


def path(t):
    """the C64's roost (build.py t_rx, t_ry, t_rz by step) and its hawk when the stick rests
    (t_hx, t_hy, two entries a step; its depth the roost's): the flock comes near and goes"""
    i, j = t & 255, 2 * t & 255
    rz = 72 + round(52 * math.sin(2 * math.pi * 3 * i / 256))
    roost = (
        128 + round(60 * math.sin(2 * math.pi * i / 256)),
        95 + round(35 * math.sin(2 * math.pi * 3 * i / 256 + 1)),
        rz,
    )
    hawk = (
        128 + round(110 * math.cos(2 * math.pi * j / 256)),
        100 + round(70 * math.sin(2 * math.pi * 2 * j / 256)),
        rz,
    )
    return hawk, roost


if __name__ == '__main__':
    w = World()
    n = []
    for t in range(400):
        hawk, roost = path(t)
        w.step(list(hawk) + list(roost))
        n.append(w.nspr)
    print('ok', w.px[:6], w.py[:6], w.pz[:6], 'sprite birds', sum(n) / len(n))
