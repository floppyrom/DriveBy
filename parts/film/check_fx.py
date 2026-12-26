"""The film's effect engine (src/fx.s) and the scenes' generated code in py65 against their model
(fx.Engine), frame by frame: the levels, the screen, the bitmap and colour RAM, the shake, the
ripples and every sprite's place, picture, colour and size. Then the cycles a frame, and where they
go.

    python3 parts/film/check_fx.py [-v] [scene ... (default: all)]
"""

import bisect
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tools'))
import build
import demotools as T
import fx
import moves
import numpy as np
import pictures
import scenes
import searchlights as lights
from py65.devices.mpu6502 import MPU

OUT = scenes.ROOT / 'build' / 'phoenix' / 'film'
CRAM = 0xD800
PARTS = {
    'fx_frame': 'frame',
    'fx_cmds': 'commands',
    'fx_sprites': 'sprites',
    'fx_gen': 'levels, cells',
    'fx_overlay': 'overlay',
}


class Cpu(MPU):
    """the 6502 with the undocumented opcodes the film uses: LAX (zp),y and SAX abs"""


def lax_iny(self):
    self.a = self.x = self.memory[self.IndirectYAddr()]
    self.FlagsNZ(self.a)
    self.pc += 1


def sax_abs(self):
    self.memory[self.AbsoluteAddr()] = self.a & self.x
    self.pc += 2


Cpu.instruct, Cpu.cycletime, Cpu.extracycles = MPU.instruct[:], MPU.cycletime[:], MPU.extracycles[:]
for op, f, n, x in ((0xB3, lax_iny, 5, 1), (0x8F, sax_abs, 4, 0)):
    Cpu.instruct[op], Cpu.cycletime[op], Cpu.extracycles[op] = f, n, x


def assemble(name, source):
    """a source text's bytes"""
    path = OUT / f'{name}.s'
    path.write_text(source)
    T.tass(path, path.with_suffix('.bin'), flags=['-a', '-B', '-b'])
    return path.with_suffix('.bin').read_bytes()


class Check:
    """one scene: its code in a 6502 beside its model"""

    def __init__(self, name):
        self.name, self.number = name, scenes.NAMES.index(name)
        self.scene, self.images, self.picture = scenes.make(
            self.number, pictures.load(), scenes.cues()
        )
        self.second = self.number & 1  # which of the two buffers
        self.screen, self.pointers = (0x7C00, 0xE4) if self.second else (0x5C00, 0x64)
        self.bitmap = self.screen & 0xE000
        self.cpu, self.cycles, self.where = Cpu(), [], {}
        self.memory = self.cpu.memory
        self.load()
        self.engine = fx.Engine(self.scene, self.picture[1])
        self.colours = bytearray(self.picture[2])  # what colour RAM should be

    def put(self, at, data):
        self.memory[at : at + len(data)] = list(data)

    def load(self):
        """the code, the effect buffer, the pictures, and what the film's program has besides"""
        OUT.mkdir(parents=True, exist_ok=True)
        name = f'fxtest_{self.name}'
        code, away = build.effects(self.number, self.scene, f'{name}_buf')
        image = assemble(
            name,
            f'rip_wave = $0380\nfilm_split = $0384\n*=$0a00\n.include "{HERE}/src/fx.s"\n'
            f'*=SPCODE\n.include "{HERE}/src/fxspr.s"\n.include "{OUT}/{name}_buf.s"\n',
        )
        self.size = f'{len(code)} bytes' + (f' and {len(away)} at ${fx.AWAY:04x}' if away else '')
        self.labels = T.syms(OUT / f'{name}.lbl')
        marks = sorted((self.labels[n], what) for n, what in PARTS.items() if n in self.labels)
        self.mark_at, self.mark_name = zip(*marks)
        self.put(0x0A00, image)
        for at, data in self.scene.spares():
            self.put(at, data)
        self.put(self.screen, self.picture[1])
        self.put(CRAM, self.picture[2])
        if self.name == 'watch':
            self.load_watch()
        self.memory[self.labels['scrsel']] = self.second
        buffer = 0xF000 if self.second else 0xE000
        self.call(self.labels['fx_scene'], buffer & 255, buffer >> 8)
        self.where.clear()
        bitmap = pictures.bitmap(self.picture[0])
        self.put(self.bitmap, bitmap)
        for i, data in enumerate(self.images):  # some places hold tables: moves.stash
            if data:
                self.put(fx.address(i, self.second), data)
        for at, data, _ in getattr(self.scene, 'extra', []):  # what the end has in the other buffer
            self.put(at, data)

    def load_watch(self):
        """the searchlights' tables and the pictures the script copies, which the program has"""
        self.put(lights.TABLES_AT, assemble('lights_test', lights.tables()))
        for line in build.store(self.scene.store).splitlines():
            if line.startswith('*='):
                at = int(line[3:], 16)
            else:
                values = line.split('.byte')[1].split(',')
                data = [int(v.replace('$', '0x'), 0) for v in values]
                self.put(at, data)
                at += len(data)

    def call(self, address, a=0, x=0):
        """a subroutine to its end; its cycles go to the parts of the code they were spent in"""
        q = self.cpu
        self.put(0x0200, [0x20, address & 255, address >> 8])
        q.pc, q.a, q.x, q.sp = 0x0200, a, x, 0xFF
        for _ in range(200000):
            if q.pc == 0x0203:
                return
            pc, before = q.pc, q.processorCycles
            q.step()
            i = bisect.bisect_right(self.mark_at, pc) - 1
            part = self.mark_name[i] if i >= 0 else 'frame'
            self.where[part] = self.where.get(part, 0) + q.processorCycles - before
        raise AssertionError(f'runaway at ${q.pc:04x}')

    def pointer(self, label):
        at = self.labels[label]
        return self.memory[at] | self.memory[at + 1] << 8

    def frame(self, f):
        """a frame on both; what differs"""
        if self.name == 'control':  # the song's page that is playing, for the scope
            now = 156 * (scenes.CUTS[self.number] + f) + 105
            self.put(0x8000, moves.played()[now & ~255 : (now & ~255) + 256])
            self.put(self.labels['now'], [now & 255, 0x80])
        before = self.cpu.processorCycles
        self.call(self.labels['fx_frame'])
        self.call(self.pointer('to_late'))
        self.cycles.append(self.cpu.processorCycles - before)
        self.engine.step()
        errors = [*self.levels(), *self.sprites()]
        if self.name == 'watch':
            errors += self.watch()
        errors += [*self.ripples(), *self.bitmap_pixels(), *self.screens(), *self.own_sprites()]
        return errors

    # ---- the comparisons ----
    def levels(self):
        for i, level in enumerate(self.engine.lev):
            got = self.memory[0x10 + i] << 8 | self.memory[0x20 + i]
            if got != level:
                yield f'level {i}: {got:04x} want {level:04x}'
        if self.memory[0x63] != self.engine.shake:
            yield 'shake'

    def sprite(self, i):
        """sprite i as the VIC has it: x, y, picture, colour, flags"""
        v = self.memory

        def bit(register):
            return v[register] >> i & 1

        flags = bit(0xD01D) | bit(0xD017) << 1 | bit(0xD01C) << 2 | bit(0xD01B) << 3
        x = v[0xD000 + 2 * i] + 256 * bit(0xD010)
        picture = v[self.screen + 0x3F8 + i]
        return x, v[0xD001 + 2 * i], picture, v[0xD027 + i] & 15, flags

    def lit(self):
        """the watch's jet shows its underside in the beams: sprite 7 too"""
        return self.name == 'watch' and self.engine.lev[3] >> 8

    def sprites(self):
        shown = {i: sprite for i, sprite in enumerate(self.engine.spr) if sprite}
        want = getattr(self.scene, 'fixed', 0) | (0x80 if self.lit() else 0)
        for i in (*shown, *self.engine.extra):
            want |= 1 << i
        if self.memory[0xD015] != want:
            yield f'$d015 {self.memory[0xD015]:02x}'
        for i, s in shown.items():
            picture = self.pointers + s['ptr'] + s['step'] & 255
            want = (2 * (s['x'] >> 8), s['y'] >> 8, picture, s['col'], s['flags'])
            if self.sprite(i) != want:
                yield f'sprite {i}: {self.sprite(i)} want {want}'

    def watch(self):
        """the searchlights' beams, and the jet's underside in them"""
        v = self.memory
        if self.lit():
            assert self.engine.spr[6] and not self.engine.spr[7]
            top, under = self.sprite(6), self.sprite(7)
            same_place = top[0] == under[0] and top[1] + 1 == under[1]
            if not (same_place and under[2:4] == (0xE4, 15) and top[4] & under[4] & 1):
                yield "the jet's underside"
        sizes = tuple(v[r] & 63 for r in (0xD017, 0xD01B, 0xD01C, 0xD01D))
        if sizes != (lights.EXPAND_Y, lights.BEHIND, lights.MULTI, lights.EXPAND_X & 63):
            yield 'beam priority or expansion'
        for lamp in range(2):
            level = self.engine.lev[lamp] >> 7
            assert 0 <= level < 64
            for band, colour in enumerate(lights.COLOURS):
                slot = 2 * band + lamp
                x, y, picture = lights.placement(lamp, level, band)
                if self.sprite(slot)[:4] != (x + 24, y + pictures.TOP - 1, picture, colour):
                    yield f'beam sprite {slot}: {self.sprite(slot)}'

    def ripples(self):
        on, off, at = (self.memory[self.labels[k]] for k in ('z_on', 'z_off', 'z_at'))
        want = self.engine.rip
        if (on and (on, off, at)) != (want and (want['on'], want['off'], want['at']) or 0):
            yield f'ripples: {on, off, at} want {want}'

    def bitmap_pixels(self):
        """the bitmap below its first two rows, where a scene changes it"""
        want = self.engine.pairs
        if want is None:
            return
        got = pictures.pairs_of(bytes(self.memory[self.bitmap : self.bitmap + 6400]))
        ys, xs = np.nonzero(got[16:] != want[16:])
        if len(ys):
            place = f'lines {ys.min() + 16}-{ys.max() + 16}, x {xs.min()}-{xs.max()}'
            yield f'the bitmap differs: {place}, {len(ys)} pixels'

    def screens(self):
        """the screen and colour RAM, but for the cells that the watch's flashes hide (moves.boat)"""
        screen = bytearray(self.memory[self.screen : self.screen + 800])
        cram = bytearray(v & 15 for v in self.memory[CRAM : CRAM + 800])
        for cell, colour in getattr(self.engine, 'hiding', {}).items():
            if (screen[cell], cram[cell]) != (colour * 17, colour):
                yield f'cell {cell}: {screen[cell]:02x} {cram[cell]:x}, want colour {colour}'
            screen[cell] = cram[cell] = 0
        for cell, colour in self.engine.cram.items():
            self.colours[cell] = colour
        for what, got, want in (
            ('screen', screen, self.engine.scr),
            ('colour RAM', cram, self.colours),
        ):
            if got != want:
                yield f'{what} differs at {[i for i in range(800) if got[i] != want[i]][:5]}'

    def own_sprites(self):
        """the sprites that the scene's own code sets"""
        if self.name == 'watch' and self.engine.extra:  # its interrupt does
            self.put(0x0200, [0x20, 0x04, 0x02])
            self.put(0x01FD, [0x24, 0x03, 0x02])  # what an interrupt at $0203 leaves on the stack
            self.cpu.pc, self.cpu.sp = moves.boat_labels()['bo_split'], 0xFC
            while self.cpu.pc != 0x0203:
                self.cpu.step()
        for i, places in self.engine.extra.items():
            for x, y, picture, colour, flags in places:
                want = (x, y, self.pointers + picture & 255, colour, flags)
                if self.sprite(i) != want:
                    yield f'own sprite {i}: {self.sprite(i)} want {want}'


def run(name):
    """a whole scene: the frames that differ, and the report"""
    check, bad, out = Check(name), 0, []
    n = check.scene.frames
    for f in range(n):
        errors = check.frame(f)
        if errors:
            bad += 1
            if bad <= 3:
                out.append(f'frame {f}: {errors[:4]}')
    cycles = check.cycles
    if '-v' in sys.argv:
        dearest = sorted(sorted(range(n), key=lambda i: -cycles[i])[:24])
        out.append('  ' + ', '.join(f'{i}: {cycles[i]}' for i in dearest))
    spent = ', '.join(f'{part} {c // n}' for part, c in check.where.items())
    out.append(
        f'{name:8s} {n:4d} frames, {bad} differ; {sum(cycles) // n:4d} cycles a frame, '
        f'at most {max(cycles)} ({spent}); buffer {check.size}'
    )
    return bad, '\n'.join(out)


def main():
    names = [a for a in sys.argv[1:] if a != '-v'] or scenes.NAMES
    bad = 0
    with Pool(4) as pool:
        for wrong, text in pool.imap(run, names):
            print(text, flush=True)
            bad += wrong
    if bad:
        raise SystemExit('FAIL')
    print('PASS')


if __name__ == '__main__':
    main()
