"""The flock kernel (parts/flock/kernel.s) in py65 against parts/flock/flock.py.

    python3 tests/flock/check_py65.py [FRAMES]

Four memory images, one per node (slot 0-3): k_init once, then every frame k_begin and k_frame with
the frame's parameters (the model's hawk and roost; a formation of each shape and strikes on the
flock, params() below), then k_idle (the next step). The in-frame exchange (xchg81.inc xchg) is
played here: every node runs up to its call, then each one's bytes go to the others. Every block for
the C64 is compared with the model's. Cycles are 6502 cycles of k_idle (the step) and of k_begin and
k_frame (the exchange, by its rate of 109 cycles a byte; every bird moved; the sprite birds' list;
the block); a 1581 runs them at 2 MHz. Each node starts with random bytes in its 8 KB of RAM.
"""

import random
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'parts' / 'flock'))
import build as B
import flock as F
import shapes

EMIT, PARAM, SLOT = 0x0900, 0x20, 0x37


class CPU(MPU):
    """py65's 6502 with the two undocumented opcodes of the kernel: anc #n (and, C = bit 7) and alr
    #n (and, lsr a)"""

    instruct, cycletime = MPU.instruct[:], MPU.cycletime[:]
    extracycles, disassemble = MPU.extracycles[:], MPU.disassemble[:]

    def anc(self):
        self.a &= self.ByteAt(self.pc)
        self.pc += 1
        self.FlagsNZ(self.a)
        self.p = self.p & ~self.CARRY | self.a >> 7

    def alr(self):
        v = self.a & self.ByteAt(self.pc)
        self.pc += 1
        self.a = v >> 1
        self.FlagsNZ(self.a)
        self.p = self.p & ~self.CARRY | v & 1


CPU.instruct[0x0B], CPU.instruct[0x4B] = CPU.anc, CPU.alr
CPU.cycletime[0x0B] = CPU.cycletime[0x4B] = 2


def params(t):
    """the frame's parameters at frame t: the model's path; each 256 frames a shape (in turn)
    streamed from its start (a point a frame) and its formation from frame 130 to 230 with a
    depth offset that swings; a strike every 70 frames with the hawk crossing the roost for its
    first 4"""
    hawk, roost = F.path(t)
    mode = 0
    if 130 <= t % 256 < 230:
        mode |= 128
        roost = (128, 100, roost[2])
    g = t % 70 - 25
    if 0 <= g < F.GMAX:
        mode |= g + 1
        if g < 4:
            hawk = (roost[0] - 10 + 6 * g, roost[1] - 8 + 4 * g, 50)
    sh = shapes.SHAPES[(t // 256) % len(shapes.SHAPES)]
    k = t % (F.N // 2)
    zoff = (t * 5) % 61 - 40
    return (
        list(hawk)
        + list(roost)
        + [mode, zoff & 255, k]
        + [v & 255 for v in sh[k] + sh[k + F.N // 2]]
    )


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    binf = B.kernel()
    lab = B.T.syms(binf.with_suffix('.lbl'))
    data = binf.read_bytes()
    org = data[0] | data[1] << 8
    nodes = []
    for s in range(F.NODES):
        mem = ObservableMemory()
        rnd = random.Random(s)  # the part before leaves anything in a drive's RAM
        for i in range(0x2000):
            mem[i] = rnd.randrange(256)
        for i, b in enumerate(data[2:]):
            mem[org + i] = b
        # wfn_emit: the byte into $c000 + the count at $c100
        stub = [
            0x8E, 0x01, 0xC1, 0xAE, 0x00, 0xC1, 0x9D, 0x00, 0xC0, 0xEE, 0x00, 0xC1, 0xAE, 0x01,
            0xC1, 0x60,
        ]  # fmt: skip
        for i, b in enumerate(stub):
            mem[EMIT + i] = b
        mem[SLOT] = s
        mem[lab['wfn_bkey']] = 0  # the framework's: the bytes as they are
        nodes.append((CPU(memory=mem), mem))

    def start(m, mem, addr):
        mem[0xFFF0], mem[0xFFF1], mem[0xFFF2], mem[0xFFF3] = 0x20, addr & 255, addr >> 8, 0xEA
        m.pc, m.sp = 0xFFF0, 0xFF

    def run(m, stop=None, limit=3_000_000):
        """to the call's end, or the first instruction at stop"""
        c0 = m.processorCycles
        while m.pc != 0xFFF3 and m.pc != stop:
            m.step()
            if m.processorCycles - c0 > limit:
                raise SystemExit(f'runaway at ${m.pc:04x}')
        return m.processorCycles - c0

    def call(m, mem, addr):
        start(m, mem, addr)
        return run(m)

    def exchange():
        """every node at its xchg: A bytes a node at xc_buf + slot * A, to everyone; then its rts"""
        A = nodes[0][0].a
        for m, mem in nodes:
            assert m.pc == lab['xchg'] and m.a == A and m.x == 4
        at = [mem[lab['xc_buf']] | mem[lab['xc_buf'] + 1] << 8 for _, mem in nodes]
        assert all(b >> 8 == b + 4 * A - 1 >> 8 for b in at), 'the exchange buffer crosses a page'
        talk = [[mem[at[s] + s * A + i] for i in range(A)] for s, (_, mem) in enumerate(nodes)]
        for s, (m, mem) in enumerate(nodes):
            for o in range(4):
                for i, v in enumerate(talk[o]):
                    mem[at[s] + o * A + i] = v
            lo, hi = mem[0x100 + (m.sp + 1 & 255)], mem[0x100 + (m.sp + 2 & 255)]
            m.sp = m.sp + 2 & 255
            m.pc = (lo | hi << 8) + 1
        return 4 * (109 * A + 110 * -(-A // 32))

    for m, mem in nodes:
        call(m, mem, lab['k_init'])
    w = F.World()
    prev = [0, 255, 127, 128, 118, 96]
    caught = shown = 0
    worst, total, n, fworst, ftotal = 0, 0, 0, 0, 0
    for t in range(frames):
        want = w.step(prev)
        caught += sum(
            sum((want[s][F.BPN + 4 * k + 1] >> 7) << k for k in range(F.SPN)) for s in want
        )
        shown += w.nspr
        prev = params(t)
        cf = [0] * F.NODES
        for m, mem in nodes:
            start(m, mem, lab['k_begin'])
        while True:  # every node at an exchange, or all of them done
            cf = [c + run(m, lab['xchg']) for c, (m, _) in zip(cf, nodes)]
            if nodes[0][0].pc != lab['xchg']:
                break
            x = exchange()
            cf = [c + x for c in cf]
        for s, (m, mem) in enumerate(nodes):
            for i, v in enumerate(prev):
                mem[PARAM + i] = v & 255
            mem[0xC100] = 0
            cf[s] += call(m, mem, lab['k_frame'])
            got = [mem[0xC000 + i] for i in range(mem[0xC100])]
            if got != want[s]:
                bad = [i for i in range(len(want[s])) if i >= len(got) or got[i] != want[s][i]]
                raise SystemExit(
                    f'frame {t} slot {s}: bytes {bad[:8]} drive {[got[i] for i in bad[:8] if i < len(got)]} len {len(got)} model {[want[s][i] for i in bad[:8]]}'
                )
        if t > 0:
            fworst, ftotal = max(fworst, *cf), ftotal + sum(cf) / F.NODES
        for m, mem in nodes:
            c = call(m, mem, lab['k_idle'])
            worst, total, n = max(worst, c), total + c, n + 1
    print(
        f'{frames} frames exact, {F.N} birds, {shown / frames:.1f} sprite birds; k_idle (the step) {total // n} cycles on average, '
        f'{worst} at most ({worst / 2000:.1f} ms at 2 MHz), {total / n / F.BPN:.0f} a bird; k_begin and k_frame '
        f'{ftotal / max(1, frames - 1):.0f} on average, {fworst} at most; {caught} caught'
    )


main()
