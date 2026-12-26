"""The flock's flight (parts/flock) in x64sc on four 1581s against the model (flock.py): the model
gets the parameters the C64 works out for each step (host.s params), and every drive must have every
bird where the model has it, at each step. So what the C64 sends reaches the drives as it was meant,
and the drives fly as they should. The run goes through the first formation, and at its end the
birds must stand in its shape (shape()).

tests/flock/dots.py checks the other half: that the C64 shows the birds where the drives have them.

    . .tools/env.sh && python3 tests/flock/flight.py [steps]

x64sc-validated only.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'parts' / 'flock'), str(ROOT / 'tests' / 'flock')]
import shapes
from dots import B, F, Mon

# the model's step before the first parameters (as tests/flock/check_py65.py)
FIRST = [0, 255, 127, 128, 118, 96]


def shape(m, H, K, limit=60):
    """at the end of the next formation: how far the birds are from their points on average (field
    units), and the shape"""
    t0 = time.time()
    while not 232 <= m.mem(H['fnum'], 1)[0] <= 241:  # a formation: steps 128 to 243 of each 256
        if time.time() - t0 > limit:
            raise RuntimeError('no formation')
        m.run(0.02)
    k, (x, y) = m.mem(H['shpi'], 1)[0], m.mem(H['fpar'] + 3, 2)
    px, py = m.mem(K['PX'], F.N, dev='8'), m.mem(K['PY'], F.N, dev='8')
    return sum(
        ((a - x - p[0]) ** 2 + (b - y - p[1]) ** 2) ** 0.5
        for a, b, p in zip(px, py, shapes.SHAPES[k])
    ) / F.N, k


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 226
    prg = B.host({'MUSIC': 0})
    H, K = B.T.syms(B.OUT / 'host.lbl'), B.T.syms(B.OUT / 'kernel.lbl')
    m = Mon(drives={8 + i: '1581' for i in range(4)}, autostart=str(prg), inject=True)
    off, first = 0, ''
    try:
        at = H['command'] + 3  # command's jsr params is over: the next step's parameters are ready
        m.c(f'break c:{at:04x}')
        m.c('x', 60)
        if m.pc() != at:
            sys.exit('FAIL  the flock did not start')
        w = F.World()
        w.step(FIRST)
        was, p = (w.px[:], w.py[:]), list(m.mem(H['fpar'], F.PARAMS))
        for n in range(1, steps):
            w.step(p)
            now = w.px[:], w.py[:]
            m.c('x', 20)
            for d in '8', '9', '10', '11':  # a drive may have started on the step already
                got = list(m.mem(K['PX'], F.N, dev=d)), list(m.mem(K['PY'], F.N, dev=d))
                if got not in (was, now):
                    off += 1
                    first = first or f', the first at step {n} on drive {d}'
            was, p = now, list(m.mem(H['fpar'], F.PARAMS))
        m.c('delete')
        far, k = shape(m, H, K)
    finally:
        m.close()
    print(f"{steps} steps on four drives: {off} not as the model's{first}")
    print(f'the formation (shape {k}): the birds {far:.1f} from their points on average')
    good = not off and far < 6
    print('PASS' if good else 'FAIL')
    sys.exit(not good)


if __name__ == '__main__':
    main()
