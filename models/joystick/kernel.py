"""Builds the joystick's drive kernels: kernel.s once for each of the four drives, with the tables
all of them share (from joystick.py) and each drive's own cells.

Writes into build/joystick: kconst.inc, ktab.inc, klow.inc (the tables), kdrive_<d>.inc (a drive's
cells) and kernel_<d>.bin (64tass --nonlinear), kernel_<d>.lbl.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools')]
import demotools as T
import joystick as M

FW = T.FW
OUT = M.OUT

PZ0, PZ1 = 96, 151  # the screen rows of the base's top: the plane's z is kept for them
RAM_END = 0x2000


def rows(name, values):
    """a table as .byte lines of 16, its label on the first line"""
    lines = [name] if name else []
    for i in range(0, len(values), 16):
        lines.append('        .byte ' + ', '.join(str(v & 255) for v in values[i : i + 16]))
    return '\n'.join(lines) + '\n'


def pack_sprite(data):
    """the sprite's rows, two pixels a byte (the even one low), in one block where rows share
    bytes: each row's offset, and the block. The high nibble of an odd row's last byte is never
    read, so anything fits there"""
    packed = []
    for row in data:
        even = row + [0] * (len(row) % 2)
        values = [even[k] | even[k + 1] << 4 for k in range(0, len(even), 2)]
        mask = [255] * len(values)
        if len(row) % 2:
            mask[-1] = 15
        packed.append((values, mask))
    block, offsets = [], [0] * len(data)

    def fits(at, values, mask):
        ks = range(min(len(values), len(block) - at))
        return all((block[at + k] & mask[k]) == values[k] for k in ks)

    for i in sorted(range(len(data)), key=lambda i: -len(packed[i][0])):
        values, mask = packed[i]
        if values:
            at = offsets[i] = next(a for a in range(len(block) + 1) if fits(a, values, mask))
            block += values[len(block) - at :]
    return offsets, block


def dither_table():
    """by shade << 4 | Bayer position the code at b = 1, at the pixel's place in the byte"""
    out = [0] * 256
    for shade in range(1, 16):
        low, limit = M.LEV[1][shade]
        for pos in range(16):
            code = low + (M.BAYER[pos] < limit)
            out[shade << 4 | pos] = code << (6 - 2 * (pos & 3))
    return out


def shared_tables(Tb, dyn, ddata):
    """what all four kernels have in common"""
    first, last = min(Tb['rows']), max(Tb['rows'])
    constants = {
        'PZ0': PZ0, 'FX': M.FX, 'FY': M.FY, 'P0X': Tb['p0'][0], 'P0Z': Tb['p0'][1],
        'EYMIN': first, 'NR': last - first + 1, 'NGREY': M.NGREY,
        'EXMIN': Tb['exmin2'], 'EXMAX': Tb['exmax2'], 'EYMAX': last,
        'SHRAD': M.SHR, 'MAXB': M.MAXB, 'CYMAX': max(cy for _, cy in dyn), 'DDATA': f'${ddata:04x}',
    }  # fmt: skip
    (OUT / 'kconst.inc').write_text(
        "; the model's constants (models/joystick/kernel.py)\n"
        + ''.join(f'{k:8s}= {v}\n' for k, v in constants.items())
    )

    sprite = [Tb['rows'].get(ey, (0, [])) for ey in range(first, last + 1)]
    assert all(x > -128 for x, row in sprite if row)
    offsets, block = pack_sprite([row for _, row in sprite])
    # quant reads codet 32 times a cell: page aligned. The row pointers, read on a new sprite row
    # only, fill the space before it
    (OUT / 'ktab.inc').write_text(
        '; the model\'s tables (models/joystick/kernel.py)\n'
        + 'rpl     .byte ' + ', '.join(f'<(sdata + {o})' for o in offsets) + '\n'
        + 'rph     .byte ' + ', '.join(f'>(sdata + {o})' for o in offsets) + '\n'
        + '        .align 256\n'
        + rows('codet', dither_table()) + '\n'
        # a row's first ex + $80 (for unsigned compares) less 1, and its width; empty: $fe, 0
        + rows('rx0m', [x + 127 if row else 254 for x, row in sprite]) + '\n'
        + rows('rwt', [len(row) for _, row in sprite]) + '\n'
        + rows('sdata', block) + '\n'
    )  # fmt: skip

    top = [py for py in range(M.H) if any(Tb['top'][py])]
    assert PZ0 <= top[0] and top[-1] <= PZ1
    pz = Tb['planez'][PZ0 : PZ1 + 1]
    assert pz == sorted(pz) and -128 <= pz[0] and pz[-1] <= 127, 'planez must grow down the screen'
    (OUT / 'klow.inc').write_text(
        "; the model's small tables, in low RAM (models/joystick/kernel.py)\n"
        + rows('pzt', pz)
        + rows('shd16', [0] + [max(1, (v * 5) >> 4) << 4 for v in range(1, 16)])
        + rows('sqt', [i * i for i in range(16)])
        + rows('q2t', [v << 4 for v in M.Q2])
    )


def static_runs(cx, cy, Tb):
    """a cell's static pixels column by column, as runs: shade << 4 | on the base's top << 3 |
    length - 1; and whether any is on the top"""
    pixels = []
    for i in range(4):
        for j in range(8):
            px, py = cx * 4 + i, cy * 8 + j
            shade = Tb['snib'][py][px] if Tb['sstate'][py][px] == 2 else 0
            pixels.append((shade, int(bool(shade and Tb['top'][py][px]))))
    runs, k = [], 0
    while k < 32:
        n = 1
        while k + n < 32 and n < 8 and pixels[k + n] == pixels[k]:
            n += 1
        shade, top = pixels[k]
        runs.append(shade << 4 | top << 3 | (n - 1))
        k += n
    return runs, any(shade for shade, _ in pixels), any(top for _, top in pixels)


def drive_cells(Tb, dyn, d):
    """a drive's cells by row: cy, then each cx (bit 7: the address of its runs follows, bit 15:
    some are on the base's top), $ff; $ff at the end; then the runs. Returns the size in bytes"""
    mine = [c for c in dyn if M.owner(*c) == d]
    assert len(mine) <= 85
    lines, runs = [], []
    for cy in sorted({cy for _, cy in mine}):
        lines.append(f'        .byte {cy}')
        for cx in sorted(x for x, y in mine if y == cy):
            encoded, any_static, any_top = static_runs(cx, cy, Tb)
            if not any_static:
                lines.append(f'        .byte {cx}')
                continue
            label = f'r{cy}_{cx}'
            lines.append(f'        .byte {cx} | $80')
            lines.append(f'        .word {label}' + (' | $8000' if any_top else ''))
            runs.append(rows(label, encoded))
        lines.append('        .byte $ff')
    lines.append('        .byte $ff')
    text = '\n'.join(lines) + '\n' + ''.join(runs)
    (OUT / f'kdrive_{d}.inc').write_text(f"; drive {d}'s cells and static runs\n" + text)
    data = [line for line in text.splitlines() if '.byte' in line or '.word' in line]
    return sum(len(line.split(',')) * (2 if '.word' in line else 1) for line in data)


def build(Tb, dyn):
    """the four kernels: where the drives' own data starts, and each kernel's labels"""
    OUT.mkdir(parents=True, exist_ok=True)
    ddata = RAM_END - max(drive_cells(Tb, dyn, d) for d in range(4))
    shared_tables(Tb, dyn, ddata)
    out = []
    for d in range(4):
        defines = {'DRIVEINC': T.quoted(f'kdrive_{d}.inc')}
        folders = [FW / 'include', OUT]
        out.append(T.tass(HERE / 'kernel.s', OUT / f'kernel_{d}.bin', defines, folders, ['-n']))
    return ddata, out
