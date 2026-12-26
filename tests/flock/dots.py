"""The flock's dots (parts/flock/host.s) in x64sc on four 1581s against the drives: at the start of
a commit every quarter of the dots has drawn the shown step, and the next step's moves are in RAW.
The drives go one step further with the next command (their exchange), whose moves are in RAW at the
command after. So for every bird its dot's place at a commit (its code's x and y, B_X and B_Y) plus
those two moves must be its place in drive 8 (PX, PY), which holds every bird. Birds shown as
sprites skip their dot's code; commit moves their place (integ), so theirs lacks the shown step's
move (BUF) as well. The dots make long moves in two halves or whole, as the time allows (host.s
how): their places at a commit are the same. At the end every dot is taken out of the bitmap: the
picture must be left, with the sky as dark as the model's (parts/flock/dusk.py) at that tick.

    . .tools/env.sh && python3 tests/flock/dots.py [commits] [--after STEPS]

MON_RAMFILL (wulf64/tools/mon.py) fills the C64's RAM at power-on: a dot that leans on memory it
never wrote shows. x64sc-validated only."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)
sys.path.insert(0, str(FW / 'tools'))
sys.path.insert(0, str(ROOT / 'parts' / 'flock'))
import backdrop
import build as B
import dusk as D
import flock as F
from mon import Mon


def compare(m, H, K, commits):
    """the flock running in m (host.s's labels H, kernel.s's K): (bird places off the drives', of
    sprite birds with integ's move still to come, checked) over the commits"""
    bs = B.B_SIZE
    bad, sprites, checked = 0, 0, 0

    def stop_at(label):
        addr = H[label]
        m.c(f'break {addr:04x}')
        m.c('x', 10)
        if m.pc() != addr:
            raise RuntimeError(f'did not reach {label} at ${addr:04x}')
        m.c('delete')

    def page(at):  # the step to prepare: RAW or RAW2 (rawpg sets rw0's operand)
        raw = m.mem(m.mem(H['rw0'] + 2, 1)[0] << 8, 4 * F.BLOCK)
        return [raw[i] for i in at]

    for k in range(commits):
        stop_at('commit')
        img = m.mem(B.PLOT, F.N * bs)
        cx = [img[b * bs + H['B_X']] for b in range(F.N)]
        cy = [img[b * bs + H['B_Y']] for b in range(F.N)]
        at = [b // F.BPN * F.BLOCK + b % F.BPN for b in range(F.N)]
        mv = page(at)
        dot = m.mem(H['DOT'], F.N)
        buf = [m.mem(H['BUF'], 4 * F.BLOCK)[a] for a in at]
        stop_at('command')
        mv2 = page(at)
        px, py = m.mem(K['PX'], F.N, dev='8'), m.mem(K['PY'], F.N, dev='8')
        dx, dy = lambda v: (v & 15) - 8, lambda v: (v >> 4) - 8
        for b in range(F.N):
            ex, ey = (cx[b] + dx(mv[b]) + dx(mv2[b])) & 255, (cy[b] + dy(mv[b]) + dy(mv2[b])) & 255
            if dot[b] != 1:  # a sprite bird: integ's move is still to come
                ex, ey, sprites = (ex + dx(buf[b])) & 255, (ey + dy(buf[b])) & 255, sprites + 1
            ok = (ex, ey) == (px[b], py[b])
            if not ok:
                bad += 1
                if bad <= 8:
                    print(
                        f'commit {k} bird {b}: dot ({cx[b]}, {cy[b]}) and two moves'
                        f' = ({ex}, {ey}), the drives ({px[b]}, {py[b]}){"" if dot[b] == 1 else " (a sprite)"}'
                    )
            checked += 1
    return bad, sprites, checked


def sky(m, H):
    """the dusk between two ticks (parts/flock/dusk.py): its tick, whether the C64's state is the
    model's there, and what the bitmap and the screen must be"""

    def at(n, k=1):
        return m.mem(H[n], k)

    line, rowb = list(at('LINE', 64)), [v - 256 if v > 127 else v for v in at('ROWB', 19)]
    t, sun, stars = at('dk_t')[0], at('dk_c')[0], at('dk_s')[0]
    want = D.Sky()
    while want.t < t:
        want.tick()
    same = (line, rowb, sun, stars, list(at('DONE', 19))) == (
        want.line,
        want.rowb,
        want.sun,
        want.stars,
        want.done,
    )
    return t, same, *D.picture(line, rowb, sun, stars)


def left(m, H):
    """at a commit between two ticks of the dusk, every dot taken out of the bitmap (its code's
    place and mask): the bytes that are not the sky's then, but for the caption's row and the
    aliens' eyes (host.s gaze); the screen's too (a star may have any of its colours). And the tick,
    and whether the dusk is the model's"""
    for _ in range(400):
        m.c(f'break {H["commit"]:04x}'), m.c('x', 10), m.c('delete')
        if m.mem(H['dk_m'], 1)[0] & 0x80:
            break
    t, same, was, col = sky(m, H)
    bs = B.B_SIZE
    img, dot = m.mem(B.PLOT, F.N * bs), m.mem(H['DOT'], F.N)
    now = bytearray(m.mem(0xE000, 24 * 320))
    for b in range(F.N):
        at = b * bs + H['B_BT']
        a = img[at + 1] | img[at + 2] << 8
        if dot[b] and 0xE000 <= a < 0xE000 + len(now):
            now[a - 0xE000] ^= img[at + 4]
    eyes = {e[0] + 8 * c + k for e in backdrop.eyes() for c in range(2) for k in range(8)}
    stars = {(y >> 3) * 40 + (x >> 2) for x, y in D.STARS}
    scr = m.mem(0xCC00, 24 * 40)

    def ok(i):
        return (
            scr[i] == col[i]
            or i in stars
            and scr[i] >> 4 == D.COLOURS[0]
            and scr[i] & 15 in D.TWINKLE
        )

    return (
        (
            [f'${0xE000 + i:04x}' for i in range(len(now)) if now[i] != was[i] and i not in eyes]
            + [f'${0xCC00 + i:04x}' for i in range(24 * 40) if not ok(i)]
        ),
        t,
        same,
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('commits', nargs='?', type=int, default=20)
    ap.add_argument('--after', type=int, default=40)
    a = ap.parse_args()
    prg = B.host({'MUSIC': 0})
    H, K = B.T.syms(B.OUT / 'host.lbl'), B.T.syms(B.OUT / 'kernel.lbl')
    m = Mon(drives={8 + i: '1581' for i in range(4)}, autostart=str(prg), inject=True)
    try:
        while True:
            m.run(0.5)
            r = m.mem(0x0340, 12)
            if r[8] == 0xEE:
                sys.exit(f'FAILED: error {r[9]}')
            if (r[2] | r[3] << 8) >= a.after:
                break
        bad, sprites, checked = compare(m, H, K, a.commits)
        rest, tick, same = left(m, H)
    finally:
        m.close()
    print(
        f"{a.commits} commits, {checked} bird places: {bad} off the drives' "
        f'({sprites} of sprite birds)'
    )
    print(
        f'without its dots the picture is {"" if not rest else "NOT "}the sky at tick {tick} of its dusk{"" if same else ", which is NOT the model" + chr(39) + "s"} {" ".join(rest[:16])}'
    )
    good = not bad and not rest and same
    print('PASS' if good else 'FAIL')
    sys.exit(not good)


if __name__ == '__main__':
    main()
