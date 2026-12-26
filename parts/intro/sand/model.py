"""The sand dissolve, exactly: the boot screen's text glows, turns to gold and crumbles into grains of
2 x 2 pixels that fall, slide down a funnel and pour into the disk slot of a 1581 drawn in the
bottom border. The drive's program (sandk.s) computes the same steps byte for byte; the C64
(sandc.s) replays them from the bytes alone.

The grid: 160 x 100 cells of 2 x 2 pixels. The funnel's walls run from the screen's sides at row
TOPW down to the slot's edges at the bottom row. Below that is the floor, and between HOLE0 and
HOLE1 the slot.

The grains' order (order): a line of text at a time, the lowest first, and in it from the middle
outwards, each cell up to 25 places late (NOISE: by its row, its side and its column), so that a
line frays from the middle to its ends.

A step (Sand.step) moves every grain that is on its way, the oldest first: they are the furthest
down, so the ones behind find room. Then it lets the next ones go: up to RATE, while its bytes are
fewer than MORE. So the sand never waits; what has no room in the bytes stays in the text. A grain

  - on the bottom row over the slot goes into the drive;
  - with nothing below falls: 1 row a step at first, then 2, 3, 4 and more (SEG, SPD), now and then
    a cell to the side (JIT / 256 each);
  - else slides, towards the middle: to the first free cell of WAYS, from the first way on or from
    THREE on, at random (with one length for all they would land on the same cells every step, and
    the stream would seem to stand still); the slow ones, up to 2 rows a step, from SLOW on. What
    lies between does not hold a grain up, so a crowd on the funnel keeps flowing;
  - else rests.

The bytes: skip << 6 | code. skip: 0-3 grains that rest before this one. code:

  1-7          a fall by so many rows
  8 + 8 dy + k  a move by dy rows and by -4 .. -1, 1 .. 4 cells (k = 0-7)
  DIE          into the drive
  STAY         no move: skips one grain (with a skip of 3, four)
  LONG         the next byte is a number of grains that rest (1-255)
  SEEK         the next two bytes are the grain that the bytes after them start from
"""

import os
from pathlib import Path

import numpy as np

W, H = 160, 100
HOLE0, HOLE1 = 48, 107  # the slot under the bottom row (cells, inclusive)
MID = 80  # the first column right of the middle
TOPW = 56  # the funnel's walls start at this row at the screen's sides
MAXB = 160  # a step's bytes stop at MAXB - 8 (then at most 4 more)
RATE, MORE = 6, 148  # grains let go a step at most; and none from so many bytes on
# let go up to SEG steps ago: SPD rows a step at most; older ones 5
SEG, SPD = (2, 3, 4, 5), (1, 2, 3, 4)
JIT = 28
# columns, rows
WAYS = ((4, 4), (4, 3), (4, 2), (3, 3), (3, 2), (2, 2), (2, 1), (1, 1), (-1, 1), (1, 0))
THREE, SLOW = 3, 7
MAXG = 1450
DIE, STAY, LONG, SEEK = 56, 57, 58, 59
LEAD = 80  # a line starts to glow so many grains before its first one goes
CHARGEN = (
    Path(
        os.environ.get(
            'VICE_ROMS',
            Path(__file__).resolve().parents[3] / '.tools' / 'vice-3.11' / 'share' / 'vice',
        )
    )
    / 'C64'
    / 'chargen-901225-01.bin'
)  # . .tools/env.sh sets VICE_ROMS

BOOT = [
    '', '    **** COMMODORE 64 BASIC V2 ****', '', ' 64K RAM SYSTEM  38911 BASIC BYTES FREE', '',
    'READY.', 'LOAD"DRIVE BY",8,1', '', 'SEARCHING FOR DRIVE BY', 'LOADING', 'READY.', 'RUN',
]  # fmt: skip


def scr_code(c):
    o = ord(c)
    return o - 64 if 64 <= o <= 95 else o


def boot_screen():
    s = np.full((25, 40), 32, np.uint8)
    for r, line in enumerate(BOOT):
        for c, ch in enumerate(line):
            s[r, c] = scr_code(ch)
    return s


def bitmap(screen):
    """320 x 200 pixels of the text (1: ink)"""
    rom = CHARGEN.read_bytes()
    b = np.zeros((200, 320), np.uint8)
    for r in range(25):
        for c in range(40):
            k = int(screen[r, c]) * 8
            for y in range(8):
                for x in range(8):
                    b[r * 8 + y, c * 8 + x] = rom[k + y] >> (7 - x) & 1
    return b


def wall_row(x):
    """the funnel wall's top row at column x (H: none, over the slot)"""
    if HOLE0 <= x <= HOLE1:
        return H
    k = x if x < HOLE0 else W - 1 - x  # cells from the screen's side
    return TOPW + (H - TOPW) * k // HOLE0


def noise_table():
    """for k mod 8: its [(delay, row, side)]: the cells (row of the text line, side of the middle)
    at the distance k - delay from the middle that are due at place k: every distance once for each
    row and side"""
    r, t = 0x2B5D, [[] for _ in range(8)]
    for c in range(8):  # the distance mod 8
        for row in range(4):
            for side in (0, 1):
                for _ in range(8):
                    r = (r << 1 & 0xFFFF) ^ (0x2D if r & 0x8000 else 0)
                o = ((r & 255) * 26 >> 8) + 3 * (3 - row)
                t[(o + c) & 7].append((o, row, side))
    return t


NOISE = noise_table()
KMAX = 80 + 25 + 9  # the last place


def all_grains(screen):
    """(x, y) of the cells with ink above the funnel, in their order"""
    cells = bitmap(screen).reshape(H, 2, W, 2).max(axis=(1, 3))
    g = []
    for line in range(24, -1, -1):
        for k in range(KMAX + 1):
            for o, row, side in NOISE[k & 7]:
                d = k - o
                if 0 <= d < 80:
                    x, y = MID + d if side else MID - 1 - d, 4 * line + row
                    if cells[y, x] and y < wall_row(x):
                        g.append((x, y))
    return g


def grains(screen):
    """the first MAXG of them"""
    return all_grains(screen)[:MAXG]


def lines(g):
    """per text line its first grain's index (None: it has none)"""
    out = [None] * 25
    for i, (_, y) in reversed(list(enumerate(g))):
        out[y >> 2] = i
    return out


def gold_cells(row):
    """text row `row`'s cells that are not all wall: from, to (not included)"""
    c = [cx for cx in range(40) if min(wall_row(4 * cx + i) for i in range(4)) >= 4 * row]
    return c[0], c[-1] + 1


SHAPE = (
    ((0x55, 0xFF), (0xAA, 0xFF), (0xFF, 0x55), (0xFF, 0xAA)) * 2
    + ((0xFF, 0xFF),) * 4
    + ((0xAA, 0x55), (0x55, 0xAA)) * 2
)


def shape(i):
    """grain i's pixels: its top and bottom row's masks (half of them lack a pixel, a quarter two:
    moving sand shimmers)"""
    i &= 255
    return SHAPE[(5 * i + (i >> 3)) & 15]


def code(dx, dy):
    return dy if dx == 0 else 8 + 8 * dy + (dx + 4 if dx < 0 else dx + 3)


def decode(c):
    """a code's move (dx, dy)"""
    if c < 8:
        return 0, c
    k = c & 7
    return (k - 4 if k < 4 else k - 3), (c >> 3) - 1


class Sand:
    def __init__(self, screen):
        g = grains(screen)
        self.gx, self.gy = [x for x, _ in g], [y for _, y in g]
        self.alive = [True] * len(g)
        self.occ = np.zeros((H + 4, W + 2), bool)  # a column of wall on each side, the floor
        self.occ[H:] = self.occ[:, 0] = self.occ[:, W + 1] = True
        for x in range(W):
            self.occ[wall_row(x) :, x + 1] = True
        for x, y in g:
            self.occ[y, x + 1] = True
        self.n = 0  # let go
        self.b = [0] * 5  # n one step ago, two, ...
        self.first = 0  # the first one not in the drive
        self.rng = 0xACE1

    def rand8(self):
        c = self.rng >> 15
        self.rng = (self.rng << 1) & 0xFFFF
        if c:
            self.rng ^= 0x2D
        return self.rng & 255

    def free(self, x, y):
        return not self.occ[y, x + 1]

    def move(self, x, y, v):
        """the grain's move (dx, dy) at the speed v, DIE or None"""
        free = self.free
        if y == H - 1 and HOLE0 <= x <= HOLE1:
            return DIE
        if free(x, y + 1):
            d = 1
            while d < v and free(x, y + d + 1):
                d += 1
            r = self.rand8()
            if r < 2 * JIT:
                k = 1 if r < JIT else -1
                if free(x + k, y + d):
                    return k, d
            return 0, d
        k = 1 if x < MID else -1
        for dx, dy in WAYS[THREE * (self.rand8() & 1) if v > 2 else SLOW :]:
            if free(x + k * dx, y + dy):
                return k * dx, dy
        return None

    def step(self):
        """one step's bytes (the rests after the last move are not sent)"""
        while self.first < self.n and not self.alive[self.first]:
            self.first += 1
        out, skip, last = [SEEK, self.first & 255, self.first >> 8], 0, 0

        def run(i, end, v, most=MAXB - 8):
            """the grains i .. end - 1 until there are `most` bytes; the next one"""
            nonlocal skip, last
            while i < end and len(out) < most:
                m = self.move(self.gx[i], self.gy[i], v) if self.alive[i] else None
                i += 1
                if m is None:
                    skip += 1
                    if skip == 255:
                        out.extend((LONG, 255))
                        skip = 0
                    continue
                if skip >= 8:
                    out.extend((LONG, skip))
                    skip = 0
                elif skip >= 4:
                    out.append(3 << 6 | STAY)
                    skip -= 4
                x, y = self.gx[i - 1], self.gy[i - 1]
                self.occ[y, x + 1] = False
                if m == DIE:
                    self.alive[i - 1] = False
                    c = DIE
                else:
                    self.gx[i - 1], self.gy[i - 1] = x + m[0], y + m[1]
                    self.occ[y + m[1], x + m[0] + 1] = True
                    c = code(*m)
                out.append(skip << 6 | c)
                skip, last = 0, len(out)
            return i

        i = self.first
        for s, v in zip(SEG[::-1], SPD[::-1]):  # up to b[4]: 5, to b[3]: 4, ...
            i = run(i, self.b[s - 1], v + 1)
        i = run(i, self.n, 1)  # the last two steps' ones: 1 row
        self.b = [self.n] + self.b[:-1]
        self.n = max(self.n, run(i, min(self.n + RATE, len(self.gx)), 1, MORE))  # the next ones
        return out[:last]

    def left(self):
        return sum(self.alive)


GLOW = (3, 3, 1, 1, 1)  # a line's colours before it is gold: cyan, white


def colours(screen, steps, ink, gold):
    """the text rows' colours after these steps (sandc.s glow): ink, one of GLOW or gold"""
    first, rows, glow, rel = lines(grains(screen)), {}, {}, 0
    left = [r for r in range(24, -1, -1) if first[r] is not None]
    for r in range(25):
        rows[r] = gold if first[r] is None else ink
    for out in steps:
        i, k = 0, 0
        while k < len(out):
            c = out[k] & 63
            if c == SEEK:
                i, k = out[k + 1] | out[k + 2] << 8, k + 3
                continue
            i += (out[k] >> 6) + (out[k + 1] if c == LONG else 1)
            k += 2 if c == LONG else 1
        rel = i  # the grain after the last one that moved
        while left and rel + LEAD >= first[left[0]]:
            glow[left.pop(0)] = 0
        for r in list(glow):
            rows[r] = GLOW[glow[r]] if glow[r] < len(GLOW) else gold
            glow[r] += 1
            if glow[r] > len(GLOW):
                del glow[r]
    return [rows[r] for r in range(25)]


def replay(screen, steps):
    """the C64's side: the moves from the bytes alone. Yields per step the moves
    [(index, old cell, new cell or None)]"""
    pos = [list(p) for p in grains(screen)]
    for out in steps:
        i, k, moves = 0, 0, []
        while k < len(out):
            b = out[k]
            k += 1
            i += b >> 6
            c = b & 63
            if c == STAY:
                i += 1
            elif c == LONG:
                i += out[k]
                k += 1
            elif c == SEEK:
                i = out[k] | out[k + 1] << 8
                k += 2
            else:
                old = tuple(pos[i])
                if c == DIE:
                    pos[i] = None
                    moves.append((i, old, None))
                else:
                    dx, dy = decode(c)
                    pos[i] = [old[0] + dx, old[1] + dy]
                    moves.append((i, old, tuple(pos[i])))
                i += 1
        yield moves


def picture(screen):
    """320 x 200 pixels (1: ink) before the first step: the text, the funnel (its top cells solid,
    dots under them; any text there goes), the grains past MAXG gone"""
    pix = bitmap(screen).copy()
    for x in range(W):
        r = wall_row(x)
        if r < H:
            pix[2 * r : 2 * r + 2, 2 * x : 2 * x + 2] = 1
            for y in range(r + 1, H):
                pix[2 * y : 2 * y + 2, 2 * x : 2 * x + 2] = 0
                pix[2 * y + 1, 2 * x + (y & 1)] = 1
    for x, y in all_grains(screen)[MAXG:]:
        pix[2 * y : 2 * y + 2, 2 * x : 2 * x + 2] = 0
    return pix


def draw(pix, moves):
    """a step's moves (replay) in the picture"""
    for i, (x, y), new in moves:
        pix[2 * y : 2 * y + 2, 2 * x : 2 * x + 2] = 0
        if new is not None:
            x, y = new
            for r, mask in enumerate(shape(i)):
                pix[2 * y + r, 2 * x : 2 * x + 2] = [mask >> 1 & 1, mask & 1]


def c64_bitmap(pix):
    """320 x 200 pixels in the C64's hires layout"""
    return np.packbits(pix.astype(np.uint8), axis=1).reshape(25, 8, 40).transpose(0, 2, 1).tobytes()
