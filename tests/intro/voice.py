"""The starting grid in x64sc (parts/intro/voice), from disk 1: the screen under the 14-second digi,
then the drive checks on the same screen, on to the picture.

    . .tools/env.sh && python3 tests/intro/voice.py [--exact] [--shots DIR] [frame ...]
    python3 tests/intro/voice.py --samples [--sid 8580]

Plain, it follows the pace: the screen's frames (voice.s v_f) against the digi's own, 156 samples a
PAL frame. A screen that falls behind shows as a growing gap. --shots keeps screenshots of the given
frames, and of the checks: gate1 (loading), gate2 (waiting), gate3 (all there).

--exact compares every frame with the Python model: the screen, the characters, the colours, both
sets of sprites and the timing of the border; then every frame of the drive checks, to the end of
the flag, and the last line of text. The frames for --shots are compared pixel by pixel; their
numbers go on into the checks.

--samples checks every value that goes to the SID, its timing, that the colours change out of
sight, and the raster lines the screen has to spare.
"""

import argparse
import re
import statistics
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT / 'wulf64' / 'tools'),
    str(ROOT / 'tests'),
    str(ROOT / 'tools'),
    str(ROOT / 'parts' / 'intro' / 'voice'),
]
import demotools as T
import digimap
import race
import sidmodel
import voice
from mon import Mon
from PIL import Image

OUT = ROOT / 'build' / 'driveby'
PHOENIX = ROOT / 'build' / 'phoenix'
DIGI = (ROOT / 'parts' / 'intro' / 'assets' / 'C64-6581-c4.digidata2').read_bytes()
VECTOR = DIGI[0]  # samples a vector
VECTORS = DIGI[3 + VECTOR * 256 :]
SCREEN, CHARACTERS, SPRITES, CRAM = 0xE000, 0xE800, 0xE640, 0xD800
BORDER_LINES = (248, 249, 250)


def check(ok, message):
    if not ok:
        raise AssertionError(message)


class Grid:
    """x64sc from disk 1, with the intro's labels"""

    def __init__(self, sid):
        self.labels = T.syms(OUT / 'driveby_intro.lbl')
        disks = {8: ROOT / 'build' / 'sand' / 'sand_08.d81'}
        disks |= {9: PHOENIX / 'disk2.d81', 10: PHOENIX / 'disk3.d81'}
        self.m = Mon(
            drives={d: '1581' for d in range(8, 12)},
            disks={d: str(path) for d, path in disks.items()},
            autostart=str(disks[8]),
            extra=sidmodel.args(sid),
        )

    def get(self, name):
        return self.m.mem(self.labels[name], 1)[0]

    def word(self, at):
        return int.from_bytes(self.m.mem(at, 2), 'little')

    def colours(self, at, n):
        return bytes(c & 15 for c in self.m.mem(at, n))

    def talking(self):
        return self.get('digi_active')

    def played(self):
        """the vectors played so far"""
        return self.word(self.labels['dz_next'] + 1) - self.labels['digi_stream'] - 1

    def stop_at(self, name):
        """a breakpoint; its number"""
        reply = self.m.c(f'break {self.labels[name]:04x}')
        return re.search(r'BREAK:\s*(\d+)', reply)[1]

    def on_to(self, name, timeout=10):
        """on to a breakpoint; the raster line there"""
        reply, at = self.m.c('x', timeout), self.labels[name]
        check(f'(C:${at:04x})' in reply, f'no stop at {name}: {reply[-200:]}')
        line = re.search(r'\)\s+(\d+)/', reply)
        return int(line[1]) if line else None

    def shot(self, path):
        self.m.c(f'screenshot "{path}" 0', 2)


# ---- --samples ----
def spare_time(trace, labels):
    """the least time the screen waits for its two raster lines, in the 15-cycle polls it makes, not
    counting interrupts or what the VIC takes"""
    frame, lower, done = (labels[k] for k in ('v_loop', 'v_open', 'v_painted'))
    waits, polls = [], {frame: 0, lower: 0}
    for hit in re.finditer(rf'(?im)^\.C:({frame:04x}|{lower:04x}|{done:04x})\s', trace):
        at = int(hit[1], 16)
        if at != done:
            polls[at] += 1
            continue
        check(all(polls.values()), 'a frame without a wait')
        waits.append([(n - 1) * 15 for n in polls.values()])  # each loop's last read ends it
        polls = {frame: 0, lower: 0}
    steady = waits[1:]  # the first frame starts with the screen off
    check(len(steady) == 714, f'{len(steady)} steady frames for 714')
    for line, cycles in zip((101, 248), zip(*steady)):
        print(f'the wait for line {line}: {min(cycles)}-{max(cycles)} cycles')
        check(min(cycles), f'no time left before line {line}')


def trace_digi(grid):
    """every sample's value and its time, every colour change's line and cycle, and the whole
    trace"""
    m, labels = grid.m, grid.labels
    handlers = [labels[f'dz_h{k}'] for k in range(4)]
    values, colours = [at + 5 for at in handlers], [at + 11 for at in handlers]
    m.c(f'break {labels["digi_start_timer"]:04x}')
    for _ in range(100):  # the sand and the unpacker run in low RAM too, before
        grid.on_to('digi_start_timer', 240)
        if all(m.mem(at, 3) == b'\x8d\x18\xd4' for at in values):
            break
    else:
        raise AssertionError('no sample player')
    grid.stop_at('digi_finished')
    for at in (*values, *colours, *(labels[k] for k in ('v_loop', 'v_open', 'v_painted'))):
        check('TRACE:' in m.c(f'trace exec c:{at:04x}'), f'no trace at ${at:04x}')
    with TemporaryDirectory(dir=OUT) as folder:
        log = Path(folder) / 'sid.trace'
        m.c(f'logname "{log}"')
        m.c('log on')
        grid.on_to('digi_finished', 120)
        m.c('log off')
        m.c('delete')  # other code comes to these addresses
        trace = log.read_text()

    def stops(places):
        """line, cycle, A and the clock at every stop there"""
        where = '|'.join(f'{at:04x}' for at in places)
        head = r'(?im)\)\s+(\d+)/\$\w+,\s+(\d+)/\$\w+\n'
        rest = rf'\.C:(?:{where})\s+[^\n]*?A:([0-9a-f]{{2}}) .+?\s(\d+)\s*$'
        return re.findall(head + rest, trace)

    written = [(int(a, 16), int(clock)) for _, _, a, clock in stops(values)]
    changes = [(int(line), (int(cycle) + 3) % 63) for line, cycle, _, _ in stops(colours)]
    return written, changes, trace


def samples(grid, sid):
    end = grid.labels['digi_end']
    check(grid.labels['digi_stream'] + len(VECTORS) == end and end % 256 == 0, "the digi's end")
    written, changes, trace = trace_digi(grid)
    book, to_8580 = digimap.codebook(DIGI[3 : 3 + 256 * VECTOR])
    if sid == '8580':
        book = book.translate(to_8580)
    want = bytes(book[256 * i + v] for v in VECTORS for i in range(VECTOR))
    got = bytes(value for value, _ in written)
    first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), None)
    check(first is None, f'sample {first}: {got[first or 0]:02x} for {want[first or 0]:02x}')
    check(len(got) == len(want), f'{len(got)} samples for {len(want)}')
    # The VIC can hold a store up; a lost interrupt would shift everything after it by two lines.
    # Which cycle of an instruction the timer meets differs from build to build.
    offsets = [clock - 126 * i for i, (_, clock) in enumerate(written)]
    spread, deviation = max(offsets) - min(offsets), statistics.pstdev(offsets)
    check(spread <= 12 and deviation <= 2, f'the samples spread {spread} cycles, {deviation:.1f}')
    # the colours change after the picture's right edge or before the next line's left one
    shown = [(line, cycle) for line, cycle in changes if 101 <= line < 251]
    cycles = sorted({cycle for _, cycle in shown})
    hidden = all(cycle <= 14 or cycle >= 57 for cycle in cycles)
    check(hidden and not any(line & 1 for line, _ in shown), f'a colour in sight: {cycles}')
    print(f'the colours change in cycles {cycles} of the line')
    spare_time(trace, grid.labels)
    print(f'{len(got)} SID values match; their times spread {spread} cycles ({deviation:.1f})')


# ---- --exact ----
class Exact:
    """the grid compared with the model, frame by frame"""

    def __init__(self, grid, shots, wanted):
        self.g, self.m, self.shots, self.wanted = grid, grid.m, shots, wanted
        self.loudness = voice.voice()
        self.model = voice.Engine(self.loudness)

    def match(self, what, got, want):
        if got != want:
            i = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
            at = f'frame {self.model.f}, {what}+{i}'
            raise AssertionError(f'{at}: {got[i]:02x} for {want[i]:02x}')

    def register(self, what, at, want, mask=255):
        got = bytes(v & mask for v in self.m.mem(at, len(want)))
        self.match(what, got, bytes(want))

    def text_mode(self):
        self.register('text mode', 0xD016, [0x18], 31)
        self.register('shading', 0xD022, [voice.grid.LIGHT, voice.grid.DARK], 15)

    def screenshot(self, f, border=None):
        """a wanted frame, pixel by pixel; border: only the two borders, as race.start_border has
        them"""
        if not self.shots or f not in self.wanted:
            return
        path = self.shots / f'voice{f:03d}.bmp'
        self.g.shot(path)
        with Image.open(path) as picture:
            check(picture.size == (384, 272) and picture.mode == 'P', 'not a normal PAL picture')
            if border is None:
                want = voice.display(self.model).tobytes()
                self.match('the picture', picture.tobytes(), want)
                return
            want = race.start_border(f - 1, *border)
            for name, a, b in (('upper', 0, 35), ('lower', 235, 272)):
                got = picture.crop((0, a, 384, b)).tobytes()
                self.match(f'{name} border', got, want[a:b].tobytes())

    # ---- the speech ----
    def sprites(self, f, flag=False):
        """the starter's lights in the upper border, or the flag in the lower one"""
        if flag:
            xs, y = [88 + 24 * i for i in range(8)], race.FLAG_Y
            pointers = [0xF1 + (race.flag_phase(f) + 2 * i & 7) for i in range(8)]
            inks = race.flag_inks(f)
        else:
            xs, y = race.LIGHTS_X * 2, race.LIGHT_Y
            pointers = [0x99] * 4 + [0x9A] * 4
            lights = race.lights(race.stage(f))
            inks = [14 if c == 11 else 1 for c in lights] + lights
        self.register('sprite places', 0xD000, [v for x in xs for v in (x & 255, y)])
        self.register('X high bits', 0xD010, [0x80 if flag else 0x88])
        for name, at in (('wide', 0xD01D), ('tall', 0xD017), ('multicolour', 0xD01C)):
            self.register(f'{name} sprites', at, [0])
        self.register('sprite pointers', SCREEN + 0x3F8, pointers)
        self.register('sprite inks', 0xD027, inks, 15)

    def frame(self):
        """a frame of the speech; how far the digi is ahead"""
        g, e = self.g, self.model
        f = g.word(2) - 1
        check(f == e.f <= e.nf, f'frame {f} for {e.f}')
        e.step()
        self.match('starter reflections', self.m.mem(SPRITES, 128), race.signal(e.glass))
        self.match('screen', self.m.mem(SCREEN, 1000), e.scr)
        self.match('colour', g.colours(CRAM, 1000), e.col)
        self.match('charset', self.m.mem(CHARACTERS, 2048), e.cs)
        talking = g.talking()
        if talking:
            self.match('line colours', self.m.mem(g.labels['DIGI_BG'], 159), e.bg[:159])
        self.register('sprites', 0xD015, [255])
        self.sprites(f)
        self.register('25 rows', 0xD011, [0x1B], 127)
        self.text_mode()
        # after the last sample the player's zero page is the KERNAL's again
        played = g.played() if talking else len(VECTORS)
        return played * VECTOR // 156 - e.f

    def speech(self):
        g, e = self.g, self.model
        # after the picture's last line, or, for screenshots, when the lights are set: the VIC has
        # drawn the first lines of the next frame by v_painted
        entry = 'v_lights' if self.shots else 'v_painted'
        breaks = [g.stop_at(entry)]
        compare = b'\xad' + g.labels['digi_active'].to_bytes(2, 'little')
        for _ in range(40):  # other code runs at these addresses before
            line = g.on_to(entry, 240)
            if self.m.mem(g.labels['v_painted'], 3) == compare and g.talking() == 1:
                break
        else:
            raise AssertionError('no speech')
        if self.shots:
            self.screenshot(0)
            breaks.append(g.stop_at('v_painted'))
            line = g.on_to('v_painted')
        breaks.append(g.stop_at('v_border'))
        self.match('lens and rim', self.m.mem(SPRITES, 128), race.signal())
        for k in range(8):  # a sprite's 64th byte is not shown
            pennant = self.m.mem(0xFC40 + 64 * k, 63)
            self.match(f'flag section {k}', pennant, race.pennant(k)[:63])
        gaps, ends, opened = [], [], []
        while True:
            gaps.append(self.frame())
            if not g.talking():
                break
            f = e.f - 1
            late = line is None or 101 <= line < 256
            check(not late, f"frame {f}'s work ends on line {line}")
            ends += [line] if f else []
            opened.append(g.on_to('v_border'))
            check(opened[-1] in BORDER_LINES, f'the border on line {opened[-1]}')
            self.sprites(f + 1, flag=True)
            if self.shots:
                g.on_to('v_lights')
                self.screenshot(f + 1)
            line = g.on_to('v_painted')
        for number in breaks:
            self.m.c(f'delete {number}')
        in_step = abs(e.f - len(self.loudness)) <= 1 and max(map(abs, gaps)) <= 1
        check(in_step, f'the screen is out of step with the digi: {min(gaps)}..{max(gaps)}')
        print(f'{e.f} frames of the speech match, their work done by line {max(ends)}', flush=True)

    # ---- the drive checks ----
    def variables(self):
        """gate.s's variables as the model takes them"""
        base = self.g.labels['vs_ph']
        block = self.m.mem(base, 64)

        def get(name, n=1):
            at = self.g.labels['vs_' + name] - base
            return block[at] if n == 1 else list(block[at : at + n])

        names = ('cur', 'busy', 'rvf', 'rv1', 'sky', 'want', 'rdy')
        values = {name: get(name) for name in names}
        return (
            values
            | {'dst': get('dst', 4), 'oink': get('oink', 4), 'led': get('led', 4)}
            | {'step': get('step', 2)}
        )

    def checks_screen(self, v):
        """the drives, the disks and the text"""
        names = ('dst', 'oink', 'led', 'step', 'cur', 'rvf', 'rv1')
        want, inks, characters = voice.checks(*(v[k] for k in names))
        got, colours = bytearray(self.m.mem(SCREEN, 800)), bytearray(self.g.colours(CRAM, 800))
        for k in (0, 1):  # the arrow over a disk that waits blinks: there or not
            at = 40 * voice.grid.ARROW_ROW + voice.grid.DISK_COL[k] + 1
            if v['step'][k] == 0 and v['dst'][k + 1] == voice.RUNS and got[at]:
                self.match('arrow', got[at : at + 2], bytes(voice.grid.art()[4]))
                got[at : at + 2] = want[at : at + 2]
        for at, character in enumerate(want):  # a blank cell's colour shows nothing
            if not character:
                colours[at] = inks[at]
        self.match('grid', got, want)
        self.match('grid ink', colours, inks)
        bank = self.m.mem(CHARACTERS, 2048) if characters else b''
        for code, rows in characters.items():
            self.match(f'character {code}', bank[8 * code : 8 * code + 8], rows)
        below = 40 * race.ROW
        self.match('empty rows', self.m.mem(SCREEN + below, 1000 - below), self.model.scr[below:])
        ink = self.g.colours(CRAM + below, 1000 - below)
        self.match("empty rows' ink", ink, self.model.col[below:])
        self.text_mode()

    def nothing_jumps(self, before, v):
        """a drive starts with its flash and runs on a frame at a time, a disk rises a step at a
        time, and no two drives start at once"""
        now = v['dst'] + v['step']
        for a, b in zip(before or now, now):
            check(b in (a, a + 1) or (a, b) == (255, 0), f'frame {self.model.f}: {before} {now}')
        check(v['dst'].count(1) <= 1, 'two drives start at once')
        return now

    def flag(self, wave):
        """the starter's flag, green, a frame of its wave"""
        mask, inks = race.finish(wave)
        self.register('flag sprites', 0xD015, [mask])
        self.register('green wave', 0xD027, inks, 15)
        phases = [0xF1 + (self.model.f + 2 * k & 7) for k in range(8)]
        self.register('flag phase', SCREEN + 0x3F8, phases)

    def checks(self):
        g, e = self.g, self.model
        breaks = [g.stop_at('vs_painted'), g.stop_at('vs_border')]
        glass = self.m.mem(SPRITES, 128)  # the reflection stays where the voice left it
        start, wave, before, lights, talked, done = e.f, 0, None, None, False, set()
        for _ in range(300):
            g.on_to('vs_painted')
            check(g.word(2) == e.f, f'the checks skip frame {e.f}')
            v = self.variables()
            talked |= bool(v['busy'] & 8)
            self.checks_screen(v)
            before = self.nothing_jumps(before, v)
            done |= {('drive', k) for k in range(4) if v['dst'][k] == voice.RUNS}
            done |= {('disk', k) for k in (0, 1) if v['step'][k] == 24}
            # the VIC still shows the frame before, the registers have the next one
            self.screenshot(e.f, (wave - 1 if wave else -1, lights, glass))
            waving = v['want'] == voice.GO and wave < voice.WAVES
            check(v['sky'] == waving, f'frame {e.f}: the borders {"open" if v["sky"] else "shut"}')
            ready = v['cur'] == voice.GO
            if ready and wave < voice.WAVES:
                self.flag(wave)
                wave += 1
            else:
                self.register('sprites off', 0xD015, [0])
                if wave == voice.WAVES:
                    break
            lights = race.start_lights(v['rdy'], ready) if v['sky'] else None
            if v['sky']:
                line = g.on_to('vs_border')
                check(line in BORDER_LINES, f'the border on line {line}')
            e.f += 1
        else:
            raise AssertionError('no start within 300 frames')
        for number in breaks:
            self.m.c(f'delete {number}')
        everything = {('drive', k) for k in range(4)} | {('disk', 0), ('disk', 1)}
        check(done == everything, f'not all of the grid seen: {done}')
        check(talked, 'nothing was said to drive 11')
        print(f'{e.f - start + 1} frames of the drive checks match, to the end of the flag')

    def last_line(self):
        """the text once the drives have left the grid"""
        dark = T.syms(PHOENIX / 'sides.lbl')['lv_dark']
        self.m.c(f'break {dark:04x}')
        for _ in range(20):
            if f'(C:${dark:04x})' in self.m.c('x', 60) and self.g.get('intro_stage') == 0x33:
                break
        else:
            raise AssertionError('the drives did not leave')
        ink, text = voice.LINES[13]
        first, end = voice.letters.columns(text)
        row = 40 * voice.TEXT_R
        inks = bytes(ink if first <= c < end else 0 for c in range(40))
        self.match("the last line's colour", self.g.colours(CRAM + row, 40), inks)
        self.m.c('bank ram')  # the screen and its characters lie under the KERNAL
        codes = bytes(voice.TXT - voice.letters.COL0 + c for c in range(40))
        self.match('the last line', self.m.mem(SCREEN + row, 40), codes)
        for code, rows in voice.text_chars(text).items():
            self.match(f'character {code}', self.m.mem(CHARACTERS + 8 * code, 8), rows)
        self.m.c('bank cpu')
        print(f'the last line matches: {text}', flush=True)


# ---- the pace, and on to the picture ----
def pace(grid, shots, wanted):
    """the speech left to run, looked at now and then"""
    m, start = grid.m, time.time()
    while not (m.pc() is not None and grid.talking() and 0 < grid.word(2) < 700):
        check(time.time() - start < 600, 'no speech')
        m.run(0.3)
    gaps, left = [], list(wanted)
    while grid.talking() and time.time() - start < 900:
        f, digi = grid.word(2), grid.played() * VECTOR // 156
        gaps.append(digi - f)
        while left and f >= left[0]:
            if shots:
                grid.shot(shots / f'voice{left[0]:03d}.bmp')
            print(f'  frame {f}, the digi at {digi}', flush=True)
            left.pop(0)
        m.run(0.02)
    print(f'the digi ahead of the screen by {min(gaps)} to {max(gaps)} frames, {len(gaps)} looks')
    check(max(gaps) - min(gaps) <= 3, 'the screen falls behind the digi')


def to_picture(grid, shots):
    """the drive checks as they go, until the title picture's displayer runs"""
    m, start, stages, taken = grid.m, time.time(), [], set()
    names = {0x30: 'gate1', 0x24: 'gate2', 0x31: 'gate3'}
    while time.time() - start < 300:
        m.run(0.1)
        stage = grid.get('intro_stage')
        if not stages or stages[-1] != stage:
            stages.append(stage)
            print(f'  stage ${stage:02x}, disks and drives {grid.get("vs_lit"):06b}', flush=True)
        name = names.get(stage)
        early = name == 'gate1' and time.time() - start < 1
        if shots and name and name not in taken and not early:
            grid.shot(shots / f'{name}.bmp')
            taken.add(name)
        pc = m.pc() or 0
        in_displayer = 0x40F0 <= pc <= 0x4100 or 0x8200 <= pc < 0x8400
        if in_displayer and m.mem(0x4104, 3) == b'\x4c\x03\x82':
            print('then the picture')
            return
    raise AssertionError(f'the checks stop at stage ${stages[-1]:02x}')


def main():
    options = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    options.add_argument('frames', nargs='*', type=int)
    options.add_argument('--exact', action='store_true')
    options.add_argument('--samples', action='store_true')
    options.add_argument('--shots', type=Path)
    options.add_argument('--sid', default='6581', choices=('6581', '8580'))
    args = options.parse_args()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    wanted = sorted(args.frames) or [30, 120, 240, 330, 440, 530, 600, 690]
    grid = Grid(args.sid)
    try:
        if args.samples:
            samples(grid, args.sid)
        elif args.exact:
            exact = Exact(grid, args.shots, wanted)
            exact.speech()
            exact.checks()
            exact.last_line()
        else:
            pace(grid, args.shots, wanted)
        to_picture(grid, args.shots)
    finally:
        grid.m.close()
    print('PASS')


if __name__ == '__main__':
    main()
