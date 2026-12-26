"""The film's effect engine, exactly as the C64 runs it (src/fx.s): its state, its command stream and
the code generated for each scene. A scene's effects are written with Scene (commands at frames) and
compiled to bytes and code (buffer); Engine runs the same script here, for the previews and the
checks.

The state: 16 levels (8.8), whose high bytes, 0-31, index their cells' tables. Each has a slope
(8.8, signed) and the frames it still applies, or runs on by itself (Scene.run). 8 sprites: x (8.8;
the high byte is half the VIC's x), y (8.8), a velocity (8.8, signed), gravity (added to vy each
frame), an animation (its first pointer, its count, the frames a step), the frames to live, the
colour. The shake (0-3, down by 1 every 3 frames) and the flash (a place in FLASH, $d021 by frame).

The stream: a wait (0-254 frames before the next batch; 255: no more), then commands to END. +n in
the first column is a level's or a sprite's number, added to the command:

  $00 +n  v                level n = v (its slope 0)
  $10 +n  lo hi f          level n: this slope for f frames
  $20 +n  xh xl? ...       sprite n on: x, y, vx, vy, gravity, pointer, count, rate, life, colour,
                           flags (1 X expand, 2 Y expand, 4 multicolour, 8 behind)
  $30 +n  vxl vxh vyl vyh  sprite n's velocity
  $38 +n                   sprite n off
  $40     a                the shake's size
  $41     i                a flash from FLASH[i]
  $42     c1 c2            $d025, $d026
  $43     x y n p          a burst: n sparks at x, y from RND, pointers from p on (3 frames), in the
                           sprites from Scene.first on
  $44 +n  c                sprite n's colour
  $4c     on off at step hold n again
                           ripples: from raster line on + 2 to off (both odd) each two lines move
                           right by the next value of Scene.waves, from at on; a step every hold
                           frames, n times, then from at again (again times). on 0: none
  $4d     n                the next n of Scene.patches: cells of the bitmap drawn anew
  $4e     lo hi v          a byte anywhere: for the scenes' own code
  $4f     n p              picture n of the store (the watch's) into pointer p's place
  $50 +n  v lo hi f        level n = v, then this slope for f frames
  $ff                      END
"""

from collections import defaultdict

from pictures import TOP

# by a flash's place, $d021 frame by frame; $ff: over
FLASH = [
    *(1, 1, 15, 15, 12, 12, 11, 11, 0, 0xFF),  # 0: white to black
    *(7, 7, 8, 8, 2, 2, 0, 0xFF),  # 10: yellow, orange, red (fire)
    *(15, 12, 11, 0, 0xFF),  # 18: a short grey
    *(2, 2, 9, 0, 0xFF),  # 23: a red alarm light
]
END = 0xFF
LEVEL, SLOPE, SPRON, SPRV, SPROFF = 0x00, 0x10, 0x20, 0x30, 0x38
SHAKE, FLASHC, MCOL, BURST, SPRCOL = 0x40, 0x41, 0x42, 0x43, 0x44
RIPPLE, PATCH, POKE, COPY, RAMP = 0x4C, 0x4D, 0x4E, 0x4F, 0x50
BURST_COLS = [7, 1, 8, 7]
AWAY = 0xCB20  # free up to $cfff: past the colours staged at $c800
WAVES = 0x20  # the waves come first in either: their place in the page
NEAR = 0xC720  # and up to $c7ff: past those staged at $c400
# after the sound rings, after the receiver: the watch's boat pictures, then free for the later
# scenes: Scene.keep
SPARE = ((0xB000, 0xB200), (0x3A0C, 0x3B00))
WEIGHT = 65  # what a byte of a scene's buffer costs to load: cycles


NAMES = """.weak
lev = $10
levl = $20
slol = $30
sloh = $40
left = $50
zt = $68
zt2 = $69
vmask = $6d
zp = $6e
fixed = $0a
fxmsb = $0b
now = $3c6e
z_on = $3c70
z_off = $3c71
z_at = $3c72
split_line = $3c79
to_rip = $3c7a
.endweak
.cpu "6502i"
"""  # src/fx.s: for the scenes' own code


# $d016: 38 columns, so that a line moved to the right by a ripple or the shake shows no gap at its
# left end; all 40 only where the letters need them (no ripples there)
NARROW, WIDE = 0x10, 0x18
LETTERS = ('alert', 'hey')


NAMES = """.weak
lev = $10
levl = $20
slol = $30
sloh = $40
left = $50
zt = $68
zt2 = $69
vmask = $6d
zp = $6e
fixed = $0a
fxmsb = $0b
now = $3c6e
z_on = $3c70
z_off = $3c71
z_at = $3c72
split_line = $3c79
to_rip = $3c7a
.endweak
.cpu "6502i"
"""  # src/fx.s: for the scenes' own code


# $d016: 38 columns, so that a line moved to the right by a ripple or the shake shows no gap at its
# left end; all 40 only where the letters need them (no ripples there)
NARROW, WIDE = 0x10, 0x18
LETTERS = ('alert', 'hey')


def columns(name):
    return WIDE if name in LETTERS else NARROW


def place(i):
    """sprite picture i's pointer in the command stream (from the buffer's own twelve on, modulo
    256): 0-11 after the bitmap, 12-13 after the screen; under cells of the picture that are black
    all the time (build.py looks): 14-15 in ALERT's sky (its bitmap's first row, the cells 16-31),
    24 in the watch's (its fourth row, the last eight); from 32 on in the other buffer, which the
    last scene has for itself"""
    assert 0 <= i < 16 or i == 24 or 32 <= i < 160, i
    return (
        i
        if i < 12
        else 0x19 + i - 12
        if i < 14
        else 0x9E + i - 14
        if i < 16
        else 0xAF
        if i == 24
        else 0x1C + i - 32
    )


def address(i, b1):
    """and where it lies (b1: buffer 1)"""
    return 0x4000 + 64 * ((0xE4 if b1 else 0x64) + place(i) & 255)


def pool(imgs):
    """the scene's sprite pictures by their pointers"""
    return {place(i): d for i, d in enumerate(imgs) if d}


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def s8(v):
    return v - 0x100 if v & 0x80 else v


class Compiler:
    """a scene's 6502 code: its levels one after the other, each with the groups on it, then the
    groups on two levels. A group's index is compared with its last one; where it has changed, its
    code runs, through a table of vectors, all of them in the buffer's first page"""

    def __init__(self, scene, scr_at, weight):
        self.scene, self.scr_at, self.weight = scene, scr_at, weight
        sequences = scene.trace()
        same, first = {}, {}  # groups on one index are one
        for g in sequences:
            first[g] = same.setdefault(self.on(g), g)
        self.sequences = {g: s for g, s in sequences.items() if first[g] == g}
        self.cells = [(first[g], *cell) for g, *cell in scene.cells]
        self.code, self.bodies, self.vectors = ['fx_gen'], [], []

    def on(self, g):
        """a group's index: a level and its mask, and another level and its mask"""
        return self.scene.groups.get(g, (g, 15, g, 0))

    def emit(self, *lines):
        self.code += lines

    def group(self, g, index, changed=False):
        """a group's code after its index (the code that gets it into A); changed: it surely has"""
        s = self.scene
        group = Group(self.cells, g, self.sequences[g], self.scr_at, self.weight, g in s.taking)
        if not group.moves:
            return
        self.emit(*index)
        keeps = not group.table and group.compares
        if not changed or keeps:
            self.emit(f'pv{g} cmp #{self.sequences[g][0]}')
            if not changed:
                self.emit(f' beq xg{g}')
            if keeps:
                self.emit(f' ldy pv{g}+1')
            self.emit(f' sta pv{g}+1')
        if group.table:
            self.emit(' tax', f' jmp dg{g}')
        else:
            page = self.vectors[0][0] if self.vectors else g
            self.emit(' asl', f' adc #<vt{g}', f' sta jg{g}+1', f'jg{g} jmp (vt{page})')
            self.vectors.append((g, group.vectors()))
        self.emit(f'xg{g}')
        body = group.source()
        if g == s.apart:  # outside the buffer
            at, end = SPARE[0]
            too_long = f'.cerror * > ${end:04x}, "group {g}: its code is too long"'
            body = ['fx_here = *', f'*=${at:04x}', *body, too_long, '*=fx_here']
        self.bodies += body

    def masked(self, n, g, loaded=False):
        """level n's high byte under its group's mask, which goes where the script stays below it"""
        _, a, _, b = self.on(g)
        mask = a | b
        plain = mask & (mask + 1) == 0 and self.scene.top[n] <= mask
        return [f' lda lev+{n}'] * (not loaded) + [f' and #{mask}'] * (not plain)

    def script_level(self, n, groups, slope):
        """a level that the script sets, or moves for so many frames"""
        self.emit(f' lda left+{n}', f' beq lx{n}', f' dec left+{n}')
        if slope:
            self.emit(' clc', f' lda levl+{n}', f' adc slol+{n}', f' sta levl+{n}')
            self.emit(f' lda lev+{n}', f' adc sloh+{n}', f' sta lev+{n}')
        for i, g in enumerate(groups):
            self.group(g, self.masked(n, g, loaded=slope and i == 0))
        self.emit(f'lx{n}')

    def running_level(self, n, groups, rate, carry_clear):
        """a level that runs on by itself; whether it leaves the carry clear"""
        if not carry_clear:
            self.emit(' clc')
        self.emit(f' lda levl+{n}', f' adc #{rate & 255}', f' sta levl+{n}')
        slow = rate < 256
        if slow:
            self.emit(f' bcc lx{n}', f' inc lev+{n}')
        else:
            self.emit(f' lda lev+{n}', ' adc #1', f' sta lev+{n}')
        for g in groups:
            _, a, _, b = self.on(g)
            self.group(g, self.masked(n, g), changed=bool((a | b) & 1))
        self.emit(*[' clc'] * slow, f'lx{n}')
        return slow

    def on_two_levels(self, g):
        a, mask_a, b, mask_b = self.on(g)
        top = self.scene.top
        if mask_a & mask_b == 0 and top[b] <= (mask_a | mask_b):
            index = [f' lda lev+{a}', f' eor lev+{b}', f' and #{mask_a}', f' eor lev+{b}']
        elif top[a] <= mask_a and top[b] <= mask_b:
            index = [f' lda lev+{a}', f' ora lev+{b}']
        else:
            index = [f' lda lev+{b}', f' and #{mask_b}', ' sta zt']
            index += [f' lda lev+{a}', f' and #{mask_a}', ' ora zt']
        self.group(g, index)

    def source(self):
        scene = self.scene
        sets, slopes = levels_of(scene.stream())
        assert not (sets | slopes) & set(scene.runs), f'{scene.name}: a command on a running level'
        by_level, on_two = defaultdict(list), []
        for g in self.sequences:
            a, _, b, _ = self.on(g)
            (by_level[a] if a == b else on_two).append(g)
        for n in sorted(sets | slopes):
            if by_level[n] or n in slopes:  # others: for the overlay or a group on two levels
                self.script_level(n, by_level[n], n in slopes)
        clear = False
        for n, rate in sorted(scene.runs.items()):
            clear = self.running_level(n, by_level[n], rate, clear)
        for g in on_two:
            self.on_two_levels(g)
        self.emit(' rts')
        vectors = [f'vt{g} .word ' + ', '.join(v) for g, v in self.vectors]
        vectors.append(
            '.cerror (* - 1) >> 8 != fx_head >> 8, "the vectors run past the first page"'
        )
        return '\n'.join(vectors + self.code + self.bodies) + '\n'


class Scene:
    """the authoring side: cells (group, address, table) and commands at frames"""

    def __init__(self, name, frames):
        self.name, self.frames = name, frames
        self.cells = []  # group, kind 'c' colour RAM / 's' screen, cell, table of 16 or 32 bytes
        self.cmds = {}  # frame -> [bytes]
        # group -> (level a, mask a, level b, mask b): the index (a & ma) | (b & mb)
        self.groups = {}
        self.runs = {}  # level -> its slope (8.8, 1-511): counting up through the whole scene
        self.waves = b''  # the ripples' values of $d016 (a page at most)
        self.patches = []  # (cell, its 8 bytes), in the order the patch commands take them
        self.first = 0  # the first sprite the bursts take
        self.spare = [b'', b'']  # what it has in SPARE, unpacked with its picture (keep)
        # the group whose code goes there (SPARE[0]), if the buffer is too small for it
        self.apart = None
        # the groups that take over cells of the picture, or of another group that is at rest again
        self.before, self.taking = {}, set()
        # the engine's first step runs a frame after the cut and shows in the frame after that: the
        # stream has each command a frame early, so that it shows in its own (film_host.s; 0 for the
        # film's first scene)
        self.lead = 1

    def keep(self, i, data, page=False):
        """data into SPARE[i], behind what is there already (page: at a page's start): its
        address"""
        at, end = SPARE[i]
        old = self.spare[i]
        if page:
            old = old.ljust(-(-(at + len(old)) // 256) * 256 - at, b'\0')
        self.spare[i] = old + bytes(data)
        assert at + len(self.spare[i]) <= end, f'${at:04x}: {len(self.spare[i])} bytes'
        return at + len(old)

    def spares(self):
        """[(address, bytes)]"""
        return [(at, d) for (at, _), d in zip(SPARE, self.spare) if d]

    def group(self, g, a, ma=15, b=None, mb=0):
        self.groups[g] = (a, ma, a if b is None else b, mb)

    def index(self, g, lev):
        """group g's index from the levels (8.8)"""
        a, ma, b, mb = self.groups.get(g, (g, 15, g, 0))
        return (lev[a] >> 8 & ma) | (lev[b] >> 8 & mb)

    def cell(self, group, kind, cell, table, before=None):
        """before: the picture's own value, if index 0 (the group's first, never come back to) is
        that and not the table's"""
        _, ma, _, mb = self.groups.get(group, (group, 15, group, 0))
        assert len(table) in (16, 32) and (ma | mb) < len(table)
        assert all(0 <= v < 256 for v in table)
        self.cells.append((group, kind, cell, bytes(table)))
        if before is not None:
            self.before[kind, cell] = before
            self.taking.add(group)

    def at(self, f, *b):
        assert 0 <= f < self.frames, (self.name, f)
        self.cmds.setdefault(f, []).extend(b)

    def run(self, n, rate):
        """level n counts up, rate a frame, all through the scene (it wraps at 256: groups mask
        it)"""
        self.runs[n] = int(rate * 256)
        assert 0 < self.runs[n] < 512

    def level(self, f, n, v):
        self.at(f, LEVEL + n, v)

    def ramp(self, f, n, start, end, frames):
        """level n from start to end over frames (start set at f)"""
        frames = max(1, frames)
        slope = int(round((end - start) * 256 / frames))
        self.at(f, RAMP + n, start, slope & 255, (slope >> 8) & 255, min(255, frames))

    def sprite(self, f, n, x, y, ptr, col, vx=0, vy=0, g=0, count=1, rate=1, life=0, flags=4):
        """x in fat pixels on the VIC's sprite grid (VIC x = 2 x), y the raster line; vx, vy in
        pixels a frame (fractions allowed), g added to vy each frame; life 0: until its off (255
        frames at most)"""
        vx, vy = int(round(vx * 256)), int(round(vy * 256))
        if count == 1:
            rate = 255  # one picture: no steps to run
        self.at(
            f,
            SPRON + n,
            int(x) & 255,
            int(y) & 255,
            vx & 255,
            (vx >> 8) & 255,
            vy & 255,
            (vy >> 8) & 255,
            int(round(g * 256)) & 255,
            place(ptr),
            count,
            rate,
            life or 255,
            col,
            flags,
        )

    def move(self, f, n, vx, vy):
        vx, vy = int(round(vx * 256)), int(round(vy * 256))
        self.at(f, SPRV + n, vx & 255, (vx >> 8) & 255, vy & 255, (vy >> 8) & 255)

    def off(self, f, n):
        self.at(f, SPROFF + n)

    def shake(self, f, a):
        self.at(f, SHAKE, a)

    def flash(self, f, i=0):
        self.at(f, FLASHC, i)

    def colours(self, f, c1, c2):
        self.at(f, MCOL, c1, c2)

    def tint(self, f, n, col):
        self.at(f, SPRCOL + n, col)

    def ripple(self, f, on, off, at=0, step=0, hold=1, n=1, again=0):
        """on, off: raster lines, odd (the samples come on the even ones), no bad lines (& 7 = 3),
        nor right after a line where the song's pages change (they do on multiples of 8 only)"""
        assert columns(self.name) == NARROW
        assert on == 0 or on & 7 in (5, 7) and off & 7 in (5, 7) and TOP < on < off < TOP + 160
        self.at(f, RIPPLE, on, off, WAVES + at, step & 255, hold, n, again)

    def poke(self, f, at, v):
        self.at(f, POKE, at & 255, at >> 8, v & 255)

    def copy(self, f, n, pointer):
        """picture n of the store (Scene.store) to a VIC pointer's place"""
        self.at(f, COPY, n, pointer)

    def patch(self, f, n):
        self.at(f, PATCH, n)

    def burst(self, f, x, y, n, ptr):
        self.at(f, BURST, int(x) & 255, int(y) & 255, n, place(ptr))

    def stream(self):
        """waits (0-254 frames, an empty batch where a gap is longer) and batches, then 255 twice:
        the end (an END, then no more waits)"""
        out, last, cmds = bytearray(), 0, {}
        for f in sorted(self.cmds):
            cmds.setdefault(max(0, f - self.lead), []).extend(self.cmds[f])
        for f in sorted(cmds):
            assert len(cmds[f]) < 250, 'a batch longer than its index'
            w = f - last
            while w > 254:
                out += bytes([254, END])
                w -= 254
            out += bytes([w]) + bytes(cmds[f]) + bytes([END])
            last = f
        return bytes(out + bytes([255, 255]))

    def trace(self):
        """each group's index, frame by frame, from the script itself (a little past the scene's
        frames: the last one plays until the sound ends)"""
        eng = Engine(self, b'')
        gs = sorted({c[0] for c in self.cells})
        seq = {g: [] for g in gs}
        for _ in range(self.frames + 24):
            eng.advance()
            for g in gs:
                seq[g].append(self.index(g, eng.lev))
        return seq

    def bake(self, pic):
        """the picture with every cell at its first frame's level: the effects write only changes"""
        pairs, scr, col = pic[0], bytearray(pic[1]), bytearray(pic[2])
        seq, owner = self.trace(), {}
        for g, kind, cell, tab in self.cells:
            if g in self.taking:  # it has none of them yet
                assert (
                    self.before[kind, cell] == (scr if kind == 's' else col)[cell]
                    or (kind, cell) in owner
                ), (self.name, kind, cell)
                continue
            v = tab[seq[g][0]]
            assert owner.setdefault((kind, cell), g) == g, (
                self.name,
                kind,
                cell,
                'two groups on one cell',
            )
            if kind == 's':
                scr[cell] = v
            else:
                col[cell] = v & 15
        return (pairs, bytes(scr), bytes(col)) + tuple(pic[3:])

    def compile(self, scr_at, weight=WEIGHT):
        """the scene's own 6502 code, as 64tass source"""
        return Compiler(self, scr_at, weight).source()

    @property
    def top(self):
        """each level's highest value in the script (the masks it does not need)"""
        if not hasattr(self, '_top'):
            eng, self._top = Engine(self, b''), {}
            for _ in range(self.frames + 24):
                eng.advance()
                for n in range(16):
                    self._top[n] = max(self._top.get(n, 0), eng.lev[n] >> 8)
        return self._top


def levels_of(s):
    """the levels a stream sets and slopes"""
    LEN = {SHAKE: 2, FLASHC: 2, MCOL: 3, BURST: 5, RIPPLE: 8, PATCH: 2, POKE: 4, COPY: 3}
    sets, slopes, p = set(), set(), 1
    while s[p : p + 2] != b'\xff\xff' and p < len(s):
        op = s[p]
        if op == END:
            p += 2  # and the wait
        elif op < 0x10:
            sets.add(op)
            p += 2
        elif op < 0x20:
            slopes.add(op & 15)
            p += 4
        elif op >= RAMP:
            slopes.add(op & 15)
            p += 5
        else:
            p += (
                14
                if op < 0x28
                else 5
                if op < 0x38
                else 1
                if op < 0x40
                else 2
                if 0x44 <= op < 0x4C
                else LEN[op]
            )
    return sets, slopes


class Group:
    """A group's code. Its index runs through the script, so every change (from p to q) and how
    often it comes are known: for each q the code writes the cells that differ, the commonest p's
    first, the others' extra cells before them behind a CPY. Cells that always change together (one
    table) can share their stores as a subroutine. Or, where that is no gain (many tables, any
    jump), the plain way: every cell, from its table. weight: the cycles a byte of the buffer is
    worth (its load)."""

    def __init__(self, cells, g, seq, scr_at, weight, taking=False):
        self.g, self.weight = g, weight
        assert not taking or seq[0] == 0 and 0 not in seq[seq.index(1) :]
        self.n = {}
        for p, q in zip(seq, seq[1:]):
            if p != q:
                self.n[p, q] = self.n.get((p, q), 0) + 1
        self.moves = sum(self.n.values())
        seen = sorted(set(seq))
        kinds = {}
        for grp, kind, cell, tab in cells:
            if grp != g:
                continue
            key = (
                kind,
                tuple(
                    -1 if taking and i == 0 else tab[i] if kind == 's' else tab[i] & 15
                    for i in seen
                ),
            )
            if len(set(key[1])) > 1:
                kinds.setdefault(key, []).append((0xD800 if kind == 'c' else scr_at) + cell)
        self.sets = [
            (kind, dict(zip(seen, vals)), sorted(at)) for (kind, vals), at in sorted(kinds.items())
        ]
        self.seen = seen
        if self.sets:
            self.plan()
        else:
            self.moves = 0

    def differ(self, p, q):
        return frozenset(i for i, (_, v, _) in enumerate(self.sets) if v[p] != v[q])

    def plan(self):
        self.steps = {}
        for q in self.seen:
            preds = sorted(((n, p) for (p, q_), n in self.n.items() if q_ == q), reverse=True)
            if not preds:
                continue
            levels, have = [], frozenset()  # the cells each further p needs
            for n, p in preds:
                new = self.differ(p, q) - have
                have |= new
                if levels and new:
                    size, cyc = self.cost(new, q, set())
                    if (
                        sum(m for m, _ in preds[: sum(len(l[0]) for l in levels)]) * cyc
                        < self.weight * 4 + 5 * n
                    ):
                        levels[-1][1] |= new
                        levels[-1][0].append(p)
                        continue
                if levels and not new:
                    levels[-1][0].append(p)
                    continue
                levels.append([[p], set(new)])
            self.steps[q] = (preds, levels)
        # which sets pay as a subroutine
        self.shared = set()
        for i, (_, _, at) in enumerate(self.sets):
            inline = sub = 0
            for q, (preds, levels) in self.steps.items():
                for k, (_, new) in enumerate(levels):
                    if i in new:
                        n = sum(m for m, p in preds if any(p in l[0] for l in levels[k:]))
                        inl = n * 4 * len(at) + self.weight * 3 * len(at)
                        inline += inl
                        sub += min(inl, n * (4 * len(at) + 12) + self.weight * 3)
            if sub + self.weight * (3 * len(at) + 1) < inline:
                self.shared.add(i)
        lines = self.stepped()
        size, cyc = measure(lines)[0] + 2 * max(self.seen) + 2, 0
        for q, (preds, levels) in self.steps.items():
            for n, p in preds:
                k = next(i for i, l in enumerate(levels) if p in l[0])
                cyc += n * (
                    22
                    + 5 * k
                    + sum(self.cost(new, q, self.shared)[1] for _, new in levels[: k + 1])
                )
        cells = sum(len(at) for _, _, at in self.sets)
        plain = (
            self.moves * (8 + 4 * cells + 4 * len(self.sets)),
            3 * cells + (3 + max(self.seen) + 1) * len(self.sets) + 6,
        )
        self.table = plain[0] + self.weight * plain[1] < cyc + self.weight * size
        self.cycles = plain[0] if self.table else cyc

    def cost(self, new, q, shared):
        lines = self.writes(new, q, shared)
        size = cyc = 0
        for l in lines:
            s, c = measure([l])
            size += s
            cyc += c
            if l.startswith(' jsr'):
                cyc += 6 + 4 * len(self.sets[int(l.split('_')[1])][2])
        return size, cyc

    def writes(self, new, q, shared):
        """store the sets' values at q: a load a value; a colour takes any byte with its low nibble;
        and where three values are a, x and a & x, the third is a SAX"""
        by, col = {}, []
        for i in sorted(new):
            kind, v, at = self.sets[i]
            if kind == 's':
                by.setdefault(v[q], []).append(i)
            else:
                col.append((v[q], i))
        for v, i in sorted(col):
            hit = next((b for b in by if b & 15 == v), v)
            by.setdefault(hit, []).append(i)
        exact = {b for b in by if any(self.sets[i][0] == 's' for i in by[b])}
        only = {b for b in by if not any(i in shared for i in by[b])}  # no subroutine: any register
        trips, left = [], set(by)
        for x in sorted(only):  # one x, as many pairs a, a & x as it gives
            pairs, rest = [], left - {x}
            for a in sorted(rest):
                for r in sorted(only & rest - {a}):
                    if (
                        a in rest
                        and r in rest
                        and (a & x == r if r in exact else (a & x) & 15 == r & 15)
                    ):
                        pairs.append((a, r))
                        rest -= {a, r}
            if len(pairs) > len(trips[1] if trips else []):
                trips = [x, pairs]
        out = []

        def put(reg, b):
            for i in sorted(by[b], key=lambda i: i not in shared):
                if i in shared:
                    out.append(f' jsr sg{self.g}_{i}')
                else:
                    out.extend(f' {reg} ${at:04x}' for at in self.sets[i][2])

        if trips:
            x, pairs = trips
            out.append(f' ldx #{x}')
            put('stx', x)
            left -= {x}
            for a, r in pairs:
                out.append(f' lda #{a}')
                put('sta', a)
                put('sax', r)
                left -= {a, r}
        for b in sorted(left):
            out.append(f' lda #{b}')
            put('sta', b)
        return out

    def stepped(self):
        g, out = self.g, []
        for q, (preds, levels) in self.steps.items():
            out.append(f'g{g}q{q}')
            for k in range(len(levels) - 1):
                for p in levels[k][0]:
                    out.extend([f' cpy #{p}', f' beq g{g}q{q}l{k}'])
            for k in range(len(levels) - 1, -1, -1):
                if k < len(levels) - 1:
                    out.append(f'g{g}q{q}l{k}')
                out.extend(self.writes(levels[k][1], q, self.shared))
            out.append(f' jmp xg{g}')
        for i in sorted(self.shared):
            out.append(f'sg{g}_{i}')
            out.extend(f' sta ${at:04x}' for at in self.sets[i][2])
            out.append(' rts')
        return out

    @property
    def compares(self):
        """whether any step looks at the index before"""
        return any(len(levels) > 1 for _, levels in self.steps.values())

    def vectors(self):
        return [
            f'g{self.g}q{q}' if q in self.steps else f'xg{self.g}'
            for q in range(max(self.seen) + 1)
        ]

    def source(self):
        if not self.table:
            return self.stepped()
        g, out = self.g, [f'dg{self.g}']
        for i, (_, _, at) in enumerate(self.sets):
            out.append(f' lda tg{g}_{i},x')
            out.extend(f' sta ${a:04x}' for a in at)
        out.append(f' jmp xg{g}')
        for i, (_, v, _) in enumerate(self.sets):
            out.append(
                f'tg{g}_{i} .byte '
                + ', '.join(str(max(0, v.get(q, 0))) for q in range(max(self.seen) + 1))
            )
        return out


def measure(lines):
    """(bytes, cycles of a straight run) of generated lines"""
    size = cyc = 0
    for l in lines:
        if not l.startswith(' '):
            l = l.partition(' ')[2]
            if not l:
                continue
            l = ' ' + l
        op, _, arg = l.strip().partition(' ')
        if op == '.byte':
            size += arg.count(',') + 1
        elif not arg:
            size += 1
            cyc += 6 if op == 'rts' else 2
        elif arg[0] == '#' or op in ('beq', 'bcc'):
            size += 2
            cyc += 2
        else:
            size += 3
            cyc += {'jsr': 6, 'jmp': 3}.get(op, 4)
    return size, cyc


class Engine:
    """the C64's state and its frame step, from a scene's compiled bytes"""

    def __init__(self, scene, scr):
        self.name = scene.name
        self.scene = scene
        self.stream = scene.stream()
        self.by = {}
        for g, kind, cell, tab in scene.cells:
            self.by.setdefault(g, []).append((kind, cell, tab))
        self.last = {}  # group -> its last index
        self.p, self.wait, self.stopped = 0, None, False
        self.lev = [0] * 16
        self.slope = [0] * 16
        self.left = [0] * 16
        self.spr = [None] * 8
        self.shake = 0
        self.shk = 0
        self.flash = None
        self.mc = getattr(scene, 'mc', (7, 8))
        self.rnd = 0x5A  # the burst's generator (8 bits, see rnd)
        self.bslot = scene.first
        self.rip = None  # the ripples: their command's values, h the frames to the next step
        self.pairs = None  # the bitmap, once a patch has changed it (set the scene's: pairs0)
        self.patched = 0
        self.poked = {}  # address -> byte
        self.drawn = {}  # sprite pointer (modulo the scene's first) -> a copied picture
        self.scr = bytearray(scr)  # the screen bytes as written
        self.cram = {}  # cell -> colour RAM as written
        self.f = 0
        self.extra = {}

    def run_cmds(self):
        """the batch due: at its frame (the wait counted down to 0); 255 stops the stream"""
        s = self.stream
        if self.stopped:
            return
        if self.wait is None:
            self.wait = s[self.p]
            self.p += 1
            if self.wait == 255:
                self.stopped = True
                return
        if self.wait == 0:
            while True:
                self.batch()
                w = s[self.p]
                self.p += 1
                if w == 255:
                    self.stopped = True
                    return
                if w:
                    self.wait = w
                    break
        self.wait -= 1

    def batch(self):
        s = self.stream
        while True:
            op = s[self.p]
            self.p += 1
            if op == END:
                return
            if op < 0x10:
                self.lev[op] = s[self.p] << 8
                self.slope[op] = 0
                self.left[op] = 0
                self.p += 1
            elif op < 0x20:
                n = op - 0x10
                self.slope[n] = s16(s[self.p] | s[self.p + 1] << 8)
                self.left[n] = s[self.p + 2]
                self.p += 3
            elif op < 0x28:
                b = s[self.p : self.p + 13]
                self.p += 13
                self.spr[op - 0x20] = dict(
                    x=b[0] << 8, y=b[1] << 8, vx=s16(b[2] | b[3] << 8), vy=s16(b[4] | b[5] << 8),
                    g=s8(b[6]), ptr=b[7], count=b[8], rate=b[9], life=b[10], col=b[11], flags=b[12],
                    step=0, tick=0,
                )  # fmt: skip
            elif op < 0x38:
                sp = self.spr[op - 0x30]
                b = s[self.p : self.p + 4]
                self.p += 4
                if sp:
                    sp['vx'] = s16(b[0] | b[1] << 8)
                    sp['vy'] = s16(b[2] | b[3] << 8)
            elif op < 0x40:
                self.spr[op - 0x38] = None
            elif op >= RAMP:
                n = op - RAMP
                self.lev[n] = s[self.p] << 8
                self.slope[n] = s16(s[self.p + 1] | s[self.p + 2] << 8)
                self.left[n] = s[self.p + 3]
                self.p += 4
            elif op == SHAKE:
                self.shake = s[self.p]
                self.shk = 0
                self.p += 1
            elif op == FLASHC:
                self.flash = s[self.p]
                self.p += 1
            elif op == MCOL:
                self.mc = (s[self.p], s[self.p + 1])
                self.p += 2
            elif op == BURST:
                x, y, n, ptr = s[self.p : self.p + 4]
                self.p += 4
                for _ in range(n):
                    r1, r2, r3 = self.rand(), self.rand(), self.rand()
                    vx = (r1 & 0x7F) - 0x40  # (-64..63)/128 fat pixels a frame
                    vy = -0x100 - r2  # -1..-2 lines a frame
                    self.spr[self.bslot] = dict(
                        x=x << 8, y=y << 8, vx=vx * 2, vy=vy, g=0x20, ptr=ptr, count=3, rate=6,
                        life=24 + (r3 & 7), col=BURST_COLS[r3 >> 6], flags=4, step=0, tick=0,
                    )  # fmt: skip
                    self.bslot = self.bslot + 1 if self.bslot < 7 else self.scene.first
            elif SPRCOL <= op < RIPPLE:
                if self.spr[op - SPRCOL]:
                    self.spr[op - SPRCOL]['col'] = s[self.p]
                self.p += 1
            elif op == RIPPLE:
                on, off, at, step, hold, n, again = s[self.p : self.p + 7]
                self.p += 7
                self.rip = (
                    dict(
                        on=on, off=off, at=at, step=step, hold=hold, n=n, again=again, first=at,
                        h=hold,
                    )
                    if on
                    else None
                )  # fmt: skip
            elif op == PATCH:
                n = s[self.p]
                self.p += 1
                self.pairs = (self.pairs if self.pairs is not None else self.scene.pairs0).copy()
                for cell, data in self.scene.patches[self.patched : self.patched + n]:
                    r, q = divmod(cell, 40)
                    for y, b in enumerate(data):
                        self.pairs[r * 8 + y, q * 4 : q * 4 + 4] = [
                            b >> 6,
                            b >> 4 & 3,
                            b >> 2 & 3,
                            b & 3,
                        ]
                self.patched += n
            elif op == POKE:
                at, v = s[self.p] | s[self.p + 1] << 8, s[self.p + 2]
                self.p += 3
                self.poked[at] = v
                if 0x88 <= at < 0x90 and self.spr[at - 0x88]:  # a sprite's line
                    self.spr[at - 0x88]['y'] = v << 8 | self.spr[at - 0x88]['y'] & 255
                if at & 0xFFF8 == 0x7FF8 and self.spr[at & 7]:  # a sprite's pointer
                    self.spr[at & 7].update(ptr=v - 0xE4 & 255, step=0)
            elif op == COPY:
                self.drawn[s[self.p + 1] - 0xE4 & 255] = self.scene.store[s[self.p]]
                self.p += 2
            else:
                raise ValueError(f'command ${op:02x}')

    def rand(self):
        """the C64's generator: an 8-bit Galois LFSR (taps $b8)"""
        lsb = self.rnd & 1
        self.rnd >>= 1
        if lsb:
            self.rnd ^= 0xB8
        return self.rnd

    def step(self):
        """one frame: the ripples' next step, the commands due, the levels, the sprites, the
        cells"""
        z = self.rip
        if z:
            z['h'] -= 1
            if not z['h']:
                z['h'] = z['hold']
                z['at'] = z['at'] + z['step'] & 255
                z['n'] -= 1
                if not z['n']:
                    z['at'] = z['first']
                    z['n'] = z['again']
                    if not z['n']:
                        self.rip = None
        self.advance()
        for i, sp in enumerate(self.spr):
            if not sp:
                continue
            sp['x'] = (sp['x'] + sp['vx']) & 0xFFFF
            sp['y'] = (sp['y'] + sp['vy']) & 0xFFFF
            sp['vy'] = s16((sp['vy'] + sp['g']) & 0xFFFF)
            sp['tick'] += 1
            if sp['tick'] >= sp['rate']:
                sp['tick'] = 0
                sp['step'] = (sp['step'] + 1) % sp['count']
            if sp['life']:
                sp['life'] -= 1
                if not sp['life']:
                    self.spr[i] = None
        if self.shake:
            self.shk += 1
            if self.shk == 3:
                self.shk = 0
                self.shake -= 1
        for g, cells in self.by.items():
            i = self.scene.index(g, self.lev)
            if self.last.get(g) == i:
                continue
            self.last[g] = i
            if i == 0 and g in self.scene.taking:  # they are not its own yet
                continue
            for kind, cell, tab in cells:
                if kind == 'c':
                    self.cram[cell] = tab[i] & 15
                else:
                    self.scr[cell] = tab[i]
        self.f += 1
        self.extra = {}  # sprite -> (VIC x, y, picture, colour, flags): the overlay's own
        if hasattr(self.scene, 'model'):
            self.scene.model(self)

    def advance(self):
        """the commands due and the levels"""
        self.run_cmds()
        for n in range(16):
            if self.left[n]:
                assert self.lev[n] + self.slope[n] >= 0, (self.name, self.f, n, 'a level below 0')
                self.lev[n] = (self.lev[n] + self.slope[n]) & 0xFFFF
                self.left[n] -= 1
        for n, r in self.scene.runs.items():
            self.lev[n] = (self.lev[n] + r) & 0xFFFF

    def bg(self):
        if self.flash is None:
            return 0
        v = FLASH[self.flash]
        if v == 0xFF:
            self.flash = None
            return 0
        self.flash += 1
        return v


def buffer(sc, base, scr_at, sptr0, mc=(7, 8), weight=WEIGHT, away=None):
    """the scene's effect buffer at base, as 64tass source: the header (fx.s: the generated code's
    address, the stream's, the frames, $d025, $d026, the sprites' first pointer, the overlay's own
    sprites, the overlay's address, the bursts' first sprite, the waves' page, the patches, the
    scene's own raster interrupt), the generated code, the stream, the overlay (the scene's own
    code, each frame after the sprites), the waves and the patches; all but the header and the
    generated code at away, if given (AWAY: only for a scene in the program)"""
    overlay = getattr(sc, 'overlay', '')
    stream = sc.stream()
    line, split = getattr(sc, 'split', (0, '0'))

    def lines(b):
        return [' .byte ' + ', '.join(str(v) for v in b[i : i + 16]) for i in range(0, len(b), 16)]

    head = [
        f'*=${base:04x}',
        'fx_head',
        f' .word fx_gen, fx_stream, {sc.frames}',
        f' .byte {mc[0]}, {mc[1]}, {sptr0}',
        f' .byte {getattr(sc, "fixed", 0)}',
        ' .word fx_overlay',
        f' .byte {sc.first}, >fx_waves',
        ' .word fx_patches',
        f' .byte {line}',
        f' .word {split}',
        # near: more code of its own, here
        sc.compile(scr_at, weight).rstrip(),
        getattr(sc, 'near', ''),
    ]
    w = bytes(sc.waves)
    assert len(w) <= 224  # in one page: right after the colours, $20 on
    waves = ['fx_waves'] + lines(w) if w else ['fx_waves = 0']
    tail = ['fx_stream'] + lines(stream)
    if overlay:
        (head if getattr(sc, 'overlay_near', False) else tail).extend(['fx_overlay', overlay])
    else:
        head.append('fx_overlay rts')
    pat = b''.join(
        (lambda a: bytes([a & 255, a >> 8]))((scr_at & 0xE000) + 8 * c - 2) + bytes(d)
        for c, d in sc.patches[: getattr(sc, 'patches_here', None)]
    )
    tail.extend(
        ['fx_patches'] + lines(pat)
        if not getattr(sc, 'patches_at', None)
        else [f'fx_patches = ${sc.patches_at:04x}']
    )
    src = [NAMES]
    far = getattr(sc, 'far', '')  # code or tables of its own there
    if away is not None:
        assert away < base
        src += [f'*=${away:04x}'] + waves + [far] + tail + ['fx_away_end'] + head
    elif w or far:
        src += [f'*=${NEAR:04x}'] + waves + [far] + head + tail
    else:
        src += waves + head + tail
    return '\n'.join(src) + '\n'
