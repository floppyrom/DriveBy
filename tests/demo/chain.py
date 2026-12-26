"""The demo's middle (parts/demo/build.py) in x64sc, four 1581s: BOOT and the parts one after the
other, each started by space, or rather by the tests' hook for it.

    . .tools/env.sh && python3 parts/demo/build.py && python3 tests/demo/chain.py [--unattended]

Every part must run at its pace: Dogfight 25 pictures a second (the stick still: nothing to draw),
Soft Landing 16.7 (16.4 or more), First Sunset 48 frames and 9.7 steps a second or more, the end
part 25 (24.5 or more), and still so once its text has run through. The birds must be where the
drives have them (tests/flock/dots.py) and in their formation's shape (tests/flock/flight.py).

--unattended: no space and no stick: each part must go on by itself after its time
(parts/demo/idle.inc).

x64sc-validated only.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tests')]
sys.path[:0] = [str(ROOT / 'tests' / 'flock'), str(ROOT / 'tools')]
import demotools as T
import dots
import flight
import sidmodel
from mon import Mon

DEMO = ROOT / 'build' / 'demo'
IDLE_OFF = '> 0313 5a'  # idle.inc IDLEOFF: no part goes on by itself
SPACE = {'Dogfight': '> 035e 04', 'Soft Landing': '> 035e 01', 'First Sunset': '> 035e 03'}
FAILED = 0xEE


class Part:
    """where a part keeps its results: res, in it its counters' places (pictures and PAL frames, 16
    bits each) and its error's. program: how to tell that it is there, by its first code"""

    def __init__(self, name, res, pictures, frames, error, program=None):
        self.name, self.res, self.error = name, res, error
        self.pictures, self.frames = pictures, frames
        self.labels = self.start = self.code = None
        if program:
            self.labels = T.syms(program.with_suffix('.lbl'))
            self.start = self.labels['start']
            at, body = T.program(program)
            self.code = body[self.start - at :][:16]

    def there(self, m):
        return self.code is None or m.mem(self.start, 16) == self.code

    def count(self, m, place):
        return int.from_bytes(m.mem(self.res + place, 2), 'little')


DOGFIGHT = Part('Dogfight', 0xC000, 2, 4, 0)
LANDING = Part('Soft Landing', 0x0340, 6, 4, 0, DEMO / 'jelly' / 'jelly.prg')
SUNSET = Part('First Sunset', 0x0340, 2, 6, 8, DEMO / 'flock' / 'flock.prg')
END = Part('the end part', 0x0340, 2, 4, 0, DEMO / 'end.prg')


class Chain:
    def __init__(self):
        d81 = str(DEMO / 'demo.d81')
        drives = {d: '1581' for d in range(8, 12)}
        self.m = Mon(drives=drives, disks={8: d81}, autostart=d81, extra=sidmodel.args())
        self.ok = True

    def check(self, ok, text):
        self.ok &= ok
        print(text if ok else f'{text}: WRONG', flush=True)

    def state(self):
        """of a part that did not start: the C64's and the drives' places, the loader's zero page"""
        m = self.m
        for _ in range(3):
            places = ' '.join(f'${m.pc(dev=d) or 0:04x}' for d in range(8, 12))
            print(f'  the C64 at ${m.pc() or 0:04x}, the drives at {places}')
            m.run(0.2)
        print(f'  $e0: {m.mem(0xE0, 16).hex(" ")}; $01: {m.mem(1, 1).hex()}', flush=True)

    def starts(self, part):
        """on until the part counts its pictures. Its counter has to move: what the part before left
        there may look like a count"""
        end, last = time.time() + 240, None
        while time.time() < end:
            self.m.run(1)
            if not part.there(self.m):
                continue
            if self.m.mem(part.res + part.error, 1)[0] == FAILED:
                break
            count = part.count(self.m, part.pictures)
            if last is not None and 4 <= count < 0x8000 and 0 < count - last < 1000:
                return
            last = count
        self.state()
        sys.exit(f'{part.name} does not start')

    def rate(self, part, seconds, *places):
        """for so many seconds: how often a second these counters count, and the PAL frames"""
        places = places or (part.pictures,)
        before = [part.count(self.m, at) for at in (*places, part.frames)]
        self.m.run(seconds)
        after = [part.count(self.m, at) for at in (*places, part.frames)]
        *counts, frames = ((b - a) & 0xFFFF for a, b in zip(before, after))
        failed = self.m.mem(part.res + part.error, 1)[0] == FAILED
        return *(0 if failed else 50 * n / max(frames, 1) for n in counts), frames

    def pace(self, part, least, most, when=''):
        rate, frames = self.rate(part, 8)
        text = f'{part.name}{when}: {rate:.2f} pictures a second in {frames} PAL frames'
        self.check(least <= rate <= most, text)

    def sunset(self):
        shown, steps, frames = self.rate(SUNSET, 16, 0, SUNSET.pictures)
        text = f'{SUNSET.name}: {shown:.2f} frames and {steps:.2f} steps a second'
        self.check(shown >= 48 and steps >= 9.7, f'{text} in {frames} PAL frames')
        drives = T.syms(ROOT / 'build' / 'flock' / 'kernel.lbl')
        off, _, places = dots.compare(self.m, SUNSET.labels, drives, 4)
        self.check(off == 0, f"  {off} of {places} birds off the drives' places")
        far, shape = flight.shape(self.m, SUNSET.labels, drives)
        self.check(far < 6, f'  in formation {shape} {far:.1f} from their points on average')

    def the_end(self):
        self.starts(END)
        self.pace(END, 24.5, 25.1)
        # the text to its end and round again: lines of 16 pixels, a pixel every two PAL frames
        through = 2 * (16 * END.labels['NL'] + 400)
        end = time.time() + 120
        while END.count(self.m, END.frames) < through and time.time() < end:
            self.m.run(2)
        self.check(END.count(self.m, END.frames) >= through, '  its text has run through')
        self.pace(END, 24.5, 25.1, ' then')

    def space(self, part):
        self.m.c(SPACE[part.name])

    def attended(self):
        m = self.m
        m.c(IDLE_OFF)
        self.starts(DOGFIGHT)
        self.pace(DOGFIGHT, 24.8, 25.2)
        m.c(IDLE_OFF)
        # the KERNAL's RS-232 flag lies under it: as in the fight's big blast
        m.c('> 02a1 ff')
        self.space(DOGFIGHT)
        self.starts(LANDING)
        self.pace(LANDING, 16.4, 16.8)
        m.c(IDLE_OFF)
        self.space(LANDING)
        self.starts(SUNSET)
        self.sunset()
        self.space(SUNSET)
        self.the_end()

    def until_next(self, part, following):
        """the PAL frames the part has counted when the next one is there"""
        m, end = self.m, time.time() + 600
        last, looks, gone = None, 0, False
        while time.time() < end:
            m.run(0.5)
            if following.there(m):
                return last or 0
            if not part.there(m):
                continue
            count = part.count(m, part.frames)
            looks += 1
            if part.code and looks <= 4 and last is not None and count < last and count < 1000:
                last = count  # its code was in, but it had not started: the last part's count
                continue
            if part is DOGFIGHT and not gone:
                # its own clock, ticks at $21, runs with its counter while it does
                ticks = int.from_bytes(m.mem(0x21, 2), 'little')
                if not 0 <= ticks - count < 400:
                    gone = bool(last)
                    continue
            # once the part has ended something else is at its results' place
            gone = gone or bool(last and not 0 <= count - last <= 3000)
            if not gone:
                last = count
        self.state()
        sys.exit(f'{part.name} does not go on by itself')

    def unattended(self):
        parts = ((DOGFIGHT, LANDING, 40), (LANDING, SUNSET, 40), (SUNSET, END, 85))
        for part, following, idle in parts:
            seconds = self.until_next(part, following) / 50
            text = f'{part.name}: on by itself after {seconds:.1f} s for {idle}'
            self.check(abs(seconds - idle) <= max(3, idle * 0.1), text)
        self.the_end()


def main():
    chain = Chain()
    try:
        chain.unattended() if '--unattended' in sys.argv else chain.attended()
    finally:
        chain.m.close()
    print('PASS' if chain.ok else 'FAIL')
    sys.exit(not chain.ok)


if __name__ == '__main__':
    main()
