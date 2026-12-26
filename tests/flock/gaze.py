"""The aliens' eyes in the flock (parts/flock/host.s gaze) against the model (backdrop.py look). In
py65: the pupils of each alien for hawks all over the field, one after the other, and the cycles.
Then in x64sc on four 1581s, the hawk flying by itself: the pupils where it is, and nothing left
behind in the eyes by them or by the birds that cross them.

    . .tools/env.sh && python3 tests/flock/gaze.py [looks]

x64sc-validated only.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT / 'parts' / 'flock'),
    str(ROOT / 'tests' / 'flock'),
    str(ROOT / 'wulf64' / 'tools'),
]
import backdrop as D
import build as B
from mon import Mon
from mpu6502x import MPU

BITMAP = 0xE000


def cells(k, look):
    """alien k's two eye cells (16 bytes), the pupils in them as look gives them"""
    at, left, right, _ = D.eyes()[k]
    out = bytearray(D.bitmap()[at : at + 16])
    for pupils in (D.UP, look):  # the bitmap's out, these in
        for n, white in enumerate((left, right)):
            for r in (1 + pupils[0], 2 + pupils[0]):
                out[8 * n + r] ^= white >> 2 * pupils[1 + n]
    return bytes(out)


def py65(prg, H):
    d = prg.read_bytes()
    m = MPU()
    at = d[0] | d[1] << 8
    m.memory[at : at + len(d) - 2] = d[2:]
    m.memory[BITMAP : BITMAP + 8000] = D.bitmap()
    bad, worst, total, n = 0, 0, 0, 0
    for hx in range(0, 256, 3):
        for hy in range(8, 219, 5):
            for k in range(4):
                m.memory[H['hawkx']], m.memory[H['hawky']], m.memory[H['phase']] = hx, hy, k
                m.sp, m.pc = 0xFD, H['gaze']
                m.memory[0x1FE] = m.memory[0x1FF] = 0xFF
                t = m.processorCycles
                while m.pc != 0:
                    m.step()
                t = m.processorCycles - t
                worst, total, n = max(worst, t), total + t, n + 1
                a = BITMAP + D.eyes()[k][0]
                bad += bytes(m.memory[a : a + 16]) != cells(k, D.look(k, hx, hy))
    print(
        f'py65: {n} looks, {bad} wrong; {total / n:.0f} cycles on average, {worst} at most',
        flush=True,
    )
    return not bad


def x64sc(prg, H, looks):
    m = Mon(drives={8 + i: '1581' for i in range(4)}, autostart=str(prg), inject=True)
    wrong, clean, seen = 0, [[] for _ in range(4)], set()
    try:
        for _ in range(200):
            m.run(0.5)
            r = m.mem(0x0340, 12)
            if r[8] == 0xEE:
                sys.exit(f'FAILED: error {r[9]}')
            if 40 <= r[2] | r[3] << 8 < 0x8000:
                break
        m.c(f'break {H["pf_nd"]:04x}')
        for i in range(looks):
            m.c('x', 10)
            if m.pc() != H['pf_nd']:
                sys.exit('the part does not come to pf_nd')
            k = m.mem(H['phase'], 1)[0]
            if k < 4:
                hawk = m.mem(H['hawkx'], 2)
                look = D.look(k, *hawk)
                seen.add(look)
                wrong += m.mem(H['GZS'] + k, 1)[0] != 1 + look[0] | look[1] << 7 | look[2] << 6
                # not: a bird there now
                clean[k].append(m.mem(BITMAP + D.eyes()[k][0], 16) == cells(k, look))
            if i % 5 == 4:  # on to another place
                m.c('delete')
                m.run(0.25)
                m.c(f'break {H["pf_nd"]:04x}')
    finally:
        m.close()
    n = sum(map(len, clean))
    good = not wrong and all(c and any(c[-6:]) for c in clean) and sum(map(sum, clean)) > 0.7 * n
    print(
        f'x64sc: {n} looks, {wrong} wrong, {len(seen)} different; eyes with no bird in them {sum(map(sum, clean))}, '
        f'in the last looks {[sum(c[-6:]) for c in clean]}',
        flush=True,
    )
    return good


if __name__ == '__main__':
    prg = B.host()
    H = B.T.syms(B.OUT / 'host.lbl')
    good = py65(prg, H)
    good &= x64sc(prg, H, int(sys.argv[1]) if len(sys.argv) > 1 else 200)
    print('PASS' if good else 'FAIL')
    sys.exit(0 if good else 1)
