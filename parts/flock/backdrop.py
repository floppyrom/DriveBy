"""The flock's backdrop, painted here: a multicolour bitmap (160 x 200) of a sunset, and on the hill
on the left the four aliens, whose eyes follow the hawk.

Every 4 x 8 cell has two light colours (screen RAM: %01 the high nibble, %10 the low one) that
dither the sky; %00 ($d021) and %11 (colour RAM) are both black. A bird is drawn by XOR with %10 in
each of its pixels: %01 becomes %11 and %10 becomes %00, so a bird is black over any sky, and over
the black skyline (%00) it shows the sky's first colour. A cell with an alien in it has the alien's
colour in place of one of the sky's: down there the sky is all yellow.

The C64 moves the pupils, by XOR as well (host.s gaze, to where look says). Here they look up to the
right.
"""

import functools
import math

W, H = 160, 200
# C64 colours by brightness for the sky, top to the horizon (VICE's palette below for previews)
STOPS = [(0, 6), (40, 4), (80, 10), (120, 8), (152, 7), (200, 7)]  # (line, colour): blends between
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
SUN = (98, 184, 13)  # centre x, y, radius (mc pixels; twice in lines)
PAL = {
    0: (0, 0, 0), 1: (255, 255, 255), 2: (136, 57, 50), 3: (103, 182, 189), 4: (139, 63, 150),
    5: (85, 160, 73), 6: (64, 49, 141), 7: (191, 206, 114), 8: (139, 84, 41), 9: (87, 66, 0),
    10: (184, 105, 98), 11: (80, 80, 80), 12: (120, 120, 120), 13: (148, 224, 137),
    14: (120, 105, 196), 15: (159, 159, 159),
}  # fmt: skip


# the aliens, the jelly part's four (its colours): centre x, y, half width, half height, colour; the
# hill hides them from its top down
ALIENS = [(12, 180, 10, 17, 2), (31, 185, 9, 14, 7), (48, 183, 7, 12, 3), (67, 180, 10, 17, 5)]
HILL = 80  # its end (mc pixels)
EYES = (-3, 2)  # an alien's eyes from its middle: 2 pixels
EYEH = 7  # wide, 7 lines high, in lines 1-7 of a cell
EYEY = 172  # their line, to look from (all four)
CROSS = 5  # the hawk this close across: over its head


def look(k, hx, hy):
    """alien k's pupils when the hawk is at hx, hy (the field: x * 5 / 8 mc pixels, the picture from
    line 36 on): their first line in the eyes (0-5, two lines each) and each eye's column (0 left, 1
    right). The higher the hawk beside how far across it is, the higher they are; when it is right
    over its head it squints up at it"""
    dx = hx - eyes()[k][3]
    a, b = dx if dx >= 0 else -dx - 1, EYEY + 36 - hy
    line = 5 if b < 0 else next((n for n in range(4) if (b >> 1) << n >= a), 4)
    return line, *((1, 0) if a < CROSS else (int(dx >= 0),) * 2)


@functools.cache
def eyes():
    """each alien's eyes: the left one's cell in the bitmap (the right one's is the next), each
    one's white in its left column (of the cell's byte), and the field's x between them"""
    pix, _ = pixels()
    out = []
    for cx, cy, rx, ry, _ in ALIENS:
        xs, top = [cx + e for e in EYES], cy - ry + 6
        assert top & 7 == 1 and all(x & 3 < 3 for x in xs) and xs[1] >> 2 == (xs[0] >> 2) + 1, (
            'eyes across cells'
        )
        white = [{pix[y][x + i] for y in range(top, top + EYEH) for i in (0, 1)} - {0} for x in xs]
        assert all(len(w) == 1 and w < {1, 2} for w in white), 'the eyes are not white'
        out.append(
            (
                (top >> 3) * 320 + (xs[0] >> 2) * 8,
                *(min(w) << 6 - 2 * (x & 3) for w, x in zip(white, xs)),
                round((cx + 0.5) * 8 / 5),
            )
        )
    return out


UP = (0, 1, 1)  # the pupils in the bitmap, as look gives them


def alien(x, y, pupils=UP):
    """the aliens' colour at mc pixel x, line y (0 their outlines and pupils, 1 their eyes), None
    beside them"""
    for cx, cy, rx, ry, c in ALIENS:

        def blob(rx, ry):
            return (abs(x - cx) / (rx + 0.4)) ** 2.3 + (abs(y - cy) / (ry + 0.4)) ** 2.3 <= 1

        if not blob(rx, ry):
            continue
        top, h = cy - ry + 6, EYEH  # the eyes: 2 x 7, outlined
        for n, ex in enumerate((cx + EYES[0], cx + EYES[1])):
            if ex - 1 <= x <= ex + 2 and top - 1 <= y <= top + h:
                side, end = x in (ex - 1, ex + 2), y in (top - 1, top + h)
                if not (side and end):
                    pupil = pupils and x == ex + pupils[1 + n] and y - top - pupils[0] in (0, 1)
                    return 0 if side or end or pupil else 1
        return c if blob(rx - 1, ry - 2) else 0
    return None


def ground(x):
    """the skyline's top at mc pixel x: hills, then trees and a few roofs on them"""
    if x < HILL:  # a low hill, for the aliens
        return round(187.6 + 1.4 * math.sin(x / 11 + 2.2))
    h = 184 - 6 * math.sin(x / 23.0) - 4 * math.sin(x / 9.0 + 1)
    tree = 4 * max(0.0, math.sin(x / 3.1)) * (1 if (x // 11) % 3 else 0)
    roof = 9 if 118 <= x < 131 else (14 if 131 <= x < 136 else 0)  # a barn and its silo
    return int(h - tree - roof)


@functools.cache
def pixels():
    """the picture as values 0-3 per mc pixel and the cells' two colours"""
    pix = [[0] * W for _ in range(H)]
    cols = [[(0, 0)] * (W // 4) for _ in range(H // 8)]
    for cy in range(H // 8):
        for cx in range(W // 4):
            # the cell's sky: the two stops around its middle line
            ym = cy * 8 + 4
            k = max(i for i in range(len(STOPS) - 1) if STOPS[i][0] <= ym)
            a, b = STOPS[k][1], STOPS[k + 1][1]
            sx, sy, sr = SUN

            def insun(x, y):
                return (x - sx) ** 2 + ((y - sy) * 0.5) ** 2 <= sr * sr

            sunc = any(insun(cx * 4 + i, cy * 8 + j) for i in range(4) for j in range(8))
            if sunc:
                # the sun's cells: its colour and the sky's nearer one (no dither there)
                t = (ym - STOPS[k][0]) / (STOPS[k + 1][0] - STOPS[k][0])
                a, b = 1 if ym < sy - sr else 7, (a if t < 0.5 else b)
                if a == b:
                    a = 1
            there = {
                p
                for p in (
                    alien(cx * 4 + i, cy * 8 + j)
                    for i in range(4)
                    for j in range(8)
                    if cy * 8 + j < ground(cx * 4 + i)
                )
                if p is not None
            }
            if there:  # an alien's cell: its colour, and its eyes' white or the sky's yellow
                sky = any(
                    alien(cx * 4 + i, cy * 8 + j) is None and cy * 8 + j < ground(cx * 4 + i)
                    for i in range(4)
                    for j in range(8)
                )
                assert not sunc and (not sky or a == b), 'an alien too high, or at the sun'
                there = there - {0} | ({a} if sky else set())  # black: the outlines, free
                assert len(there) <= 2, f'cell {cx}, {cy}: colours {there}'
                a, b = max(there), min(there)
            # dusk.py: a colour that two dithers have in common is the same pixel value in both
            odd = k & 1 and not sunc and not there
            if odd:
                a, b = b, a
            cols[cy][cx] = (a, b)
            for j in range(8):
                y = cy * 8 + j
                for i in range(4):
                    x = cx * 4 + i
                    if y >= ground(x):
                        pix[y][x] = 0
                    elif there:
                        p = alien(x, y)
                        pix[y][x] = (
                            0 if p == 0 else 1 if (STOPS[-1][1] if p is None else p) == a else 2
                        )
                    elif sunc:
                        pix[y][x] = 1 if insun(x, y) else 2
                    else:
                        lo, hi = STOPS[k][0], STOPS[k + 1][0]
                        t = (y - lo) / (hi - lo)  # 0: colour a, 1: colour b
                        pix[y][x] = 2 if (t * 16 > BAYER[y & 3][x & 3] + 0.5) != odd else 1
    return pix, cols


def bitmap():
    pix, _ = pixels()
    out = bytearray(8000)
    for cy in range(25):
        for cx in range(40):
            for j in range(8):
                v = 0
                for i in range(4):
                    v = v << 2 | pix[cy * 8 + j][cx * 4 + i]
                out[cy * 320 + cx * 8 + j] = v
    return bytes(out)


def screen():
    _, cols = pixels()
    return bytes(a << 4 | b for row in cols for a, b in row)


def preview(birds=(), scale=3, hawk=(238, 100)):
    """an RGB image of the picture with birds (mc pixel x, y) drawn as the C64 does, the aliens
    looking at the hawk"""
    from PIL import Image

    pix, cols = pixels()
    pix = [r[:] for r in pix]
    img = Image.new('RGB', (W * 2, H))
    p = img.load()
    for k, (cx, cy, rx, ry, _) in enumerate(ALIENS):
        for x in range(cx + EYES[0], cx + EYES[1] + 2):
            for y in range(cy - ry + 6, cy - ry + 6 + EYEH):
                if alien(x, y, None) == 1:
                    white = max(pix[v][x] for v in range(cy - ry + 6, cy - ry + 6 + EYEH))
                    pix[y][x] = 0 if alien(x, y, look(k, *hawk)) == 0 else white
    for x, y in birds:
        if 0 <= x < W and 0 <= y < H:
            pix[y][x] ^= 2
    for y in range(H):
        for x in range(W):
            v = pix[y][x]
            a, b = cols[y // 8][x // 4]
            c = PAL[{0: 0, 1: a, 2: b, 3: 0}[v]]
            p[2 * x, y] = p[2 * x + 1, y] = c
    return img.resize((W * 2 * scale, H * scale), Image.NEAREST)


if __name__ == '__main__':
    import sys

    preview().save(sys.argv[1] if len(sys.argv) > 1 else 'backdrop.png')
