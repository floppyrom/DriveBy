"""Soft Landing (parts/jelly) on four 1581s in x64sc, with a recorded stick, against the models.

    . .tools/env.sh && python3 tests/jelly/run.py [frames] [shot.png]

The C64's program checks every screen it composes against parts/jelly/build.py's (screens.bin) and
the last one is compared cell by cell; whole pictures, with the jellies, the lake and the sprites,
are compared pixel by pixel with models/jelly/volcano.py. A summary has the frame rate and where the
C64's time goes. The settings of host.s for tests (VERIFY, MUSIC, WAITX, ...) can be given in the
environment.
"""

import copy
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
JELLY = ROOT / 'parts' / 'jelly'
sys.path[:0] = [str(JELLY), str(ROOT / 'tools'), str(ROOT / 'wulf64' / 'tools')]
import build as B
import demotools as T
import volcano as V
from demotools import address, quoted
from mon import Mon

FW, OUT = B.FW, B.OUT
RESIDENT, SETUP, DCZP = 0x6000, 0x5000, 0x58
RES = 0x0340  # the results: host.s
DONE, ERROR = 0xAA, 0xEE
PHASES = ('start', 'installed', 'kernels uploaded', 'job set', 'frames')
SETTINGS = {'NOIRQ': 0, 'VERIFY': 1, 'WAITX': 0, 'NOCOMP': 0, 'PHASES': 1}
SETTINGS |= {'BANKV': 0, 'MUSIC': 1, 'TRAP': 0}
SCREENS = (0xC000, 0xC400, 0xE000)
PICTURES = 60  # whole pictures compared, at most
SKIP = 10  # the first composes: the start


def word(data, i):
    return data[i] | data[i + 1] << 8


def program(frames):
    """the part's program with its test; its symbols"""
    framework = T.wulf64_build().build(str(OUT), RESIDENT, SETUP, DCZP, features=('eor',))
    resident = T.syms(OUT / 'resident.lbl')
    defines = {
        'WF_RESIDENT': address(RESIDENT),
        'WF_SETUP': address(SETUP),
        'FRAMES': frames,
        'KEEP': 1,
        'ERUPT': B.erupt(frames),
        'SETUPPRG': quoted(framework['setup']),
        'RESPRG': quoted(framework['resident']),
        'WF_SIGNAL': resident['fr_end'] + 3,  # wf_frame's jsr x_signal
        'WF_XSIGNAL': resident['x_signal'],
        **{name: os.environ.get(name, value) for name, value in SETTINGS.items()},
    }
    return T.tass(JELLY / 'host.s', OUT / 'host.prg', defines, [FW / 'include', OUT])


def compare(bmp, want, changes):
    """a screenshot against the model's picture: the lines where a change of the background colour
    came a line late (host.s irqs), and how many other pixels are wrong"""
    with Image.open(bmp) as im:
        assert im.mode == 'P' and im.size == (384, 272), (im.mode, im.size)
        got = np.array(im.crop((32, 35, 352, 235)))
    lines, colours = zip(*changes)
    before = dict(zip(lines, (V.SKY0, *colours)))
    late, wrong = [], 0
    for y in np.nonzero((got != want).any(1))[0].tolist():
        differs = got[y] != want[y]
        if (got[y, differs] == before.get(y, -1)).all():
            late.append(y)
        else:
            wrong += int(differs.sum())
    return late, wrong


def games(frames):
    """by picture, from 1: what volcano.screen draws it from"""
    out = [None]
    for game, *rest in V.play(frames, B.stick, erupt=B.erupt(frames)):
        game = copy.copy(game)
        for name in ('heat', 'cry', 'bn', 'bc', 'gag', 'gt'):
            setattr(game, name, list(getattr(game, name)))
        out.append((game, *rest))
    return out


def to_line_250(m, symbols):
    """on to the raster interrupt below the picture, before it shows the next screen"""
    m.c(f'break {symbols["irq"]:04x}')
    for _ in range(8):  # the tune's interrupts come there too
        m.c('x', 0.1)
        for _ in range(100):
            try:
                if m.pc() == symbols['irq']:
                    break
            except TimeoutError:
                pass
        if m.mem(0xD012, 1)[0] in (250, 251):
            break
    m.c('delete')


def pictures(m, symbols, frames):
    """whole pictures until the test ends: (number, the lake's line, lines late, pixels wrong)"""
    model, out, bmp = games(frames), [], OUT / 'picture.bmp'
    end = time.time() + 60
    while time.time() < end and m.mem(RES, 1)[0] not in (DONE, ERROR):
        m.run(0.1)
        composed = word(m.mem(RES + 6, 2), 0)
        if composed < 2 or len(out) >= PICTURES:
            continue
        to_line_250(m, symbols)
        # the number of the screen shown: its low byte, and near the number of composes
        low, lake = m.mem(symbols['shownc'], 1)[0], m.mem(symbols['vly'], 1)[0]
        composed = word(m.mem(RES + 6, 2), 0)
        number = min(range(low, frames + 1, 256), key=lambda n: abs(n - composed))
        if number:
            m.c(f'screenshot "{bmp}" 0', 1.0)
            want = V.screen(*model[number], lake)
            out.append((number, lake, *compare(bmp, want, V.lake(lake))))
    return out


def last_screen(m, symbols):
    """the cells and the colours that are wrong in the last screen"""
    final = (OUT / 'final.bin').read_bytes()
    screen = m.mem(SCREENS[m.mem(symbols['shown'], 1)[0]], 1000)
    colours = m.mem(0xD800, 1000)
    cells = [i for i in range(1000) if screen[i] != final[i]]
    inks = [i for i, ink in enumerate(final[1000:]) if ink != 255 and colours[i] & 15 != ink | 8]
    return cells, inks


def stopped(m, results, drives):
    phase = PHASES[results[13]] if results[13] < len(PHASES) else results[13]
    why = f'error {results[5]}' if results[0] == ERROR else 'no end'
    places = ', '.join(f'drive {d} at ${m.pc(dev=d):04x}' for d in drives)
    composed, wrong = word(results, 6), word(results, 1)
    return (
        f'STOPPED in phase "{phase}": {why}; the C64 at ${m.pc():04x}, {places}; '
        f'{composed} screens composed, {wrong} wrong'
    )


def summary(m, results, drives):
    """the frame rate, the longest compose, and where the time goes"""
    composed = word(results, 6)
    ring = list(m.mem(0x0601, min(composed, 255)))  # PAL frames by compose, from 1 on
    steady = ring[SKIP - 1 :]
    if steady:
        rate = 50 * len(steady) / max(sum(steady), 1)
        held = sum(g > 3 for g in steady)
        print(f'{rate:.2f} pictures a second; {held} held longer than three PAL frames')
    print(f'the longest compose: {word(results, 10) * 16} cycles')
    late = {}
    for d in drives:
        symbols = T.syms(OUT / ('physk.lbl' if d < 10 else 'rendk.lbl'))
        late[d] = m.mem(symbols['lated'], 1, dev=d)[0]
    print(f'frames a drive had not done in the waits (mod 256): {late}')
    marks = {
        'until the first block': 5,
        'the first block': 6,
        'the last block': 0,
        'waiting for a free screen': 1,
        "the compose's start": 2,
        'wf_frame': 3,
        'the rest of the compose': 4,
    }
    print('cycles a frame:')
    for name, k in marks.items():
        cycles = int.from_bytes(results[16 + 3 * k : 19 + 3 * k], 'little')
        print(f'  {name}: {cycles / max(composed, 1):.0f}')


def verdict(results, shots, cells, inks):
    """what is wrong, or nothing"""
    late = [shot[:3] for shot in shots if shot[2]]
    wrong = [shot for shot in shots if shot[3]]
    checks = {
        f'{word(results, 1)} wrong screens': word(results, 1) and os.environ.get('VERIFY') != '0',
        f'wrong cells in the last screen: {cells[:12]}': cells,
        f'wrong colours in the last screen: {inks[:12]}': inks,
        'the colour queue ran over': results[3],
        'no whole picture was compared': not shots,
        f'pictures with wrong pixels: {wrong[:6]}': wrong,
        f'colours a line late in {len(late)} pictures: {late}': len(late) > 1 + len(shots) // 10,
    }
    print(f'{len(shots)} whole pictures compared, {len(late)} with a colour a line late')
    return [text for text, bad in checks.items() if bad]


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    B.build(frames)
    symbols = program(frames)
    drives = range(8, 12)
    prg = str(OUT / 'host.prg')
    m = Mon(drives={d: '1581' for d in drives}, autostart=prg, inject=True)
    try:
        shots = pictures(m, symbols, frames)
        m.run(1)
        results = m.mem(RES, 56)
        if results[0] != DONE:
            sys.exit(stopped(m, results, drives))
        cells, inks = last_screen(m, symbols)
        print(f'{word(results, 6)} screens composed')
        summary(m, results, drives)
        if len(sys.argv) > 2:
            shot = Path(sys.argv[2])
            m.c(f'screenshot "{shot.with_suffix(".bmp")}" 0', 1.0)
            Image.open(shot.with_suffix('.bmp')).save(shot)
    finally:
        m.close()
    problems = verdict(results, shots, cells, inks)
    print('\n'.join(problems) or 'PASS')
    sys.exit(bool(problems))


if __name__ == '__main__':
    main()
