"""DRIVE BY's intro in x64sc, from disk 1: the sand dissolve, the digi, the drive checks and the
title picture.

    . .tools/env.sh && python3 tools/make.py
    python3 tests/intro/run.py

With four 1581s and all three disks the intro must reach the picture by itself: its displayer runs
with the patches of parts/intro/build.py, its sound plays, and its lamps wake one by one and then
blink together, each byte of them right on the screen. With drive 11 missing it must stay at the
drive checks, and say so.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tests'), str(ROOT / 'tools')]
import demotools as T
import sidmodel
from grid_text import shown as text_shown
from mon import Mon

OUT = ROOT / 'build' / 'driveby'
DISKS = {
    8: ROOT / 'build' / 'sand' / 'sand_08.d81',
    9: ROOT / 'build' / 'phoenix' / 'disk2.d81',
    10: ROOT / 'build' / 'phoenix' / 'disk3.d81',
}
WAITING, FAILED = 0x24, (0xE1, 0xE2)  # stages: drives or disks missing; the loader's errors
CHECKS = range(0x22, 0x37)  # the drive checks up to the picture
# the displayer, patched: its frame loop, both raster interrupts' ends, its $dd00 write
PATCHES = {0x4104: b'\x4c\x03\x82', 0x312C: b'\x4c\x00\x80', 0x320B: b'\x4c\x00\x80'}
PATCHES[0x307D] = b'\x29\x00'
WAKING = bytes([0, 1, 3, 7, 15, 0, 15])  # the lamps' masks: one by one, then all, off and on
BLINKING = 5  # from this phase on


def check(ok, message):
    if not ok:
        raise AssertionError(message)


class Intro:
    """x64sc from disk 1"""

    def __init__(self, drives, disks):
        self.labels = T.syms(OUT / 'driveby_intro.lbl')
        self.m = Mon(
            drives={d: '1581' for d in drives},
            disks={d: str(DISKS[d]) for d in disks},
            autostart=str(DISKS[8]),
            extra=sidmodel.args(),
        )

    def get(self, name, n=1):
        value = self.m.mem(self.labels[name], n)
        return value[0] if n == 1 else value

    def stage(self):
        return self.get('intro_stage')

    def next_stop(self, seconds=20):
        """on to a breakpoint; False if none comes"""
        self.m.s.sendall(b'x\n')
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if '(C:$' in self.m.rr(0.05):
                return True
        self.m.c('r', 0.3)
        return False


def waits_for_drive_11(intro):
    """the drive checks with three drives: they show it, and stay"""
    m = intro.m
    check(m.wait_byte(intro.labels['intro_stage'], WAITING, timeout=120), 'no drive checks')
    m.run(4)  # the first look at drives 9-11, then the text
    text = 'switch on drive 11.'
    check(text_shown(m, text), f'the screen does not say {text!r}')
    control, memory, bank = m.mem(0xD011, 1)[0], m.mem(0xD018, 1)[0], m.mem(0xDD00, 1)[0]
    text_mode = control & 0x70 == 0x10 and memory & 0xFE == 0x8A and bank & 3 == 0
    check(text_mode and m.mem(0xD01A, 1)[0] & 1, 'the grid is not up')
    lit = intro.get('vs_lit')
    check(lit & 15 == 7, f'drives 8-10 run, 11 does not: {lit:06b}')
    check(m.mem(0x6000, 1) == b'\x4c', 'the detector is not at $6000')
    for _ in range(18):
        m.run(0.35)
        check(intro.stage() == WAITING, f'on without drive 11, to stage ${intro.stage():02x}')


def reaches_picture(intro, timeout=240):
    """on to the first update of the picture's lamps. (x64sc in warp could pass the whole picture
    between two looks, so it stops there. The checks' memory holds other code before they run)"""
    m, armed, stages = intro.m, False, set()
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if not armed and intro.stage() in CHECKS:
            m.c(f'break {intro.labels["nuflix_led_paint"]:04x}', 0.3)
            armed = True
        if armed:
            m.c('x', 60)
        else:
            m.run(0.1)
        stage = intro.stage()
        stages.add(stage)
        failed = stage in FAILED and m.pc() == intro.labels['intro_error_loop']
        check(not failed, f'the intro gave up at stage ${stage:02x}')
        if m.pc() == intro.labels['nuflix_led_paint'] and m.mem(0x4104, 3) == PATCHES[0x4104]:
            return
    raise AssertionError(f'no picture; the stages: {sorted(stages)}')


def displayer(intro):
    """the picture's own program, unpacked whole and patched"""
    at, picture = T.program(OUT / 'driveby_nuflix.prg')
    code = picture[0x3000 - at : 0x3010 - at]
    check(intro.m.mem(0x3000, 16) == code, "the displayer's code is wrong")
    for place, patch in PATCHES.items():
        check(intro.m.mem(place, len(patch)) == patch, f'the displayer at ${place:04x}')
    check(intro.m.mem(0x8203, 1) == b'\x4c', "the film's launcher is not there")
    check(intro.m.mem(0x8000, 3) == b'\x08\x48\x8a', "the lamps' hook is not at $8000")
    check(intro.get('nuflix_led_states', 7) == WAKING, "the lamps' order")


def lamp_bytes():
    """the bitmap's bytes with lamps: address, lit, off, the lamp's bit"""
    columns = (
        (OUT / f'led_{name}.bin').read_bytes() for name in ('lo', 'hi', 'on', 'off', 'group')
    )
    out = [(low | high << 8, lit, off, lamp) for low, high, lit, off, lamp in zip(*columns)]
    check({lamp for *_, lamp in out} == {1, 2, 4, 8}, 'four lamps')
    return out


def lamps(intro):
    """the lamps' bytes on the screen, update by update, until all have been seen on and off. A stop
    has the new mask chosen and not drawn yet: the screen shows the last one"""
    m, places = intro.m, lamp_bytes()
    state = T.syms(ROOT / 'build' / 'phoenix' / 'launch.lbl')['state']
    drawn, seen, shots = None, set(), set()
    for _ in range(40):
        # no update: the fade holds the lamps. In states 2 and 3 the launcher takes the picture away
        if not intro.next_stop() or m.mem(state, 1)[0] in (2, 3):
            break
        mask, phase = intro.get('nuflix_led_mask'), intro.get('nuflix_led_phase')
        check(mask in WAKING and phase < len(WAKING), f'mask {mask}, phase {phase}')
        if drawn:
            shown, shown_phase = drawn
            seen.add(shown)
            for at, lit, off, lamp in places:
                got, want = m.mem(at, 1)[0], lit if shown & lamp else off
                check(got == want, f'the lamp at ${at:04x}: ${got:02x} for ${want:02x}')
            if shown_phase >= BLINKING and shown in (0, 15) and shown not in shots:
                name = 'all_on' if shown else 'all_off'
                m.c(f'scrsh "{OUT / f"nuflix_led_{name}.bmp"}"', 1.0)
                shots.add(shown)
        drawn = mask, phase
        if shots == {0, 15}:
            break
    m.c('delete', 0.3)
    check(shots == {0, 15}, f'the lamps do not blink together: masks {sorted(seen)}')
    return len(places), sorted(seen)


def sound(intro):
    """the picture's sound (parts/film/launch/hum.s): voices 1 and 2 on, voice 1 through the filter,
    the volume up"""
    voices = intro.m.mem(0xD404, 1)[0], intro.m.mem(0xD40B, 1)[0] & 0xFE
    check(voices == (0x21, 0x10), "the picture's sound was not started")
    check(intro.m.mem(0xD417, 2) == b'\x41\x1f', "the picture's sound: the filter or the volume")


def main():
    check(DISKS[8].exists(), 'build the disks first: python3 tools/make.py')
    intro = Intro(range(8, 12), (8, 9, 10))
    try:
        reaches_picture(intro)
        displayer(intro)
        count, masks = lamps(intro)
        sound(intro)
    finally:
        intro.m.close()
    print(f'PASS the picture, with its sound; the lamps: {count} bytes, masks {masks}', flush=True)
    # Another type of drive on the bus cannot be tested from disk 1: with a 1571 at device 10 the
    # sand dissolve does not finish (parts/intro/README.md).
    intro = Intro(range(8, 11), (8,))
    try:
        waits_for_drive_11(intro)
    finally:
        intro.m.close()
    print('PASS without drive 11 the grid waits, and says so', flush=True)


if __name__ == '__main__':
    main()
