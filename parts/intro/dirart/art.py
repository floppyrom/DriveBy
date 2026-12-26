"""The DRIVE BY disks' directory art (screen codes, upper case set: 16 a row; no reverse, no
quote (34), no shifted space (96: it ends a name)). art.py renders previews; dirart.py puts it on
the disks with DART."""

# thin box lines: corners, sides, junctions (the upper case set)
H, V = 64, 93  # ─ │
TL, TR, BL, BR = 112, 110, 109, 125  # ┌ ┐ └ ┘
RTR, RBR = 73, 75  # ╮ ╯
LT, RT = 107, 115  # ├ ┤
DS, DB = 77, 78  # ╲ ╱
SP = 32


def text(s):
    """a row of text, centred in 16"""
    s = s.upper()
    out = []
    for c in s:
        o = ord(c)
        out.append(o - 64 if 65 <= o <= 90 else o)
    pad = 16 - len(out)
    return [SP] * (pad // 2) + out + [SP] * (pad - pad // 2)


# the logo: DRIVE BY, three rows, letters in thin rounded lines
LETTERS = {
    'D': [[TL, RTR], [V, V], [BL, RBR]], 'R': [[TL, RTR], [LT, RBR], [V, DS]], 'I': [[V], [V], [V]],
    'V': [[101, 103], [101, 103], [DS, DB]], 'E': [[TL, H], [LT, SP], [BL, H]],
    'B': [[TL, RTR], [LT, RT], [BL, RBR]], 'Y': [[DS, DB], [SP, 101], [SP, 101]],
    ' ': [[SP], [SP], [SP]],
}  # fmt: skip


def logo(word='DRIVE BY'):
    rows = [[], [], []]
    for c in word:
        for r in range(3):
            rows[r] += LETTERS[c][r]
    w = len(rows[0])
    assert w <= 16, w
    return [[SP] * ((16 - w) // 2) + r + [SP] * (16 - w - (16 - w) // 2) for r in rows]


def drives(lit=None):
    """four 1581s side by side, devices 8-11 under them; lit: the one with its light on"""
    r1, r2, r3 = [], [], []
    for d in (8, 9, 10, 11):
        r1 += [TL, H, H, TR]
        r2 += [V, 100, 81 if d == lit else 87, V]
        r3 += [BL, H, H, BR]
    return [r1, r2, r3, text('8   9  10  11')]


def disk(n):
    rows = logo()
    rows += [[SP] * 16]
    if n == 1:
        rows += drives()
        rows += [
            [H] * 16, text('DISK 1 OF 3'), text('DEVICE 8'), text('NEEDS FOUR 1581S'),
            text('DISKS 2, 3 IN'), text('DEVICES 9, 10'), [H] * 16,
        ]  # fmt: skip
    else:
        rows += drives(lit=7 + n)
        rows += [[H] * 16, text(f'DISK {n} OF 3'), text(f'DEVICE {7 + n}'), [H] * 16]
    for r in rows:
        assert len(r) == 16 and 34 not in r and 96 not in r and max(r) < 128, r
    return rows
