"""The fire button (parts/joystick/host.s firesmp and input, gunsight.s gu_step) in py65: fire
pressed 3 to 8 times a second, pictures of 2 to 6 PAL frames, also longer than the button is let go
for, the interrupt between a picture's input and its fight too. Each press must reach the fight,
once. Negative control: without ftap, the interrupt's note of a new press, some must be lost.

    . .tools/env.sh && python3 tests/joystick/check_fire.py
"""

import random
import re
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'parts' / 'joystick'))
import build as B

FRAMES = 1500  # 30 s of each


class Mem(list):
    fire = 0

    def __getitem__(self, a):
        return 255 - self.fire if a == 0xDC00 else 255 if a == 0xDC01 else list.__getitem__(self, a)


def main():
    d = Path(B.host()).read_bytes()
    lst = (B.OUT / 'host.lst').read_text(errors='replace').splitlines()
    L = {
        m[1]: int(m[2][1:], 16) if m[2][0] == '$' else int(m[2])
        for m in re.finditer(
            r'(?m)^(\w+)\s*=\s*(\$[0-9a-f]+|\d+)\s*$', (B.OUT / 'host.lbl').read_text()
        )
    }

    def at(text):
        return next(
            int(row[1:5], 16) for row in lst if row[:1] == '.' and re.search(r'\s' + text, row)
        )

    ticks, pressed = at('inc ticks'), at('stx upr') + 2
    mem = Mem([0] * 65536)
    mem[d[0] | d[1] << 8 : (d[0] | d[1] << 8) + len(d) - 2] = d[2:]
    cpu = MPU(memory=mem)

    def run(start, end):
        mem[0x1FE], mem[0x1FF], cpu.sp, cpu.pc = 0xFE, 0xFF, 0xFD, start
        for _ in range(5000):
            if cpu.pc in (end, 0xFFFF):
                return
            cpu.step()
        sys.exit(f'${start:04x} does not come to ${end:04x}')

    def presses(rate, down, frames, note=True):
        rnd, f, last, done, seen = random.Random(1), 0, 0, 0, 0
        for k in ('kfire', 'kfireo', 'ktap', 'ftap', 'ufire', 'upr'):
            mem[L[k]] = 0

        def pal(n):
            nonlocal f, last, done
            for _ in range(n):
                on = 16 if f < FRAMES and f % (50 / rate) < down else 0
                done += on > last
                mem.fire = last = on
                run(L['ir_vbl'], ticks)
                f += 1

        while f < FRAMES + 20:  # the last press comes to the fight, too
            n = rnd.choice(frames)
            run(L['input'], 0xFFFF)
            if not note:
                mem[L['ftap']] = 0
            k = rnd.randrange(n)  # the fight comes later in the picture
            pal(k)
            run(L['gu_step'], pressed)
            seen += mem[L['upr']]
            pal(n - k)
        return done, seen

    lost = 0
    for rate, down in ((3, 4), (5, 4), (6, 4), (8, 3)):
        for frames in ((2, 3), (3, 4), (5, 6)):
            done, seen = presses(rate, down, frames)
            old = presses(rate, down, frames, False)[1]
            lost += done - old
            print(
                f'{rate} presses a second, {frames[0]}-{frames[1]} PAL frames a picture: {done} presses, {seen} in the fight ({old} without ftap)'
            )
            if seen != done:
                sys.exit('FAIL')
    if not lost:
        sys.exit('FAIL: the negative control loses none')
    print('PASS')


if __name__ == '__main__':
    main()
