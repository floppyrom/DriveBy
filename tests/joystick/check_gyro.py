"""The gyro's code (parts/joystick/gyro.s) in py65 against its model (gyro.py), and the fight on its
glass (gunsight.s) against gunsight.py.

    . .tools/env.sh && python3 tests/joystick/check_gyro.py [TILTS a look] [PICTURES a fight]

The gyro, in every look, for a walk over the tilts: the ball's cells in the bitmap, their colours,
the lamp's and the tube's, the sprites; then the look's 44 pattern tables.

The fight, with every weapon, the pilot's own flying and then a stick that does anything: picture by
picture its state, the pilot's next move, the sprites; and where those go on to between two pictures
(gl_way).
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JOYSTICK = ROOT / 'parts' / 'joystick'
sys.path[:0] = [str(ROOT / 'wulf64' / 'tools'), str(JOYSTICK)]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'models' / 'joystick')]
import demotools as T
import gunsight as W
import gyro as G
import joystick
from mpu6502x import MPU

OUT = ROOT / 'build' / 'joystick'
SCREEN, BITMAP, CRAM, VIC = 0x0400, 0x2000, 0xD800, 0xD000
RETURN = 0xFFFF
TABLES_THERE = 44  # gnext: no table left to make
WEAPONS = ('the gun', 'the laser', 'the missile')
GUN, LASER, MISSILE = range(3)
SRC = """
        .cpu "6502i"
SCREEN = $0400
BITMAP = $2000
joy     = $20                   ; (host.s's)
ticks   = $21
ftap    = $14
tx      = $61
tz      = $62
aidle   = $6a
AUTOWAIT = 75
CARD    = 0
GLIDE   = 1
gclk    = $08
ubrd    = $76
QSL     = $c100
QSH     = $c201
QXL     = $fd00
QXH     = $fe00
        .include "gyroconst.inc"
        .include "gunconst.inc"
        .include "gyromem.inc"
        * = $1000
gmload
        .include "gyromask.inc"
gym_end
        * = $7000
        .dsection gyi
        .dsection gyj
gtload  .logical GTB
        .dsection gyr
gte     .cerror * > $c400 || GTB < gvars_end
        .endlogical
gyi_end
        * = $8000
        .dsection gyb
gyb_end
        * = $9000
        .dsection gyc
        .dsection gyd
gyd_end
        * = $a000
        .dsection guc
guc_end
        * = $b000
        .dsection gum
gum_end
        * = $b800
        .dsection gup
        .dsection gus
gup_end
        .include "gyro.s"
        .include "gunsight.s"
"""


def signed(v):
    return v - 256 * (v > 127)


def check(ok, message):
    if not ok:
        sys.exit(message)


class Instrument:
    """the instrument's code in a 6502, with as much of a C64 around it as it needs: the raster line
    where it waits for one, and the RAM under the I/O area where it banks that in"""

    def __init__(self, rnd):
        G.asm(OUT)
        W.asm(OUT)
        source, prg = OUT / 'gyrotest.s', OUT / 'gyrotest.prg'
        source.write_text(SRC)
        self.labels = T.tass(source, prg, include=[OUT, JOYSTICK])
        at, code = T.program(prg)
        # nothing may lean on what was there
        memory = [rnd.randrange(256) for _ in range(65536)]
        memory[at : at + len(code)] = code
        self.case(memory)
        self.squares(memory)
        self.cpu = MPU(memory=memory)
        self.memory = self.cpu.memory
        self.under_io, self.io_out = [rnd.randrange(256) for _ in range(4096)], False
        self['ticks'] = self['gclk']  # the fight is up to date: gl_way has nothing to make up for

    def __getitem__(self, name):
        return self.memory[self.labels[name]]

    def __setitem__(self, name, value):
        self.memory[self.labels[name]] = value & 255

    def word(self, name):
        """a signed one"""
        at = self.labels[name]
        return signed(self.memory[at + 1]) << 8 | self.memory[at]

    def bytes(self, name, n):
        at = self.labels[name]
        return self.memory[at : at + n]

    def case(self, memory):
        """the instrument's case in the bitmap (build.py), its pictures"""
        code, kinds, _ = G.art()
        for cx, cy in kinds:
            at = BITMAP + 320 * (G.ROW + cy) + 8 * (G.COL + cx)
            memory[at : at + 8] = G.art_bytes(code, cx, cy)
        images = G.images()
        memory[0x3F40 : 0x3F40 + len(images)] = images

    def squares(self, memory):
        """host.s qsinit, qxinit: the quarter squares of 0-256 and of 256-510"""
        for low, high, first, n in (('QSL', 'QSH', 0, 257), ('QXL', 'QXH', 256, 255)):
            for i in range(n):
                square = (first + i) ** 2 // 4
                memory[self.labels[low] + i] = square & 255
                memory[self.labels[high] + i] = square >> 8

    def beam(self):
        """the raster line where the code waits for it"""
        m, at = self.memory, self.cpu.pc
        if at == self.labels['gl_w'] + 2:
            m[0xD012] = self.cpu.processorCycles // 63 & 255
        elif at == self.labels['u_low']:  # as the big blast does
            m[0xD011:0xD013] = 0x3B, 200
        elif at == self.labels['gb_try']:
            m[0xD011:0xD013] = 0x3B, 200 if self['gbp'] > 1 else self.labels['GBTOP'] + 8

    def bank(self):
        """the ball's code goes on under the I/O area, with $01 at $34"""
        m = self.memory
        if (m[1] & 7 == 4) != self.io_out:
            self.under_io, m[0xD000:0xE000] = m[0xD000:0xE000], self.under_io
            self.io_out = not self.io_out

    def call(self, name, each=None):
        """a subroutine to its end; its cycles. each: called after every instruction"""
        cpu = self.cpu
        self.memory[0x1FE], self.memory[0x1FF] = 0xFE, 0xFF
        cpu.sp, cpu.pc = 0xFD, self.labels[name]
        start = cpu.processorCycles
        while cpu.pc != RETURN:
            self.beam()
            cpu.step()
            self.bank()
            if each:
                each()
            check(cpu.processorCycles - start < 5_000_000, f'{name}: runaway')
        return cpu.processorCycles - start

    def place(self, n):
        return sprite_place(self.memory, n)

    def shows(self, n):
        return self.memory[VIC + 0x15] >> n & 1

    def sprites(self, want, at):
        check_sprites(self.memory, want, at)


# ---- the sprites ----
def sprite_place(memory, n):
    """a sprite's x and y as the VIC has them"""
    return memory[VIC + 2 * n] + 256 * (memory[VIC + 0x10] >> n & 1), memory[VIC + 1 + 2 * n]


def check_sprites(memory, want, at):
    """the sprites shown as one picture against the model's shapes, from the front: 0 the shot, 1
    the UFO, 2 the pointer, 3 and 4 the sight, 5 and 6 its edge, 7 the ball"""
    got, model = {}, {}
    for n in reversed(range(8)):
        if memory[VIC + 0x15] >> n & 1:
            x, y = sprite_place(memory, n)
            image = memory[SCREEN + 0x3F8 + n] * 64
            rows = [memory[image + 3 * j : image + 3 * j + 3] for j in range(21)]
            shape = [[row[i >> 3] >> (7 - i % 8) & 1 for i in range(24)] for row in rows]
            wide, high = memory[VIC + 0x1D] >> n & 1, memory[VIC + 0x17] >> n & 1
            put(got, x - 24, y - 50, memory[VIC + 0x27 + n] & 15, shape, wide, high)
    for x, y, colour, shape, size in reversed(want):
        put(model, x, y, colour, shape, size == 1, size > 0)
    wrong = sorted(k for k in set(got) | set(model) if got.get(k) != model.get(k))
    there = [(k, got.get(k), model.get(k)) for k in wrong[:6]]
    check(not wrong, f'{at}: the sprites differ (place, there, wanted): {there}')


def put(out, x, y, colour, shape, wide, high):
    """a sprite's pixels into a picture"""
    for j, row in enumerate(shape):
        for i, v in enumerate(row):
            if v:
                for b in range(1 + high):
                    for a in range(1 + wide):
                        out[x + (i << wide) + a, y + (j << high) + b] = colour


# ---- the gyro ----
def fixed_tables(gyro):
    tables = {
        'gparr': [v for row in G.PARR for v in row],
        'gparc': [v for row in G.PARC for v in row],
        'gslc': [v for row in G.SLC for v in row],
        'gpgt': [(G.TABS >> 8) + 4 * (i + G.NS2) for i in G.SLOPE],
    }
    for name, want in tables.items():
        check(gyro.bytes(name, len(want)) == want, f'the table {name}')


def ball(gyro, at, tx, tz, look):
    """the ball's cells in the bitmap"""
    for (row, column), want in G.window(tx, tz, look).items():
        place = BITMAP + 320 * (G.WROW + row) + 8 * (G.WCOL + column)
        got = gyro.memory[place : place + 8]
        check(got == want, f'{at}, cell {row},{column}: {got} for {want}')


def colours(gyro, at, look, press):
    _, kinds, _ = G.art()
    for (column, row), kind in kinds.items():
        if kind != 'g':
            one, two, three = G.colours(kind, look, press)
            cell = 40 * (G.ROW + row) + G.COL + column
            got = gyro.memory[SCREEN + cell], gyro.memory[CRAM + cell] & 15
            want = one << 4 | two, three
            check(got == want, f'{at}, cell {column},{row} ({kind}): colours {got} for {want}')


def pattern_tables(gyro, look):
    size = slice(G.ULO + G.U0 - 128, G.UHI + G.U0 - 128)
    for k in range(-G.NS2, G.NS2 + 1):
        for ladder in (0, 1):
            for odd in (0, 1):
                at = G.TABS + 256 * ((k + G.NS2) * 4 + 2 * ladder + odd)
                got, want = gyro.memory[at : at + 256], G.table(look, k, odd, ladder)
                same = got[size] == want[G.ULO : G.UHI]
                check(same, f'look {look}: the table {k}, {odd}, {ladder}')


def drawings(gyro, look, tilts, rnd):
    """the tilts one after the other; by drawing with all the tables there, the cycles of its
    steps"""
    gyro['glook'], gyro.memory[1] = look, 0x36
    gyro.call('gy_look')
    steady = []
    for k, (tx, tz) in enumerate(tilts):
        slip, press = rnd.randint(-18, 18), rnd.choice((0, 2, 3, 6))
        gyro['gtx'], gyro['gtz'], gyro['gslip'], gyro['gpress'] = tx, tz, slip, press
        gyro.call('gy_new')
        ready = gyro['gnext'] == TABLES_THERE  # else the tables it wants come first
        steps = []
        while True:
            cycles = gyro.call('gy_step')
            if gyro.cpu.p & 1:
                break
            steps.append(cycles)
        # a new look: the ball's step twice, black and in its colours
        check(not ready or len(steps) == 3 + (k == 0), f'look {look}: {len(steps)} steps')
        at = f'look {look}, tilt {tx},{tz}'
        ball(gyro, at, tx, tz, look)
        colours(gyro, at, look, press)
        gyro.sprites(G.sprites(tx, slip, look), f'{at}, slip {slip}')
        if gyro['gnext'] == TABLES_THERE:
            steady.append(steps)
        if k == len(tilts) // 2:
            idle = []
            while gyro['gnext'] != TABLES_THERE:
                idle.append(gyro.call('gy_idle'))
            print(f'{G.LOOKS[look]["name"]}: {len(idle)} times idle for tables, {sum(idle)} cycles')
    pattern_tables(gyro, look)
    return steady


# ---- the fight ----
STATE = ('udist', 'ushot', 'uhold', 'uhit', 'ublow', 'unear', 'useen', 'uon', 'uturn', 'ubolt')


def fight_state(gyro):
    speeds = [signed(gyro.memory[gyro.labels['uv'] + k]) for k in (0, 2)]
    score = 10 * gyro['uten'] + gyro['uone']
    return [
        *(gyro.word('ux'), gyro.word('uy'), *speeds, score, *gyro.bytes('urnd', 4)),
        *(signed(gyro['utm']), *(gyro[name] for name in STATE), gyro['uhurt']),
    ]


def model_state(f):
    return [
        *(f.x, f.y, f.vx, f.vy, f.score, *f.r),
        *(f.tm, f.dist, f.shot, f.hold, f.hit, f.blow, f.near, int(f.seen), int(f.on)),
        *(f.turn, f.bolt, f.hurt),
    ]


def steady_sprites(gyro, at):
    """a picture's sprites being put down: all the while the fight's two, while they are on, are
    where they were or where they go. A frame of a place half worked out would be a flicker"""

    def place(n):
        """x's low byte, its high bit, y: the VIC takes them one by one"""
        x, y = gyro.place(n)
        return x & 255, x >> 8, y

    before, seen = [place(n) for n in (0, 1)], (set(), set())

    def each():
        for n in (0, 1):
            if gyro.shows(n):
                seen[n].add(place(n))

    cycles = gyro.call('gy_step', each)
    for n in (0, 1):
        ends = [before[n]] + [place(n)] * gyro.shows(n)
        for there in seen[n]:
            fine = all(v in end for v, end in zip(there, zip(*ends)))
            check(fine, f'{at}: sprite {n} on its way from {ends[0]} to {ends[-1]} is at {there}')
    return cycles


class Glide:
    """gl_way: after 2, 4 and 6 more PAL frames (the interrupt's gl_add, gl_put) the fight's two
    sprites are where one, two and three more steps of the fight would put them. off: by kind of
    sprite how far they were off, in pixels"""

    KINDS = {1: 'its box or heart', 2: 'its bolt', 3: 'the missile'}

    def __init__(self, gyro):
        self.gyro, self.off = gyro, {}

    def shot_kind(self):
        """how sprite 0 moves: 0 it stays, 1 with the UFO, 2 the bolt, 3 the missile"""
        g = self.gyro
        if g['ublow']:
            return 1
        if g['glook'] == MISSILE:
            return 3 if g['ushot'] else 2 if g['ubolt'] else 1
        return 0 if g['ushot'] else 2

    def state(self):
        """while this is the same, the sprites fly on as they did"""
        g = self.gyro
        speeds = [g.memory[g.labels['uv'] + k] for k in (0, 2)]
        pictures = [*g.bytes('uwas', 2), g['ubolt'] > 9, g['unear'], g['ublow'] and g['uscl']]
        shown = g.memory[VIC + 0x15] & 3
        return self.shot_kind(), speeds, g['ublow'] > 0, shown, pictures

    def stays(self, kind):
        """which of the two do: near the rim the UFO and its box, in the big blast, in the beam"""
        g = self.gyro
        far = g['gldist'] >= g.labels['UGLIM']
        blast, beam = g['glook'] == MISSILE and g['ublow'], g['glook'] == LASER and g['ushot']
        held = bool(far or blast or beam)
        return kind == 0 or (kind == 1 and held), held

    def places(self):
        return [self.gyro.place(n) for n in (0, 1)]

    def check(self, at):
        g = self.gyro
        kept, shown = list(g.memory), [g.shows(n) for n in (0, 1)]
        state, kind = self.state(), self.shot_kind()
        still = self.stays(kind)
        by_frame = [self.places()]
        for _ in range(6):
            g.call('gl_add')
            g.call('gl_put')
            by_frame.append(self.places())
        for n in (0, 1):
            if shown[n] and still[n]:
                check(by_frame[6][n] == by_frame[0][n], f'{at}: sprite {n} should stay')
        for steps in range(4):
            glided = by_frame[2 * steps]
            # the same picture, so many frames late: made up for at once
            g.memory[:] = kept
            g['ticks'], g['gst'] = g['gclk'] + 2 * steps, g.labels['GS_SPR']
            g.call('gy_step')
            late = self.places()
            check(late == glided, f'{at}: {2 * steps} frames late at {late}, not {glided}')
            # so many steps on
            g.memory[:] = kept
            g['un'], g['gst'] = steps, g.labels['GS_SPR']
            if steps:
                g.call('gu_step')
            g.call('gy_step')
            if self.state() != state:
                continue  # the UFO turned, came nearer or was hit
            for n, there in enumerate(self.places()):
                if shown[n] and not still[n]:
                    name = 'the UFO' if n else self.KINDS[kind]
                    far = max(abs(a - b) for a, b in zip(glided[n], there))
                    self.off.setdefault(name, []).append(far)
        g.memory[:] = kept

    def report(self):
        for name, off in self.off.items():
            near = sum(v < 2 for v in off) / len(off)
            print(f'between the pictures {name}: {near:.1%} within a pixel, {max(off)} off at most')
            check(max(off) <= 3 and near >= 0.9, 'the glide is off')


def wild_stick(rnd, stick, first):
    """now and then another direction, with fire or without"""
    if first or rnd.random() < 0.15:
        return rnd.choice((0, 1, 2, 4, 8, 5, 9, 6, 10)) | 16 * rnd.randrange(2)
    return stick


def fight(gyro, glide, pictures, weapon, wild, change, seed):
    """a fight from its start. wild: a stick that does anything, not the pilot; change: the next
    weapon at any time. The cycles of its steps and of its sprites"""
    rnd = random.Random(seed)
    gyro.call('gy_init')
    gyro['aidle'], gyro['glook'] = 0, weapon - 1 if weapon else MISSILE
    gyro.call('gu_next')
    check(gyro['glook'] == weapon, 'gu_next')
    model, stick = W.Fight(), joystick.advance(None, 0, True)
    model.select(weapon)
    joy, held, slip, tap, steps, sprites = 0, 0, 0, 0, [], []
    for p in range(pictures):
        if change and rnd.random() < 0.08:
            gyro.call('gu_next')
            weapon = (weapon + 1) % 3
            model.select(weapon)
        n, (tx, tz, _, _, press) = rnd.choice((0, 1, 1, 2, 3, 3, 4, 8)), stick
        slip = G.slip(slip, tx)
        for name, value in (('gtx', tx), ('gtz', tz), ('tx', tx), ('tz', tz), ('joy', joy)):
            gyro[name] = value
        gyro['un'], gyro['gslip'], gyro['gpress'], gyro['ftap'] = n, slip, press, tap
        model.update(n, tx, tz, joy, tap)
        steps.append(gyro.call('gu_step'))
        at = f'{WEAPONS[weapon]}, picture {p} ({n} steps, tilt {tx},{tz}, stick {joy})'
        got, want = fight_state(gyro), model_state(model)
        check(got == want, f'{at}: the state is {got} for {want}')
        gyro.call('gy_new')
        if gyro['gnewc']:  # a new look: its sight comes with the ball
            gyro['gnewc'], gyro['gblook'], gyro['gbp'] = 0, weapon, 3
            while gyro['gbp']:
                gyro.call('gbtry')
        gyro['gst'] = gyro.labels['GS_SPR']
        sprites.append(steady_sprites(gyro, at))
        gyro.sprites(G.sprites(tx, slip, weapon, model.sprites()), at)
        check(gyro['ubrd'] == (2 if model.hurt else 0), f'{at}: the border')  # host.s: $d020
        glide.check(at)
        gyro.call('gu_pilot')
        joy = gyro.cpu.a
        check(joy == model.pilot(tx, tz), f'{at}: the pilot has {joy}')
        # fire, let go for less than a picture
        tap = int(wild and joy & 16 and rnd.random() < 0.3)
        if wild:
            joy = held = wild_stick(rnd, held, p == 0)
        stick = joystick.advance(stick, joy)
    return model.score, steps, sprites


def fights(gyro, pictures):
    glide = Glide(gyro)
    plans = [(weapon, wild, False) for weapon in range(3) for wild in (False, True)]
    for weapon, wild, change in [*plans, (GUN, False, True)]:
        seed = (3 if change else weapon) + 10 * wild
        score, steps, sprites = fight(gyro, glide, pictures, weapon, wild, change, seed)
        who = 'any stick' if wild else 'the pilot'
        print(
            f'{"each in turn" if change else WEAPONS[weapon]}, {who}: {score} shot down in '
            f'{pictures} pictures; a step {sum(steps) // len(steps)} cycles ({max(steps)} at '
            f'most), the sprites {sum(sprites) // len(sprites)} ({max(sprites)} at most)',
            flush=True,
        )
    glide.report()


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    pictures = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    OUT.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(1)
    gyro = Instrument(rnd)
    print(f'gy_init {gyro.call("gy_init")} cycles, gy_put {gyro.call("gy_put")}')
    fixed_tables(gyro)
    tilts = [(0, 0), (36, -36), (-36, 36), (30, 0), (0, 30), (0, -30), (-30, -30)]
    tilts += [(rnd.randint(-36, 36), rnd.randint(-36, 36)) for _ in range(count - len(tilts))]
    steady = [steps for look in (1, 2, 0) for steps in drawings(gyro, look, tilts, rnd)]
    totals = [sum(steps) for steps in steady]
    print(
        f'{3 * len(tilts)} drawings exact; a drawing {sum(totals) // len(totals)} cycles on '
        f'average, {max(totals)} at most, a step {max(map(max, steady))} at most'
    )
    fights(gyro, pictures)
    print('PASS')


if __name__ == '__main__':
    main()
