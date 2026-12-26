"""First sunset's dusk (parts/flock/dusk.s) in x64sc on four 1581s against its model
(parts/flock/dusk.py), with the birds in the sky: at stops through the whole of it, between two
ticks, the C64's thresholds, rows, sun and stars must be the model's after as many ticks, and the
bitmap without the dots, and the screen's colours, what the model paints of them. It must be over by
the time the birds have formed the heart.

    . .tools/env.sh && python3 tests/flock/dusk_sky.py

x64sc-validated only.
"""

import sys

from dots import B, D, Mon, left

STOPS = [30, 60, 90, 130, 180, 230, 280, 330, 380, 430, 480, 530, 580, 620, 660, 700]  # steps


def main():
    prg = B.host()
    H = B.T.syms(B.OUT / 'host.lbl')
    m = Mon(drives={8 + i: '1581' for i in range(4)}, autostart=str(prg), inject=True)
    good, over = True, None

    def word(at):
        return int.from_bytes(m.mem(at, 2), 'little')

    try:
        for stop in STOPS:
            while word(0x0342) < stop:
                m.run(0.05)
                if m.mem(0x0348, 1)[0] == 0xEE:
                    sys.exit('FAIL  the flock did not start')
            rest, t, same = left(m, H)
            done = D.Sky()
            while done.t < t:
                done.tick()
            step, late = word(0x0342), m.mem(H['dk_due'], 1)[0]
            if done.over() and over is None:
                over = step
            good &= same and not rest
            print(
                f'step {step}: tick {t}, {late} waiting; {"the model" if same else "NOT the model"}, {len(rest)} bytes off {" ".join(rest[:8])}',
                flush=True,
            )
    finally:
        m.close()
    good &= over is not None and over <= 740
    print(
        f'the sun is down and the stars are out by step {over}' if over else 'the dusk is not over'
    )
    print('PASS' if good else 'FAIL')
    sys.exit(not good)


if __name__ == '__main__':
    main()
