"""What the two drawing drives make of the jellies' outlines, exactly, and what the C64 makes of the
units they send (parts/jelly/README.md, the drawing).

An outline as exchanged is 8 points (x >> 1, y in pixels). In units of 1/32 pixel, 256 a character
cell, x = 64 xb + 32 and y = 32 yb + 16. It is smoothed twice by cutting corners (Chaikin: 32
segments) and sampled at each segment's start and middle: 64 samples, which a drive steps through
with second differences (samples).

  * A cell with a sample is an edge cell. Its character is the line through its best sample (the
    nearest to the cell's middle: SQ), at the segment's angle (24 steps: seg_angle) and at the
    middle's distance from that line in steps of 1.5 pixels (offset). Character 0 is all sky, 1 all
    body.
  * The cells of a row between two edge cells are body, or, where the outline is dented, outside:
    the angles of the edge cells on both sides tell (inside).

So a blob's cells in a row are one run, its span: codes 0-141, 1 for the body.

The C64's picture (picture): a cell takes the code of the first blob whose span has it; over a
character of the ground, one with both the blob and the rock beyond its line (gsel). Then each later
blob: its full body goes over whatever is there. Of two edges that leave each other room, the one
that covers more of the cell (COV) keeps it, in its touch variant (TOUCH: black outside the line).
Where the two are pressed together (COV together MEET or more) the later one's line is the border of
both: the blob with more of the cell on its side of the line keeps it, black beyond the line (TOUCH,
or COMP: the line's other side). So the border is one curve, not a cell's steps. Colour RAM has the
colour of the blob that keeps the cell.

    python3 models/jelly/draw.py [frames]

prints the units' sizes, and checks that the C64's side of them (Screen) gives the picture.
"""

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M
import rocktab as R

N = M.N
QA, QC = 24, 1.5  # angles a turn, offset steps (hires pixels)
OUT = 1.1  # the outline's half width (hires pixels)
OFFS = range(-4, 5)  # the offsets a sample in the cell can give

# ---- the glyphs ----


def bitmap(ang, c, touch):
    """an edge glyph's 32 multicolour pixels (4 x 8): body (3) inside the line, black (1) along it,
    outside the sky (0; black when another blob shares the cell)"""
    a = ang * 2 * math.pi / QA
    v = []
    for y in range(8):
        for x in range(4):
            d = math.cos(a) * (2 * x + 1 - 4) + math.sin(a) * (y + 0.5 - 4) + c * QC
            v.append(3 if d < -OUT else 1 if d <= OUT or touch else 0)
    return tuple(v)


def _glyphs():
    codes = {tuple([0] * 32): 0, tuple([3] * 32): 1}
    glyph = [[[0] * len(OFFS) for _ in range(QA)] for _ in (0, 1)]
    for touch in (0, 1):
        for ang in range(QA):
            for j, c in enumerate(OFFS):
                glyph[touch][ang][j] = codes.setdefault(bitmap(ang, c, touch), len(codes))
    chars = [None] * len(codes)
    for b, k in codes.items():
        chars[k] = [sum(b[r * 4 + i] << (6 - 2 * i) for i in range(4)) for r in range(8)]
    return glyph, chars


GLYPH, SHAPES = _glyphs()  # GLYPH[touch][angle][offset + 4]: a shape; SHAPES[shape]: its 8 bytes
FULL = 1
# the shapes the drives send: codes 0-141, the touch variants from there on
GSELN = len({v for a in GLYPH[0] for v in a} | {0, FULL})
# pixels: two edges' bodies together from which they meet; half a cell but the line
MEET, HALF = 20, 12

# ---- the drives' tables ----
# a fraction's closeness to the middle; logarithms
SQ = [1 + round(126 * (1 - ((v - 127.5) / 127.5) ** 2)) for v in range(256)]
LOG = [0] + [min(127, round(16 * math.log2(v))) for v in range(1, 256)]
_T = [math.log2(math.tan(math.radians(d))) * 16 for d in (7.5, 22.5, 37.5, 52.5, 67.5, 82.5)]
# by LOG[a] - LOG[b] + 128: atan(a / b), 0-6
AT = [sum(d - 128 > t for t in _T) for d in range(256)]
COSM = [127, 123, 110, 90, 64, 33, 0]  # |cos| of an angle by its steps off the axis (127ths)
MID = 31  # the products' middle (none is below 0)


def _prod(m):
    """(31 - 2 f) m / 127 + MID, f 0-31 (1/4 pixel), in 1/8 pixel: odd about the middle"""
    h = [round((31 - 2 * f) * m / 127) for f in range(16)]
    return [MID + v for v in h + [-v for v in reversed(h)]]


PROD = [_prod(c) for c in COSM]


def _axes():
    """by angle: the product tables of x and y, and their signs"""
    out = []
    for a in range(QA):

        def t(a):
            return min(a % 12, 12 - a % 12)  # steps off the axis

        c, s = math.cos(a * 2 * math.pi / QA), math.sin(a * 2 * math.pi / QA)
        out.append((t(a), t(a + 6), c < -1e-9, s < -1e-9))
    return out


AXES = _axes()


def seg_angle(hx, hy):
    """a segment's outward normal (hy, -hx) in 24 steps, from its half step"""
    q = AT[LOG[min(255, abs(hx))] - LOG[min(255, abs(hy))] + 128]
    return ((q if hx <= 0 else 24 - q) if hy >= 0 else (12 - q if hx <= 0 else 12 + q)) % 24


def offset(ang, fx, fy):
    """the cell's middle from the line through the sample (fx, fy: its fractions, 0-255): steps
    -4..4"""
    k, l, nx, ny = AXES[ang]
    a, b = fx >> 3, fy >> 3
    v = PROD[k][31 - a if nx else a] + PROD[l][31 - b if ny else b] - 2 * MID
    return (abs(v) + 6) // 12 * (1 if v >= 0 else -1)


def samples(outline):
    """the 64 samples (x, y, segment) and the 32 segments' half steps: P the smoothed outline's
    points, each segment two half steps h, h going by a second difference a segment"""
    out, steps = [], []
    e = [
        (outline[(i + 1) % N][0] - outline[i][0], outline[(i + 1) % N][1] - outline[i][1])
        for i in range(N)
    ]
    x = 40 * outline[0][0] + 24 * outline[1][0] + 32
    y = 20 * outline[0][1] + 12 * outline[1][1] + 16
    hx, hy = 8 * e[0][0], 4 * e[0][1]
    for i in range(N):
        ddx, ddy = 2 * (e[(i + 1) % N][0] - e[i][0]), e[(i + 1) % N][1] - e[i][1]
        for j in range(4):
            for _ in range(2):
                out.append((x, y, 4 * i + j))
                x, y = x + hx, y + hy
            steps.append((hx, hy))
            hx, hy = hx + ddx, hy + ddy
    return out, steps


def spans(outline):
    """by row the columns (first, last + 1) of the blob's edge cells"""
    s = {}
    for x, y, _ in samples(outline)[0]:
        r, c = y >> 8, x >> 8
        if r < 25:
            a, b = s.get(r, (c, c + 1))
            s[r] = min(a, c), max(b, c + 1)
    return s


def inside(al, ar, below):
    """the cells between two edge cells of angles al (on the left) and ar: 1 the body. So they are
    when the left one's normal goes left or the right one's right. When only one does, and it is
    within 2 steps of straight up or down, or none does and one is straight up or down, the
    outline between them goes on in the row above or below: a bulge or a dent (below: the cell
    under the first or the last is an edge)"""
    left, right = 6 < al < 18, ar < 6 or ar > 18
    if left and right:
        return 1
    if left or right:
        v = al if left else ar
        if min(abs(v - 6), abs(v - 18)) > 2:
            return 1
    else:
        v = al if al in (6, 18) else ar
        if v not in (6, 18):
            return 0
    return int(bool(below) == (v < 12))


def blob_rows(outline):
    """a blob's rows: {row: (first column, codes, the edge cells' marks)}"""
    pts, steps = samples(outline)
    best = {}
    for x, y, seg in pts:
        if y >> 8 < 25:
            d = SQ[x & 255] + SQ[y & 255]
            c = (y >> 8, x >> 8)
            if d >= best.get(c, (0,))[0]:  # the last of the nearest
                best[c] = d, x & 255, y & 255, seg
    rows = {}
    for r in sorted({c[0] for c in best}):
        cols = sorted(c[1] for c in best if c[0] == r)
        codes, marks, ang = [], [], {}
        for c in cols:
            _, fx, fy, seg = best[r, c]
            ang[c] = seg_angle(*steps[seg])
        for i, c in enumerate(cols):
            if i and c > cols[i - 1] + 1:
                p = cols[i - 1]
                under = (r + 1, p + 1) in best or (r + 1, c - 1) in best
                codes += [inside(ang[p], ang[c], under)] * (c - p - 1)
                marks += [0] * (c - p - 1)
            _, fx, fy, seg = best[r, c]
            codes.append(GLYPH[0][ang[c]][offset(ang[c], fx, fy) + 4])
            marks.append(1)
        rows[r] = cols[0], codes, marks
    return rows


assert all(
    AXES[a][0] == AXES[(a + 6) % QA][1] and AXES[a][2] == AXES[(a + 6) % QA][3] for a in range(QA)
)


def tables():
    """the drives' tables (rend.s) by name"""
    face = [
        (6 < a < 18) << 7 | (a < 6 or a > 18) << 6 | (abs(a - 18) <= 2) << 1 | (abs(a - 6) <= 2)
        for a in range(QA)
    ]
    return {
        'SQ': SQ,
        'LOG': LOG,
        'AT': AT,
        'PROD': sum(PROD, []),
        'OFF': [
            4 + (abs(v) + 6) // 12 * (1 if v >= 0 else -1) for v in range(-2 * MID, 2 * MID + 1)
        ],
        'GLYPH0': [GLYPH[0][a][j] for a in range(QA) for j in range(len(OFFS))],
        # KX: at + 6
        'KY': [AXES[a % QA][1] << 5 | (31 if AXES[a % QA][3] else 0) for a in range(QA + 6)],
        'K9': [9 * a for a in range(QA)],
        'FACE': face,
        'SKYL': [a if a < b else 255 for a, b in SKY],
        'SKYE': [b - 1 if a < b else 0 for a, b in SKY],
        'EYEY': [40 - v for v in EYEOFF],
    }


# ---- the thermometer (volcano.py's): 3 x 9 hires cells in the rock, their colour black: its windows show $d021, as the sky does
GCOL, GROW, GH = 1, 15, 9


def gauge():
    """the panel's 24 x 72 pixels, 1 black: a tube, a bulb, a scale"""
    g = [[1] * 24 for _ in range(8 * GH)]
    for y in range(8 * GH):
        for x in range(24):
            if 3 <= y < 64 and 8 <= x < 16 and not (y < 6 and abs(x - 11.5) > (y - 2) * 1.4 + 0.5):
                g[y][x] = 0
            if y >= 56 and math.hypot(x - 11.5, y - 62.5) < 7.8:
                g[y][x] = 0
            if 8 <= y < 52 and y % 8 in (2, 6) and 18 <= x < (22 if y % 8 == 2 else 20):
                g[y][x] = 0
    return g


def panel():
    """the characters it needs besides the empty and the full one, and its cells' (code or number of
    its own: 256 + n)"""
    g, own, cells = gauge(), [], []
    for r in range(GH):
        for c in range(3):
            ch = tuple(sum(g[8 * r + j][8 * c + i] << 7 - i for i in range(8)) for j in range(8))
            if ch == (0,) * 8:
                cells.append(0)
            elif ch == (255,) * 8:
                cells.append(FULL)
            else:
                if ch not in own:
                    own.append(ch)
                cells.append(256 + own.index(ch))
    return own, cells


PANEL, PCELLS = panel()

# ---- the ground ----
GCODE0 = len(SHAPES)  # the ground's own characters: codes from here on; then the thermometer's
GCODES = 256 - GCODE0 - len(PANEL)
_COST = {(1, 3): 0, (1, 1): 0.4, (1, 0): 1, (0, 0): 0, (0, 1): 0.4, (0, 3): 1}


def _pairs(ch):
    return [(ch[r] >> (6 - 2 * i)) & 3 for r in range(8) for i in range(4)]


def ground(codes=GCODES):
    """the background screen and the ground's characters: by cell the glyph nearest the ground
    (the region below model.ground_px), from the edge glyphs and the full body, at most codes of
    them, the least missed going first; a ground character is its shape with the body in
    $d023 (bit pair 2) in place of colour RAM, so colour RAM serves the blobs only. Returns the
    codes (0 the sky) and the ground characters' bitmaps"""
    cand = sorted(({FULL} | {GLYPH[0][a][j] for a in range(QA) for j in range(len(OFFS))}) - {0})
    bits = {c: _pairs(SHAPES[c]) for c in cand + [0]}
    want = [
        tuple(
            int(cy * 8 + r + 0.5 > M.ground_px(cx * 8 + 2 * i + 1))
            for r in range(8)
            for i in range(4)
        )
        for cy in range(25)
        for cx in range(40)
    ]
    order = {
        w: sorted((sum(_COST[a, b] for a, b in zip(w, bits[c])), c) for c in cand + [0])
        for w in set(want)
    }
    use = set(cand) | {0}
    while True:
        best = {w: next(c for _, c in o if c in use) for w, o in order.items()}
        fit = [best[w] for w in want]
        n = {c: fit.count(c) for c in use if c}
        if len(n) <= codes:
            break
        miss = {c: 0 for c in n}  # what each shape's cells would lose with their next best
        for w in want:
            a, b = [x for x in order[w] if x[1] in use][:2]
            if a[1]:
                miss[a[1]] += b[0] - a[0]
        use.discard(min(miss, key=lambda c: (miss[c], c)))
    shapes = sorted(c for c in n if n[c])
    code = {c: GCODE0 + k for k, c in enumerate(shapes)}
    chars = [
        [
            sum(
                (2 if v == 3 else v) << (6 - 2 * i)
                for i, v in enumerate(bits[c][r * 4 : r * 4 + 4])
            )
            for r in range(8)
        ]
        for c in shapes
    ]
    return [code.get(c, 0) for c in fit], chars


BG, GCHARS = ground()


def sky(row):
    """a row's columns that are all sky, first and last + 1: the ground is a bowl, so one run"""
    columns = [c for c in range(40) if not BG[40 * row + c]]
    assert not columns or len(columns) == columns[-1] + 1 - columns[0]
    return (columns[0], columns[-1] + 1) if columns else (0, 0)


SKY = [sky(row) for row in range(25)]
for _i, _c in enumerate(PCELLS):  # the thermometer: the drives need not know, no blob gets there
    BG[40 * (GROW + _i // 3) + GCOL + _i % 3] = _c if _c < 256 else GCODE0 + len(GCHARS) + _c - 256


# ---- the characters where a blob lies on the rock ----
# There the picture needs the blob, the rock beyond its line and the ground's own line in one cell,
# and each pair of an edge and a ground character is another picture: some 600 of them come up.
# rock.py plays the game, counts them and picks (rocktab.py) the pairs that get a character of their
# own (ROCK); the touch variants missed least make room for them (GONE). Every other pair, and those
# variants, take the closest character there is. The C64 has a table by pair (gsel): of a ground
# character's row only the codes that come up (RANGE), beyond them a blob's code stays as it is.
#                    got: sky, black, rock, blob
# by what it should be: a wrong pixel's weight (lava in the rock 10)
MISS = ((0, 4, 8, 9), (5, 0, 5, 8), (10, 4, 0, 9), (10, 7, 10, 0))


def both(k, g):
    """ground character k's pixels with a blob's edge g over them"""
    return [a or b for a, b in zip(_pairs(SHAPES[g]), _pairs(GCHARS[k]))]


def miss(want, got):
    return sum(MISS[a][b] for a, b in zip(want, got))


def packed(px):
    return [sum(px[4 * r + i] << 6 - 2 * i for i in range(4)) for r in range(8)]


CHARS = (
    SHAPES[:GSELN]
    + [c for i, c in enumerate(SHAPES[GSELN:]) if i not in R.GONE]
    + [packed(both(k, g)) for k, g in R.ROCK]
)
assert len(CHARS) == GCODE0
_PX = [_pairs(c) for c in CHARS + GCHARS]


def closest(want, codes=range(GCODE0)):
    """the code whose character is closest to these pixels"""
    return min(codes, key=lambda c: (miss(want, _PX[c]), c))


_T = [closest(_pairs(c)) for c in SHAPES]  # by shape its code
TOUCH = list(range(GCODE0))  # a code's touch variant
COMP = list(range(GCODE0))  # an edge's other side: the body beyond its line, black inside
for _a in range(QA):
    for _j in range(len(OFFS)):
        TOUCH[GLYPH[0][_a][_j]] = _T[GLYPH[1][_a][_j]]
        COMP[GLYPH[0][_a][_j]] = _T[GLYPH[1][(_a + QA // 2) % QA][len(OFFS) - 1 - _j]]
TOUCH[FULL] = FULL
for _i, (_, _g) in enumerate(R.ROCK):  # an edge on the rock that a later blob touches: the edge's
    TOUCH[GCODE0 - len(R.ROCK) + _i] = TOUCH[_g]
# its body's pixels
COV = [sum(((b >> s) & 3) == 3 for b in ch for s in (0, 2, 4, 6)) for ch in CHARS]


def gsel(k, g):
    """a blob's code g over the ground's character k: the code for both"""
    if not g:
        return GCODE0 + k
    lo, hi = R.RANGE[k]
    return closest(both(k, g), range(len(_PX))) if lo <= g < hi else g


GSEL = {(GCODE0 + k, g): gsel(k, g) for k in range(len(GCHARS)) for g in range(GSELN)}


def merge(s, g, p):
    """cell p with a lower blob's code s and a later blob's g: the code, and 1 when the later one
    takes the cell (its colour), 0 when not"""
    if not s or s >= GCODE0:  # nothing of the lower one there
        return (GSEL[BG[p], g] if BG[p] else g), 1
    if not g:
        return s, 0
    if COV[g] + COV[s] >= MEET:  # pressed together: g's line for both
        return (TOUCH[g], 1) if COV[g] >= HALF else (COMP[g], 0)
    return (TOUCH[g], 1) if COV[g] >= COV[s] else (TOUCH[s], 0)


def picture(rows):
    """the screen's codes and by cell the blob whose colour it needs (None: any) from the four
    blobs' rows (blob_rows)"""
    scr, own = list(BG), [None] * 1000
    for k in range(4):
        for r, (left, codes, _) in rows[k].items():
            for i, g in enumerate(codes):
                p = 40 * r + left + i
                if any(
                    r in rows[j] and rows[j][r][0] <= left + i < rows[j][r][0] + len(rows[j][r][1])
                    for j in range(k)
                ):
                    scr[p], took = merge(scr[p], g, p)
                    own[p] = k if took else own[p]
                else:
                    scr[p], own[p] = (GSEL[BG[p], g] if BG[p] else g), k
    return scr, own


# ---- the units ----
# A drawing drive's unit after its length byte: the head, its first blob's block, its second blob's,
# the restores and their count: the C64 does both units' restores before it draws. The head: by own
# blob the eyes, 3 bytes: the sprite's x (low), its y, its image (bits 0-3) and the x's bit 8 (bit
# 7). A block: the first row (or END: no rows), then a record a row, then END. A record, by its
# first byte b0:
#   0-179   edges, body, edges: b0 = d + 2 + 5 (rl + 3 (rr + 3 v)): the span's first column d (-2..2)
#           from the last row's (of the first row: from column 20); rl, rr (0-2): the cells before and after the span to put back to
#           the background; v: what the C64 looks at: 0 nothing, 1 the edges' colours, 2 those and
#           the ground under them, 3 those and the body's colours. Then b1: the body's cells (bits
#           4-7, 1-15), the edges before it less 1 (bits 2-3) and after it (bits 0-1), 1-3 each
#   180-219 a list: b0 = d + 200 (d -20..19). Then b1: its cells less 1 (bits 0-3), rl, rr (bits 4-5, 6-7)
#   LISTM   a list with a mask: d - 3 (a byte), the cells, rl + 16 rr, the mask
#   ROWM    edges, body, edges with a mask: d - 3, b1 as above, rl + 16 rr (bit 7: the
#           body's colours), the mask
#   and then the codes: the edges' or every cell's of a list (the body is 1). A mask (a bit a code,
#   bit 0 first, 8 a byte): 1 where a lower blob has the cell, to merge. A list and a masked row
#   have their edges' colours and the ground looked at.
# The restores, 2 bytes each: a position (10 bits, low byte first) and its cells (bits 2-7 of the
# second byte) to put back to the background (whoever has them now), then their count.
LIST, LISTM, ROWM = 180, 220, 221
# Restores past what leaves ROOM in a unit of OUTMAX bytes wait: the drive keeps the cells as if the
# blob still had them, for the next picture on that screen.
END = 255
OUTMAX, ROOM = 223, 20
EYEOFF = [round(M.BLOBS[k][1] * 0.12) for k in range(4)]  # the eyes above the middle


def eyes(o, prev):
    """a blob's eyes: the middle of its points' box, and where they look: 3 (ly + 1) + lx + 1 by the
    middle's move since the last frame (its sign)"""

    def mid(o):
        return [
            (min(x for x, _ in o) + max(x for x, _ in o)) >> 1,
            (min(y for _, y in o) + max(y for _, y in o)) >> 1,
        ]

    c = mid(o)
    p = mid(prev) if prev else c

    def sg(v):
        return (v > 0) - (v < 0)

    return c[0], c[1], 3 * (sg(c[1] - p[1]) + 1) + sg(c[0] - p[0]) + 1


def cells_of(sp, r):
    return range(*sp[r]) if r in sp else ()


def box(o):
    """the box of a blob's points in cells: first, last column, first, last row"""
    xs, ys = [x for x, _ in o], [y for _, y in o]
    return min(xs) >> 2, max(xs) >> 2, min(ys) >> 3, min(24, max(ys) >> 3)


def near(a, b):
    """two boxes within 2 columns of each other, in the same rows: only then does a drive look at
    the other blob's spans"""
    return a[3] >= b[2] and b[3] >= a[2] and a[1] + 2 >= b[0] and b[1] + 2 >= a[0]


class Drive:
    """a drawing drive (0, 1; blobs 2 r and 2 r + 1): it knows what it sent for each screen (three
    in turn: the spans of its blobs three pictures back) and where its blobs' colours are"""

    def __init__(self, r):
        self.own = (2 * r, 2 * r + 1)
        self.hist = {k: [{}, {}, {}] for k in self.own}  # spans, the last picture's first
        self.core = {k: {} for k in self.own}  # the last span's cells no other blob had
        self.prev = None

    def unit(self, outlines):
        new = [spans(o) for o in outlines]
        boxes = [box(o) for o in outlines]
        rows = {k: blob_rows(outlines[k]) for k in self.own}
        out, rest = [], []
        kept = {k: dict(new[k]) for k in self.own}
        for k in self.own:
            x, y, look = eyes(outlines[k], self.prev and self.prev[k])
            x = 2 * x + 13
            out += [x & 255, (y + 40 - EYEOFF[k]) & 255, look | (x >> 8) << 7]
        for k in self.own:
            old, core = self.hist[k][2], self.core[k]
            close = [new[j] if near(boxes[j], boxes[k]) else {} for j in range(4)]
            rs = sorted(rows[k])
            assert rs == list(range(rs[0], rs[-1] + 1)) if rs else True
            out += rs[:1]
            self.last = 20
            for r in range(25):

                def put(cells):
                    return self.runs(r, cells, out, rest, kept[k])

                if r in rows[k]:
                    out += self.record(k, r, rows[k][r], old, core, close, put)
                    self.last = rows[k][r][0]
                else:
                    put(list(cells_of(old, r)))
            out.append(END)
        for k in self.own:  # the history, and the cells sure of their colour
            self.hist[k] = [kept[k]] + self.hist[k][:2]
            self.core[k] = {}
            for r, (a, b) in new[k].items():
                # a higher blob's cells: its box is enough; in one pass: a cell in doubt is not sure
                for j in range(4):
                    if j == k or not near(boxes[j], boxes[k]):
                        continue
                    if j < k:
                        c, d = new[j].get(r, (99, 0))
                    else:
                        c, d = (
                            (boxes[j][0], boxes[j][1] + 1)
                            if boxes[j][2] <= r <= boxes[j][3]
                            else (99, 0)
                        )
                    if c < b and d > a:
                        if c <= a:
                            a = d
                        elif d >= b:
                            b = c
                        else:
                            a = b
                        if a >= b:
                            break
                if a < b:
                    self.core[k][r] = a, b
        self.prev = outlines
        # the last one first
        back = [v for i in range(len(rest) - 2, -1, -2) for v in rest[i : i + 2]]
        return out + back + [len(rest) // 2]

    @staticmethod
    def runs(r, cells, out, rest, kept):
        """a run of old cells to put back"""
        if not cells:
            return
        assert cells == list(range(cells[0], cells[-1] + 1))
        if OUTMAX - len(rest) - len(out) < ROOM:
            a, b = kept.get(r, (99, 0))
            kept[r] = min(a, cells[0]), max(b, cells[-1] + 1)
            return
        p = 40 * r + cells[0]
        rest += [p & 255, p >> 8 | len(cells) << 2]

    def record(self, k, r, row, old, core, new, put):
        left, codes, marks = row
        end = left + len(codes)

        def lower(c):
            return any(r in new[j] and new[j][r][0] <= c < new[j][r][1] for j in range(k))

        def safe(a, b):
            return r in core and core[r][0] <= a and b <= core[r][1]

        # the old span's cells before and after the new one: the nearest 2 with the record, up to a
        # lower blob's; past that one's the others with the restores
        ol, oe = old.get(r, (99, 0))
        rl = rr = 0
        a, b = ol, min(oe, left)
        if b == left:
            while b > a and rl < 2 and not lower(b - 1):
                b, rl = b - 1, rl + 1
            while b > a and lower(b - 1):
                b -= 1
        put(list(range(a, b)))
        a, b = max(ol, end), oe
        if a == end:
            while a < b and rr < 2 and not lower(a):
                a, rr = a + 1, rr + 1
            while a < b and lower(a):
                a += 1
        put(list(range(a, b)))
        n1 = marks.index(0) if 0 in marks else len(marks)
        nf = marks.count(0)
        n2 = len(codes) - n1 - nf
        body = (
            nf
            and n1 <= 3
            and n2 <= 3
            and nf <= 15
            and codes[n1 : n1 + nf] == [1] * nf
            and not any(marks[n1 : n1 + nf])
        )
        sent = [i for i in range(len(codes)) if not (body and n1 <= i < n1 + nf)]
        send = [codes[i] for i in sent]
        m = [lower(left + i) for i in sent]
        mask = [sum(x << i for i, x in enumerate(m[j : j + 8])) for j in range(0, len(m), 8)]
        d = left - self.last
        assert -20 <= d <= 19
        if not body:
            if any(m) or len(codes) > 16:
                return [LISTM, d - 3 & 255, len(codes), rl | rr << 4] + mask + send
            return [LIST + 20 + d, len(codes) - 1 | rl << 4 | rr << 6] + send
        shape = nf << 4 | (n1 - 1) << 2 | n2 - 1
        cf = not safe(left + n1, left + n1 + nf) or any(lower(left + i) for i in range(n1, n1 + nf))
        if any(m) or not -2 <= d <= 2:
            return [ROWM, d - 3 & 255, shape, rl | rr << 4 | cf << 7] + mask + send
        v = 3 if cf else 2 if left < SKY[r][0] or end > SKY[r][1] else 0 if safe(left, end) else 1
        return [d + 2 + 5 * (rl + 3 * (rr + 3 * v)), shape] + send


class Screen:
    """the C64: three screens in turn and colour RAM, from the units"""

    def __init__(self):
        self.scr = [list(BG) for _ in range(3)]
        self.col = [None] * 1000  # by cell the blob whose colour it has
        self.c = 0
        self.n = {}  # counts, for tests

    def count(self, what, n=1):
        self.n[what] = self.n.get(what, 0) + n

    def paint(self, k, p):
        if self.col[p] != k:
            self.col[p] = k
            self.count('colours')

    def put(self, scr, k, p, g, shared):
        if shared:
            scr[p], took = merge(scr[p], g, p)
        else:
            scr[p], took = (GSEL[BG[p], g] if BG[p] else g), 1
        if took:
            self.paint(k, p)

    def back(self, scr, p, n):
        for q in range(p, p + n):
            scr[q] = BG[q]
        self.count('restored', n)

    def compose(self, units):
        """a picture: the screen it is on"""
        self.c = (self.c + 1) % 3
        scr = self.scr[self.c]
        for u in units:  # the restores
            for j in range(len(u) - 1 - 2 * u[-1], len(u) - 1, 2):
                self.back(scr, u[j] | (u[j + 1] & 3) << 8, u[j + 1] >> 2)
                self.count('restores')
        at = [6, 6]
        for k in range(4):
            u, i = units[k >> 1], at[k >> 1]
            r = u[i]
            i += 1
            left = 20
            while r != END and u[i] != END:
                b0, b1, mask, cf, v = u[i], u[i + 1], [], 0, 2
                i += 2
                if b0 < LIST:
                    left, rl, rr, v = left + b0 % 5 - 2, b0 // 5 % 3, b0 // 15 % 3, b0 // 45
                    cf = v == 3
                    self.count('rows, looking at %d' % v)
                elif b0 < LISTM:
                    left, rl, rr, b1 = left + b0 - LIST - 20, b1 >> 4 & 3, b1 >> 6, (b1 & 15) + 1
                    self.count('lists')
                else:
                    left, b1, fl = left + (b1 + 3 + 128 & 255) - 128, u[i], u[i + 1]
                    rl, rr, cf = fl & 15, fl >> 4 & 7, fl >> 7
                    i += 2
                    self.count('masked ' + ('lists' if b0 == LISTM else 'rows'))
                n1, nf, n2 = (
                    (b1, 0, 0)
                    if LIST <= b0 <= LISTM
                    else ((b1 >> 2 & 3) + 1, b1 >> 4, (b1 & 3) + 1)
                )
                p = 40 * r + left
                if b0 >= LISTM:
                    mask = [u[i + (j >> 3)] >> (j & 7) & 1 for j in range(n1 + n2)]
                    i += (n1 + n2 + 7) >> 3
                self.back(scr, p - rl, rl)
                self.back(scr, p + n1 + nf + n2, rr)
                self.count('edges', n1 + n2)
                self.count('body', nf)
                for j in list(range(n1)) + list(range(n1 + nf, n1 + nf + n2)):
                    if v:
                        self.put(scr, k, p + j, u[i], mask and mask[j - (nf if j >= n1 else 0)])
                    else:
                        scr[p + j] = u[i]
                    if v == 1:
                        assert not BG[p + j]
                    i += 1
                for j in range(n1, n1 + nf):
                    scr[p + j] = FULL
                    if cf:
                        self.paint(k, p + j)
                r += 1
            at[k >> 1] = i + (r != END)
        assert all(len(u) == i + 2 * u[-1] + 1 for u, i in zip(units, at))
        return scr


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    import random

    rnd, pad, s = random.Random(seed), M.Pad(), 0
    w, drives, c64 = M.World(), [Drive(0), Drive(1)], Screen()
    sizes, bad = [], 0
    for f in range(1, frames + 1):
        if seed and f % 7 == 0:
            s = rnd.choice([0, 0, 4, 8, 4, 8, 16, 20, 24, 1, 5, 9])
        w.frame(f, pad.step(f, s) if f > 1 else (0, 0))
        units = [d.unit(w.outlines) for d in drives]
        sizes += [len(u) for u in units]
        got = c64.compose(units)
        scr, own = picture([blob_rows(o) for o in w.outlines])
        wrong = [
            p
            for p in range(1000)
            if got[p] != scr[p] or own[p] is not None and c64.col[p] != own[p]
        ]
        if wrong:
            bad += 1
            if bad < 4:
                print(
                    f'frame {f}: cells',
                    [(divmod(p, 40), got[p], scr[p], c64.col[p], own[p]) for p in wrong[:8]],
                )
    print(
        ('PASS' if not bad else 'FAIL')
        + f' {frames} pictures, {bad} wrong; a unit {sum(sizes) / len(sizes):.0f} bytes on average, at most {max(sizes)}'
    )
    print('a picture:', ', '.join(f'{k} {v / frames:.1f}' for k, v in sorted(c64.n.items())))
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
