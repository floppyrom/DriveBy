"""A part that starts under its title card shows nothing unfinished (x64sc, four 1581s): the card
stays whole till the part takes it off, then a short black, and the first picture has everything:
Dogfight the joystick, the gyro and the text, the flock its birds and the hawk, the end part the
logo, the jelly and the four drives.

    . .tools/env.sh && python3 parts/demo/build.py && python3 tests/demo/starts.py
    [dogfight | flock | end]

x64sc-validated only.
"""

import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tests'), str(ROOT / 'tools')]
import demotools as T
import sidmodel
from mon import Mon

BLACK = 0.75  # seconds from the card to the first picture, at most
CLOCK = 985248


def labels(path):
    return T.syms(ROOT / 'build' / path)


class Run:
    def __init__(self, folder):
        d81 = str(ROOT / 'build' / 'demo' / 'demo.d81')
        self.shot = Path(folder) / 'shot.bmp'
        self.m = Mon(
            drives={d: '1581' for d in range(8, 12)},
            disks={8: d81},
            autostart=d81,
            extra=sidmodel.args(),
        )

    def to(self, at, limit=40):
        self.m.c(f'break {at:04x}')
        self.m.c('x', limit)
        there = self.m.pc() == at
        self.m.c('delete')
        assert there, f'${at:04x} not reached'

    def clock(self):
        return int(re.findall(r'(\d{5,})', self.m.c('stopwatch', 0.5))[-1]) / CLOCK

    def screen(self):
        """320 pixels across, and all lines from 16 on, as palette indices"""
        self.m.c(f'screenshot "{self.shot}" 0', 3)
        with Image.open(self.shot) as im:
            return np.array(im)[:, 32:352]

    def start(self, name, shown, ready, off, frame):
        """from the label shown (the part's first step; its card on) to off (the card goes), then a
        picture at a time (frame: its interrupt, once a frame or more often) up to the first that is
        not black. That one, a frame later"""
        self.to(shown)
        card = self.screen()
        self.to(ready)
        last = self.screen()
        assert (card[35:235] != 0).mean() > 0.3 and np.array_equal(card, last), (
            f'{name}: the card changed while it was on'
        )
        self.to(off)
        t = self.clock()
        for n in range(200):
            self.to(frame)
            if (self.screen() != 0).any():
                break
        black = self.clock() - t
        for _ in range(4):
            self.to(frame)
        assert black < BLACK, f'{name}: {black:.2f} s black'
        return black, self.screen()


def dogfight(run):
    boot, joy = labels('demo/boot.lbl'), labels('demo/joystick.lbl')
    run.to(boot['tz_show'], 90)
    run.to(boot['TZGO'])
    black, first = run.start('Dogfight', joy['wf_detect'], joy['st_on'], joy['cardoff'], joy['irq'])
    for _ in range(12):
        run.to(joy['irq'])
    first, later = first[35:235], run.screen()[35:235]
    for part, ys, xs in (
        ('joystick', slice(0, 190), slice(0, 150)),
        ('gyro', slice(0, 190), slice(160, 320)),
        ('text', slice(192, 200), slice(0, 320)),
    ):
        a, b = (first[ys, xs] != 0).sum(), (later[ys, xs] != 0).sum()
        assert b > 200 and abs(int(a) - int(b)) < 0.03 * b, (
            f'Dogfight: the {part} is not all there at first ({a} of {b} pixels)'
        )
    print(
        f'PASS Dogfight: {black:.2f} s from its card to a picture with the joystick, the gyro and the text',
        flush=True,
    )


def flock(run):
    joy, jelly, go, fl = (
        labels('demo/joystick.lbl'),
        labels('demo/jelly/jelly.lbl'),
        labels('demo/flockgo.lbl'),
        labels('demo/flock/flock.lbl'),
    )
    run.to(joy['loop'], 90)
    run.to(joy['gyfin'])
    run.m.c('> 035e 04')
    run.to(joy['exit'])
    run.to(jelly['floop'])
    run.m.run(1)
    run.m.c('> 035e 01')
    run.to(go['go'])
    run.to(go['TEASEGO'])
    black, first = run.start('the flock', fl['wf_detect'], fl['mkcpm'], fl['cardoff'], fl['itop'])
    sky = first[35:185] == 0  # all that is black before the hills: the birds, the hawk
    hawk = sky[:, 230:].sum()
    birds = sky[:, 40:220].sum()
    assert hawk > 60 and birds > 150, f'the flock: {birds} pixels of birds, {hawk} of the hawk'
    print(
        f'PASS the flock: {black:.2f} s from its card to a picture with the birds ({birds} pixels) and the hawk ({hawk})',
        flush=True,
    )


def end(run):
    joy, jelly, fl, go, en = (
        labels('demo/joystick.lbl'),
        labels('demo/jelly/jelly.lbl'),
        labels('demo/flock/flock.lbl'),
        labels('demo/endgo.lbl'),
        labels('demo/end.lbl'),
    )
    run.to(joy['loop'], 90)
    run.to(joy['gyfin'])
    run.m.c('> 035e 04')
    run.to(joy['exit'])
    run.to(jelly['floop'])
    run.m.run(0.5)
    run.m.c('> 035e 01')
    run.to(fl['mkcpm'])
    run.to(fl['commit'])
    run.m.run(0.5)
    run.m.c('> 035e 03')
    run.to(go['go'])
    run.to(go['TEASEGO'])
    black, first = run.start(
        'the end part', en['wf_detect'], en['xl_make'], en['cardoff'], en['e1']
    )
    lit = [int((first[ys] != 0).sum()) for ys in (slice(0, 35), slice(100, 235), slice(235, 272))]
    assert min(lit) > 1000, f'the end part: {lit} pixels of the logo, the jelly and the drives'
    print(
        f'PASS the end part: {black:.2f} s from its card to a picture with the logo, the jelly and the drives ({lit} pixels)',
        flush=True,
    )


if __name__ == '__main__':
    which = sys.argv[1:] or ['dogfight', 'flock', 'end']
    for name in which:
        with TemporaryDirectory() as tmp:
            run = Run(tmp)
            try:
                {'dogfight': dogfight, 'flock': flock, 'end': end}[name](run)
            finally:
                run.m.close()
