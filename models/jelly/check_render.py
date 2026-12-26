"""rend.s against draw.py in py65: a drawing drive's unit byte for byte, every frame of the script
(or of a random stick), and the 6502 cycles it takes. With most, a smaller unit: restores wait.

    python3 models/jelly/check_render.py [frames] [drive: 0, 1] [seed (0: the script)] [most]
"""

import random
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools')]
import demotools as T
import draw as D
import model as M

OUT = HERE.parents[1] / 'build' / 'jelly'
# the work area (parts/jelly/rendk.s places the same): WD, WS a page each
WORK = """
        .align 256
WD      .fill 256
WS      .fill 256
OB      .fill 66
SFX     .fill 64
SFY     .fill 64
EAN     .fill 64
NSL     .fill 75
NSE     .fill 75
KX      = KY + 6
HIST    .fill 300
CL      .fill 50
CE      .fill 50
BXL     .fill 4
BXR     .fill 4
BXT     .fill 4
BXB     .fill 4
        .align 256
OUT     .fill 256
PCX     .fill 6
PCY     = PCX + 1
OWN0    .fill 1
pvalid  .fill 1
"""


def source(tables):
    out = []
    for name, v in tables.items():
        if len(v) == 256:
            out.append('        .align 256')
        out.append(name)
        out += [
            '        .byte ' + ', '.join(str(x & 255) for x in v[i : i + 16])
            for i in range(0, len(v), 16)
        ]
    return '\n'.join(out) + '\n'


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    test, out = OUT / 'rend_test.s', OUT / 'rend.bin'
    head = ['        .cpu "6502"', 'ZB = $40', f'OUTMAX = {D.OUTMAX}', '        * = $1000']
    code = [f'        .include {T.quoted(HERE / "rend.s")}', '        #dr_initm', '']
    test.write_text('\n'.join(head + code) + source(D.tables()) + WORK)
    labels = T.tass(test, out, flags=['-b', '-L', str(OUT / 'rend.lst')])
    return out.read_bytes(), labels


class Machine:
    """a drawing drive's rend.s"""

    def __init__(self, code, lab, own0):
        self.lab, self.mem = lab, [0x55] * 65536
        self.mem[0x1000 : 0x1000 + len(code)] = code
        self.mem[lab['OWN0']] = 2 * own0
        self.cpu = MPU(memory=self.mem)
        self.call('dr_init')

    def call(self, name):
        m, a = self.cpu, self.lab[name]
        self.mem[0x0FF0:0x0FF3] = [0x20, a & 255, a >> 8]
        m.pc, m.sp, c = 0x0FF0, 0xFF, m.processorCycles
        while m.pc != 0x0FF3:
            m.step()
        return m.processorCycles - c

    def unit(self, outlines):
        ob = self.lab['OB']
        for k, o in enumerate(outlines):
            for p, (xb, y) in enumerate(o):
                self.mem[ob + 16 * k + p], self.mem[ob + 16 * k + 8 + p] = xb, y
        c = self.call('draw')
        return self.mem[self.lab['OUT'] : self.lab['OUT'] + self.mem[self.lab['on']]], c


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    own0 = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    D.OUTMAX = int(sys.argv[4]) if len(sys.argv) > 4 else D.OUTMAX
    code, lab = build()
    drive, ref = Machine(code, lab, own0), D.Drive(own0)
    w, pad, rnd, s = M.World(), M.Pad(), random.Random(seed), 0
    bad, cyc, size = 0, [], 0
    for f in range(1, frames + 1):
        if seed and f % 7 == 0:
            s = rnd.choice([0, 0, 4, 8, 4, 8, 16, 20, 24, 1, 5, 9])
        w.frame(f, pad.step(f, s) if f > 1 else (0, 0))
        want = ref.unit(w.outlines)
        got, c = drive.unit(w.outlines)
        cyc.append(c)
        size = max(size, len(want))
        if got != want:
            bad += 1
            if bad <= 3:
                i = next(
                    (i for i in range(min(len(got), len(want))) if got[i] != want[i]),
                    min(len(got), len(want)),
                )
                print(
                    f'frame {f}: {len(got)} bytes against {len(want)}, first difference at {i}:\n'
                    f'  got  {got[max(0, i - 6) : i + 12]}\n  want {want[max(0, i - 6) : i + 12]}'
                )
            if bad > 8:
                break
    print(
        ('PASS' if not bad else 'FAIL')
        + f' {len(cyc)} frames, {bad} units wrong (at most {size} bytes); {min(cyc)}-{max(cyc)} cycles, '
        f'{sum(cyc) / len(cyc):.0f} on average'
    )
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
