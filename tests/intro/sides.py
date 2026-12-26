"""The starting grid's test whether the drives run side by side (parts/intro/sides.s) in x64sc, from
disk 1: the test again and again, each time sent to the drives at another pace and started on
another line of the picture. In VICE 3.11, which tools/setup.sh builds, it must pass every time.

    . .tools/env.sh && python3 tests/intro/sides.py [--times N] [--old X64SC]

--old: with that x64sc, one from before VICE 3.11: it must fail every time, and the demo stays on
the grid with the line that says what to do. --shots DIR keeps the screens."""

import argparse
import os
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tests'), str(ROOT / 'tools')]
import demotools as T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--times', type=int, default=60)
    ap.add_argument('--old')
    ap.add_argument('--shots', type=Path)
    a = ap.parse_args()
    if a.old:
        os.environ['X64SC'] = a.old
    import sidmodel
    from mon import Mon

    L = T.syms(ROOT / 'build/phoenix/sides.lbl')
    G = T.syms(ROOT / 'build/driveby/driveby_intro.lbl')
    disk = [
        str(ROOT / 'build' / f)
        for f in ('sand/sand_08.d81', 'phoenix/disk2.d81', 'phoenix/disk3.d81')
    ]
    m = Mon(
        drives={d: '1581' for d in range(8, 12)},
        disks=dict(zip((8, 9, 10), disk)),
        autostart=disk[0],
        extra=sidmodel.args(),
    )
    rnd, passed, places, ok = random.Random(3), 0, set(), True

    def stop(limit=60):
        """on to the next breakpoint; the registers"""
        m.c('x', limit)
        q = re.findall(r'\.;([0-9a-f]{4}) .*?([01]{8}) (\d+)', m.c('r', 3), re.I)[-1]
        return int(q[0], 16), q[1], int(q[2])

    try:
        t = time.time()  # the load, the sand, the speech
        m.c(f'break {L["sd_test"]:04x}')  # other parts run here before
        while stop(200)[0] and (
            m.mem(G['intro_stage'], 1)[0] != 0x31 or m.mem(L['sides'], 3)[0] != 0x8E
        ):
            if time.time() - t > 200:
                sys.exit('the grid did not come to the test')
        m.c('r pc = %04x' % L['sd_again'])
        m.c(f'break {L["sd_judge"]:04x}')
        m.c(f'break {L["sd_sent"]:04x}')
        n = 0
        while n < a.times:
            pc, flags, line = stop()
            if pc == L['sd_test']:
                (
                    m.c(f'> {L["sd_pace"] + 1:04x} {rnd.randrange(8, 40):02x}'),
                    m.c(f'> {L["sd_row"] + 1:04x} {rnd.randrange(110, 190):02x}'),
                )
            elif pc == L['sd_sent']:
                places.add(line)
            elif pc == L['sd_judge']:
                n += 1
                good = flags[6] == '1'  # N V - B D I Z C
                passed += good
                if good != (not a.old):
                    ok = False
                m.c('r pc = %04x' % L['sd_again'])  # once more, whatever it said
        m.c('delete')
        print(
            f'{a.times} tests, started on {len(places)} different lines of the picture: {passed} passed, {a.times - passed} failed'
        )
        for k in range(12):
            m.run(1.5)
            if a.shots:
                a.shots.mkdir(parents=True, exist_ok=True)
                m.c(f'screenshot "{a.shots / f"sides{k:02d}.bmp"}" 0', 2)
        there = m.mem(G['intro_stage'], 1)[0] == 0x31 and m.mem(L['sides'], 3)[0] == 0x8E
        print(
            'the demo',
            f'stays on the grid, the line of text {m.mem(G["vs_cur"], 1)[0]}'
            if there
            else 'goes on',
        )
        ok &= there == bool(a.old)
    finally:
        m.close()
    print('PASS' if ok else 'FAIL')
    sys.exit(not ok)


if __name__ == '__main__':
    main()
