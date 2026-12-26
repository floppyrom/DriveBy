"""The sunset sets: the flock's sky from gold to dusk, the sun down behind the hill, the stars out
(the C64's part: host.s dusk).

The sky of lines 0-151 is four dithers between five colours (backdrop.py STOPS), each a row of 16
thresholds. A threshold is one pixel in four of every fourth line: above it that pixel has the upper
colour, below it the lower one. So the sky darkens by moving the 64 thresholds down, each at its own
pace, from where they are in the picture to where they belong at dusk (START, END: the colours'
lines). A threshold that comes to its next line turns that pixel over in the whole line, 40 bytes;
nothing else changes.

A cell has two colours, so a char row belongs to one dither at a time. Neighbouring dithers share a
colour, and it has the same pixel value in both (backdrop.py): when the last of a dither's 32 pixels
in a row of cells has turned, the row holds only the shared colour, and its other one is changed for
the next dither's unseen. A threshold that comes to a row before that waits.

The sun sinks a line at a time: only the pixels at its edge turn over. A row that is all blue has a
colour free: the stars'. Everything turns pixels over by XOR, as the birds do, so the birds may be
anywhere meanwhile."""

import backdrop as B

COLOURS = [c for _, c in B.STOPS[:5]]  # blue, purple, light red, orange, yellow
START = [y for y, _ in B.STOPS[:5]]
END = [64, 96, 120, 136, 152]  # whole char rows, as START: a row has one dither at the end
TICK = 5  # steps a tick (half a second)
FIRST = 40  # steps before the first
TICKS = 112  # the thresholds' way down
SUN0, SUN1 = 8, 34  # the sun: its first tick, its lines down (one every other tick)
STAR0 = 74  # the stars' first tick (one every other tick)
STARS = [
    (37, 4),
    (9, 6),
    (127, 13),
    (22, 17),
    (77, 30),
    (109, 3),
    (51, 25),
    (141, 22),
    (97, 19),
    (63, 12),
    (118, 27),
    (30, 36),
    (152, 8),
    (84, 7),
    (134, 45),
    (58, 41),
    (16, 46),
    (103, 38),
    (146, 39),
    (71, 50),
]  # mc x, line
TWINKLE = [14, 15, 14, 1]
# a threshold's lines mod 4, its pixel
BX = [next((r, x) for r in range(4) for x in range(4) if B.BAYER[r][x] == b) for b in range(16)]
SX, SY, SR = B.SUN
# the sun's half width by the distance from its middle line
WID = [int((SR * SR - d * d / 4) ** 0.5) for d in range(2 * SR + 1)]
SUNX = range(SX - SR, SX + SR + 1)
FLOOR = [B.ground(x) for x in SUNX]


def first(y0, len_, b):
    """the first line of threshold b that is below it, in a dither from line y0 on"""
    r = BX[b][0]
    return next(y for y in range(y0, 400) if y & 3 == r and (y - y0) * 32 > (2 * b + 1) * len_)


# each threshold's next line, now
LINE = [first(START[k], START[k + 1] - START[k], b) for k in range(4) for b in range(16)]
# and at the end
LAST = [first(END[k], END[k + 1] - END[k], b) for k in range(4) for b in range(16)]
# 1/256 of a line's turn a tick
RATE = [round((b - a) / 4 * 256 / TICKS) for a, b in zip(LINE, LAST)]
NEXT = [min(255, max(0, (b - a) // 4 * 256 + 128 - r * TICKS)) for a, b, r in zip(LINE, LAST, RATE)]
# a row's dither
ROWB = [next(k for k in range(4) if START[k] <= 8 * r < START[k + 1]) for r in range(19)]
DONE = [
    sum(
        LINE[16 * ROWB[r] + b] > y
        for b in range(16)
        for y in range(8 * r, 8 * r + 8)
        if y & 3 == BX[b][0]
    )
    for r in range(19)
]
PAIR = [COLOURS[0] << 4 | TWINKLE[0]] + [
    (COLOURS[k] << 4 | COLOURS[k + 1]) if k % 2 == 0 else (COLOURS[k + 1] << 4 | COLOURS[k])
    for k in range(4)
]


class Sky:
    """the C64's state, a tick at a time"""

    def __init__(self):
        self.line, self.phase, self.rowb, self.done = LINE[:], NEXT[:], ROWB[:], DONE[:]
        self.sun, self.stars, self.t = SY, 0, 0

    def tick(self):
        self.t += 1
        for m in range(64):
            if self.line[m] >= LAST[m]:
                continue
            p = self.phase[m] + RATE[m]
            if p >= 256:
                r = self.line[m] >> 3
                if self.rowb[r] != m >> 4:
                    continue  # the row is not this dither's yet
                self.line[m] += 4
                self.done[r] += 1
                if self.done[r] == 32:
                    self.done[r], self.rowb[r] = 0, self.rowb[r] - 1
            self.phase[m] = p & 255
        if self.t >= SUN0 and self.t & 1 == 0 and self.sun < SY + SUN1:
            self.sun += 1
        if (
            self.t >= STAR0
            and self.t & 1
            and self.stars < len(STARS)
            and self.rowb[STARS[self.stars][1] >> 3] < 0
        ):
            self.stars += 1

    def over(self):
        return self.line == LAST and self.sun == SY + SUN1 and self.stars == len(STARS)


def picture(line, rowb, sun, stars):
    """the bitmap and the screen of that state (the stars all at TWINKLE[0]'s colour)"""
    out, col = bytearray(B.bitmap()), bytearray(B.screen())
    for r in range(19):
        k = rowb[r]
        for y in range(8 * r, 8 * r + 8):
            v = 0
            for x in range(4):
                b = B.BAYER[y & 3][x]
                upper = k < 0 or y < line[16 * k + b]
                v = v << 2 | (1 if k < 0 or upper == (k % 2 == 0) else 2)
            for cx in range(40):
                out[r * 320 + cx * 8 + (y & 7)] = v
        col[r * 40 : r * 40 + 40] = bytes([PAIR[k + 1]] * 40)
    for x, y in STARS[:stars]:
        out[(y >> 3) * 320 + (x >> 2) * 8 + (y & 7)] ^= 3 << 6 - 2 * (x & 3)
    for n, x in enumerate(SUNX):
        for y in range(SY - 2 * SR, FLOOR[n]):
            v = 1 if abs(y - sun) <= 2 * SR and abs(x - SX) <= WID[abs(y - sun)] else 2
            i, s = (y >> 3) * 320 + (x >> 2) * 8 + (y & 7), 6 - 2 * (x & 3)
            if col[(y >> 3) * 40 + (x >> 2)] != 0x17:
                continue  # a cell the sun never touches
            out[i] = out[i] & ~(3 << s) & 255 | v << s
    return bytes(out), bytes(col)
