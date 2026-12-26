"""The drawn 1581 below the sand's funnel, as sprites: its front plate with the disk slot, and the
drive's LED."""

import model as M

# The case spans seven Y-expanded multicolour sprites. Each cell is 2x2 pixels. MC0 changes from
# black to red on raster 263, between rows 4 and 6.
DW, DH, DX, DY = 84, 18, 72, 252
LEDX, POWW, LEDW = 3, 6, 8


def drive_art():
    """1581 faceplate. The funnel and the slot share their horizontal limits."""
    case, shade, ink = 2, 3, 1
    a = [[case] * DW for _ in range(DH)]

    def fill(x, y, width, height, colour):
        for row in a[y : y + height]:
            row[x : x + width] = [colour] * width

    left = M.HOLE0 - DX // 2
    right = M.HOLE1 + 1 - DX // 2
    # Rounded corners, moulding seam and inset base.
    fill(0, 0, 1, 1, 0)
    fill(DW - 1, 0, 1, DH, shade)
    fill(DW - 1, 0, 1, 1, 0)
    fill(0, 17, DW, 1, shade)
    for x in (0, DW - 2):
        fill(x, 17, 2, 1, 0)

    # Recess above and below the shutter. Stagger the bevel on the lower lip.
    fill(32, 0, 19, 17, shade)
    fill(33, 0, 17, 3, case)
    fill(33, 10, 17, 5, case)
    fill(34, 9, 16, 1, case)
    fill(35, 8, 14, 1, case)
    fill(0, 3, DW, 2, shade)
    fill(left, 5, right - left + 1, 2, shade)
    fill(left, 4, right - left, 1, ink)
    fill(33, 3, 17, 1, ink)
    fill(LEDX, POWW, 3, 1, ink)
    fill(LEDX, LEDW, 3, 1, shade)
    # Right-hand eject button with a dropped shadow.
    fill(61, 8, 12, 5, shade)
    fill(62, 9, 10, 3, case)
    # Reversed C= and model number on the nameplate.
    fill(3, 10, 27, 7, shade)
    for y, row in enumerate(
        (
            ' ###     #  ### ###  # ',
            '#   ### ##  #   # # ## ',
            '#        #  ### ###  # ',
            '#   ###  #    # # #  # ',
            ' ###    ### ### ### ###',
        )
    ):
        for x, bit in enumerate(row):
            if bit == '#':
                a[11 + y][5 + x] = case
    return a


def sprites():
    """the 7 case sprites (12 cells each) and sprite 0: the drive LED (its own colour, green)"""
    a = drive_art()
    out = bytearray()
    for k in range(7):
        blk = bytearray(64)
        for w in range(DH):
            for b in range(3):
                v = 0
                for i in range(4):
                    v = v << 2 | a[w][12 * k + 4 * b + i]
                blk[3 * w + b] = v
        out += blk
    led = bytearray(64)
    led[3 * LEDW] = 0b10101000
    out += led
    return bytes(out)
