"""The volcano's code on the C64 (parts/jelly/volcano.s and host.s's params) in py65 against
volcano.py: games with the pilot, with a wild stick, with eruptions and the rounds after them.
Compared picture by picture: the parameters for the drives, the whole state, the gags, the sprites,
the eyes; then the colour changes for every height of the lake. Prints the cycles.

    . .tools/env.sh && python3 parts/jelly/build.py
    python3 tests/jelly/check_volcano.py [pictures a game]
"""

import random
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'models' / 'jelly'), str(ROOT / 'parts' / 'jelly')]
import draw as D
import run
import volcano as V

UNITS, SCREEN, SPRITES = 0x8200, 0xC000, 0xD000
GAGS = (
    'asleep', 'in love', 'PHEW!', 'OOF!', 'dizzy', 'uh-oh', 'HMPH!', 'WHEE!', 'HUH?', 'MWAH!',
    'HA HA', 'scream',
)  # fmt: skip
STATE = (
    'vlev', 'vgoal', 'vnxt', 'vwarn', 'vspl', 'vupt', 'vert', 'vy', 'vsm', 'vjump', 'pnext',
    'vhard', 'vlaugh', 'valone',
)  # fmt: skip
BY_JELLY = ('vgag', 'vheat', 'vcry', 'vbn', 'vr', 'vbore')


class Program:
    """the part's program in a 6502"""

    def __init__(self):
        self.labels = run.program(100)
        at, code = run.T.program(run.OUT / 'host.prg')
        memory = [68] * 65536  # what no code sets
        memory[at : at + len(code)] = code
        self.cpu = MPU(memory=memory)
        self.memory = self.cpu.memory
        self.reader = self.get('vi_get', 3)[1:]
        self.looks = [v for eyes in V.EYES for v in (*eyes, 0)]
        self.cycles = {k: [] for k in ('params', 'vo_step', 'eyes', 'vl_list')}

    def get(self, name, n):
        at = self.labels[name]
        return list(self.memory[at : at + n])

    def set(self, name, *values):
        at = self.labels[name]
        self.memory[at : at + len(values)] = values

    def set_word(self, name, value):
        self.set(name, value & 255, value >> 8)

    def call(self, name):
        """a subroutine to its end; its cycles are kept for the report"""
        cpu = self.cpu
        self.memory[0x1FE], self.memory[0x1FF] = 0xFE, 0xFF
        cpu.sp, cpu.pc = 0xFD, self.labels[name]
        start = cpu.processorCycles
        while cpu.pc != 0xFFFF:
            cpu.step()
        if name in self.cycles:
            self.cycles[name].append(cpu.processorCycles - start)

    def start(self):
        """vo_init, which unpacks the sprites. Its reading moves on through the packed data: back to
        the start for another game"""
        self.set('vi_get', self.get('vi_get', 1)[0], *self.reader)
        self.call('vo_init')
        own = [b for s in V.SPRITES for b in [*s, 0]]
        assert self.memory[SPRITES : SPRITES + len(own) + 9 * 64] == own + self.looks


def signed(v):
    return v - 256 * (v > 127)


def expect(got, want, what):
    if got != want:
        sys.exit(f'{what}:\n{got} for\n{want}')


def stick_script(game, rnd):
    """the stick by picture: the pilot's games leave it alone, the others move it at random, all
    through or on and off"""
    held = 0

    def stick(f):
        nonlocal held
        if game % 3 and rnd.random() < 0.2:
            moves = game % 3 == 1 or f % 300 < 150
            held = rnd.choice((0, 0, 1, 4, 8, 4, 8, 16, 20, 24, 5, 17)) if moves else 0
        return held

    return stick


class Game:
    """a game on both, for n pictures"""

    def __init__(self, program, number, n):
        self.p, self.number, self.n = program, number, n
        self.ouches, self.gags = 0, [0] * (len(GAGS) + 1)

    def play(self):
        p, rnd = self.p, random.Random(self.number)
        p.start()
        p.set('pidle', 255)
        p.set('vpt', 1)
        for name in ('pprev', 'pnext', 'ptilt', 'vside', 'vpup', 'vpf', 'vhard'):
            p.set(name, 0)
        seed = [rnd.randrange(256) for _ in range(4)]
        p.set('vr', *seed)
        V.ROUND = 960 if self.number % 2 else self.n // 3  # shorter rounds, in the program too
        for name, value in (('vs_rl', V.ROUND & 255), ('vs_rh', V.ROUND >> 8)):
            p.memory[p.labels[name] + 1] = value

        script, sticks, params = stick_script(self.number, rnd), {}, {}

        def stick(f):
            sticks[f] = script(f)
            return sticks[f]

        def drive_parameters(f):
            self.parameters(f, sticks[f - 1], params[f])

        erupt, was = self.n // 2, [0] * 4
        game = V.play(self.n, stick, V.Game(seed), erupt, params)
        for c, (state, new, old, rows) in enumerate(game, 1):
            if c == 1:
                drive_parameters(2)
            if c == erupt:
                p.set('vert', 1)
            drive_parameters(c + 2)
            p.set_word('cnum', c)
            self.where = f'game {self.number} picture {c}'
            spans = [(min(r), max(r)) if r else (0, 0) for r in rows]
            self.state(state, spans)
            nobody = [(0, 0, 0)] * 4
            eyes = [D.eyes(o, old and old[k]) for k, o in enumerate(new)] if new else nobody
            self.sprites(state, eyes, spans, c & 1)
            self.ouches += sum(v == V.CRY for v in state.cry)
            for k in range(4):
                self.gags[state.gag[k]] += state.gag[k] != was[k]
            was = list(state.gag)

    def parameters(self, f, stick, want):
        """picture f's tilt and jumps for the drives"""
        p = self.p
        p.set_word('pp', 0x334)
        p.memory[0x334] = stick
        p.set_word('fnum', f - 1)
        p.call('params')
        tilt, jumps = p.get('fblock', 4)[2:]
        expect((signed(tilt), jumps), want, f'game {self.number} picture {f}: the parameters')

    def state(self, g, spans):
        """a step of the game; spans: by jelly its first and last row"""
        p = self.p
        p.set('vfr', *(first for first, _ in spans))
        p.set('vlr', *(last for _, last in spans))
        p.call('vo_step')
        low, high = p.get('vt', 2)
        got = [low | high << 8, *(p.get(name, 1)[0] for name in STATE)]
        got += [v for name in BY_JELLY for v in p.get(name, 4)]
        got += [t if gag else 0 for t, gag in zip(p.get('vgt', 4), g.gag)]
        want = [
            g.t, g.lev, g.goal, g.nxt, g.warn, g.spl, g.upt, g.ert, g.y, g.sm, g.jumps, g.next,
            g.hard, g.laugh, g.love, *g.gag, *g.heat, *g.cry, *g.bn, *g.r, *g.bore,
            *(t if gag else 0 for t, gag in zip(g.gt, g.gag)),
        ]  # fmt: skip
        expect(got, want, f'{self.where}: the state')

    def shown(self, slot, k):
        """sprite k of the picture that is made: x, y and colour"""
        p = self.p
        high = p.get('SPMSB', 2)[slot] >> k & 1
        j = 8 * slot + k % 8
        x, y, colour = (p.get(name, 16)[j] for name in ('SPX', 'SPY', 'SPC'))
        return (x | high << 8) - 24, y - 50, colour & 15

    def sprites(self, g, eyes, spans, slot):
        """the eyes (sprites 0-3) from the units' heads, and the game's own (4-7)"""
        p = self.p
        for k, (x, y, look) in enumerate(eyes):
            unit, i = divmod(k, 2)
            p.memory[p.labels['ustart'] + unit] = 100
            x = 2 * x + 13
            at = UNITS + 256 * unit + 100 + 3 * i
            p.memory[at : at + 3] = [x & 255, y + 40 - D.EYEOFF[k], look | (x >> 8) << 7]
        p.set('scrh', SCREEN >> 8)
        p.call('eyes')
        on, behind = p.get('SPON', 2)[slot], p.get('SPBACK', 2)[slot]
        for k, (x, y, look) in enumerate(eyes):
            picture, colour = g.eyes(k, look)
            low, side = g.move(k)
            wide = picture >= V.WIDE
            pointer = 64 + (picture - V.WIDE if wide else len(V.SPRITES) + picture)
            got = (*self.shown(slot, k), p.memory[SCREEN + 0x3F8 + k], on >> k & 1, behind >> k & 1)
            want = ((2 * x + 13 ^ side) - 24, y - 10 - D.EYEOFF[k] + low, colour, pointer, 1, 0)
            expect(got, want, f'{self.where}: eyes {k}')
            s = 4 + k
            own = g.sprite(k, spans[k], 2 * x - 11)
            got, want = (on >> s & 1,), (0,)
            if own:
                got += (*self.shown(slot, s), p.memory[SCREEN + 0x3F8 + s], behind >> s & 1)
                want = (1, own[1], own[2], own[3], 64 + own[0], 1 - own[4])
            expect(got, want, f'{self.where}: sprite {s}')


def lake(p):
    """the list of the colour changes with the lake at every line: on the way up, on the way down,
    and jumping about"""
    p.start()
    p.call('vl_make')
    for y in [*range(200, -1, -1), *range(201), *random.Random(2).sample(range(201), 201)]:
        p.set('vly', y)
        p.call('vl_list')
        colours, lines = p.get('SKC', 20), p.get('SKL', 20)
        n = colours.index(0)
        got = [(line - 50, colour) for line, colour in zip(lines[:n], colours)]
        # bit 7: the last one, or two lines before the next one with a badline between them
        changes = V.lake(y)
        want = [
            (line, colour | (after is None or after[0] - line == 2 and after[0] % 8 == 2) << 7)
            for (line, colour), after in zip(changes, [*changes[1:], None])
        ]
        expect((got, lines[n]), (want, 250), f'the lake at {y}')


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 700
    program = Program()
    gags = [0] * (len(GAGS) + 1)
    for number in range(6):
        game = Game(program, number, n)
        game.play()
        gags = [a + b for a, b in zip(gags, game.gags)]
        who = ('the pilot', 'any stick', 'both in turn')[number % 3]
        print(f'game {number}, {who}: {n} pictures, {game.ouches} times ouch: exact', flush=True)
    print('gags: ' + ', '.join(f'{name} {count}' for name, count in zip(GAGS, gags[1:])))
    lake(program)
    spent = [f'{k} {sum(v) // len(v)} {max(v)}' for k, v in program.cycles.items()]
    print('the lake at every line: exact; cycles, on average and at most: ' + ', '.join(spent))
    print('PASS')


if __name__ == '__main__':
    main()
