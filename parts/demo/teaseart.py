"""The teaser screens' art (parts/demo/tease.py): a multicolor bitmap (160 x 200 double-wide pixels,
at most 3 colors besides black in each 4 x 8 cell) with hires sprites over it for the details
(the jelly's eyes and gloss, the chrome's sparkles). Drawn here in C64 colors, then converted:
a cell's fourth color and beyond go to the nearest of its three.

    image: rows of 160 color numbers (0 the background: black); sprites: (X, Y, color, 21 rows of
    24 bits) in the VIC's coordinates (24, 50: the screen's top left)
"""

import math
import sys
from pathlib import Path

PARTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PARTS.parent / 'tools'))
import demotools as T

FLOCK = PARTS / 'flock'

PALETTE = [
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189), (139, 63, 150), (85, 160, 73),
    (64, 49, 141), (191, 206, 114), (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
    (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159),
]  # fmt: skip
W, H = 160, 200

# a 3 x 5 font for the jokes (rows top to bottom, 3 bits each, left bit first); . , and : stand at
# the left: as near to the word as its letters are to each other
FONT = {
    'A': '010101111101101',
    'B': '110101110101110',
    'C': '011100100100011',
    'D': '110101101101110',
    'E': '111100110100111',
    'F': '111100110100100',
    'G': '011100101101011',
    'H': '101101111101101',
    'I': '111010010010111',
    'J': '001001001101010',
    'K': '101101110101101',
    'L': '100100100100111',
    'M': '101111111101101',
    'N': '110101101101101',
    'O': '010101101101010',
    'P': '110101110100100',
    'Q': '010101101110011',
    'R': '110101110101101',
    'S': '011100010001110',
    'T': '111010010010010',
    'U': '101101101101111',
    'V': '101101101101010',
    'W': '101101111111101',
    'X': '101101010101101',
    'Y': '101101010010010',
    'Z': '111001010100111',
    '.': '000000000000100',
    ',': '000000000010100',
    ':': '000100000100000',
    '!': '010010010000010',
    '?': '110001010000010',
    "'": '010010000000000',
    '-': '000000111000000',
    ' ': '000000000000000',
    '0': '010101101101010',
    '1': '010110010010111',
    '2': '110001010100111',
    '3': '110001010001110',
    '4': '101101111001001',
    '5': '111100110001110',
    '6': '011100111101111',
    '7': '111001010010010',
    '8': '111101111101111',
    '9': '111101111001110',
}


def blank():
    return [[0] * W for _ in range(H)]


def put(img, x, y, c):
    if 0 <= x < W and 0 <= y < H:
        img[y][x] = c


def text3x5(img, y, s, colors, halo=False):
    """centred, 4 pixels a character (3 and a gap): 40 a line; colors cycled per word; halo: a black
    pixel all around, over a scene"""
    x0 = (W - 4 * len(s) + 1) // 2
    w = 0
    if halo:
        for i, ch in enumerate(s):
            for k, bit in enumerate(FONT[ch]):
                if bit == '1':
                    rect(
                        img,
                        x0 + 4 * i + k % 3 - 1,
                        y + k // 3 - 1,
                        x0 + 4 * i + k % 3 + 2,
                        y + k // 3 + 2,
                        0,
                    )
    for i, ch in enumerate(s):
        g = FONT[ch]
        for r in range(5):
            for b in range(3):
                if g[r * 3 + b] == '1':
                    put(img, x0 + 4 * i + b, y + r, colors[w % len(colors)])
        if ch == ' ':
            w += 1


def kern(text, rom):
    """the ROM glyphs' pixels in 8 rows, trimmed to their columns and kerned: each letter as far
    left as it goes with a pixel's gap in every row to what is there"""
    canvas = [[] for _ in range(8)]
    least = 0  # after a space: no letter further left
    for i, c in enumerate(text):
        o = ord(c)
        code = o - 0x40 if 0x40 <= o <= 0x5F else o
        g = rom[code * 8 : code * 8 + 8]
        used = [b for b in range(8) if any(g[r] >> (7 - b) & 1 for r in range(8))]
        if not used:  # a space: 4 columns past the last letter
            least = max(map(len, canvas)) + 4
            continue
        cols = [[g[r] >> (7 - b) & 1 for b in range(used[0], used[-1] + 1)] for r in range(8)]
        ends = [max([x for x, v in enumerate(row) if v], default=-9) for row in canvas]
        starts = [min([x for x, v in enumerate(cr) if v], default=99) for cr in cols]
        x = max(least, max(e + 2 - s for e, s in zip(ends, starts))) if i else 0
        for r in range(8):
            canvas[r] += [0] * (x + len(cols[r]) - len(canvas[r]))
            for k, v in enumerate(cols[r]):
                if v:
                    canvas[r][x + k] = 1
    n = max(map(len, canvas))
    return [row + [0] * (n - len(row)) for row in canvas]


def logo(img, text, rom, y, ramp, shadow, sx=2, sy=3, lean=1, cx=W // 2):
    """a title: the ROM glyphs, sx x sy pixels a glyph pixel, leaning (a pixel right per 2 lean rows
    up), filled with ramp (a color per pixel row, top to bottom), a shadow one pixel down right;
    centred on column cx"""
    g = kern(text, rom)
    w = len(g[0]) * sx + 4 * sy // lean
    hgt = 8 * sy

    def cover(px, py):
        gy = py // sy
        gx = (px - (hgt - 1 - py) // (lean * 2)) // sx
        return 0 <= gy < 8 and 0 <= gx < len(g[0]) and g[gy][gx]

    on = [px for px in range(w) if any(cover(px, py) for py in range(hgt))]
    x0 = cx - (on[0] + on[-1] + 1) // 2
    for py in range(hgt + 1):
        for px in range(w + 2):
            if cover(px - 1, py - 1) and not cover(px, py):
                put(img, x0 + px, y + py, shadow)
    for py in range(hgt):
        for px in range(w):
            if cover(px, py):
                put(img, x0 + px, y + py, ramp[py * len(ramp) // hgt])


def ellipse_px(cx, cy, rx, ry):
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 < 1:
                yield x, y


def shadow(img, cx, cy, rx, ry, c):
    """a floor shadow: solid in the middle, checkered at the rim"""
    for x, y in ellipse_px(cx, cy, rx, ry):
        q = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
        if 0 <= y < H and 0 <= x < W and img[y][x] == 0 and (q < 0.55 or (x + y) & 1):
            img[y][x] = c


def jelly(img, cx, top, bottom, rx, cols, face=True, lean=0.0):
    """a jelly blob (rx in double-wide pixels): a round top, a soft flat foot, leaning; cols: light,
    body, shade, highlight. Returns where its eyes are (for the hires catchlights)"""
    light, body, shade, hi = cols
    ry = bottom - top

    def norm(x, y):
        v = (y - top) / ry
        if v < 0 or v > 1:
            return 9, 0, v
        xc = cx + lean * (1 - v) * rx
        u = (x - xc) / rx
        if v < 0.55:
            return math.hypot(u, (0.55 - v) / 0.55), u, v
        return (abs(u) ** 4 + ((v - 0.55) / 0.45) ** 6) ** 0.25, u, v

    for y in range(int(top), int(bottom) + 1):
        for x in range(int(cx - rx * 1.4), int(cx + rx * 1.4) + 1):
            d, u, v = norm(x + 0.5, y + 0.5)
            if d >= 1:
                continue
            # light from the top left: light, body, shade bands (dithered at the seams)
            lam = -0.75 * u - 0.9 * (v - 0.45) + 0.25 * (1 - d)
            dth = 0.05 if (x + y) & 1 else -0.05
            c = light if lam + dth > 0.35 else body if lam + dth > -0.35 else shade
            if d > 0.86 and u * 0.7 + (v - 0.5) > 0.1:
                c = shade
            hu, hv = u + 0.40, v - 0.30
            if 0.66 < math.hypot(hu / 0.62, hv / 0.42) < 0.90 and hu < 0.05 and hv < 0:
                c = hi
            put(img, x, y, c)
    eyes = []
    if face:
        ey = top + ry * 0.50
        for sgn in (-1, 1):
            ex = cx + sgn * 0.32 * rx + lean * 0.45 * rx
            er, eh = max(1.2, 0.14 * rx), max(1.5, 0.15 * ry)
            for x, y in ellipse_px(ex, ey, er, eh):
                put(img, x, y, 0)
            eyes.append((ex, ey, er, eh))
        my, mw = ey + 0.15 * ry + 2, 0.18 * rx
        for x in range(int(cx - mw), int(cx + mw) + 1):
            t = (x + 0.5 - cx) / mw
            put(img, x, int(my + (1 - t * t) * 0.07 * ry), 0)
    return eyes


def ball(img, cx, cy, r, chrome, cols):
    """a sphere, r in rows (double-wide pixels: r / 2 across). chrome: cols = sky, horizon, floor
    light, floor dark, shade; else cols = light, body, shade, highlight"""
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r / 2) - 1, int(cx + r / 2) + 2):
            dx, dy = (x + 0.5 - cx) / (r / 2), (y + 0.5 - cy) / r
            q = dx * dx + dy * dy
            if q >= 1:
                continue
            nz = math.sqrt(1 - q)
            dth = 0.04 if (x + y) & 1 else -0.04
            if chrome:
                sky, hor, fl, fd, sh = cols
                up = -(2 * nz * dy)
                if up > 0.10:
                    c = hor if up < 0.24 + dth else sky
                    if up > 0.80 + dth:
                        c = sh
                elif up > -0.06:
                    c = sh
                else:
                    t = 1 / max(0.05, -up)
                    c = fl if (math.floor(2 * nz * dx * t * 0.6) + math.floor(t * 0.6)) & 1 else fd
                if q > 0.86 and dy > -0.3:
                    c = sh
            else:
                light, body, shade, hi = cols
                lam = -0.55 * dx - 0.65 * dy + 0.55 * nz
                c = light if lam + dth > 0.45 else body if lam + dth > 0.0 else shade
                if math.hypot(dx + 0.35, dy + 0.42) < 0.22:
                    c = hi
            put(img, x, y, c)


def convert(img):
    """the bitmap: per 4 x 8 cell the three most used colors (black is the background), the others
    to the nearest of them. Returns bitmap (8000), screen (1000), color RAM (1000), the image as
    shown"""

    def dist(a, b):
        return sum((p - q) ** 2 for p, q in zip(PALETTE[a], PALETTE[b]))

    bitmap, screen, colram = bytearray(8000), bytearray(1000), bytearray(1000)
    shown = [row[:] for row in img]
    for cy in range(25):
        for cx in range(40):
            count = {}
            for y in range(cy * 8, cy * 8 + 8):
                for x in range(cx * 4, cx * 4 + 4):
                    c = img[y][x]
                    if c:
                        count[c] = count.get(c, 0) + 1
            keep = sorted(count, key=lambda c: -count[c])[:3]
            keep += [0] * (3 - len(keep))
            code = {0: 0}
            for i, c in enumerate(keep):
                if c:
                    code[c] = (1, 2, 3)[i]
            screen[cy * 40 + cx] = (keep[0] << 4 | keep[1]) & 0xFF
            colram[cy * 40 + cx] = keep[2]
            for y in range(8):
                b = 0
                for x in range(4):
                    c = img[cy * 8 + y][cx * 4 + x]
                    if c not in code:
                        c = min([k for k in keep if k] + [0], key=lambda k: dist(k, c))
                    shown[cy * 8 + y][cx * 4 + x] = c
                    b = b << 2 | code[c]
                bitmap[cy * 320 + cx * 8 + y] = b
    return bitmap, screen, colram, shown


def sprite_from(mask, X, Y, color):
    """a hires sprite: mask is a set of (x, y) hires pixels (0-319, 0-199) it covers, X, Y its
    place in the VIC's coordinates. Returns (X, Y, color, 63 bytes)"""
    data = bytearray(63)
    for x, y in mask:
        sx, sy = x - (X - 24), y - (Y - 50)
        if 0 <= sx < 24 and 0 <= sy < 21:
            data[sy * 3 + sx // 8] |= 0x80 >> (sx % 8)
    return X, Y, color, bytes(data)


def sparkle(cx, cy, r):
    """a four-pointed star (hires pixels)"""
    pts = set()
    for k in range(-r, r + 1):
        pts.add((cx + k, cy))
        pts.add((cx, cy + k // 2 if abs(k) > 1 else cy + k))
    for k in (-1, 1):
        pts.add((cx + k, cy + k))
        pts.add((cx + k, cy - k))
    return pts


BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def mix(a, b, f, x, y):
    """a or b, b with weight f (0-1), ordered dither"""
    return b if (BAYER[y & 3][x & 3] + 0.5) / 16 < f else a


def spr(pts, color):
    """a hires sprite around the pixels pts (hires x 0-319, y 0-199)"""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert max(xs) - min(xs) < 24 and max(ys) - min(ys) < 21, 'too big for a sprite'
    return sprite_from(pts, min(xs) + 24, min(ys) + 50, color)


def bands(img, y0, rows):
    """a backdrop from y0, a cell row (8 lines) each: (a, b, f0, f1): b mixed into a from f0 to
    f1"""
    for k, (a, b, f0, f1) in enumerate(rows):
        for y in range(y0 + 8 * k, y0 + 8 * k + 8):
            f = f0 + (f1 - f0) * (y - y0 - 8 * k + 0.5) / 8
            for x in range(W):
                img[y][x] = mix(a, b, f, x, y)


def floor(img, y0, y1, c1, c2, scale=1.0, shift=0.0):
    """a checkerboard in perspective from the horizon y0 down to y1 (a mix of both far away)"""
    for y in range(y0, y1):
        d = y - y0 + 0.5
        t = 70 / d
        for x in range(W):
            if d < 3:
                c = mix(c1, c2, 0.5, x, y)
            else:
                u = (x - 80) * t * 0.05 * scale + shift
                v = t * 0.6 * scale
                c = c1 if (math.floor(u) + math.floor(v)) & 1 else c2
            img[y][x] = c


def floor_shadow(img, cx, cy, rx, ry):
    """black on the floor: solid in the middle, dithered at the rim"""
    for x, y in ellipse_px(cx, cy, rx, ry):
        q = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
        if 0 <= y < H and 0 <= x < W and (q < 0.45 or mix(0, 1, 1.6 * (1 - q), x, y)):
            img[y][x] = 0


def chrome(img, cx, cy, r, sky, fl1, fl2, rim):
    """a mirror ball (r in rows; double-wide pixels: r / 2 across) in the scene's sky and floor:
    sky = the colors from straight up to the horizon"""
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r / 2) - 1, int(cx + r / 2) + 2):
            dx, dy = (x + 0.5 - cx) / (r / 2), (y + 0.5 - cy) / r
            q = dx * dx + dy * dy
            if q >= 1:
                continue
            nz = math.sqrt(1 - q)
            rx_, ry_, rz_ = 2 * nz * dx, 2 * nz * dy, 1 - 2 * nz * nz
            if ry_ < 0.02:  # the sky: up is dark, the horizon bright
                e = min(0.999, max(0, -ry_ + 0.06 * ((BAYER[y & 3][x & 3] / 16) - 0.5)))
                c = sky[min(len(sky) - 1, int((1 - e) ** 1.5 * len(sky)))]
            else:  # the floor, in perspective
                t = 1.2 / ry_
                u, v = rx_ * t * 0.8, (rz_ + 1.5) * t * 0.8
                c = fl1 if (math.floor(u) + math.floor(v)) & 1 else fl2
                if ry_ < 0.12:
                    c = mix(fl1, fl2, 0.5, x, y)
            if q > 0.92 or (q > 0.80 and mix(0, 1, (q - 0.8) / 0.12, x, y)):
                c = rim
            put(img, x, y, c)


def blob(img, cx, top, bottom, rx, light, body, shade, lean=0.0, squash=1.0):
    """a jelly: a round top, a soft wide foot, leaning, lit from the top left, three tones dithered
    and a dark rim at the bottom right (the gloss and the eyes' lights: sprites)"""
    ry = bottom - top

    def inside(x, y):
        v = (y - top) / ry
        if v < 0 or v > 1:
            return 9, 0, v
        u = (x - cx - lean * (1 - v) * rx) / (rx * (1 + 0.12 * v * squash))
        if v < 0.55:
            return math.hypot(u, (0.55 - v) / 0.55), u, v
        return (abs(u) ** 4 + ((v - 0.55) / 0.45) ** 6) ** 0.25, u, v

    pts = set()
    for y in range(int(top), int(bottom) + 1):
        for x in range(int(cx - rx * 1.6), int(cx + rx * 1.6) + 1):
            if inside(x + 0.5, y + 0.5)[0] < 1:
                pts.add((x, y))
    for x, y in pts:  # a black outline: off the stage behind it
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1)):
            if (nx, ny) not in pts:
                put(img, nx, ny, 0)
    for x, y in pts:
        d, u, v = inside(x + 0.5, y + 0.5)
        lam = -0.8 * u - 0.9 * (v - 0.4) + 0.35 * (1 - d) + (BAYER[y & 3][x & 3] / 16 - 0.5) * 0.45
        # the shade a rim: the stage is that color
        c = light if lam > 0.4 else body if lam > -0.8 else shade
        if d > 0.88 and u * 0.6 + (v - 0.5) > 0.15:
            c = shade if (x + y) & 1 else 0
        put(img, x, y, c)


def face(img, cx, top, bottom, rx, lean=0.0, mood=1):
    """eyes and a smile; returns the eyes' catchlights (hires pixels)"""
    ry = bottom - top
    ey = top + ry * 0.48
    lights = set()
    for sgn in (-1, 1):
        ex = cx + sgn * 0.33 * rx + lean * 0.5 * rx
        er, eh = max(1.3, 0.15 * rx), max(1.6, 0.17 * ry)
        for x, y in ellipse_px(ex, ey, er, eh):
            put(img, x, y, 0)
        hx, hy = int(2 * (ex - er * 0.45)), int(ey - eh * 0.5)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)) if rx > 14 else ((0, 0),):
            lights.add((hx + dx, hy + dy))
    my, mw = ey + 0.18 * ry + 1.5, 0.2 * rx
    for x in range(int(cx + lean * 0.5 * rx - mw), int(cx + lean * 0.5 * rx + mw) + 1):
        t = (x + 0.5 - cx - lean * 0.5 * rx) / mw
        put(img, x, int(my + mood * (1 - t * t) * 0.08 * ry), 0)
    return lights


def gloss(cx, cy, rx, ry, a0, a1, thick=2):
    """a hires arc (a highlight): the ellipse's rim from angle a0 to a1 (degrees, 0 = right)"""
    pts = set()
    for k in range(120):
        a = math.radians(a0 + (a1 - a0) * k / 119)
        for t in range(thick):
            pts.add((int(cx + (rx - t) * math.cos(a)), int(cy - (ry - t * 0.5) * math.sin(a))))
    return pts


def rect(img, x0, y0, x1, y1, c):
    """a box: x0 to x1 - 1, y0 to y1 - 1"""
    for y in range(int(y0), int(y1)):
        for x in range(int(x0), int(x1)):
            put(img, x, y, c)


def cable(img, x0, y0, x1, y1, sag, c):
    """a cable on the floor from (x0, y0) to (x1, y1), sagging sag pixels down in the middle"""
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 2
    for k in range(n + 1):
        t = k / n
        put(img, round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)), c)


def glow(img, cx, cy, rx, ry, c):
    """a soft glow: c dithered over what is there, strongest in the middle"""
    for y in range(int(cy - ry), int(cy + ry) + 1):
        for x in range(int(cx - rx), int(cx + rx) + 1):
            q = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
            if q < 1 and 0 <= y < H and 0 <= x < W and mix(0, 1, (1 - q) ** 2 * 0.45, x, y):
                img[y][x] = c


def stack1581(img, sprites, x, top, direction):
    """Two front panels, each 72 hires pixels across, its lid from line top on. The inner
    side faces the wolf."""
    # The lids recede towards the centre. Leave the slot and eject button on the same
    # side on both stacks, even though the perspective is mirrored.
    for i in range(10):
        left = x + direction * ((10 - i) // 2)
        rect(img, left, top + i, left + 36, top + 1 + i, 15 if i < 9 else 1)
        if i == 7:
            rect(img, left, top + 7, left + 36, top + 8, 12)
    for y in (top + 10, top + 34):
        for i in range(6):
            sx = x + 36 + i if direction == 1 else x - 1 - i
            rect(img, sx, y - 2 * i, sx + 1, y + 22 - 2 * i, 11)
            rect(img, sx, y - 2 * i, sx + 1, y + 2 - 2 * i, 12)
            rect(img, sx, y + 21 - 2 * i, sx + 1, y + 23 - 2 * i, 0)
        rect(img, x, y, x + 36, y + 24, 0)
        rect(img, x, y, x + 36, y + 21, 15)
        rect(img, x, y, x + 36, y + 1, 1)
        rect(img, x, y + 20, x + 36, y + 22, 12)
        rect(img, x + 1, y + 22, x + 35, y + 23, 11)
        # A continuous channel carries the two lamps and the disk slot.
        rect(img, x, y + 5, x + 36, y + 9, 12)
        rect(img, x, y + 9, x + 36, y + 10, 1)
        rect(img, x, y, x + 4, y + 1, 15)
        rect(img, x + 2, y + 5, x + 4, y + 7, 2)
        rect(img, x + 2, y + 8, x + 4, y + 10, 5)
        rect(img, x + 7, y + 5, x + 32, y + 9, 0)
        # Recessed central grip with a sloping lower lip.
        rect(img, x + 14, y, x + 22, y + 5, 12)
        rect(img, x + 15, y + 1, x + 22, y + 4, 15)
        rect(img, x + 14, y + 9, x + 22, y + 21, 12)
        rect(img, x + 15, y + 10, x + 22, y + 13, 1)
        rect(img, x + 15, y + 13, x + 22, y + 19, 15)
        rect(img, x + 27, y + 11, x + 33, y + 15, 11)
        rect(img, x + 28, y + 11, x + 32, y + 14, 15)
        rect(img, x + 28, y + 11, x + 32, y + 12, 1)
        # One hires sprite per unit for the embossed C= and two-line badge.
        rect(img, x + 2, y + 15, x + 13, y + 19, 11)
        marks = set()
        for k, row in enumerate(
            (
                '.###', '#...###', '#...##', '.###', '', '####.##.###.#..#.##.#', '',
                '##.##.#.###.##.#.####',
            )
        ):  # fmt: skip
            for j, bit in enumerate(row):
                if bit == '#':
                    marks.add((2 * x + 4 + j, y + 11 + k))
        sprites.append(spr(marks, 1))


def thick_cable(img, x0, y0, x1, y1, sag):
    """a cable two pixels thick (light grey) with its shadow under it"""
    cable(img, x0, y0 + 2, x1, y1 + 2, sag, 0)
    cable(img, x0, y0 + 1, x1, y1 + 1, sag, 11)
    cable(img, x0, y0, x1, y1, sag, 15)


def c64c(img, top):
    """From line top on: low wedge, ribbed rear deck, power lamp and a separate bank of function
    keys."""
    for r in range(36):
        y = top + r
        inset = (35 - r) // 5
        rect(img, 30 + inset, y, 130 - inset, y + 1, 0)
        rect(img, 31 + inset, y, 129 - inset, y + 1, 1 if r in (0, 34) else 15)
        if 2 <= r <= 7:
            for i in range(43, 118, 2):
                put(img, i + (6 - r) // 4, y, 12)
    rect(img, 31, top + 35, 129, top + 37, 12)
    rect(img, 32, top + 37, 128, top + 39, 11)
    rect(img, 33, top + 39, 127, top + 40, 0)
    # Badge and power light sit above the keyboard on opposite ends.
    rect(img, 40, top + 9, 53, top + 12, 11)
    for k, c in enumerate((2, 8, 7, 5, 6)):
        rect(img, 48 + k, top + 9, 49 + k, top + 12, c)
    rect(img, 116, top + 9, 118, top + 11, 2)
    for j in range(4):
        y = top + 14 + 4 * j
        x = 39 - j
        rect(img, x, y - 1, x + 72 + 2 * j, y + 4, 0)
        # Stagger the alphanumeric block and reserve wider keys at both ends.
        left = x + 1
        widths = (
            [4] + [4] * 14 + [5, 5],
            [6] + [4] * 14 + [10],
            [4, 6] + [4] * 13 + [7, 5],
            [4, 7] + [4] * 11 + [7, 5, 5, 4],
        )[j]
        for k, width in enumerate(widths):
            right = left + width - 1
            col = 15 if k == 0 or width >= 6 else 1
            rect(img, left, y, right, y + 3, col)
            rect(img, left, y + 2, right, y + 3, 12)
            left += width
        fx = 113 + j
        rect(img, fx, y - 1, fx + 8, y + 4, 0)
        rect(img, fx + 1, y, fx + 7, y + 3, 12)
        rect(img, fx + 1, y, fx + 7, y + 1, 15)
    rect(img, 51, top + 29, 97, top + 34, 0)
    rect(img, 52, top + 30, 96, top + 32, 1)
    rect(img, 52, top + 32, 96, top + 33, 12)


from pathlib import Path

# Wulf64's logo: a wolf's head, black lines on white
WOLF = Path(__file__).resolve().parent / 'assets' / 'wulf64_logo.png'


def wolf_mask(rows, path=None):
    """the wolf's head, rows high in double-wide pixels (the C64's 2:1): the set of (x, y) on its
    lines, x from 0, y from 0"""
    from PIL import Image

    im = Image.open(path or WOLF).convert('L')
    px = im.load()
    w, h = im.size
    xs = [x for x in range(w) for y in range(0, h, 4) if px[x, y] < 128]
    ys = [y for y in range(h) for x in range(0, w, 4) if px[x, y] < 128]
    x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
    sy = (y1 - y0) / rows  # source pixels a row; a double-wide pixel: 2 sy across
    cols = int((x1 - x0) / (2 * sy) + 0.5)
    out = set()
    for y in range(rows):
        for x in range(cols):
            n = d = 0
            for yy in range(int(y0 + y * sy), int(y0 + (y + 1) * sy)):
                for xx in range(int(x0 + x * 2 * sy), int(x0 + (x + 1) * 2 * sy), 2):
                    n += 1
                    d += px[xx, yy] < 128
            if n and d / n > 0.38:
                out.add((x, y))
    # the head is symmetric, the double-wide pixels fall on its two halves differently: each
    # line as wide as on its wider side
    return out | {(cols - 1 - x, y) for x, y in out}, cols


def wolf(img, cx, top, rows, ramp, outline, width=1):
    """the wolf's head centred at cx from top, rows high: its lines in the ramp (top to bottom),
    an outline width pixels around them"""
    m, cols = wolf_mask(rows)
    x0 = cx - cols // 2
    for x, y in m:
        for dx in range(-width, width + 1):
            for dy in range(-width, width + 1):
                if abs(dx) + abs(dy) <= width and (x + dx, y + dy) not in m:
                    put(img, x0 + x + dx, top + y + dy, outline)
    for x, y in m:
        put(img, x0 + x, top + y, ramp[y * len(ramp) // rows])
    return x0, cols


def grid(img, y0, y1, c, cx=80):
    """a neon grid on a black floor from the horizon y0 to y1: rays to a vanishing point above
    the horizon, rows closer together far away, the horizon itself light blue"""
    vy = y0 - 10
    for bx in range(cx - 200, cx + 201, 20):
        for y in range(y0 + 1, y1):
            x = cx + (bx - cx) * (y - vy) / (y1 - vy)
            put(img, round(x), y, c)
    for k in range(1, 9):
        y = y0 + round(1.6 * k * k * (y1 - y0) / 100) + 1
        if y < y1:
            for x in range(W):
                img[y][x] = c
    for x in range(W):
        img[y0][x] = 14


# the hawk as the flock part draws it (parts/flock/build.py hawk_img): gliding banked, and with its
# wings up (hires, 24 x 21)
HAWK = [
    bytes.fromhex(
        '00000000000000000000000000000e0000780021fe003ff8003ffe03fff80ffff07fffe0fffc807ffe001fef003f8f80000f00000e00000000000000000000'
    ),
    bytes.fromhex(
        '0000000000000000003800000c00003f80001fcc002fec003ffde00fffff0ffff807fffe03fff0007ffc00f3e000f80000f800007000000000000000000000'
    ),
]


def bird(img, x, y, c=0):
    """a far bird: a small v"""
    put(img, x - 1, y - 1, c)
    put(img, x, y, c)
    put(img, x + 1, y - 1, c)


def joystick_px(cx, bottom, sy=0.8):
    """the joystick part's joystick (assets/joystick.png: a crop of x64sc's picture of the part,
    the stick upright) in fat pixels, its bottom centre at (cx, bottom), sy of its lines: its black
    surroundings left out, its own black kept: [(x, y, colour)]"""
    from pathlib import Path

    from PIL import Image

    im = Image.open(Path(__file__).resolve().parent / 'assets' / 'joystick.png').convert('RGB')
    w, h = im.size
    near = {}

    def idx(p):
        if p not in near:
            near[p] = min(range(16), key=lambda k: sum((a - b) ** 2 for a, b in zip(PALETTE[k], p)))
        return near[p]

    px = [[idx(im.getpixel((x, y))) for x in range(w)] for y in range(h)]
    # the background: each row's black outside its first and last coloured pixel. A dither's black
    # inside the joystick stays: no sky through it
    out_ = set()
    for y in range(h):
        xs = [x for x in range(w) if px[y][x]]
        lo, hi = (xs[0], xs[-1]) if xs else (w, -1)
        out_ |= {(x, y) for x in range(w) if x < lo or x > hi}
    # its multicolour pixels as they are: only lines left out, so the dithers keep
    fw, fh = w // 2, round(h * sy)
    res = []
    for fy in range(fh):
        for fx in range(fw):
            x, y = 2 * fx, min(h - 1, int((fy + 0.5) / sy))
            if (x, y) not in out_:
                res.append((cx - fw // 2 + fx, bottom - fh + fy, px[y][x]))
    return res


def poly(img, pts, c):
    """a filled shape, its corners in hires pixels: the double-wide pixels it covers by half"""

    def inside(x, y):
        odd = False
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                odd = not odd
        return odd

    for y in range(int(min(q[1] for q in pts)) - 1, int(max(q[1] for q in pts)) + 2):
        for x in range(int(min(q[0] for q in pts)) // 2 - 1, int(max(q[0] for q in pts)) // 2 + 2):
            if sum(inside(2 * x + u, y + v) for u in (0.3, 0.9, 1.5) for v in (0.2, 0.5, 0.8)) > 4:
                put(img, x, y, c)


def turned(cx, cy, bank, size):
    """from a shape's own places (x right, y up, 1 a hires pixel) to the picture's, banked
    (degrees)"""
    c, s = math.cos(math.radians(bank)) * size, math.sin(math.radians(bank)) * size
    return lambda *pts: [(cx + x * c + y * s, cy + x * s - y * c) for x, y in pts]


def fighter(img, cx, cy, bank, size, light, fire):
    """the pilot's jet from behind, black against the sky, the light on its upper edges. Returns
    where its two engines burn"""
    at = turned(cx, cy, bank, size)
    for m in (-1, 1):

        def f(*pts):
            return at(*[(m * x, y) for x, y in pts])

        poly(img, f((5, 3), (48, -4), (50, -7), (46, -8), (5, -5)), 0)  # the wing
        poly(img, f((8, 3), (47, -3.4), (47, -4.8), (8, 0.8)), light)
        poly(img, f((44, -6), (52, -6), (52, -8), (44, -8)), 0)  # a rocket on its tip
        poly(img, f((5, -2), (22, -9), (22, -11), (4, -7)), 0)  # the tailplane
        poly(img, f((3, 3), (9, 21), (14, 21), (11, 2)), 0)  # the fin
        poly(img, f((8.6, 20), (13, 20), (12.3, 16), (7.6, 16)), light)
    poly(
        img,
        at(
            (-12, -1),
            (-10, 5),
            (-4, 8),
            (-3, 12),
            (3, 12),
            (4, 8),
            (10, 5),
            (12, -1),
            (10, -7),
            (-10, -7),
        ),
        0,
    )
    poly(img, at((-2.4, 11), (2.4, 11), (3.4, 8), (-3.4, 8)), light)
    engines = [at((m * 5.6, -0.6))[0] for m in (-1, 1)]
    for x, y in engines:
        for px, py in ellipse_px(x / 2, y, 2.3 * size, 4.3 * size):
            put(img, px, py, fire)
    return engines


def saucer(img, cx, cy, bank, size, light):
    """an alien's ship, black against the sky, its pilot under the dome (light) looking back"""
    at = turned(cx, cy, bank, size)

    def ring(rx, ry, a0=0, a1=360, dy=0):
        return [
            (rx * math.cos(math.radians(a)), dy + ry * math.sin(math.radians(a)))
            for a in range(a0, a1 + 1, 12)
        ]

    poly(img, at(*ring(11, 12, 0, 180, 1)), 0)
    poly(img, at(*ring(8.6, 9.6, 0, 180, 1.6)), light)
    poly(img, at(*ring(26, 6.4)), 0)
    poly(img, at(*ring(23, 2.6, 0, 180, 1.2)), light)
    poly(img, at((-15, -3), (-10, -9), (10, -9), (15, -3)), 0)
    for x in (-3.4, 3.4):  # its eyes
        ex, ey = at((x, 6.4))[0]
        for y in (-1, 0, 1):
            put(img, int(ex // 2), int(ey + y), 0)


def tracers(img, x0, y0, x1, y1, n, c):
    """shots from (x0, y0) to (x1, y1), hires pixels: n dashes, shorter and closer the further they
    are"""
    for k in range(n):
        a, b = 1 - (1 - k / n) ** 1.6, 1 - (1 - (k + 0.5) / n) ** 1.6
        for j in range(24):
            u = a + (b - a) * j / 23
            put(img, int(x0 + (x1 - x0) * u) // 2, int(y0 + (y1 - y0) * u), c)


def backdrop():
    """the flock part's backdrop (parts/flock/backdrop.py)"""
    return T.load('flock_backdrop', FLOCK / 'backdrop.py')


def flock_logo():
    """the Commodore logo as the flock flies it (parts/flock/shapes.py): its 192 points, in
    double-wide pixels"""
    sys.path.insert(0, str(FLOCK))  # shapes.py imports its neighbours
    try:
        shapes = T.load('flock_shapes', FLOCK / 'shapes.py')
    finally:
        sys.path.remove(str(FLOCK))
    return [(x * 5 / 8 * 0.8, y * 0.8) for x, y, _ in shapes.commodore()]


def lava(x, y, top):
    """the volcano's lake at double-wide pixel x, line y: bright at its surface top, then streams of
    yellow, orange, red"""
    d = y - top - 1.5 * math.sin(x / 7) - 0.8 * math.sin(x / 3.1 + 2)
    if d < 0:
        return None
    if d < 2:
        return 1
    h = 1.32 - d / 27 + 0.36 * math.sin(x / 10 + 1.6 * math.sin(d / 5) + d / 3) * min(1, d / 8)
    h += (BAYER[y & 3][x & 3] / 16 - 0.47) * 0.26
    return 7 if h > 0.86 else 8 if h > 0.3 else 2


def rim(x):
    """the volcano's far wall and its sides at x: the rim's line"""
    u = min(x, 159 - x)
    v = 121 + 2 * math.sin(x / 9) + 1.3 * math.sin(x / 3.7 + 1)
    return round(min(v, 100 + 0.9 * u + 2 * math.sin(u / 2.7 + (x < 80))))


def dome(img, cx, base, rx, ry, x0, x1):
    """the film's dome against the evening sky: the glass, its ribs, the building it stands on with
    its lamps, two towers, the town on both sides (from column x0 to x1); base: the dome's foot"""
    lit = 7
    for x in range(x0, x1):  # the town: roofs, a few windows
        u = abs(x - cx)
        h = 5 + 4 * ((x // 5 * 7) % 4) - (u < 20) * 3 + 3 * ((x // 3 * 5) % 3 == 0)
        for y in range(base + 14 - h, base + 22):
            put(img, x, y, 0)
        if x % 5 in (1, 3) and (x * 7 + 3) % 4 and h > 6:
            put(img, x, base + 17 - h, 8 if x % 3 else lit)
    for x, y in ellipse_px(cx, base, rx, ry):  # the glass: dark, the evening on its left
        if y < base:
            u, v = (x + 0.5 - cx) / rx, (base - y - 0.5) / ry
            q = math.hypot(u, v)
            shine = 0.62 - 2.2 * abs(math.hypot(u + 0.12, v + 0.06) - 0.72) if u < 0 else 0
            put(
                img,
                x,
                y,
                (7 if u < -0.1 else 10)
                if q > 0.94
                else mix(0, 6, max(shine, 0.3 - 0.5 * u - 0.3 * v), x, y),
            )
    for y in range(base - ry, base):  # its ribs and hoops, one pixel wide
        w = rx * math.sqrt(1 - ((base - y - 0.5) / ry) ** 2)
        for k in range(-3, 4):
            x = round(cx - 0.5 + w * math.sin(k * math.pi / 7.4))
            if math.hypot((x + 0.5 - cx) / rx, (base - y - 0.5) / ry) < 0.92:
                put(img, x, y, 14 if k < 1 else 6)
        if base - y - 1 in (14, 27, 38):
            for x in range(cx - rx, cx + rx):
                if math.hypot((x + 0.5 - cx) / rx, (base - y - 0.5) / ry) < 0.92:
                    put(img, x, y, 14 if x < cx else 6)
    for k, (w, h) in enumerate(((rx + 3, 5), (rx + 1, 8), (rx + 6, 22))):
        # its ring and the building
        rect(img, cx - w, base + (0, 5, 8)[k], cx + w, base + h, (11, 0, 0)[k])
    rect(img, cx - rx - 3, base, cx + rx + 3, base + 1, 14)
    for x in range(cx - rx, cx + rx, 4):
        rect(img, x + 1, base + 11, x + 3, base + 14, lit if (x // 4) % 3 else 8)
    for tx, top in ((cx - 45, base - 38), (cx + 46, base - 26)):  # the towers
        for y in range(top, base + 18):
            w = 1 + (y - top) // 18
            rect(img, tx - w, y, tx + w, y + 1, 0)
            if (y - top) % 6 == 5:
                rect(img, tx - w - 1, y, tx + w + 1, y + 1, 0)
        rect(img, tx - 4, top + 4, tx + 4, top + 7, 0)
        rect(img, tx - 3, top + 5, tx + 3, top + 6, lit)
        put(img, tx - 1, top - 1, 10)
        put(img, tx, top - 1, 10)


def film_card(img, sprites, rom):
    """before the film: the dome in the last light, and three ships that come in over it"""
    bands(
        img,
        0,
        [
            (0, 6, 0, 0.25), (0, 6, 0.25, 0.6), (0, 6, 0.6, 1), (6, 6, 0, 0), (6, 6, 0, 0),
            (6, 6, 0, 0), (6, 6, 0, 0), (6, 4, 0, 0.25), (6, 4, 0.25, 0.5), (6, 4, 0.5, 0.8),
            (4, 4, 0, 0), (4, 2, 0, 0.4), (4, 2, 0.4, 0.9), (2, 8, 0, 0.4), (2, 8, 0.4, 0.9),
            (8, 10, 0, 0.5), (8, 7, 0.1, 0.5), (10, 7, 0.4, 0.8), (7, 7, 0, 0), (7, 7, 0, 0),
        ],
    )  # fmt: skip
    logo(img, 'PHOENIX', rom, 8, [1, 7, 7, 10, 10, 2], 0, sy=4)
    logo(img, 'RISING', rom, 43, [1, 7, 7, 10, 10, 2], 0, sy=4)
    dome(img, 80, 146, 30, 46, 0, W)
    for x, y, size in ((262, 92, 0.75), (298, 108, 0.5), (226, 104, 0.42)):
        saucer(img, x, y, -8, size, 13)
    rect(img, 0, 166, W, H, 0)
    text3x5(img, 173, 'LAST LIGHT OVER THE DOME. ALL IS QUIET.', [15])
    text3x5(img, 181, 'THE ALIENS ARE COMING. WAKE THE PILOT.', [7])
    text3x5(img, 189, 'TWO DRIVES SING, ONE PAINTS. LIVE.', [10])
    sprites.append(spr(sparkle(2 * 12, 22, 4), 1))  # the first stars
    sprites.append(spr(sparkle(2 * 148, 34, 3), 7))


def dogfight_card(img, sprites, rom):
    """after the film: the title, the joystick as the next part draws it, standing on the dusk grid
    (the teasers' stage), the story's lines on the floor before it"""
    bands(
        img,
        0,
        [(6, 6, 0, 0)] * 5
        + [
            (6, 4, 0, 0.35), (6, 4, 0.35, 0.7), (6, 4, 0.7, 1), (4, 10, 0, 0.35),
            (4, 10, 0.35, 0.7), (4, 10, 0.7, 1), (10, 8, 0, 0.35), (10, 8, 0.35, 0.7),
            (10, 8, 0.7, 1), (8, 0, 0, 0.5), (8, 0, 0.5, 1),
        ],
    )  # fmt: skip
    grid(img, 128, H, 4)
    logo(img, 'DOG', rom, 6, [1, 7, 7, 10, 10, 2], 0, cx=33)
    logo(img, 'FIGHT', rom, 32, [1, 7, 7, 10, 10, 2], 0, cx=38)
    # the fight: the pilot's jet on a UFO's tail, its shots, the gunsight; another one far off
    saucer(img, 292, 66, 10, 0.5, 13)
    saucer(img, 158, 74, -14, 0.9, 13)
    for k, (x, y) in enumerate(((92, 100), (104, 104))):
        tracers(img, x, y, 146 + 6 * k, 84 + k, 7, 7)
    burn = fighter(img, 64, 101, 16, 1.05, 15, 7)
    floor_shadow(img, 116, 171, 37, 4)
    for x, y, c in joystick_px(116, 174, 1):
        put(img, x, y, c)
    for y, s, c in (
        (177, 'SOME GOT AWAY. THE FIGHT GOES ON.', 15),
        (185, 'YOUR TURN, PILOT: SHOOT THEM DOWN.', 7),
        (193, 'GRAB THE JOYSTICK IN PORT 2.', 10),
    ):
        rect(img, 78 - 2 * len(s), y - 1, 82 + 2 * len(s), y + 6, 0)  # no grid behind the words
        text3x5(img, y, s, [c])
    sprites.append(spr(sparkle(2 * 144, 24, 4), 1))  # the first stars
    sprites.append(spr(sparkle(2 * 8, 30, 3), 7))

    def sight(x0, x1):
        return {(x, y) for x in range(x0, x1) for y in (55, 56, 89, 90)} | {
            (x, y)
            for x in ((x0, x0 + 1) if x0 < 150 else (x1 - 2, x1 - 1))
            for y in (*range(55, 62), *range(84, 91))
        }

    for x0, x1 in ((128, 136), (180, 188)):  # the gunsight's corners
        pts = sight(x0, x1)
        sprites.append(spr({p for p in pts if p[1] < 75}, 1))
        sprites.append(spr({p for p in pts if p[1] > 75}, 1))
    # the burners' hearts
    sprites.append(
        spr(
            {(round(x) + u, round(y) + v) for x, y in burn for u in (-1, 0, 1) for v in (-1, 0, 1)},
            1,
        )
    )


def landing_card(img, sprites, rom):
    """the volcano's crater: the film's sunset over brown rock, the lake of lava, and the aliens who
    came down in it, in the air. Their shade is black, so a cell holds an alien's two tones, black
    and one of what is behind it"""
    bands(
        img,
        0,
        [(6, 6, 0, 0)] * 5
        + [
            (6, 4, 0, 0.35), (6, 4, 0.35, 0.7), (6, 4, 0.7, 1), (4, 10, 0, 0.35),
            (4, 10, 0.35, 0.7), (4, 10, 0.7, 1), (10, 8, 0, 0.35), (10, 8, 0.35, 0.7),
            (10, 8, 0.7, 1),
        ]
        + [(8, 8, 0, 0)] * 11,
    )  # fmt: skip
    for x in range(W):
        top = rim(x)
        for y in range(top, H):  # the rock, lit by the lake
            k = (y - 128) / 26 + 0.22 * math.sin(x / 5 + 2 * math.sin(y / 6))
            img[y][x] = 0 if y < top + 2 else mix(9, 2, k, x, y)
        for y in range(140, H):
            c = lava(x, y, 151)
            if c is not None:
                img[y][x] = c
    logo(img, 'SOFT', rom, 8, [1, 7, 7, 10, 10, 2], 0, sy=4)
    logo(img, 'LANDING', rom, 43, [1, 7, 7, 10, 10, 2], 0, sy=4)
    blob(img, 80, 90, 144, 29, 13, 5, 0, lean=0.06)
    eyes = face(img, 80, 90, 144, 29, lean=0.06)
    blob(img, 28, 127, 155, 15, 10, 2, 0, lean=-0.12, squash=1.7)
    eyes2 = face(img, 28, 127, 155, 15, lean=-0.12, mood=-1)
    blob(img, 131, 119, 146, 13, 7, 8, 0, lean=0.1)
    eyes3 = face(img, 131, 119, 146, 13, lean=0.1)
    blob(img, 137, 82, 106, 12, 3, 14, 0, lean=0.15)
    eyes4 = face(img, 137, 82, 106, 12, lean=0.15)
    text3x5(img, 177, 'THE ALIENS CAME DOWN SOFTLY.', [1], halo=True)
    text3x5(img, 185, 'WRONG CRATER. THE FLOOR IS LAVA.', [7], halo=True)
    text3x5(img, 193, 'GRAB THE JOYSTICK. KEEP BOUNCING.', [1], halo=True)
    el = sorted(eyes, key=lambda p: p[0])
    sprites.append(spr({p for p in el if p[0] < 160}, 1))
    sprites.append(spr({p for p in el if p[0] >= 160}, 1))
    sprites.append(spr(gloss(156, 119, 46, 27, 122, 148, 2), 1))  # the big one's gloss
    sprites.append(spr(eyes2, 1))
    sprites.append(spr(eyes3, 1))
    sprites.append(spr(eyes4 | gloss(275, 93, 15, 9, 108, 150, 1), 1))
    sprites.append(spr(sparkle(2 * 16, 22, 4), 1))  # the first stars
    sprites.append(spr(sparkle(2 * 143, 30, 3), 7))


def sunset_card(img, sprites, rom):
    """the flock (parts/flock): its sunset, the Commodore logo flown by the birds, the hawk diving
    at it, more birds streaming in, the four aliens on the hill watching; the title in the night
    blue above"""
    bands(
        img,
        0,
        [(6, 6, 0, 0)] * 7
        + [
            (6, 4, 0, 0.35), (6, 4, 0.35, 0.7), (6, 4, 0.7, 1), (4, 10, 0, 0.5),
            (4, 10, 0.5, 1), (10, 8, 0, 0.5), (10, 8, 0.5, 1), (8, 7, 0, 0.35),
            (8, 7, 0.35, 0.7), (8, 7, 0.7, 1), (7, 7, 0, 0), (7, 7, 0, 0), (7, 7, 0, 0),
        ],
    )  # fmt: skip
    logo(img, 'FIRST', rom, 6, [1, 7, 7, 10, 10, 2], 0)
    logo(img, 'SUNSET', rom, 33, [1, 7, 7, 10, 10, 2], 0)
    for x, y in ellipse_px(106, 154, 20, 24):  # the sun on the horizon
        put(img, x, y, 1)
    # the hills, the aliens' as in the part (its lines - up: whole cells, so that the colours
    # fit here too)
    bd, up = backdrop(), 32
    for x in range(W):
        top = (
            bd.ground(x) - up
            if x < bd.HILL
            else 154 + int(2.5 * math.sin(x / 9 + 2) + 1.5 * math.sin(x / 4 + 1))
        )
        for y in range(110, H):
            c = bd.alien(x, y + up) if x < bd.HILL and y < top else None
            if y >= top or c is not None:
                put(img, x, y, c or 0)
    for x, y in flock_logo():  # the logo, a bird a point
        bird(img, round(80 + 1.05 * x), round(100 + 0.98 * y))
    for k in range(56):  # more birds streaming in from the left and right
        t = k / 56
        side = 1 if k & 1 else -1
        bx = 80 + side * (38 + 40 * t) + 6 * math.sin(k * 1.7)
        by = 98 - 26 * t + 34 * math.sin(t * 3.1 + side) + 3 * math.cos(k)
        bird(img, round(bx), round(by))
    text3x5(img, 170, 'THE ALIENS STAY TO WATCH THE BIRDS.', [1])
    text3x5(img, 178, '4 DRIVES FLY 192 OF THEM, 48 EACH, LIVE.', [7])
    text3x5(img, 186, 'GRAB THE JOYSTICK: YOU ARE THE HAWK.', [10])
    text3x5(img, 194, 'NO BIRD WAS HARMED. SOME TUMBLED.', [15])
    sprites.append((24 + 2 * 116, 50 + 66, 0, HAWK[0]))  # the hawk diving at the logo
    sprites.append((24 + 2 * 20, 50 + 82, 0, HAWK[1]))  # and one far behind (a second pass)
    sprites.append(spr(sparkle(2 * 140, 18, 4), 1))  # the first stars
    sprites.append(spr(sparkle(2 * 18, 30, 3), 7))


def wulf64_card(img, sprites, rom):
    """Wulf64: its logo (a wolf's head) in a blue glow over four 1581s, two stacks of two cabled to
    a C64, on a dark tiled floor"""
    bands(
        img,
        0,
        [(0, 6, 0, 0)]
        + [(0, 6, k / 7, k / 7 + 0.1) for k in range(1, 7)]
        + [
            (6, 14, 0, 0.15), (6, 14, 0.15, 0.3), (6, 14, 0.3, 0.45), (6, 14, 0.45, 0.6),
            (6, 14, 0.6, 0.4), (6, 14, 0.4, 0.2), (6, 0, 0, 0.3), (6, 0, 0.3, 0.6),
        ],
    )  # fmt: skip
    floor(img, 120, H, 6, 0, scale=0.8)
    logo(img, 'WULF64', rom, 5, [1, 1, 3, 14, 14, 14], 0)
    text3x5(img, 33, 'WORK UNLOADING TO LEGACY FLOPPIES', [15], halo=True)
    glow(img, 80, 86, 50, 40, 3)
    wolf(img, 80, 47, 80, [1, 1, 3, 3, 14, 14], 0, 2)
    for x0, x1 in ((44, 66), (115, 93)):
        thick_cable(img, x0, 84, x1, 133, 19)
        thick_cable(img, x0, 106, x1 + (7 if x0 < 80 else -7), 133, 11)
    stack1581(img, sprites, 4, 70, 1)
    stack1581(img, sprites, 120, 70, -1)
    floor_shadow(img, 80, 171, 56, 4)
    c64c(img, 132)
    text3x5(img, 185, 'CAN YOU IMAGINE A BEOWULF CLUSTER', [1], halo=True)
    text3x5(img, 193, 'OUT OF THESE?', [1], halo=True)
    sprites.append(spr(sparkle(2 * 30, 8, 4), 1))
    sprites.append(spr(sparkle(2 * 128, 24, 4), 7))
    sprites.append(spr(sparkle(2 * 14, 52, 3) | sparkle(2 * 22, 60, 2), 1))
    sprites.append(spr(sparkle(2 * 146, 56, 3), 15))


CARDS = {
    'film': film_card,
    'tease0': dogfight_card,
    'tease1': landing_card,
    'tease2': sunset_card,
    'tease3': wulf64_card,
}


def art(name, rom):
    """a card: its image and its sprites (rom: the C64's font)"""
    img, sprites = blank(), []
    CARDS[name](img, sprites, rom)
    return img, sprites
