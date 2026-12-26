"""The sand dissolve as the C64 shows it, from the model (model.py): the whole PAL picture with its
borders and the drawn 1581, as a GIF.

    . .tools/env.sh && python3 parts/intro/sand/preview.py out.gif
"""

import sys

import build as B
import model as M
import numpy as np
from PIL import Image

# the C64's colours the scene uses (Pepto)
COLOUR = {
    0: (0, 0, 0), 1: (255, 255, 255), 2: (0x88, 0x39, 0x32), 3: (0x67, 0xB6, 0xBD),
    6: (0x35, 0x28, 0x79), 7: (0xBF, 0xCE, 0x72), 11: (0x44, 0x44, 0x44), 12: (0x6C, 0x6C, 0x6C),
    13: (0x9A, 0xD2, 0x84), 14: (0x6C, 0x5E, 0xB5), 15: (0x95, 0x95, 0x95),
}  # fmt: skip
INK, PAPER, GOLD = 14, 6, 7
BX, BY = 32, 35  # the screen's place in the PAL picture (384 x 272)
SECOND = 23.2  # steps a second (tests/intro/sand.py --full)


def drive(img, busy):
    """the sprites of build.py; the slot's black turns red under it (the power lamp)"""
    x0, y0 = BX + B.DX, BY + B.DY + 1 - 51
    for row, cells in enumerate(B.drive_art()):
        for col, cell in enumerate(cells):
            x, y = x0 + 2 * col, y0 + 2 * row
            img[y : y + 2, x : x + 2] = (INK, 0 if row < 5 else 2, 15, 12)[cell]
    x, y = x0 + 2 * B.LEDX, y0 + 2 * B.LEDW
    img[y : y + 2, x : x + 6] = 13 if busy else 11


def frame(pix, rows, busy):
    img = np.full((272, 384), INK, np.uint8)
    ink = np.full((200, 320), INK, np.uint8)
    for r, c in enumerate(rows):
        a, b = M.gold_cells(r)
        ink[8 * r : 8 * r + 8, 8 * a : 8 * b] = c
    img[BY : BY + 200, BX : BX + 320] = np.where(pix == 1, ink, PAPER)
    drive(img, busy)
    f = Image.fromarray(img, 'P')
    f.putpalette([v for c in range(16) for v in COLOUR.get(c, (0, 0, 0))])
    return f


def main():
    screen, outs = M.boot_screen(), []
    s = M.Sand(screen)
    while s.left():
        outs.append(s.step())
    pix, busy = M.picture(screen), 0
    frames = [frame(pix, M.colours(screen, [], INK, GOLD), False)]
    for n, moves in enumerate(M.replay(screen, outs), 1):
        M.draw(pix, moves)
        busy = 2 if any(new is None for _, _, new in moves) else busy - 1
        frames.append(frame(pix, M.colours(screen, outs[:n], INK, GOLD), busy > 0))
    print(f'{len(outs)} steps, at most {max(map(len, outs))} bytes a step')
    frames[0].save(
        sys.argv[1],
        save_all=True,
        append_images=frames[1:],
        duration=[800] + [round(1000 / SECOND)] * (len(frames) - 2) + [800],
        loop=0,
    )


if __name__ == '__main__':
    main()
