"""Compile the film artwork to the VIC-II's 4 x 8 multicolour cells.

    python3 parts/film/newpics.py [preview.png]

The sheet (art/film.png) is the colour reference. The animated lettering, beam paths,
lighting masks and every colour decision stay on the C64 grid, and so do the details drawn
by hand (art/retouch.png). See scenes.py for timing.
"""

from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
import pictures
from PIL import Image, ImageFilter


def lab(rgb):
    """sRGB (0-255, ... x 3) to CIE Lab (D65)"""
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116.0)
    return np.stack(
        [116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1
    )


ART = Path(__file__).resolve().parent / 'art'
# Source ink samples for each VIC colour. A short ramp keeps the moon cool, separates the warm
# windows and prevents spurious green pixels in the fire.
INKS = {
    0: (4, 3, 11), 6: (55, 49, 126), 14: (116, 116, 209), 15: (173, 177, 226), 1: (251, 247, 233),
    2: (122, 50, 52), 8: (210, 102, 51), 10: (242, 142, 125), 7: (255, 208, 74), 4: (128, 63, 131),
}  # fmt: skip
KEYS = np.array(list(INKS), np.uint8)
SAMPLES = np.array(list(INKS.values()), float)
COMBOS = np.array(list(combinations(range(1, len(INKS)), 3)))

# All coordinates are double-width pixels.
HORIZON, MOON = 97, (81, 57)
SEA = 144
FLAMES = [(45, 99), (54, 107)]
WING_FLAMES = [(30, 62), (25, 82)]
FLAME_SEGS = list(zip(FLAMES + WING_FLAMES, [(12, 114), (34, 120), (17, 64), (8, 84)]))
BLAST = (128, 64)
TRACERS = [((85, 76), (114, 69)), ((92, 80), (112, 71))]
LASERS = [((42, 69), (96, 123)), ((51, 65), (95, 109))]


def sun_e(x, y):
    return ((x - 122) / 22.8) ** 2 + ((y - 97) / 46) ** 2


def index_of(pic):
    """Expand a VIC bitmap, screen and colour RAM to 160 x 160 palette indices."""
    pairs, screen, colour = pic
    s = np.frombuffer(bytes(screen), np.uint8)
    lut = np.stack(
        [np.zeros_like(s), s >> 4, s & 15, np.frombuffer(bytes(colour), np.uint8) & 15], axis=1
    )
    y, x = np.indices(pairs.shape)
    return lut[(y // 8) * 40 + x // 4, pairs]


@lru_cache(None)
def sheet():
    img = Image.open(ART / 'film.png').convert('RGB')
    assert img.size == (1330, 1350), 'film.png layout changed'
    return img


def colour_indices(k):
    """Fit the entire cell at once, keeping the same ink ramps across the cuts."""
    x, y = k % 2 * 668, k // 2 * 339
    frame = sheet().crop((x, y, x + 662, y + 333))
    small = frame.resize((160, 160), Image.Resampling.LANCZOS, box=(0, 3 / 7, 662, 333))
    rgb = np.asarray(small.filter(ImageFilter.UnsharpMask(1, 85, 3))).astype(float)
    # Balance luminance and chroma. A thin warm edge should survive even inside a blue cell. Do not
    # spread quantisation error into the next tile.
    d = rgb[..., None, :] - SAMPLES
    delta = (lab(rgb)[..., None, :] - lab(SAMPLES)) * [1.25, 0.78, 0.62]
    cost = 0.57 * (d**2 @ [0.32, 0.48, 0.2]) + 2.15 * (delta**2).sum(-1)
    tiles = cost.reshape(20, 8, 40, 4, -1).transpose(0, 2, 1, 3, 4).reshape(800, 32, -1)
    # Work one character row at a time to bound scratch memory.
    palette = np.zeros((800, 4), int)
    for start in range(0, 800, 40):
        row = tiles[start : start + 40]
        scores = np.minimum(row[..., :1], row[..., COMBOS[:, 0]])
        for i in (1, 2):
            np.minimum(scores, row[..., COMBOS[:, i]], out=scores)
        palette[start : start + 40, 1:] = COMBOS[scores.sum(1).argmin(-1)]
    pairs = np.take_along_axis(tiles, palette[:, None, :], axis=2).argmin(-1)
    indices = KEYS[np.take_along_axis(palette, pairs, axis=1)]
    img = indices.reshape(20, 40, 8, 4).transpose(0, 2, 1, 3).reshape(160, 160)
    if not k % 2:  # the left panels' first column lies half on the sheet's dark edge
        img[:, 0] = img[:, 1]
    return img


CLEAR = 16


def retouch(k, img):
    """The details drawn by hand on the C64's own pixels, over the finished picture: 160 x 160 a
    panel, in the VIC's colours (CLEAR: nothing drawn). The pilot's helmet, the horn's rim, the
    strut before the beam, a cloud's edge over the watch, the dusk's stars; and what the conversion
    made black but is not in the paintings."""
    drawn = Image.open(ART / 'retouch.png')
    assert drawn.mode == 'P' and drawn.size == (320, 640), 'retouch.png layout changed'
    x, y = k % 2 * 160, k // 2 * 160
    over = np.asarray(drawn.crop((x, y, x + 160, y + 160)))
    img[over != CLEAR] = over[over != CLEAR]


def encode(img, live):
    """Assign the animated pixels to pair 11. Leave the other colours in
    screen RAM. A hit can then light a hairline without changing its neighbours.
    """
    pairs = np.zeros_like(img)
    screen, colour = bytearray(800), bytearray(800)
    for cell in range(800):
        r, q = divmod(cell, 40)
        box = np.s_[r * 8 : r * 8 + 8, q * 4 : q * 4 + 4]
        tile, moving = img[box], live[box]
        count = np.bincount(tile[~moving], minlength=16)
        count[0] = 0
        n = 2 if moving.any() else 3
        used = [int(c) for c in np.argsort(-count, kind='stable') if count[c]]
        keep = used[:n]
        for c in used:
            # Thin lines sometimes cross cells which already use all three inks.
            slot = min(
                [0] + keep, key=lambda a: sum((i - j) ** 2 for i, j in zip(INKS[c], INKS[a]))
            )
            if slot:
                pairs[box][tile == c] = keep.index(slot) + 1
        keep += [0] * (n - len(keep))
        if n == 2:
            assert np.ptp(tile[moving]) == 0
            keep.append(int(tile[moving][0]))
            pairs[box][moving] = 3
        screen[cell] = keep[0] * 16 + keep[1]
        colour[cell] = keep[2]
    return pairs, bytes(screen), bytes(colour)


def sunset(img):
    """The lower limb is a single ellipse. Widen the gaps between the bars
    towards the distant shore and use shared inks at the outermost cells.
    """
    for y0, y1, width, ink, gap in (
        (98, 103, 1, 1, 10), (103, 108, 1, 1, 10), (108, 113, 2, 1, 10), (113, 118, 2, 1, 10),
        (118, 123, 2, 7, 8), (123, 128, 3, 7, 8), (128, 133, 3, 7, 2), (133, 138, 4, 7, 2),
        (138, 143, 4, 7, 2),
    ):  # fmt: skip
        for y in range(y0, y1):
            for x in range(99, 146):
                edge = sun_e(x, y)
                if edge <= 1:
                    img[y, x] = gap if y - y0 < width else ink
                elif edge < 1.18 and img[y, x] in (1, 7, 10, 8):
                    img[y, x] = 4 if y < 130 else 2


def instruments(img, live):
    """Draw the control desk at native resolution. Leave one ink for the
    moving phosphor trace. All other marks stay put as the cursor passes.
    """
    for start in (40, 60):
        img[144:160, start : start + 16] = 0
        img[145, start + 1 : start + 15] = 14
        img[146, start + 1 : start + 15] = 6
        img[157, start + 1 : start + 15] = 6
        img[158, start + 4 : start + 12 : 2] = 10
    last = 0
    for x, y in enumerate((0, 0, 0, -1, 0, 1, -3, 3, 0, 0, -1, -1, 0, 0), 41):
        lo, hi = sorted((last, y))
        live[152 + lo : 153 + hi, x] = True
        last = y
    for x, height in enumerate((3, 5, 4, 7, 6, 3, 2), 0):
        live[156 - height : 156, 61 + 2 * x] = True
    img[live] = 14


def shots(img, live, lines, *, laser=False):
    paths = []
    visited = set()
    for (x0, y0), (x1, y1) in lines:
        path = {}
        for x in range(x0, x1 + 1):
            t = (x - x0) / (x1 - x0)
            y = round(y0 + (y1 - y0) * t)
            cell = y // 8 * 40 + x // 4
            if cell in visited:
                continue
            # Centre the pulse on its painted track. Do not recolour neighbouring pixels when a path
            # crosses the glass.
            if laser:
                # The exhaust is roughly four pixels across in the sketch.
                # Remove its offset outline over clear sky. Taper each muzzle
                # into a single-pixel line, preserving the skyline at the hit.
                if x < 82 and x >= x0 + 3:
                    img[y - 3 : y + 4, x] = 6
                else:
                    for yy in (y - 1, y + 1):
                        if img[yy, x] in (1, 7, 10, 2):
                            img[yy, x] = 6
                if x < x0 + 9:
                    img[y - 1, x] = 10 if x < x0 + 4 else 4
                if x < x0 + 4:
                    img[y + 1, x] = 10
            live[y, x] = True
            img[y, x] = 10 if laser else 8
            path[x, y] = t
        visited.update(y // 8 * 40 + x // 4 for x, y in path)
        paths.append(path)
    return paths


@lru_cache(None)
def plate(name):
    """Compile the artwork and the effect masks together."""
    k = pictures.FILM_ORDER.index(name)
    img = colour_indices(k)
    live = np.zeros_like(img, bool)
    info = {}
    if name in ('hey', 'alert'):
        import lettering

        lettering.compose(img, live, name == 'alert')
        info['face'] = np.flatnonzero(live.reshape(20, 8, 40, 4).any(axis=(1, 3))).tolist()
    elif name == 'watch':
        import searchlights

        searchlights.compose(img)
    elif name == 'control':
        instruments(img, live)
        info['scope'] = np.flatnonzero(live.reshape(20, 8, 40, 4).any(axis=(1, 3))).tolist()
    elif name == 'attack':
        info['tracers'] = shots(img, live, LASERS, laser=True)
    elif name == 'climax':
        sunset(img)
        info['tracers'] = shots(img, live, TRACERS)
    retouch(k, img)
    pic = encode(img, live)
    if name == 'watch':
        import searchlights

        pic, info['spill'] = searchlights.spill(pic)
    return pic, info


def layers(name):
    return plate(name)[1]


def preview(path):
    """Preview the eight unanimated screens at their physical aspect ratio."""
    page = Image.new('RGB', (1288, 1304))
    for k, name in enumerate(pictures.FILM_ORDER):
        idx = index_of(plate(name)[0])
        im = Image.fromarray(np.uint8(pictures.PAL)[idx]).resize(
            (640, 320), Image.Resampling.NEAREST
        )
        page.paste(im, (648 * (k % 2), 328 * (k // 2)))
    page.save(path)


if __name__ == '__main__':
    import sys

    out = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else ART.parents[2] / 'build' / 'phoenix' / 'film' / 'newpics.png'
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    preview(out)
    print(out)
