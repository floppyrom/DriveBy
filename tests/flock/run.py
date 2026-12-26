"""First sunset (parts/flock) in x64sc on four 1581s: its frames and steps a second, screenshots.

    . .tools/env.sh && python3 tests/flock/run.py [--seconds 20] [--shots 3] [-D NAME=VALUE ...]

-D: defines for host.s (MUSIC=0: silent). The screenshots go to build/flock/shot-N.png.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'parts' / 'flock'), str(ROOT / 'wulf64' / 'tools')]
import build as B
from mon import Mon

RES = 0x0340  # host.s: its counters, 16 bits each; +8 $ee: a failure, its code at +9
COUNTERS = {'shown': 0, 'steps': 2, 'waited': 4, 'frames': 6}


def counters(m):
    data = m.mem(RES, 12)
    if data[8] == 0xEE:
        sys.exit(f'FAIL: error {data[9]}')
    return {name: data[at] | data[at + 1] << 8 for name, at in COUNTERS.items()}


def main():
    options = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    options.add_argument('--seconds', type=float, default=20)
    options.add_argument('--shots', type=int, default=3)
    options.add_argument('-D', dest='defines', action='append', default=[])
    args = options.parse_args()
    program = B.host(dict(define.split('=') for define in args.defines))
    m = Mon(drives={d: '1581' for d in range(8, 12)}, autostart=str(program), inject=True)
    try:
        for _ in range(300):
            m.run(0.5)
            if counters(m)['steps'] >= 4:
                break
        else:
            sys.exit('FAIL: no steps')
        before = counters(m)
        for i in range(args.shots):
            m.run(args.seconds / args.shots)
            shot = B.OUT / f'shot-{i}.bmp'
            m.c(f'screenshot "{shot}" 0', 1.0)
            with Image.open(shot) as picture:
                picture.save(shot.with_suffix('.png'))
        after = counters(m)
    finally:
        m.close()
    n = {name: (after[name] - before[name]) & 0xFFFF for name in COUNTERS}
    shown, steps = (50 * n[name] / max(n['frames'], 1) for name in ('shown', 'steps'))
    print(
        f'{shown:.2f} frames and {steps:.2f} steps a second in {n["frames"]} PAL frames, '
        f'{n["waited"]} of them waited for a step'
    )
    good = shown >= 48 and steps >= 9.7
    print('PASS' if good else 'FAIL')
    sys.exit(not good)


if __name__ == '__main__':
    main()
