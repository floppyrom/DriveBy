"""The end part's sprites: the 64 blocks of VIC bank 1's $7000-$7fff (build.py lays them out).

    $7000-$71ff  the lens: two buffers of four quarters, from the drives
    $7200-$79ff  the body: 8 squash levels, four parts each (multicolour, expanded)
    $7a00-$7cff  the face: 6 pictures, left and right (multicolour)
    $7d00-$7eff  the logo in the top border: W, U, L, F, 6, 4 (multicolour, X expanded), and two
                 sparkles (hires)
    $7f00-$7fff  the 1581s in the bottom border: four hires faceplates; the multicolour case that
                 they share is at $67c0

A multicolour sprite's bits: 01 the shared colour $d025, 10 the sprite's own, 11 the shared $d026.

    python3 parts/end/art.py <dir>     (previews: PNG)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

# the colours by screen part: ($d025, $d026, the sprites' own)
JELLY = dict(c1=14, c3=1, body=6, face=0, lens=1)
LOGO = dict(c1=14, c3=1, own=6)  # the jelly's: no change of $d025, $d026 between them
DRIVES = dict(c1=15, c3=2, shade=11, led_on=13, led_off=11)  # the LED: light green while busy
SPARK = 1

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def mc_sprite(grid, x0=0):
    """grid rows of multicolour codes (0-3), 12 wide from x0: 64 bytes"""
    spr = bytearray(64)
    for r in range(21):
        for c in range(12):
            v = grid[r][x0 + c] if r < len(grid) else 0
            spr[r * 3 + c // 4] |= v << (6 - 2 * (c & 3))
    return bytes(spr)


def hi_sprite(rows):
    """rows of '#'/'.' (24 wide): 64 bytes"""
    spr = bytearray(64)
    for r, row in enumerate(rows[:21]):
        for c, ch in enumerate(row[:24]):
            if ch == '#':
                spr[r * 3 + c // 8] |= 0x80 >> (c & 7)
    return bytes(spr)


# ---- the face: 24 multicolour pixels (48 screen pixels) x 21 rows, two sprites ----
K, W, T = 2, 3, 1  # black (the sprite's own), white, the body's tint
EYE_DX = 11  # the eyes' middles: 11 screen pixels either side of the middle


def face_grid(kind):
    """the face's 24 x 21 multicolour pixels"""
    g = [[0] * 24 for _ in range(21)]

    def at(mx, r):
        return (2 * mx + 1) - 24, r + 0.5  # the pixel's middle from the face's middle (x)

    pupil = {
        M.F_AHEAD: (0, 1.0), M.F_LEFT: (-2.6, 0.6), M.F_RIGHT: (2.6, 0.6), M.F_UP: (0, -2.2),
        M.F_HAPPY: (0, 0), M.F_BLINK: (0, 0),
    }[kind]  # fmt: skip
    ecy = 8.0  # the eyes' middle row
    for side in (-1, 1):
        ecx = side * EYE_DX
        for r in range(21):
            for mx in range(24):
                x, y = at(mx, r)
                dx, dy = x - ecx, y - ecy
                if kind in (M.F_BLINK, M.F_HAPPY):
                    # closed: an arc (blink: a smile of a line; happy: a ^)
                    sgn = 1 if kind == M.F_HAPPY else -1
                    yy = sgn * 0.11 * dx * dx
                    if abs(dx) <= 6.5 and abs(dy - yy - sgn * -1.5) <= 1.0:
                        g[r][mx] = K
                    continue
                e = (dx / 7.0) ** 2 + (dy / 8.6) ** 2
                if e <= 1.0:
                    g[r][mx] = K
                    if (dx / 5.4) ** 2 + (dy / 7.4) ** 2 <= 1.0:
                        g[r][mx] = W
                        px, py = pupil
                        if ((dx - px) / 3.7) ** 2 + ((dy - py) / 5.0) ** 2 <= 1.0:
                            g[r][mx] = K
                            if ((dx - px + 1.6) / 1.3) ** 2 + ((dy - py + 2.2) / 1.3) ** 2 <= 1.0:
                                g[r][mx] = W
    # the mouth
    for r in range(21):
        for mx in range(24):
            x, y = at(mx, r)
            if kind == M.F_UP:  # an "o"
                if (x / 3.2) ** 2 + ((y - 18.0) / 2.6) ** 2 <= 1.0:
                    g[r][mx] = K
            elif kind == M.F_HAPPY:  # a wide open smile
                if abs(x) <= 7 and 16.0 <= y <= 17.0 + 3.2 * (1 - (x / 7.5) ** 2):
                    g[r][mx] = K
            else:  # a small smile
                yy = 17.0 + 0.06 * x * x
                if abs(x) <= 6 and abs(y - (19.5 - (yy - 17.0))) <= 0.75:
                    g[r][mx] = K
    return g


def face_y(level):
    """the face's top line above the feet (the eyes a third of the way up the ellipse)"""
    a, b = M.SQ[level]
    return b + round(0.30 * b) + 8


# ---- the logo: W U L F 6 4, each 12 multicolour pixels x 20 rows, X expanded ----
LETTERS = {
    'W': [
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###..##..###',
        '###..##..###',
        '###..##..###',
        '###..##..###',
        '###.####.###',
        '###.####.###',
        '############',
        '.##########.',
        '..###..###..',
        '...##..##...',
        '...#....#...',
        '............',
        '............',
        '............',
    ],
    'U': [
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '####....####',
        '.##########.',
        '..########..',
        '...######...',
        '............',
        '............',
        '............',
    ],
    'L': [
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '##########..',
        '##########..',
        '##########..',
        '............',
        '............',
        '............',
    ],
    'F': [
        '##########..',
        '##########..',
        '##########..',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '########....',
        '########....',
        '########....',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '###.........',
        '............',
        '............',
        '............',
    ],
    '6': [
        '...#######..',
        '..########..',
        '.####.......',
        '####........',
        '###.........',
        '###.........',
        '###.######..',
        '###########.',
        '####....####',
        '###......###',
        '###......###',
        '###......###',
        '###......###',
        '####....####',
        '.##########.',
        '..########..',
        '...######...',
        '............',
        '............',
        '............',
    ],
    '4': [
        '.......###..',
        '......####..',
        '.....#####..',
        '....###.##..',
        '...###..##..',
        '..###...##..',
        '.###....##..',
        '###.....##..',
        '###.....##..',
        '############',
        '############',
        '############',
        '........##..',
        '........##..',
        '........##..',
        '........##..',
        '........##..',
        '............',
        '............',
        '............',
    ],
}
LOGO_ROWS = 17


def letter_grid(ch):
    """a letter in the jelly's colours: a white top edge, light blue ($d025) going to blue (its
    own) below, dithered"""
    rows = LETTERS[ch]
    g = [[0] * 12 for _ in range(21)]
    for r in range(LOGO_ROWS):
        t = r / (LOGO_ROWS - 1)
        for c in range(12):
            if rows[r][c] != '#':
                continue
            d = (BAYER[r & 3][c & 3] + 0.5) / 16
            top = r == 0 or rows[r - 1][c] != '#'
            if top or (t < 0.25 and d > 0.5 + 2 * t):
                v = W
            elif t < 0.45 + 0.35 * d:
                v = T
            else:
                v = K
            g[r][c] = v
    return g


SPARKS = [
    ['....#...', '....#...', '...###..', '#########'[:8], '...###..', '....#...', '....#...'],
    ['..#..', '.###.', '#####', '.###.', '..#..'],
]


def spark_sprite(k):
    rows = SPARKS[k]
    full = [r.ljust(24, '.') for r in rows]
    return hi_sprite(full)


# ---- the drives: a 1581 seen from the front, 12 x 21 multicolour pixels, X expanded ----
DIGITS = {
    '8': ['###', '#.#', '###', '#.#', '###'],
    '9': ['###', '#.#', '###', '..#', '###'],
    '1': ['.#.', '##.', '.#.', '.#.', '###'],
    '0': ['###', '#.#', '#.#', '#.#', '###'],
}


def drive_case():
    """Common rear sprite. The individual sprite colour controls just the busy lamp."""
    rows = [[1] * 12 for _ in range(19)]
    for y in (5, 6, 7):
        rows[y][2:11] = [0] * 9
    for y in (5, 6):
        rows[y][1] = 3
    for y in (8, 9):
        rows[y][1] = 2
    return mc_sprite(rows)


def drive_plate(dev):
    """Hires moulding and device number, in front of the two lamps."""
    rows = [
        '#........#....#........#',
        '.........#....#.........',
        '.........#....#.........',
        '.........######.........',
        '##########....##########',
        '#...#...................',
        '#...#...................',
        '####..................##',
        '#...######....##########',
        '#........#....#.........',
        '.#########....#..#####..',
        '.........#....#..#...#..',
        '.........#....#..#####..',
        '.........#....#.........',
        '.........#....#.........',
        '.........#....#.........',
        '.#########....#.........',
        '.........######.........',
        '########################',
        '..###..............###..',
    ]
    for y in range(5):
        number = '.'.join(DIGITS[ch][y] for ch in str(dev))
        badge = number.center(7, '.').translate(str.maketrans('.#', '#.'))
        rows[11 + y] = '.#' + badge + rows[11 + y][9:]
    return hi_sprite(rows)


# ---- all blocks ----
def blocks():
    """the 56 blocks from $7200 on (the lens' 8 come from the drives): {address: 64 bytes}"""
    out = {}
    for lv in range(8):
        body = M.body_sprites(lv)
        for q in range(4):
            out[0x7200 + 256 * lv + 64 * q] = body[64 * q : 64 * q + 64]
    for k in range(6):
        g = face_grid(k)
        out[0x7A00 + 128 * k] = mc_sprite(g, 0)
        out[0x7A00 + 128 * k + 64] = mc_sprite(g, 12)
    for k, ch in enumerate('WULF64'):
        out[0x7D00 + 64 * k] = mc_sprite(letter_grid(ch))
    out[0x7D00 + 64 * 6] = spark_sprite(0)
    out[0x7D00 + 64 * 7] = spark_sprite(1)
    for k, dev in enumerate((8, 9, 10, 11)):
        out[0x7F00 + 64 * k] = drive_plate(dev)
    for a, b in out.items():
        assert len(b) == 64 and b[63] == 0, hex(a)
    return out


# ---- previews ----
def draw_mc(put, spr, X, Y, cols, xexp=False, yexp=False):
    """a multicolour sprite at screen (X, Y): cols = (c01, c10, c11)"""
    for r in range(21):
        for c in range(12):
            v = spr[r * 3 + c // 4] >> (6 - 2 * (c & 3)) & 3
            if v:
                w = 4 if xexp else 2
                for k in range(w):
                    for h in range(2 if yexp else 1):
                        put(X + c * w + k, Y + r * (2 if yexp else 1) + h, cols[v - 1])


def draw_hi(put, spr, X, Y, col, xexp=False, yexp=False):
    for r in range(21):
        for c in range(24):
            if spr[r * 3 + c // 8] >> (7 - (c & 7)) & 1:
                w = 2 if xexp else 1
                for k in range(w):
                    for h in range(2 if yexp else 1):
                        put(X + c * w + k, Y + r * (2 if yexp else 1) + h, col)


def face_draw(put, jx, jy, level, kind, B=None):
    """the face over the jelly (preview coordinates: y in the text window, line 55 = 0)"""
    B = B or blocks()
    X, Y = jx - 24, jy - face_y(level)
    cols = (JELLY['c1'], JELLY['face'], JELLY['c3'])
    draw_mc(put, B[0x7A00 + 128 * kind], X, Y, cols)
    draw_mc(put, B[0x7A00 + 128 * kind + 64], X + 24, Y, cols)


LOGO_X = [16 + 48 * k for k in range(6)]  # the letters' screen x
LOGO_Y = 16  # raster line of the logo's top (Y expanded: to 49)
DRIVE_X = [36 + 72 * k for k in range(4)]  # the drives' screen x (48 wide each)
DRIVE_Y = 262  # sprites 4-7: lines 262-282


def screen(laid, pix, S, jel, text, frame, leds=(1, 1, 1, 1)):
    """the whole visible picture: 384 x 272 (screen x -32..351, raster lines 16..287)"""
    from PIL import Image

    B = blocks()
    img = Image.new('RGB', (384, 272))
    P = M.PALETTE

    def put(x, y, c):  # screen x, raster line
        if -32 <= x < 352 and 16 <= y < 288:
            img.putpixel((x + 32, y - 16), P[c])

    win = M.preview(
        laid, pix, S, jel, text, frame, face=lambda p, jx, jy, lv, k: face_draw(p, jx, jy, lv, k, B)
    )
    img.paste(win, (32, M.TOP - 16))
    for k, ch in enumerate('WULF64'):
        draw_mc(
            put,
            B[0x7D00 + 64 * k],
            LOGO_X[k],
            LOGO_Y,
            (LOGO['c1'], LOGO['own'], LOGO['c3']),
            xexp=True,
            yexp=True,
        )
    t = frame % 64
    if t < 24:
        sk = B[0x7D00 + 64 * (6 if t % 8 < 4 else 7)]
        draw_hi(put, sk, LOGO_X[(frame // 64) % 6] + 36, LOGO_Y - 3, SPARK)
    for k in range(4):
        cols = (DRIVES['c1'], DRIVES['led_on'] if leds[k] else DRIVES['led_off'], DRIVES['c3'])
        draw_mc(put, drive_case(), DRIVE_X[k], DRIVE_Y, cols, xexp=True)
        draw_hi(put, B[0x7F00 + 64 * k], DRIVE_X[k], DRIVE_Y, DRIVES['shade'], xexp=True)
    return img


if __name__ == '__main__':
    import text as TX
    from PIL import Image

    out = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    out.mkdir(parents=True, exist_ok=True)
    B = blocks()
    # the faces
    sheet = Image.new('RGB', (6 * 56, 24), (40, 40, 60))
    for k in range(6):

        def put(x, y, c, k=k):
            if 0 <= x < 48 and 0 <= y < 21:
                sheet.putpixel((k * 56 + x + 4, y + 1), M.PALETTE[c])

        cols = (JELLY['c1'], JELLY['face'], JELLY['c3'])
        draw_mc(put, B[0x7A00 + 128 * k], 0, 0, cols)
        draw_mc(put, B[0x7A00 + 128 * k + 64], 24, 0, cols)
    sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST).save(out / 'faces.png')
    laid = M.layout(TX.LINES)
    pix = M.text_pixels(laid)
    text, jel = M.Text(laid), M.Jelly()
    S, shots = 0, []
    for f in range(140):
        for k in range(2):
            jel.step(M.IN_BEAT if (2 * f + k) % 56 == 0 else 0)
        S = (S + 2) % text.ht
        if f in (20, 45, 70, 110):
            shots.append(screen(laid, pix, S, jel, text, f))
    sh = Image.new('RGB', (2 * 384 + 8, 2 * 272 + 8))
    for k, im in enumerate(shots):
        sh.paste(im, ((k % 2) * 392, (k // 2) * 280))
    sh.resize((sh.width * 2, sh.height * 2), Image.NEAREST).save(out / 'screens.png')
    print(out)
