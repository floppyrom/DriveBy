"""The flock's interrupts (parts/flock/host.s) in x64sc on four 1581s, with the tune:

- the write that opens the borders ($d011 to 24 rows, iopen) must land in lines 248-250 of every
  frame (in line 247 or from 251 on the border closes for a frame), the caption's ($d016, icapt)
  in line 243, or in line 244 before its first letter's pixels (column 2 or later: cycle 18);
- the half of the sprite birds' entries on the screen must not change from L_SKY to L_CAPT
  (the lines of its events, its sprites, its start places: what prep writes for the next step; the
  places build moves are not compared).

    . .tools/env.sh && python3 tests/flock/irq.py [SECONDS] [--frames N]

SECONDS of the monitor's time (about 70 frames each) for the first check, N frames for the second.
x64sc-validated only.
"""

import argparse
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'wulf64' / 'tools'))
sys.path.insert(0, str(ROOT / 'parts' / 'flock'))
import build as B
from mon import Mon


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('seconds', nargs='?', type=float, default=15)
    ap.add_argument('--frames', type=int, default=150)
    a = ap.parse_args()
    prg = B.host({})
    H = B.T.syms(B.OUT / 'host.lbl')
    code = [
        (int(l[1:5], 16), l) for l in open(B.OUT / 'host.lst') if re.match(r'\.[0-9a-f]{4}\s', l)
    ]

    def at(text, label):
        return next(p for p, l in code if p >= H[label] and text in l)

    marks = {at('sta $d011', 'iopen'): 'borders', at('sty $d016', 'capsp'): 'caption'}
    log = B.OUT / 'irq.log'
    log.unlink(missing_ok=True)
    m = Mon(drives={8 + i: '1581' for i in range(4)}, autostart=str(prg), inject=True)
    try:
        while True:
            m.run(0.5)
            r = m.mem(0x0340, 12)
            if r[8] == 0xEE:
                sys.exit(f'FAILED: error {r[9]}')
            if r[2] | r[3] << 8 >= 6:
                break
        half = H['EHALF']
        shown = ['E_LINE', 'E_S2', 'E_SPR', 'E_BIT', 'E_P0XL', 'E_P0YL', 'E_PB', 'E_SB']

        def stop(label):
            m.c(f'break {H[label]:04x}')
            m.c('x', 10)
            if m.pc() != H[label]:
                raise RuntimeError(f'did not reach {label}')
            m.c('delete')

        def entries():
            f = m.mem(H['front'], 1)[0]
            return f, [m.mem(H[e] + f, half) for e in shown]

        changed = 0
        for k in range(a.frames):
            stop('isky')
            f0, e0 = entries()
            n = e0[0].index(255) if 255 in e0[0] else half  # to its end
            stop('icapt')
            f1, e1 = entries()
            changed += f0 != f1 or any(x[:n] != y[:n] for x, y in zip(e0, e1))
        for p in marks:
            m.c(f'trace exec c:{p:04x}')
        m.c(f'logname "{log}"')
        m.c('log on')
        m.run(a.seconds)
    finally:
        m.close()
    lines = {'borders': collections.Counter(), 'caption': collections.Counter()}
    odd = 0
    for l in open(log, errors='replace'):
        g = re.search(r'\(Trace\s+exec ([0-9a-f]{4})\)\s+(\d+)/\$\w+,\s*(\d+)', l)
        if g and int(g[1], 16) in marks:
            # the write: the 4th cycle
            k, line, cycle = marks[int(g[1], 16)], int(g[2]), int(g[3]) + 3
            lines[k][line] += 1
            odd += not (
                248 <= line <= 250 if k == 'borders' else line == 243 or line == 244 and cycle < 18
            )
    for k, c in lines.items():
        print(f'{k}: ' + ', '.join(f'{n} in line {x}' for x, n in sorted(c.items())))
    print(
        f'{odd} writes out of place; {changed} of {a.frames} frames with their entries changed while shown'
    )
    ok = odd == 0 and changed == 0 and min(sum(c.values()) for c in lines.values()) > 100
    print('PASS' if ok else 'FAIL')
    sys.exit(not ok)


if __name__ == '__main__':
    main()
