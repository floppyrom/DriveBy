"""Dogfight (parts/joystick) in x64sc on four 1581s with a scripted stick: after so many pictures
every cell and every sprite must be as in the models, the joystick (models/joystick/joystick.py), the
gyro (gyro.py) and the fight on it (gunsight.py, two steps a picture).

    . .tools/env.sh && python3 tests/joystick/run.py [pictures] [--pilot] [-D NAME=VALUE ...]

--pilot: the stick as the part's own pilot moves it: UFOs are shot down. -D: defines for host.s.
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests' / 'joystick'), str(ROOT / 'wulf64' / 'tools')]
sys.path.insert(0, str(ROOT / 'parts' / 'joystick'))
import build as B
import gunsight as W
import gyro as G
from check_gyro import check_sprites
from mon import Mon

M = B.M
RES, DONE, FAILED = 0xC000, 0xAA, 0xEE
WEAPONS = ('gun', 'laser', 'missile')
F1 = 32


class Model:
    """the stick, the gyro and the fight after so many pictures; script: the stick by picture"""

    def __init__(self, pictures, pilot):
        self.stick, self.slip = M.advance(None, 0, True), 0
        self.fight, self.script = W.Fight(), []
        for f in range(pictures):
            if f > 255:
                joy = self.script[f & 255]  # the part reads its script with one byte
            else:
                joy = B.joy_script(f + 20)
                if pilot:
                    joy = joy & F1 | self.fight.pilot(*self.stick[:2])
                self.script.append(joy)
            self.step(joy)

    def step(self, joy):
        self.stick = M.advance(self.stick, joy & 31)
        self.slip = G.slip(self.slip, self.stick[0])
        fight = self.fight
        if joy & F1:
            fight.select((fight.weapon + 1) % 3)
        fight.update(2, *self.stick[:2], joy & 31)
        # its random numbers go on with every picture drawn
        self.sprites = G.sprites(self.stick[0], self.slip, fight.weapon, fight.sprites())

    def cells(self):
        """by cell its bitmap, its screen byte and its colour"""
        tx, tz, _, _, press = self.stick
        look = self.fight.weapon
        joystick, ball = M.picture(tx, tz, press, M.load()), G.window(tx, tz, look)
        code, kinds, _ = G.art()
        out = {}
        for cy in range(M.CH):
            for cx in range(M.CW):
                at = cx - G.COL, cy - G.ROW
                if at in kinds:
                    kind = kinds[at]
                    in_glass = kind == 'w'
                    rows = ball[at[1] - 2, at[0] - 1] if in_glass else G.art_bytes(code, *at)
                    one, two, three = G.colours(kind, look, press)
                    out[cx, cy] = rows, one << 4 | two, three
                else:
                    kind, rows = joystick.get((cx + B.SHIFT, cy), (0, [0] * 8))
                    out[cx, cy] = rows, *M.colours(kind)
        return out


def run(program):
    """the part until its script is over: its results and what it shows"""
    m = Mon(drives={d: '1581' for d in range(8, 12)}, autostart=str(program), inject=True)
    try:
        end = time.time() + 600
        results = b'\0'
        while time.time() < end and results[0] not in (DONE, FAILED):
            m.run(2)
            results = m.mem(RES, 8)
        if results[0] != DONE:
            sys.exit(f'FAIL: status {results[0]:02x}, error {results[1]}')
        memory = [0] * 0x10000
        for at, n in ((0x0240, 0x5C0), (0x2000, 0x2000), (0xD000, 0x30), (0xD800, 960)):
            memory[at : at + n] = m.mem(at, n)
    finally:
        m.close()
    counts = [results[i] | results[i + 1] << 8 for i in (2, 4, 6)]
    return memory, *counts


def wrong_cells(memory, cells):
    """the cells that look different. One without pixels of a colour may keep any there"""
    for (cx, cy), (rows, screen, colour) in cells.items():
        bitmap, cell = 0x2000 + 320 * cy + 8 * cx, 40 * cy + cx
        got = memory[bitmap : bitmap + 8], memory[0x0400 + cell], memory[0xD800 + cell] & 15
        used = {row >> k & 3 for row in rows for k in (0, 2, 4, 6)}
        same = got[0] == list(rows)
        same &= not used & {1, 2} or got[1] == screen
        same &= 3 not in used or got[2] == colour
        if not same:
            yield f'cell {cx},{cy}: {got} for {(list(rows), screen, colour)}'


def main():
    options = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    options.add_argument('pictures', nargs='?', type=int, default=120)
    options.add_argument('--pilot', action='store_true')
    options.add_argument('-D', dest='defines', action='append', default=[])
    args = options.parse_args()
    model = Model(args.pictures, args.pilot)
    defines = {'JOYTEST': 1, 'TFRAMES': args.pictures}
    defines |= dict(define.split('=') for define in args.defines)
    memory, pictures, frames, late = run(B.host(defines, model.script + [0]))
    fight = model.fight
    print(
        f'{pictures} pictures in {frames} PAL frames, {50 * pictures / max(frames, 1):.2f} a '
        f'second, {late} late; {fight.score} UFOs down, last with the {WEAPONS[fight.weapon]}'
    )
    check_sprites(memory, model.sprites, 'the last picture')
    problems = list(wrong_cells(memory, model.cells()))
    if memory[0xD020] & 15 != (2 if fight.hurt else 0):
        problems.append(f'the border: {memory[0xD020] & 15}')
    print('\n'.join([*problems[:8], f'FAIL: {len(problems)}']) if problems else 'PASS')
    sys.exit(bool(problems))


if __name__ == '__main__':
    main()
