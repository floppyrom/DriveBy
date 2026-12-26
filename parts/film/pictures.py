"""The VIC-II bitmap format used by the film. See newpics.py for the artwork."""

import numpy as np

PAL = [
    (0, 0, 0), (255, 255, 255), (104, 55, 43), (112, 164, 178), (111, 61, 134), (88, 141, 67),
    (53, 40, 121), (184, 199, 111), (111, 79, 37), (67, 57, 0), (154, 103, 89), (68, 68, 68),
    (108, 108, 108), (154, 210, 132), (108, 94, 181), (149, 149, 149),
]  # fmt: skip
# the raster line of the pictures' first row: two character rows lower than usual (film_host.s
# irq_down), so that they lie in the middle of the screen
TOP = 67


# The pre-film tools address the pictures by their old file numbers.
# The reference sheet is in projection order.
FILE_ORDER = ('dome', 'alert', 'attack', 'control', 'hey', 'phoenix', 'watch', 'climax')
FILM_ORDER = ('dome', 'watch', 'attack', 'control', 'alert', 'phoenix', 'hey', 'climax')


def pairs_of(bm):
    b = np.frombuffer(bytes(bm[:6400]), np.uint8).reshape(20, 40, 8)
    p = np.stack([(b >> s) & 3 for s in (6, 4, 2, 0)], -1)  # row, col, line, pixel
    return p.transpose(0, 2, 1, 3).reshape(160, 160)


def load():
    """Keep the original file order used by scenes.PIC and the preview tools."""
    import newpics

    return [newpics.plate(name)[0] for name in FILE_ORDER]


def bitmap(pairs):
    """the 6400 bitmap bytes of a pairs array"""
    p = pairs.reshape(20, 8, 40, 4).transpose(0, 2, 1, 3)
    return (p[..., 0] << 6 | p[..., 1] << 4 | p[..., 2] << 2 | p[..., 3]).astype(np.uint8).tobytes()


def recode(pic, cell, colour):
    """the cell re-encoded with colour in its colour RAM slot (bit pair 11; its pixels look the
    same): returns the new pic"""
    pairs, scr, col = pic
    c = [None, scr[cell] >> 4, scr[cell] & 15, col[cell] & 15]
    if c[3] == colour or colour not in c[1:]:
        return pic
    k = c.index(colour, 1)
    pairs = pairs.copy()
    scr = bytearray(scr)
    col = bytearray(col)
    r, q = divmod(cell, 40)
    blk = pairs[r * 8 : r * 8 + 8, q * 4 : q * 4 + 4]
    a, b = blk == k, blk == 3
    blk[a], blk[b] = 3, k
    c[k], c[3] = c[3], c[k]
    scr[cell] = c[1] << 4 | c[2]
    col[cell] = (col[cell] & 0xF0) | c[3]
    return pairs, bytes(scr), bytes(col)
