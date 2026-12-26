"""The sand dissolve in x64sc, one 1581: the program of parts/intro/sand without the intro behind it,
from the screen that autostart leaves.

    . .tools/env.sh && python3 tests/intro/sand.py [--stopat 60 | --full] [--drives N] [--shots DIR]

The grains of that screen must be the model's, and after so many steps the C64's bitmap and colours
too, byte for byte, and the drawn drive's sprites. --full: to the end, when every grain must have gone
into the drive. --drives: so many switched on; drive 8 computes, the others wait.
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'wulf64' / 'tools')]
sys.path.insert(0, str(ROOT / 'parts' / 'intro' / 'sand'))
import build as B
import faceplate
import model as M
import sidmodel
from mon import Mon

RES, DONE, FAILED = 0x03B0, 0xAA, 0xEE  # sandc.s's results
GRAINS_X, GRAINS_Y, SPRITES, BITMAP, COLOURS = 0x8000, 0x8600, 0x5800, 0x6000, 0x5C00
INK, BACKGROUND, GOLD = 14, 6, 7


def expected(screen, steps):
    """the C64's bitmap and colours after so many steps"""
    sand, picture = M.Sand(screen), M.picture(screen)
    sent = [sand.step() for _ in range(steps)]
    for moves in M.replay(screen, sent):
        M.draw(picture, moves)
    colours = bytearray([INK << 4 | BACKGROUND] * 1000)
    for row, colour in enumerate(M.colours(screen, sent, INK, GOLD)):
        first, end = M.gold_cells(row)
        colours[40 * row + first : 40 * row + end] = [colour << 4 | BACKGROUND] * (end - first)
    return M.c64_bitmap(picture), bytes(colours)


def disk(program):
    """a disk with the program alone"""
    d81 = B.OUT / 'sandtest.d81'
    d81.unlink(missing_ok=True)
    names = ['-n', 'SANDTEST', '-i', 'ST', '-f', 'SANDTEST', '-w', str(program)]
    subprocess.run([os.environ['CC1541'], '-q', *names, str(d81)], check=True)
    return str(d81)


def run(m, shots):
    """on to the end: the results"""
    end, n = time.time() + 600, 0
    while time.time() < end:
        m.run(1.0)
        results = m.mem(RES, 10)
        if results[0] in (DONE, FAILED):
            break
        if shots and m.mem(0x15, 2) != b'\0\0':
            m.c(f'screenshot "{shots / f"sand{n:02d}.png"}" 2', 1.0)
            n += 1
    if results[0] != DONE:
        sys.exit(f'FAIL: not finished (status {results[0]:02x}, error {results[1]:02x})')
    return [int.from_bytes(results[i : i + 2], 'little') for i in (2, 4, 6, 8)]


def face_differs(data):
    """the seven case sprites side by side, and the lamp's; a sprite's 64th byte is not shown"""
    face = faceplate.drive_art()
    face += [[0] * faceplate.DW] * (21 - len(face))
    for y, want in enumerate(face):
        for x, colour in enumerate(want):
            byte = data[64 * (x // 12) + 3 * y + x % 12 // 4]
            if byte >> (6 - 2 * (x % 4)) & 3 != colour:
                return f"the drawn drive's row {y}"
    lamp = bytearray(64)
    lamp[3 * faceplate.LEDW] = 0b10101000
    return "the drawn drive's lamp" if data[448:512] != lamp else ''


def differences(m, steps, count):
    """what is not as in the model"""
    screen = np.frombuffer(m.mem(0x0400, 1000), np.uint8).reshape(25, 40)
    bitmap, colours = expected(screen, steps)
    grains = list(zip(m.mem(GRAINS_X, count), m.mem(GRAINS_Y, count)))
    if grains != M.grains(screen):
        yield 'the grains'
    if face := face_differs(m.mem(SPRITES, 512)):
        yield face
    if m.mem(COLOURS, 1000) != colours:
        yield f'the colours after {steps} steps'
    got = m.mem(BITMAP, 8000)
    wrong = [i for i in range(8000) if got[i] != bitmap[i]]
    if wrong:
        yield f'{len(wrong)} bytes of the bitmap after {steps} steps, from ${BITMAP + wrong[0]:04x}'


def main():
    options = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    options.add_argument('--stopat', type=int, default=60)
    options.add_argument('--full', action='store_true')
    options.add_argument('--drives', type=int, default=1)
    options.add_argument('--shots', type=Path)
    options.add_argument('-D', dest='defines', action='append', default=[])
    args = options.parse_args()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    defines = dict(define.split('=') for define in args.defines)
    stop = 0 if args.full else args.stopat
    d81 = disk(B.main(['--test', '--stopat', str(stop)], defines))
    m = Mon(
        drives={d: '1581' for d in range(8, 8 + args.drives)},
        disks={8: d81},
        autostart=d81,
        extra=sidmodel.args(),
    )
    try:
        steps, count, eaten, frames = run(m, args.shots)
        rate = 50 * steps / max(frames, 1)
        print(f'{count} grains, {eaten} in the drive after {steps} steps, {rate:.1f} a second')
        problems = list(differences(m, steps, count))
        if args.shots:
            m.c(f'screenshot "{args.shots / "sand_end.png"}" 2', 1.0)
    finally:
        m.close()
    if args.full and eaten != count:
        problems.append(f'{count - eaten} grains left')
    print('FAIL: ' + '; '.join(problems) if problems else 'PASS')
    sys.exit(bool(problems))


if __name__ == '__main__':
    main()
