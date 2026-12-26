"""sandk.s against model.py in py65: the boot screen's grains (as wf_bcast puts them), every step's
bytes compared, the drive's cycles a step. Builds sandk.s first.

    . .tools/env.sh && python3 parts/intro/sand/check.py [steps]
"""

import random
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)
OUT = ROOT / 'build' / 'sand'
sys.path[:0] = [str(HERE), str(ROOT / 'tools')]
import demotools as T
import model as M


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    return T.tass(HERE / 'sandk.s', OUT / 'sandk.bin', include=FW / 'include', flags=['-n'])


def grain_blocks(screen, lab):
    """what the C64 sends with wf_bcast: (address, bytes): their count (word)
    and the grains' columns and rows"""
    g = M.grains(screen)
    return [
        (lab['HDR'], bytes([len(g) & 255, len(g) >> 8])),
        (lab['GX'], bytes(x for x, _ in g)),
        (lab['GY'], bytes(y for _, y in g)),
    ]


class Drive:
    def __init__(self, lab, seed=1):
        self.q = MPU()
        r = random.Random(seed)
        for a in [
            *range(0x40, 0x100),
            *range(0x0382, 0x0500),
            *range(0x0500, 0x0900),
            *range(0x0C00, 0x2000),
        ]:
            self.q.memory[a] = r.randrange(256)
        data, i = (OUT / 'sandk.bin').read_bytes(), 0
        while data[i] | data[i + 1]:
            n, a = data[i] | data[i + 1] << 8, data[i + 2] | data[i + 3] << 8
            self.q.memory[a : a + n] = data[i + 4 : i + 4 + n]
            i += 4 + n
        self.lab = lab

    def call(self, addr):
        q = self.q
        q.memory[0x0200:0x0203] = [0x20, addr & 255, addr >> 8]
        q.memory[0x0203] = 0
        q.pc, q.sp, q.p = 0x0200, 0xFB, 0x24
        c0 = q.processorCycles
        while q.pc != 0x0203:
            q.step()
        return q.processorCycles - c0


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 900
    lab = build()
    scr = M.boot_screen()
    d = Drive(lab)
    d.call(0x0C00)  # k_init (wf_kernel)
    for a, blk in grain_blocks(scr, lab):  # wf_bcast
        d.q.memory[a : a + len(blk)] = blk
    s = M.Sand(scr)
    bad, cyc, first = 0, [], None
    for t in range(steps):
        c = d.call(0x0C06) + d.call(0x0C03)  # k_begin, k_frame
        n = d.q.memory[0x0500]
        got = list(d.q.memory[0x0501 : 0x0501 + n])
        want = s.step()
        cyc.append(c)
        if got != want:
            bad += 1
            if first is None:
                first = t
                k = next(
                    (i for i in range(min(len(got), len(want))) if got[i] != want[i]),
                    min(len(got), len(want)),
                )
                print(f'step {t}: first difference at byte {k} of {len(want)} (kernel {len(got)})')
                print('  model ', want[max(0, k - 6) : k + 8])
                print('  kernel', got[max(0, k - 6) : k + 8])
        if not s.left():
            break
    print(
        f'{t + 1} steps, {bad} differ; drive cycles a step: first {cyc[0]}, then max {max(cyc[1:])}, '
        f'mean {sum(cyc[1:]) // max(len(cyc) - 1, 1)}; grains left {s.left()}'
    )
    good = not bad and (steps < 900 or not s.left())
    print('PASS' if good else 'FAIL')
    sys.exit(not good)


if __name__ == '__main__':
    main()
