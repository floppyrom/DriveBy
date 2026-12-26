"""The end part's kernel (kernel.s) against its model (model.py) in py65, byte for byte.

    python3 parts/end/check_kernel.py [pictures] [--joy]

Writes the tables (ktab.py), assembles the kernel (build/end/kernel.bin, 64tass --nonlinear) and
runs four nodes, one quarter each, on the model's parameters (model.run: the text feeder, the
beat, and with --joy a stick script), pipelined as the job runs them: frame p brings picture p's
parameters (k_begin), sends picture p - 1 (k_frame: its length, then model.unit) and draws
picture p in the waits (k_idle). Prints the drive cycles of k_begin + k_frame (the C64 waits for
them) and of k_idle.
"""

import random
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)
OUT = ROOT / 'build' / 'end'
sys.path[:0] = [str(HERE), str(ROOT / 'tools')]
import demotools as T
import ktab
import model as M
import text as TX

BKEY = 0x5A  # the bus key in the test: every byte xored with it


def build():
    ktab.write(OUT)
    folders = [FW / 'include', OUT, FW / 'src' / 'drive']
    listing = ['-L', str(OUT / 'kernel.lst')]
    return T.tass(HERE / 'kernel.s', OUT / 'kernel.bin', include=folders, flags=['-n', *listing])


class Node:
    def __init__(self, d):
        self.q = MPU()
        r = random.Random(d + 1)  # a drive's RAM holds anything: the kernel may assume nothing
        for a in [*range(0x40, 0x100), *range(0x0382, 0x0900), *range(0x0C00, 0x2000)]:
            self.q.memory[a] = r.randrange(256)
        for a, data in T.ranges(OUT / 'kernel.bin'):
            self.q.memory[a : a + len(data)] = data
        self.q.memory[0x021E] = BKEY
        self.q.memory[0x0910] = 0x60  # WFK_FULL: the core sends the block
        self.call(0x0C00)

    def call(self, addr):
        q = self.q
        q.memory[0x0200:0x0203] = [0x20, addr & 255, addr >> 8]
        q.memory[0x0203] = 0
        q.pc, q.sp, q.p = 0x0200, 0xFF, 0x24
        start = q.processorCycles
        while q.pc != 0x0203:
            q.step()
        return q.processorCycles - start


def joy_script(f):
    if f < 120:
        return 0
    return [0, M.IN_LEFT, M.IN_LEFT | M.IN_HOP, 0, M.IN_RIGHT, M.IN_RIGHT, M.IN_HOP, 0][
        (f - 120) // 69 % 8
    ]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    pictures = int(args[0]) if args else 120
    joy = joy_script if '--joy' in sys.argv else (lambda p: 0)
    lab = build()
    print(f'kernel to ${lab["kend"]:04x}')
    laid = M.layout(TX.LINES)
    text = M.Text(M.lead(laid))
    nodes = [Node(d) for d in range(4)]
    bad, cyc, icyc, worst = 0, [], [], (0, None)
    last = None
    for p, S, par, st, ring in M.run(laid, pictures, joy=joy):
        S16 = S & 0xFFFF
        assert par[0] == S16 & 255
        if last is None:  # frame 0: an empty picture (at rest)
            want = [bytes(M.NT[Q][M.ROUND]) for Q in range(4)]
        else:
            want = [M.unit(Q, last[1], last[0], text) for Q in range(4)]
        for d, node in enumerate(nodes):
            m = node.q.memory
            m[0x20 : 0x20 + M.NPAR] = par
            m[0x30], m[0x31] = p & 255, p >> 8
            m[0x32], m[0x33] = d, 1
            m[0x04:0x08] = [0, 3, 0, 0]
            m[0x3D] = 4  # the plan: one block a node, in slot order
            m[0x0240:0x0244] = [0, 1, 2, 3]
            c = node.call(0x0C06) + node.call(0x0C03)
            cyc.append(c)
            if c > worst[0]:
                worst = (c, (p, d))
            plen = list(m[0x0220:0x0224])
            assert plen == [1 + len(w) for w in want], (plen, [len(w) for w in want])
            got = bytes(b ^ BKEY for b in m[0x0300 : 0x0300 + plen[d]])
            assert got[0] == len(want[d]), got[0]
            got = got[1:]
            icyc.append(node.call(lab['k_idle']))
            if got != want[d]:
                bad += 1
                if bad <= 4:
                    k = next(
                        (i for i in range(min(len(got), len(want[d]))) if got[i] != want[d][i]),
                        min(len(got), len(want[d])),
                    )
                    print(
                        f'picture {p} quarter {d}: first difference at {k} of {len(want[d])} ({len(got)} got);'
                        f' jelly {st} S {S}'
                    )
                    print('  model ', want[d][max(0, k - 6) : k + 10].hex(' '))
                    print('  kernel', got[max(0, k - 6) : k + 10].hex(' '))
        last = (S, st)
        if p % 20 == 0:
            print(p, st, max(cyc[-4:]), max(icyc[-4:]), flush=True)
    print(
        f'{pictures} pictures x 4 quarters, {bad} wrong; k_begin + k_frame {min(cyc)}-{max(cyc)} drive cycles,'
        f' mean {sum(cyc) / len(cyc):.0f}; worst at {worst[1]}; k_idle {min(icyc)}-{max(icyc)}, mean'
        f' {sum(icyc) / len(icyc):.0f}, the slowest of four a picture {sum(max(icyc[k : k + 4]) for k in range(0, len(icyc), 4)) * 4 / len(icyc):.0f}'
    )
    print('PASS' if not bad else 'FAIL')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
