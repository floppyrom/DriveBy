"""phys.s against model.py in py65: every blob's frame, every frame of the script, exact; and the
6502 cycles a blob's frame takes.

    python3 models/jelly/check_phys.py [frames]
"""

import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools')]
import demotools as T
import model as M

OUT = HERE.parents[1] / 'build' / 'jelly'


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    labels = T.tass(HERE / 'phys.s', OUT / 'phys.bin', flags=['-b'])
    return (OUT / 'phys.bin').read_bytes(), labels


def tables(mem, lab, blob, others):
    def put(a, vals):
        for i, v in enumerate(vals):
            mem[a + i] = v & 255

    q = [((i - 256) ** 2) // 4 for i in range(512)]
    put(lab['TL'], [v & 255 for v in q])
    put(lab['TH'], [v >> 8 for v in q])
    put(lab['FT'], blob.FT)
    put(lab['DT'], M.DT)
    put(lab['ATQ'], [M.ATQ[y][x] for y in range(16) for x in range(16)])
    put(lab['SIN'], M.SIN)
    put(lab['GROUND'], M.GROUND)
    put(lab['A2REST'], [blob.a2rest & 255, blob.a2rest >> 8])
    mem[lab['KA']] = blob.ka
    mem[lab['NO']] = len(M.BLOBS)
    mem[lab['OWN']] = blob.k
    put(lab['CORE'], [M.core(blob.r, M.BLOBS[k][1]) for k in range(len(M.BLOBS))])


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    code, lab = build()
    w = M.World()
    mems = []
    for b in w.blobs:
        mem = ObservableMemory()
        for i, v in enumerate(code):
            mem[0x1000 + i] = v
        mem[0x0FF0], mem[0x0FF1], mem[0x0FF2] = 0x20, lab['frame'] & 255, lab['frame'] >> 8
        tables(mem, lab, b, [k for k in range(len(w.blobs)) if k != b.k])
        mems.append((MPU(memory=mem), mem))
    N = M.N
    bad, cyc = 0, []
    for f in range(1, frames + 1):
        pre = [(b.x[:], b.y[:], b.qx[:], b.qy[:]) for b in w.blobs]
        outl = w.outlines
        tilt, jumps = M.script(f)
        w.frame(f)
        for b in w.blobs:
            m, mem = mems[b.k]
            for arr, base in zip(pre[b.k], (lab['XL'], lab['YL'], lab['QXL'], lab['QYL'])):
                for i, v in enumerate(arr):
                    mem[base + i] = v & 255
                    mem[base + N + i] = (v >> 8) & 255
            for k, o in enumerate(outl):  # every outline, as exchanged: x by point, then y
                for i, (xb, yb) in enumerate(o):
                    mem[lab['OX'] + 2 * N * k + i] = xb
                    mem[lab['OX'] + 2 * N * k + N + i] = yb
            mem[lab['TILT']] = tilt & 255
            mem[lab['JUMP']] = jumps >> b.k & 1
            side = M.JUMP_SIDE if tilt <= 0 else -M.JUMP_SIDE
            mem[lab['SIDEL']], mem[lab['SIDEH']] = side & 255, (side >> 8) & 255
            mem[lab['DAMP']] = int(M.damped(f))
            m.pc, m.sp = 0x0FF0, 0xFF
            c0 = m.processorCycles
            while m.pc != 0x0FF3:
                m.step()
            cyc.append(m.processorCycles - c0)
            got = []
            for base in (lab['XL'], lab['YL'], lab['QXL'], lab['QYL']):
                got.append([mem[base + i] | mem[base + N + i] << 8 for i in range(N)])
            want = [[v & 0xFFFF for v in arr] for arr in (b.x, b.y, b.qx, b.qy)]
            if got != want:
                bad += 1
                if bad <= 3:
                    print(f'frame {f} blob {b.k}:')
                    for name, g, wv in zip(('x', 'y', 'qx', 'qy'), got, want):
                        if g != wv:
                            print(f'  {name} got  {g}\n  {name} want {wv}')
                    # continue from the model's state
    pairs = [a + b for a, b in zip(cyc[::2], cyc[1::2])]  # a drive's two
    print(
        ('PASS' if not bad else 'FAIL') + f' {frames} frames x {len(w.blobs)} blobs: {bad} wrong; '
        f"a blob's frame: min {min(cyc)}, mean {sum(cyc) / len(cyc):.0f}, max {max(cyc)} cycles, "
        f"a drive's two: at most {max(pairs)} (a frame at 16.7 pictures a second is 119,700 on a 1581)"
    )
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
