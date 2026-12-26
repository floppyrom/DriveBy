"""The volcano: the exact integer model of the game the C64 plays with the jellies
(parts/jelly/volcano.s), its pictures and tables.

The crater has a lake of lava at its bottom. It rises and falls to goals taken by chance, the higher
the longer the game goes; before a surge it bubbles. A jelly in it gets hot: its eyes go wide, then
yellow, then red, and it smokes; after OUCH pictures it jumps by itself, with a cry. Fire makes the
next one jump (it looks up), up all four: when they come down into the lake together, it splashes
up. At the end of a round the volcano erupts and throws all four up; the lake drains away, they fall
back into the crater, and the next round is harder. (The C64 lets it erupt before it goes on to the
next part too.)

And they have their moments (the gags). Their heads still spin when a round starts. When the lake
bubbles before a surge they shiver and sweat, and the next to jump says UH-OH. The one that got out
just in time says PHEW!; one that lands flat says OOF! and sees stars. When one has burnt itself,
the others laugh, each in its own way, and it sulks: HMPH! All four jump: WHEE! (the green one loves
it: it says so every time it jumps). One that has nothing to do falls asleep; when it is made to
jump then: HUH? The red one and the yellow one are in love, when they are left alone side by side,
and with some peace they kiss: MWAH! And when the volcano erupts they all scream. In between they
blink.

The C64's loop, picture c (compose c): the units of frame c, params (frame c + 2's tilt and jumps),
then step(c): what the drawing drives' units tell of the jellies (their first and last rows, their
eyes' places) and the lake give the heat, the sprites."""

import functools
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw as D
import model as M

DRY = 200  # the lake's surface (a line of the picture): none
# a jelly's heat: smoke, red eyes, it jumps, the heat then; the cry's pictures
HOT, RED, OUCH, AFTER, CRY = 5, 22, 34, 14, 13
FIRST, ROUND = 40, 960  # pictures of a round: until the lake's first goal; until it erupts
HARDER, HARDEST = 8, 24  # how much harder a round is than the last one, at most
# by what is left of a splash, how many lines it is up
SPLASH = [0] + [round(17 * math.sin(math.pi * i / 14)) for i in range(1, 14)] + [0]
LIFE, BURST = 13, 9  # a bubble's pictures; from then on its drops
# the gags and how many pictures each lasts; the first two end for any other
ZZZ, LOVE, PHEW, OOF, DIZZY, UHOH, HMPH, WHEE, HUH, MWAH, HAHA, SCREAM = range(1, 13)
GTIME = (0, 130, 30, 18, 14, 48, 22, 20, 12, 12, 14, 24, 99)
STUN = 24  # the stars after an OOF!
FLAT = 5  # OOF!: fewer rows from its first to its last one
LAUGH = 4  # pictures from an OUCH! until the others laugh
# pictures until one with nothing to do sleeps, until two that are side by side are in love
BORED, NEAR = 34, 10
FAN = 3  # the one that says WHEE! alone too
POP = (5, 1, -2, -1, 0)  # a word's first pictures: lines lower
TILTUP = 128  # the eruption: down is up
# the eruption's pictures: until down is up, until the lake comes faster, until it drains (or the
# part is over), until down is down again, until the next round
RISE, FAST, OVER, DOWN, REST = 6, 12, 40, 56, 64
IDLE = 84  # pictures (5 s) without the stick until the pilot plays
# the pilot: pictures from up to up; from fire to fire with one hot, with more, with none
UPS, FEW, MANY, HOP = 90, 9, 6, 28

# the sky, by line: a change is asked for on the line before; so not where that one is a badline (8
# n + 1), nor where the tune's interrupts start (FORBID)
SKY0 = 6
SKY = [(27, 4), (29, 6), (31, 4), (75, 10), (77, 4), (79, 10), (116, 4)]
FORBID = [(46, 50), (124, 128)]
# the lake: its changes below its surface, by how high it stands (the higher the hotter)
DEPTH = [0, 3, 6, 9, 12, 30, 33]
GLOW = [
    [7, 8, 10, 8, 2, 2, 2],
    [1, 7, 8, 7, 8, 10, 8],
    [1, 7, 8, 7, 8, 7, 8],
    [1, 7, 8, 7, 8, 7, 8],
]
HEAT = [186, 172, 156]


def line(p):
    """the first line from p on where $d021 may change"""
    if p & 7 == 1:
        p += 1
    for a, b in FORBID:
        if a <= p < b:
            p = b
    return p


def lake(y):
    """the picture's colour changes with the lake at line y: [(line, colour)] from the top, at least
    two lines apart: one of the lake's too close to the one before goes to the next line where one
    may be"""
    out = [(p, c) for p, c in SKY if p <= line(y) - 2]
    for d, c in zip(DEPTH, GLOW[sum(y <= v for v in HEAT)]):
        p = line(y + d)
        if out and p < out[-1][0] + 2:
            p = line(out[-1][0] + 2)
        if p > 197:
            break
        out.append((p, c))
    return out


class Game:
    def __init__(self, seed=(0x5A, 0x33, 0xC7, 0)):
        self.r = list(seed)
        self.t = 0  # pictures
        self.lev = self.goal = DRY
        self.nxt, self.warn, self.spl, self.upt, self.ert, self.hard = FIRST, 0, 0, 0, 0, 0
        self.heat, self.cry, self.bn, self.bc = [0] * 4, [0] * 4, [LIFE] * 4, [0] * 4
        # jumps: the burnt ones', for the next params
        self.tilt, self.prev, self.next, self.idle, self.jumps = 0, 0, 0, 255, 0
        self.pt, self.side, self.pup, self.pf = 1, 0, 0, 0  # the pilot's
        self.sm = 0
        self.y = DRY
        self.wet = [0] * 4
        self.gag, self.gt = [DIZZY] * 4, [0] * 4  # by jelly its gag, for how long;
        # one for all, pictures until the others laugh, who jumps;
        self.all, self.laugh, self.jump = 0, 0, 0
        # by jelly how long it has had nothing to do; how long the two are alone
        self.bore, self.love = [0] * 4, 0
        self.was = None  # the eyes' places in the last picture

    def rnd(self):
        a, b, c, x = self.r
        x = x + 1 & 255
        a ^= c ^ x
        b = b + a & 255
        c = (c + (b >> 1) & 255) ^ a
        self.r = [a, b, c, x]
        return c

    def pilot(self):
        """nobody at the stick: its bits"""
        self.pt -= 1
        if not self.pt:
            r = self.rnd()
            self.side, self.pt = (4, 4, 4, 8, 8, 8, 0, 0)[r & 7], 14 + (r >> 4)
        self.pup, self.pf = min(255, self.pup + 1), min(255, self.pf + 1)
        n = sum(h > HOT for h in self.heat)
        if n > 1 and self.pup >= UPS:
            self.pup = 0
            return self.side | 1
        if self.pup >= 20 and self.pf >= (MANY if n > 1 else FEW if n else HOP):
            self.pf = 0
            return self.side | 16
        return self.side

    def params(self, f, stick):
        """frame f's tilt and jumps from the stick (bits 0-4 up, down, left, right, fire; 1 pressed)
        read before frame f - 1 starts. Left and right tilt the world (to TILT_MAX), centred it
        levels, at most TILT_STEP a frame, 1 less on odd ones"""
        s = stick & 0x1F
        self.idle = 0 if s else min(self.idle + 1, 255)
        self.jump = 0
        if self.ert:
            self.jumps = self.tilt = 0
            return (-TILTUP if RISE <= self.ert < DOWN else 0), 0
        if self.idle >= IDLE:
            s = self.pilot()
        aim = -M.TILT_MAX if s & 4 else M.TILT_MAX if s & 8 else 0
        step = M.TILT_STEP - (f & 1)
        self.tilt += max(-step, min(step, aim - self.tilt))
        press, self.prev = s & ~self.prev, s
        jumps = self.jumps  # the burnt ones jump by themselves
        self.jumps = 0
        if press & 16:
            jumps |= 1 << self.next
            self.next = self.next + 1 & 3
        if press & 1:
            jumps, self.upt = 15, 1
        self.jump = jumps
        return self.tilt, jumps

    def lava(self):
        hard = min(24, self.t >> 5) + self.hard
        if self.t >= ROUND:
            self.ert, self.t = 1, 0
        if self.ert:
            self.ert += 1
            if self.ert == RISE + 1:
                self.gag, self.gt, self.bore = [SCREAM] * 4, [0] * 4, [0] * 4
            if self.ert < OVER:
                self.lev = max(0, self.lev - (3 if self.ert < FAST else 6))
            elif self.ert < REST:
                self.lev = min(DRY, self.lev + 10)
            else:
                self.gag, self.gt, self.bore = [DIZZY] * 4, [0] * 4, [0] * 4
                self.ert = self.t = self.warn = self.upt = 0
                self.goal, self.nxt, self.hard = DRY, FIRST, min(HARDEST, self.hard + HARDER)
        else:
            self.nxt -= 1
            if not self.nxt:
                r = self.rnd()
                # three surges in four
                self.goal = 190 - (hard >> 1) if r & 3 == 3 else 180 - hard - (r >> 2 & 7)
                self.nxt = 38 + (r >> 4)
                if self.goal + 10 < self.lev:
                    self.warn, self.all = 10, UHOH
            if self.warn:
                self.warn -= 1
            elif self.lev > self.goal:
                self.lev -= 1
            elif self.lev < self.goal:
                self.lev += 1
        if self.spl:
            self.spl -= 1
        self.y = max(0, self.lev - SPLASH[self.spl])

    def moment(self, k, first, last):
        """a jelly out of the lake: a gag for it now?"""
        h, hop = self.heat[k], self.jump >> k & 1
        g = 0
        if self.ert or self.gag[k] >= PHEW:
            return  # most gags are not cut short
        if h >= RED and 8 * last + 16 < self.y:
            g = PHEW
        elif h > HOT:
            return
        elif 2 <= last - first < FLAT:
            g = OOF
        elif self.all:
            g = self.all
        elif self.cry[k] == 1:
            g = HMPH
        elif hop and (self.jump == 15 or k == FAN):
            g = WHEE
        elif hop and self.gag[k] == ZZZ:
            g = HUH
        elif hop:
            self.bore[k] = 0
            if self.gag[k] == LOVE:
                self.gag[k] = 0
        elif self.gag[k]:
            self.bore[k] = 0
        elif k < 2 and self.love >= NEAR:
            g = LOVE
        elif h:
            self.bore[k] = 0
        else:
            self.bore[k] += 1
            if self.bore[k] >= BORED:
                g = ZZZ
        if g:
            self.gag[k], self.gt[k], self.bore[k] = g, 0, 0

    def alone(self):
        """the red one and the yellow one side by side with nothing else to do?"""
        near = False
        if self.was and not any(self.gag[:2]) and max(self.heat[:2]) <= HOT:
            (ax, ay), (bx, by) = self.was[:2]
            near = abs(ax - bx) < 120 and abs(ay - by) < 64
        self.love = self.love + 1 if near else 0

    def step(self, rows, open_, at=None):
        """picture c: rows by jelly its first and last row (None: not there), open_ the background's
        open cells, at its eyes' sprite's place"""
        self.t += 1
        self.sm = (self.sm + 1) % 12
        self.all = 0
        self.lava()
        if self.laugh:
            self.laugh -= 1
            if not self.laugh:
                self.all = HAHA
        self.alone()
        self.was = at
        n = 0
        for k in range(4):
            first, last = rows[k] or (0, 0)
            self.wet[k] = int(rows[k] is not None and 8 * last >= self.y)
            if self.cry[k]:
                self.cry[k] -= 1
            if self.gag[k]:
                self.gt[k] += 1
                if self.gt[k] >= GTIME[self.gag[k]]:
                    self.gag[k], self.gt[k] = {
                        OOF: (DIZZY, GTIME[DIZZY] - STUN),
                        LOVE: (MWAH, 0),
                    }.get(self.gag[k], (0, 0))
            if self.wet[k]:
                n += 1
                self.bore[k] = 0
                if not self.ert:
                    self.gag[k] = 0
                self.heat[k] += 1
                if self.heat[k] >= OUCH:
                    self.heat[k] = OUCH - 1
                    if not self.ert:
                        self.heat[k], self.cry[k] = AFTER, CRY
                        self.jumps |= 1 << k
                        self.laugh = LAUGH
            else:
                self.moment(k, first, last)
                self.heat[k] = max(0, self.heat[k] - 1 - (self.t & 1))
        if self.upt:
            self.upt += 1
            if self.upt >= 10 and n >= 2:
                self.spl, self.upt = 14, 0
            elif self.upt == 60:
                self.upt = 0
        for k in range(4):
            if self.bn[k] < LIFE:
                self.bn[k] += 1
        r = self.rnd()
        if self.lev < 192 and (not r & 7 or r & 1 and (self.warn or self.ert)):
            k = r >> 3 & 3
            c = 4 + (self.rnd() & 31)
            if self.bn[k] >= LIFE and open_[40 * min(24, self.y + 7 >> 3) + c]:
                self.bn[k], self.bc[k] = 0, c

    # ---- what is shown: by jelly its eyes' picture and colour; the other four sprites
    def eyes(self, k, look):
        """a jelly's eyes, by its gag, its heat: the picture (a look, 0-8, or from WIDE on SPRITES),
        the colour"""
        h, g = self.heat[k], self.gag[k]
        if g and not (g == SCREAM and h > HOT):
            return WIDE + (
                0, CLOSED, HEARTS, HAPPY, SHUT, SWIRL + (self.sm >> 2 & 1), SCARED, ANGRY, HAPPY,
                SCARED, CLOSED, HAPPY, SCARED,
            )[g], 10 if g == LOVE else 1  # fmt: skip
        if h > HOT:
            return WIDE, 7 if h < RED else 2 if self.t & 1 else 10
        if not self.t + BLINK[k] & 0x3A:
            return WIDE + CLOSED, 1
        return (look % 3 if k == self.next and not self.ert else look), 1

    def move(self, k):
        """how its gag moves its eyes: lines lower (it breathes, its heart beats, it laughs, it
        screams), from side to side (it shivers)"""
        t = self.t
        return {
            ZZZ: (t >> 4 & 1, 0),
            LOVE: (self.sm >> 2 & 1, 0),
            UHOH: (0, 2 * (t & 1)),
            HAHA: (t & 2, 0),
            SCREAM: (t & 2, 2 * (t & 1)),
        }.get(self.gag[k], (0, 0))

    def sprite(self, k, row, x):
        """jelly k's other sprite: (picture, x, line, colour, before the jellies) or None; x: its
        eyes' sprite's"""
        g, e = self.gag[k], self.gt[k]
        low, side = self.move(k)
        x = (x + 24 ^ side) - 24
        word = (
            0,
            0,
            0,
            PHEWP,
            OOFP,
            0,
            UHOHP * (k == self.next),
            HMPHP,
            WHEEP,
            HUHP,
            MWAHP,
            HAHAP + k,
            SCREAMP + k,
        )[g]
        if self.cry[k]:
            word, low, e, g = CRYP, 0, CRY - self.cry[k], 0
        if row is not None and word:  # it pops up; PHEW! goes on up
            y = low + POP[min(e, 4)] - (e >> 1 if g == PHEW else 0)
            return word, x, (8 * row[0] - 11 if row[0] > 1 else 8 * row[1] + 12) + y, 1, 1
        if row is not None and self.heat[k] > HOT:
            q = (self.sm + 3 * k) % 12 >> 1
            return PUFF + q, x, 8 * row[0] - 17 - q, SMOKE[q], 0
        n = self.bn[k]
        if n < BURST:
            return RING + (n >> 1), 8 * self.bc[k] - 8, self.y - 9 + max(0, 4 - n), BUBBLE[n], 0
        if n < LIFE:
            return DROP + n - BURST, 8 * self.bc[k] - 8, self.y - 15, BUBBLE[n], 0
        if row is not None and g:
            pic, y, c = {
                ZZZ: (ZS + (self.sm >> 2), 15, 1),
                LOVE: (HEART + (self.sm >> 2), 15, 10),
                DIZZY: (STARS + (self.sm >> 1) % 3, 7, 7),
                UHOH: (SWEAT + (self.sm >> 1) % 3, 7, 3),
            }[g]
            y = max(0, 8 * row[0] - y)
            # the hearts dark where the sky is light
            return pic, x, y, 2 if g == LOVE and 72 <= y < 108 else c, 1
        return None


# ---- the pictures (24 x 21): the wide eyes (multicolour), the smoke, the bubbles, their drops, the cry; the gags' eyes (multicolour), their
# words, the stars and the sweat
# by number in SPRITES, but WIDE: the look after the nine, SPRITES[0]
WIDE, PUFF, RING, DROP, CRYP = 9, 1, 7, 12, 16
HAPPY, SHUT, SCARED, SWIRL, CLOSED, ANGRY, HEARTS = 17, 18, 19, 20, 22, 23, 24
PHEWP, OOFP, UHOHP, HMPHP, WHEEP, HUHP, MWAHP, HAHAP, SCREAMP, SWEAT, STARS, ZS, HEART = (
    25, 26, 27, 28, 29, 30, 31, 32, 36, 40, 43, 46, 49,
)  # fmt: skip
BLINK = (0, 23, 41, 9)  # when each blinks (twice)
SMOKE = (1, 1, 15, 15, 12, 12)
BUBBLE = (7, 7, 7, 7, 7, 7, 7, 1, 1, 1, 7, 8, 10)


def wide():
    """both eyes wide open, as build.py's eye_sprites: 12 x 21 double pixels, 1 black, 2 the
    sprite's colour"""
    px = [[0] * 12 for _ in range(21)]
    for ex in (2.5, 8.5):
        for r in range(21):
            for c in range(12):
                d = ((c - ex) / 2.75) ** 2 + ((r - 10.5) / 8.2) ** 2
                if d <= 1:
                    px[r][c] = 1 if d > 0.62 else 2
        for r in (9, 10):
            px[r][int(ex)] = 1
    return px


def puff(k):
    """the smoke, k 0-5: round billows in single pixels that rise, spread and thin out, each with a
    gap round it, its lower right side in a fine dither"""
    g = [[0] * 24 for _ in range(21)]
    for x, y, q in [
        (12, 16, 4.2),
        (8.5, 12, 4.4),
        (15.5, 10.5, 4.6),
        (11, 6.5, 4.4),
        (17, 4.5, 3.4),
    ][: 3 + min(k, 2)]:
        q, y, x = q + 0.22 * k - (0.9 if k == 0 else 0), y - 0.35 * k, x + (x - 12) * 0.07 * k
        for j in range(21):
            for i in range(24):
                d = math.hypot(i - x, (j - y) * 1.05)
                if d < q:
                    keep = (i + j) & 1 if (i - x) * 0.55 + (j - y) * 0.83 > q * 0.45 or k > 3 else 1
                    if k == 3:
                        keep = keep and (i + 2 * j) % 4 != 0
                    if k == 5:
                        keep = keep and (i // 2 + j) % 3 != 0
                    g[j][i] = int(bool(keep))
                elif d < q + 1.1:
                    g[j][i] = 0
    return g


def ring(q):
    """a bubble: its outline, a glint"""
    return [
        [
            int(
                (lambda d: d < q and (d > q - 1.3 or math.hypot(i - 9.5, j - 7.5) < 1.2))(
                    math.hypot(i - 11.5, j - 10)
                )
            )
            for i in range(24)
        ]
        for j in range(21)
    ]


def drops(k):
    """a bubble that burst, k 0-3: nine drops on their way"""
    g = [[0] * 24 for _ in range(21)]
    for a in range(9):
        t = math.pi * (a + 0.5) / 9
        x, y = 11.5 + math.cos(t) * (3 + 3 * k), 14 - math.sin(t) * (4 + 3.2 * k) + k * k * 0.7
        for dx, dy in ((0, 0), (1, 0), (0, 1)):
            if 0 <= int(x + dx) < 24 and 0 <= int(y + dy) < 21:
                g[int(y + dy)][int(x + dx)] = 1
    return g


OUCHP = [
    '.###.#..#.###.#..#.##',
    '#..#.#..#.#...#..#.##',
    '#..#.#..#.#...#..#.##',
    '#..#.#..#.#...####.##',
    '#..#.#..#.#...####.##',
    '#..#.#..#.#...#..#.##',
    '#..#.#..#.#...#..#...',
    '###...##..###.#..#.##',
]


# the gags' eyes (double pixels: # black, o the sprite's colour), from the first line that is not
# empty
GAGEYES = [
    (7, '..#.....# ..#.....# .###...### .#.#...#.# ##.##.##.## #...#.#...# #...#.#...#'),
    (
        6,
        '#.........# ##.......## .##.....## ..##...## ...##.## ..##...## .##.....## ##.......## #.........#',
    ),
    (
        4,
        '.###...### #ooo#.#ooo# #ooo#.#ooo# #ooo#.#ooo# #ooo#.#ooo# #ooo#.#ooo# #ooo#.#ooo# #ooo#.#ooo# #o#o#.#o#o# #o#o#.#o#o# '
        '#ooo#.#ooo# .###...###',
    ),
    (
        5,
        '.###...### #ooo#.#ooo# ###o#.###o# #o#o#.#o#o# #o#o#.#o#o# #o#o#.#o#o# #o###.#o### #ooo#.#ooo# #ooo#.#ooo# .###...###',
    ),
    (
        5,
        '.###...### #ooo#.#ooo# #ooo#.#ooo# ###o#.###o# #o#o#.#o#o# #o#o#.#o#o# #o#o#.#o#o# #o###.#o### #ooo#.#ooo# .###...###',
    ),
    (10, '#...#.#...# ##.##.##.## .###...###'),
    (
        5,
        '##.......## ####...#### #o###.###o# #ooo#.#ooo# #oo##.##oo# #oo##.##oo# #ooo#.#ooo# .###...###',
    ),
    (
        5,
        '.#.#...#.# #o#o#.#o#o# #ooo#.#ooo# #ooo#.#ooo# #ooo#.#ooo# .#o#...#o# .#o#...#o# ..#.....#',
    ),
]
# the words: their letters, 8 lines each
FONT = {
    'A': '.##. #..# #..# #### #..# #..# #..# #..#',
    'E': '### #.. #.. ##. #.. #.. #.. ###',
    'F': '#### #... #... ###. #... #... #... #...',
    'H': '#..# #..# #..# #### #..# #..# #..# #..#',
    'I': '# # # # # # # #',
    'K': '#..# #..# #.#. ##.. ##.. #.#. #..# #..#',
    'L': '#.. #.. #.. #.. #.. #.. #.. ###',
    'M': '#...# ##.## ##.## #.#.# #.#.# #...# #...# #...#',
    'N': '#...# ##..# ##..# #.#.# #.#.# #..## #..## #...#',
    'O': '#### #..# #..# #..# #..# #..# #..# ####',
    'P': '###. #..# #..# #..# ###. #... #... #...',
    'U': '#..# #..# #..# #..# #..# #..# #..# ####',
    'W': '#...# #...# #...# #...# #.#.# #.#.# ##.## #...#',
    '!': '## ## ## ## ## .. ## ##',
    '?': '#### ...# ...# ..## .##. .... .##. .##.',
    '-': '.. .. .. ## .. .. .. ..',
    ' ': '. . . . . . . .',
}


WORDS = (
    'PHEW!', 'OOF!', 'UH-OH', 'HMPH!', 'WHEE!', 'HUH?', 'MWAH!', 'HA HA', 'HI HI', 'HO HO', 'HE HE',
    'AAAH!', 'HELP!', 'NOOO!', 'EEEK!',
)  # fmt: skip


def word(text):
    """a word in the middle of 24 x 21, a line's gap between its letters"""
    rows = ['.'.join(FONT[c].split()[j] for c in text) for j in range(8)]
    left = (24 - len(rows[0])) // 2
    assert left >= 0, text
    return [[int(c == '#') for c in ('.' * left + r).ljust(24, '.')] for r in rows] + [
        [0] * 24
    ] * 13


def drawn(top, rows):
    """such eyes as 24 x 21 (a bit pair a pixel)"""
    g = [[0] * 24 for _ in range(21)]
    for j, r in enumerate(rows.split()):
        for i, c in enumerate(r):
            g[top + j][2 * i : 2 * i + 2] = divmod('.#o'.index(c), 2)
    return g


def put(g, shape, x, y, way=1):
    for j, r in enumerate(shape.split()):
        for i, c in enumerate(r):
            if c == '#':
                g[y + j][x + way * i] = 1


def sweat(k):
    """fat drops that fly off a head on both sides, k 0-2"""
    g = [[0] * 24 for _ in range(21)]
    for x, y in (((6, 1), (2, 6)), ((5, 1), (1, 7)), ((4, 2), (0, 8)))[k]:
        for at, way in (x, 1), (23 - x, -1):
            put(g, '...# ..## .### ###. .#..', at, y, way)
    return g


def stars(k):
    """five stars round a head, k 0-2: a third of the way to the next one's place; the farther
    behind it the smaller"""
    g = [[0] * 24 for _ in range(21)]
    for a in range(5):
        t = 2 * math.pi * (a + k / 3) / 5 + 0.3
        x, y, near = 11.5 + 9.4 * math.cos(t), 7 + 4.6 * math.sin(t), math.sin(t)
        if near > 0.25:
            put(g, '..#.. ..#.. ##### .###. ##.##', round(x - 2), round(y - 2))
        elif near > -0.6:
            put(g, '.#. ### .#.', round(x - 1), round(y - 1))
        else:
            put(g, '## ##', round(x - 0.5), round(y - 0.5))
    return g


def zs(k):
    """the Zs of one that sleeps, k 0-2: they rise to the right and grow"""
    g = [[0] * 24 for _ in range(21)]
    for n, x, y in (
        ((0, 11, 17), (1, 14, 9), (2, 17, 0)),
        ((0, 12, 14), (1, 15, 6)),
        ((0, 13, 12), (2, 16, 3)),
    )[k]:
        put(
            g,
            (
                '### .#. ###',
                '##### ...#. ..#.. .#... #####',
                '####### .....## ....##. ...##.. ..##... .##.... #######',
            )[n],
            x,
            y,
        )
    return g


def hearts(k):
    """hearts that rise and grow, k 0-2"""
    g = [[0] * 24 for _ in range(21)]
    big, mid, small = (
        '.##.##. ####### ####### ####### .#####. ..###.. ...#...',
        '.#.#. ##### ##### .###. ..#..',
        '#.# ### .#.',
    )
    for p, x, y in (
        ((big, 4, 0), (small, 16, 15), (mid, 13, 6)),
        ((mid, 5, 11), (big, 14, 2)),
        ((small, 6, 15), (mid, 4, 7), (big, 14, 0)),
    )[k]:
        put(g, p, x, y)
    return g


def packed(g):
    return [
        sum(v << 7 - i for i, v in enumerate(r[8 * b : 8 * b + 8])) for r in g for b in range(3)
    ]


PICS = (
    [[[int(v >> s & 1) for v in r for s in (1, 0)] for r in wide()]]
    + [puff(k) for k in range(6)]
    + [ring(2.3 + k) for k in range(5)]
    + [drops(k) for k in range(4)]
    + [[[int(c == '#') for c in r.ljust(24, '.')] for r in OUCHP] + [[0] * 24] * 13]
    + [drawn(*p) for p in GAGEYES]
    + [word(w) for w in WORDS]
    + [sweat(k) for k in range(3)]
    + [stars(k) for k in range(3)]
    + [zs(k) for k in range(3)]
    + [hearts(k) for k in range(3)]
)
SPRITES = [packed(p) for p in PICS]


def eyes(look):
    """two eyes in multicolour, white (bit pair 2, the sprite's colour) with a black outline (1,
    $d025) and a black pupil. look, 0-8: left to right, then up to down"""
    across, down = look % 3 - 1, look // 3 - 1
    pixels = [[0] * 12 for _ in range(21)]
    for middle in (2.5 + across, 8.5 + across):  # looking sideways: the eyes a column over
        for row in range(21):
            for column in range(12):
                away = ((column - middle) / 2.4) ** 2 + ((row - 10.5) / 6.2) ** 2
                if away <= 1:
                    pixels[row][column] = 1 if away > 0.62 else 2
        for row in range(9, 13):
            pixels[row + 2 * down][int(middle)] = 1
    return [
        sum(row[4 * k + i] << (6 - 2 * i) for i in range(4)) for row in pixels for k in range(3)
    ]


EYES = [eyes(look) for look in range(9)]


# ---- a game, and what the C64 shows of it
# the thermometer's tube is open too, but left of where bubbles come
OPEN = [int(not c) for c in D.BG]


def play(pictures, stick=None, game=None, erupt=None, par=None):
    """by picture c, from 1: (the game after its step, the drawing drives' outlines, the ones before
    (None at first)); stick(f): the stick before frame f; erupt: the picture before which the
    eruption starts; par: takes the frames' tilts and jumps"""
    g, w = game or Game(), M.World()
    stick = stick or (lambda f: 0)
    par = {} if par is None else par
    par[1], par[2] = (0, 0), g.params(2, stick(1))
    old, new = None, None  # frame 1's units: no jellies yet
    for c in range(1, pictures + 1):
        if c == erupt:
            g.ert = 1
        par[c + 2] = g.params(c + 2, stick(c + 1))
        r = [D.blob_rows(o) for o in new] if new else [None] * 4
        g.step(
            [x and (min(x), max(x)) for x in r],
            OPEN,
            new
            and [
                (2 * x - 11, y - D.EYEOFF[k])
                for k, (x, y, _) in enumerate(D.eyes(o, old and old[k]) for k, o in enumerate(new))
            ],
        )
        yield g, new, old, r
        old = new
        w.frame(c, par[c])
        new = w.outlines


@functools.cache
def character_pixels():
    """the character set as bit pairs: by code, its rows of four"""
    codes = np.zeros((256, 8), np.uint8)
    rows = [list(c) for c in D.CHARS + D.GCHARS + D.PANEL]
    codes[: len(rows)] = rows
    return codes[..., None] >> np.array([6, 4, 2, 0]) & 3


def screen(g, new, old, rows, y=None):
    """picture c as the VIC shows it: 200 lines of 320 colours. y: the lake's surface now, if not
    where picture c has it"""
    codes, blobs = D.picture(rows) if new else (D.BG, [None] * 1000)
    pixels = character_pixels()[np.array(codes)].reshape(25, 40, 8, 4)
    pixels = pixels.transpose(0, 2, 1, 3).reshape(200, 160).repeat(2, 1)
    inks = np.array([0 if k is None else M.BLOBS[k][0] for k in blobs], np.uint8)
    inks = inks.reshape(25, 40).repeat(8, 0).repeat(8, 1)
    ground = np.full(200, SKY0, np.uint8)
    for line, colour in lake(g.y if y is None else y):
        ground[line:] = colour
    ground = ground[:, None]
    image = np.choose(pixels, [ground, np.uint8(0), np.uint8(9), inks])
    # the thermometer, in hires
    gauge = slice(8 * D.GROW, 8 * (D.GROW + D.GH)), slice(8 * D.GCOL, 8 * D.GCOL + 24)
    image[gauge] = np.where(np.array(D.gauge()), 0, ground[gauge[0]])
    behind = pixels < 2

    def sprite(data, x, y, colours, multi, front):
        bits = np.unpackbits(np.array(data, np.uint8)).reshape(21, 24)
        if multi:
            bits = (2 * bits[:, ::2] + bits[:, 1::2]).repeat(2, 1)
        for j, i in zip(*np.nonzero(bits)):
            line, column = y + j, x + i
            on_screen = 0 <= line < 200 and 0 <= column < 320
            if on_screen and (front or behind[line, column]):
                image[line, column] = colours[bits[j, i]]

    # the VIC draws sprite 0 last, so on top
    middles = [D.eyes(o, old and old[k]) for k, o in enumerate(new)] if new else []
    lefts = [2 * middle[0] - 11 for middle in middles] or [0] * 4
    for k in reversed(range(4)):
        extent = rows[k] and (min(rows[k]), max(rows[k]))
        extra = g.sprite(k, extent, lefts[k])
        if extra:
            number, x, top, colour, front = extra
            sprite(SPRITES[number], x, top, (0, colour), False, front)
    for k in reversed(range(len(middles))):
        number, colour = g.eyes(k, middles[k][2])
        down, side = g.move(k)
        data = SPRITES[number - WIDE] if number >= WIDE else EYES[number]
        top = middles[k][1] - 10 - D.EYEOFF[k] + down
        sprite(data, (lefts[k] + 24 ^ side) - 24, top, (0, 0, colour, 0), True, True)
    return image
