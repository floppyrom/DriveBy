"""sandc.s in py65: from the boot screen the C64's picture, its grains, their order and colours,
then the model's steps replayed, against model.py: the bitmap and the colours after every step; the
C64 cycles a move. Builds the test host first (build.py --test).

    . .tools/env.sh && python3 parts/intro/sand/check_replay.py [steps]
"""

import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build as B
import model as M

INK, BG = 14, 6


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 420
    raw = B.main(['--test'])
    lab = B.T.syms(B.OUT / 'sandc.lbl')
    q = MPU()
    at, code = B.T.program(raw)
    q.memory[at : at + len(code)] = code
    q.memory[0x1000 + 21] = 0x60  # wf_service: rts (counted apart)

    def call(addr):
        q.memory[0x0200:0x0203] = [0x20, addr & 255, addr >> 8]
        q.memory[0x0203] = 0
        q.pc, q.sp = 0x0200, 0xFF
        c0 = q.processorCycles
        while q.pc != 0x0203:
            q.step()
        return q.processorCycles - c0

    scr = M.boot_screen()
    q.memory[0x0400:0x07E8] = scr.flatten().tolist()
    q.memory[0xD000:0xE000] = M.CHARGEN.read_bytes()  # py65 has no banks
    q.memory[lab['ink']], q.memory[lab['bg']], q.memory[lab['csel']] = INK, BG, 0
    once = {
        n: call(lab[n]) for n in ('tabinit', 'mkbitmap', 'funnel', 'mkgrains', 'colours', 'shapes')
    }
    g = M.grains(scr)
    ok = True

    def same(what, got, want):
        nonlocal ok
        if ok and bytes(got) != bytes(want):
            ok = False
            print(
                f'{what} differs, first at {next(i for i in range(len(want)) if got[i] != want[i])}'
            )

    n = q.memory[lab['ng']] | q.memory[lab['ng'] + 1] << 8
    same('the number of grains', [n & 255, n >> 8], [len(g) & 255, len(g) >> 8])
    same(
        'the grains',
        q.memory[lab['GXC'] : lab['GXC'] + n] + q.memory[lab['GYC'] : lab['GYC'] + n],
        [x for x, _ in g] + [y for _, y in g],
    )
    pix = M.picture(scr)
    same('the first picture', q.memory[0x6000 : 0x6000 + 8000], M.c64_bitmap(pix))

    def rows():
        want = bytearray([INK << 4 | BG] * 1000)
        for r, c in enumerate(M.colours(scr, outs[:t], INK, 7)):
            a, b = M.gold_cells(r)
            want[40 * r + a : 40 * r + b] = bytes([c << 4 | BG] * (b - a))
        return want

    s, outs, t = M.Sand(scr), [], 0
    same('the first colours', q.memory[lab['VSCR'] : lab['VSCR'] + 1000], rows())
    outs = [s.step() for _ in range(steps)]
    total, moves, most, glows = 0, 0, 0, 0
    for t, (out, mv) in enumerate(zip(outs, M.replay(scr, outs)), 1):
        buf = t - 1 & 1
        base = lab['DEST'] + 0x400 * buf
        q.memory[base] = len(out)
        q.memory[base + 1 : base + 1 + len(out)] = out
        for k in 1, 2, 3:  # idle drives' empty blocks
            q.memory[base + lab['BLOCK'] * k] = 0
        q.memory[lab['bufp']] = buf
        c = call(lab['replay'])
        glows += call(lab['glow'])
        total, moves, most = total + c, moves + len(mv), max(most, c)
        M.draw(pix, mv)
        same(f'step {t}: the bitmap', q.memory[0x6000 : 0x6000 + 8000], M.c64_bitmap(pix))
        if t < 200 or t == steps:
            same(f'step {t}: the colours', q.memory[lab['VSCR'] : lab['VSCR'] + 1000], rows())
    print(', '.join(f'{k} {v}' for k, v in once.items()), 'cycles once')
    print(
        f'{steps} steps, {len(g) - s.left()} of {len(g)} grains in the drive; {moves} moves, {total / max(moves, 1):.0f} C64 cycles a '
        f'move, {total // steps} a step on average, {most} at most; the glow {glows // steps}'
    )
    print('PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
