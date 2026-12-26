"""The starting grid: the four 1581s in a row under the starter's lights, as characters. A drive is
a box of 10 x 4 cells: running (multicolour: two greys and one colour a cell, which holds its lights
and the disk in its slot, so those change by colour RAM alone), or off, a thin outline (hires). Its
race number is a hires plate of 2 x 2 cells, the same characters on and off. Below them the marks of
the grid, the start line, and in the drive checks the two disks that wait under their drives and
rise into their slots.

voice.py puts them in the speech's charset and asm_data; tests/intro/voice.py and disks.py compare
the C64 with them."""

from functools import lru_cache

import numpy as np

COLS, ROWS = 10, 4  # a drive's box
ROW0 = 1  # its first screen row
MARKS, LINE = 5, 7  # the rows of the grid's marks and of the start line
LIGHT, DARK = 15, 11  # $d022, $d023: the case and its shade
CODE = 40  # the first of the grid's character codes (voice.py's charset)
PLATE = (7, 2)  # the race number's cells in the box: column, row
NUMBERS = ('8', '9', '10', '11')
BUSY_CELL = (1, 2)  # the activity light's cell (green, or black: off), under the power light
SLOT_CELLS = tuple((c, 1) for c in range(2, 8))  # the slot's: black, or cyan with a disk in it
GREEN, NODISK, DISKIN = 13, 8, 11  # their colour RAM (multicolour: 8 + colour)


def running():
    """40 x 32 multicolour pixels: 0 black, 1 LIGHT, 2 DARK, 3 the cell's colour; and the colours by
    cell"""
    a = np.zeros((32, 40), np.uint8)
    a[1:31, 2:38] = 1
    a[29:31, 2:38] = 2  # its shade, its lit edges
    a[2:29, 37] = 2
    a[1, 3:37] = a[2:29, 2] = 3
    a[1, 2] = a[1, 37] = a[30, 2] = a[30, 37] = 0
    a[8:12, 8:32] = 2  # the slot in its recess, the grip in the middle
    a[6:8, 16:24] = a[12:14, 16:24] = 2
    a[9:11, 9:31] = 3
    a[12:15, 33:36] = 2  # the eject button, below the slot's right end
    a[12, 33:36] = 3
    a[14:16, 5:7] = a[18:20, 5:7] = 3  # power, activity below it
    a[25:27, 5:12] = 2  # the badge
    a[25, 8] = 1
    ink = np.full((ROWS, COLS), 9, np.uint8)  # white: the edges
    for c, r in SLOT_CELLS:
        ink[r, c] = NODISK
    ink[1, 1] = 10  # red: the power light
    ink[BUSY_CELL[1], BUSY_CELL[0]] = NODISK
    ink[PLATE[1] : PLATE[1] + 2, PLATE[0] : PLATE[0] + 2] = 1  # the number's plate: hires
    return a, ink


def off():
    """80 x 32 hires pixels: the same drive's outline"""
    a = np.zeros((32, 80), np.uint8)
    a[1, 6:74] = a[30, 6:74] = 1
    a[3:29, 4] = a[3:29, 75] = 1
    a[2, 5] = a[2, 74] = a[29, 5] = a[29, 74] = 1
    a[9, 18:62] = a[10, 18:62] = 1
    a[12:15, 65:72] = 1
    a[13, 66:71] = 0
    a[14:16, 10:14] = a[18:20, 10:14] = 1
    return a


DIGITS = {  # 6 x 12
    '0': ' #### |######|##  ##|##  ##|##  ##|##  ##|##  ##|##  ##|##  ##|##  ##|######| #### ',
    '1': '  ##  | ###  | ###  |  ##  |  ##  |  ##  |  ##  |  ##  |  ##  |  ##  | #### | #### ',
    '8': ' #### |######|##  ##|##  ##|##  ##| #### | #### |##  ##|##  ##|##  ##|######| #### ',
    '9': ' #### |######|##  ##|##  ##|##  ##|######| #####|    ##|    ##|##  ##|######| #### ',
}


def plate(number):
    """16 x 16 hires: a race number, black on the plate's colour"""
    a = np.ones((16, 16), np.uint8)
    a[0, 0] = a[0, 15] = a[15, 0] = a[15, 15] = 0
    for i, c in enumerate(number):
        x = 5 if len(number) == 1 else 1 + 7 * i + (c == '0')
        for y, row in enumerate(DIGITS[c].split('|')):
            for k, p in enumerate(row):
                if p == '#':
                    a[2 + y, x + k] = 0
    return a


def cells(a, multi):
    """an image's cells, 8 bytes each, row by row"""
    h, w = a.shape
    if multi:
        a = np.unpackbits(a.reshape(h, w, 1), axis=2)[:, :, 6:].reshape(h, 2 * w)
    b = np.packbits(a, axis=1)
    return [[bytes(b[y : y + 8, x]) for x in range(b.shape[1])] for y in range(0, h, 8)]


@lru_cache(maxsize=1)
def art():
    """(the glyphs from CODE on; the box's codes running, off, in the white flash as it starts; the
    first code of the four plates; the marks' and the start line's codes; the arrow's). A plate's
    cells are 0 in the maps"""
    glyphs = []

    def code(g):
        if not any(g):
            return 0
        if g not in glyphs:
            glyphs.append(g)
        return CODE + glyphs.index(g)

    plates = [cells(plate(n), False) for n in NUMBERS]
    for p in plates:  # 4 codes a drive, in turn: left, right, below them
        glyphs += [p[0][0], p[0][1], p[1][0], p[1][1]]
    px, py = PLATE
    maps = []
    for a, multi in ((running()[0], True), (off(), False)):
        a = a.copy()
        w = 4 if multi else 8
        a[8 * py : 8 * py + 16, w * px : w * px + 2 * w] = 0
        maps.append([[code(g) for g in row] for row in cells(a, multi)])
    flash = np.zeros((32, 80), np.uint8)
    flash[:, 4:76] = 1
    maps.append([[code(g) for g in row] for row in cells(flash, False)])
    mark = np.zeros((8, 80), np.uint8)
    mark[1:3, 4:76] = 1
    mark[3:7, 4:6] = mark[3:7, 74:76] = 1
    marks = [code(g) for g in cells(mark, False)[0]]
    line = code(bytes([0xF0] * 4 + [0x0F] * 4))
    tip = np.zeros((8, 16), np.uint8)
    for y in range(7):
        tip[y, 7 - y : 9 + y] = 1
    arrow = [code(g) for g in cells(tip, False)[0]]
    assert CODE + len(glyphs) <= FACE_CODE[0], len(glyphs)
    return glyphs, maps, marks, line, arrow


# ---- the disks
DISK_ROW = 10  # where they wait: rows 10-13
ARROW_ROW = 9
DISK_COL = (13, 23)  # under drives 9 and 10
CLIP = MARKS  # the first row below the drives
SPEED, STEPS = 3, 32  # pixels a frame, frames until one is in
WINDOW = 5  # rows of characters each one is drawn with below the drives
# their first codes, a column after the other (the speech's letters and peak caps are over by then)
DISK_CODE = (128, 150)
# In front of its drive a disk is in the drive's own cells, from the slot down: 3 rows of 4 columns,
# line by line the disk or the face. Multicolour, with cyan as the cells' colour: the disk's pixels
# are the same in pairs.
FACE_ROW = ROW0 + 1
FACE_CODE = (97, 109)  # their first codes, a column after the other
# the frame before one gets there: those cells are ready then
FACE_FROM = (8 * (DISK_ROW - CLIP)) // SPEED
SLOT_LINE = 2  # the first of the 24 lines that shows the disk: in the slot


def disk(number):
    """32 x 32 hires: a 3.5 inch disk, two black pixels at its sides. Its edges fall on even pixels:
    it is also shown in multicolour"""
    a = np.zeros((32, 32), np.uint8)
    a[1:31, 2:30] = 1
    a[1:3, 28:30] = 0
    a[1:13, 8:24] = 0
    a[1:12, 10:22] = 1
    a[3:10, 16:20] = 0
    a[15:30, 4:28] = 0
    a[16:30, 6:26] = 1
    digit = {
        2: ' ###### |########|      ##|      ##| #######|####### |##      |##      |########|########',
        3: '####### |########|      ##|      ##| ###### | ###### |      ##|      ##|########|####### ',
    }[number]
    for y, row in enumerate(digit.split('|')):
        for k, p in enumerate(row):
            if p == '#':
                a[18 + y, 12 + k] = 0
    return a


def disk_columns(number):
    """its 4 columns of bytes, 8 empty lines before and after each: a window of 40 lines at any of 8
    places"""
    b = np.packbits(disk(number), axis=1)
    return [bytes(8) + bytes(b[:, c]) + bytes(8) for c in range(4)]


def disk_place(step):
    """(the first screen row of its window, its first line in the padded columns) step frames after
    it was accepted"""
    y = 8 * DISK_ROW - SPEED * step
    return y >> 3, 8 - (y & 7)


def face():
    """the drive's face behind a disk: 4 columns of 24 bytes, the slot black"""
    x = 4 * (DISK_COL[0] % COLS)
    a = running()[0][8:32, x : x + 16].copy()
    a[a == 3] = 0
    rows = cells(a, True)
    return [b''.join(rows[r][c] for r in range(3)) for c in range(4)]


def over(step, number):
    """the 4 columns with the disk in front"""
    first = 8 * FACE_ROW - (8 * DISK_ROW - SPEED * step)  # the disk's line on the window's first
    out = []
    for back, front in zip(face(), disk_columns(number)):
        out.append(
            bytes(
                front[8 + first + y] if y >= SLOT_LINE and 0 <= first + y < 32 else b
                for y, b in enumerate(back)
            )
        )
    return out


if __name__ == '__main__':
    glyphs, maps, *_ = art()
    print(len(glyphs), 'glyphs, codes', CODE, '-', CODE + len(glyphs) - 1)
