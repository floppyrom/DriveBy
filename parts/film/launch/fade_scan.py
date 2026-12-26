"""Makes the data for the title picture's fade (parts/intro/assets/nuflix_fade.bin).

    python3 parts/film/launch/fade_scan.py [nuflix.prg]

The fade closes like a tube television turned off: darkness comes in from the top and the bottom
edge to the middle line, each pair of lines a shade darker (DARK, which keeps the hue), then black,
a step after the pair outside it. The edge is crisp, so the parts that cannot dim go black with the
rest: the light grey of the FLI bug, the sprite colours shared with $d011 or $d018.

It runs the displayer's raster code once in py65 (both interrupt handlers) and notes, for every
store to a colour register, which operand or zero page byte gave the value and at which of the 100
line pairs, and for every $d018 write which screen row the VIC shows.

    $000  256 bytes  the darker colour of each byte (both nibbles)
    $100  100 bytes  each line pair's record: its address, the low bytes
    $164  100 bytes  the high bytes
    $1c8  the records. Each has its screen row's address (40 bytes; 0: another pair's, darkened with
          it); its colour sources, a byte each, and 0; the sprite colour stores to retire (their
          operands; bit 15: a colour source to set to 0), and 0; its $d011 values, and 0.

The last two belong to a pair's last shade. A $d011 value gets bit 6: with the bitmap mode an
invalid mode, all black, also in the first three columns, which no colour reaches; the bad lines and
the scroll stay.

A source that feeds anything but colours stays as it is. The sprite colour stores that use it are
retired once their line pair is black: the register keeps its last value, which the fade has
darkened. So are the stores in GREY_DOTS: on the newer VIC-II (8565) a write to a colour register
shows a light grey pixel where the beam is, and these two would leave a ':' on the black. Retired,
they write to $d03f, which shows nothing.
"""

import sys
from pathlib import Path
from typing import NamedTuple

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'parts' / 'intro' / 'assets' / 'nuflix_fade.bin'
HANDLERS = (0x3071, 0x314F)  # the two top-of-frame handlers; both end in jmp $ea81
# stores (their address: register) retired for the 8565
GREY_DOTS = {0x11C0: 0xD02D, 0x11E4: 0xD02D}
# a shade darker, the hue kept while it lasts: white, light grey, grey, dark grey; yellow, light
# red, orange, red, brown; light green, green; cyan, light blue, blue, purple (the last shade:
# black, ECM, whatever is left)
DARK = [0, 15, 9, 14, 6, 11, 0, 10, 2, 0, 8, 0, 11, 5, 6, 12]
STEPS = 2
GAP = 1  # line pairs between one shade's front and the next's
RECORDS = 0x1C8
FADET_AT = 0xC400  # build.py: FADET; the records' addresses are absolute
# where a character row starts in the lower part (bank 0 from line pair 64), the displayer's $d018
# write comes late: that row's first line shows the screen of the pair before it, in the new bank,
# at the new row. Those 40 bytes are in no pair's record: by pair, x64sc-validated (filled black,
# the three lines went black with the rest)
LATE = {64: 0x0280, 80: 0x2320, 96: 0x27C0}

LDI = {0xA9: 'A', 0xA2: 'X', 0xA0: 'Y'}
LDZ = {0xA5: 'A', 0xA6: 'X', 0xA4: 'Y'}
LDA = {0xAD: 'A', 0xAE: 'X', 0xAC: 'Y'}
LDX = {
    0xBD: 'A', 0xB9: 'A', 0xB5: 'A', 0xB1: 'A', 0xA1: 'A', 0xBE: 'X', 0xB6: 'X', 0xBC: 'Y',
    0xB4: 'Y', 0x68: 'A',
}  # fmt: skip
TR = {0xAA: ('A', 'X'), 0xA8: ('A', 'Y'), 0x8A: ('X', 'A'), 0x98: ('Y', 'A'), 0xBA: (None, 'X')}
CHG = {
    0xE8: 'X', 0xCA: 'X', 0xC8: 'Y', 0x88: 'Y', 0x09: 'A', 0x29: 'A', 0x49: 'A', 0x69: 'A',
    0xE9: 'A', 0x0A: 'A', 0x4A: 'A', 0x2A: 'A', 0x6A: 'A',
}  # fmt: skip
ST = {0x8D: 'A', 0x8E: 'X', 0x8C: 'Y', 0x99: 'A', 0x9D: 'A'}


class Store(NamedTuple):
    register: int  # its address
    value: int
    source: int  # where the value came from: an operand's or a zero page address; None: neither
    pc: int
    op: int


def run(body, entry):
    """one of the displayer's interrupt handlers from start to end: a Store for each of its
    absolute stores"""
    m = MPU()
    m.memory[0x1000 : 0x1000 + len(body)] = list(body)
    m.memory[0xD1:0xF1] = m.memory[0x4140:0x4160]  # the displayer's set-up
    m.pc, m.sp = entry, 0xF0
    sources = dict.fromkeys('AXY')
    stores = []
    for _ in range(200000):
        pc = m.pc
        if pc == 0xEA81:
            return stores
        op, operand = m.memory[pc], m.memory[pc + 1]
        word = operand | m.memory[pc + 2] << 8
        if op in LDI:
            sources[LDI[op]] = pc + 1
        elif op in LDZ:
            sources[LDZ[op]] = operand
        elif op in LDA:
            sources[LDA[op]] = word
        elif op in LDX:
            sources[LDX[op]] = None
        elif op in TR:
            old, new = TR[op]
            sources[new] = sources.get(old)
        elif op in CHG:
            sources[CHG[op]] = None
        elif op in ST:
            index = {0x99: m.y, 0x9D: m.x}.get(op, 0)
            value = {'A': m.a, 'X': m.x, 'Y': m.y}[ST[op]]
            stores.append(Store(word + index, value, sources[ST[op]], pc, op))
        m.step()
    raise AssertionError(f'${entry:04x} did not end')


def is_colour(register):
    return 0xD021 <= register <= 0xD02E


def near(pair):
    """how near an edge a line pair is: the fade's wave reaches the nearest first"""
    return min(pair, 99 - pair)


class Picture:
    """what the displayer does in each of the picture's 100 line pairs. Each starts with a $d018
    write; the first write is before the picture"""

    def __init__(self, body):
        self.runs = []  # by handler: (line pair, -1 before the picture; Store)
        for entry in HANDLERS:
            pair, stores = -1, []
            for store in run(body, entry):
                stores.append((pair, store))
                pair += store.register == 0xD018
            assert pair == 100, f'{pair} FLI writes, not 100'
            self.runs.append(stores)
        self.rows = self.screen_rows()

    def screen_rows(self):
        """by line pair the address of the screen row that the VIC shows"""
        rows = {}
        for stores in self.runs:
            bank = 0x4000
            for pair, store in stores:
                if store.register == 0xDD00:
                    bank = (3 - (store.value & 3)) * 0x4000
                elif store.register == 0xD018 and pair >= 0:
                    row = bank + (store.value >> 4) * 0x400 + pair // 4 * 40
                    assert rows.setdefault(pair, row) == row, f'line pair {pair}: two screen rows'
        return [rows[pair] for pair in range(100)]

    def colour_sources(self):
        """by line pair the colour sources that get darker there: a source on the first pair that
        the wave reaches of those on which its value is in force, from its store to the next store
        to the register. (A sprite colour set nearer the middle no longer stays lit below the
        edge)"""
        in_force, other = {}, set()
        for stores in self.runs:
            current = {}

            def end(register, last, current=current):
                source, since = current[register]
                in_force.setdefault(source, set()).update(range(since, last))

            for pair, store in stores:
                if store.source is None:
                    black = store.value & 15 == 0
                    assert black or not is_colour(store.register), 'a colour from nowhere'
                elif not is_colour(store.register):
                    other.add(store.source)
                else:
                    if store.register in current:
                        end(store.register, max(pair, 0) + 1)
                    current[store.register] = store.source, max(pair, 0)
            for register in current:
                end(register, 100)
        out = [[] for _ in range(100)]
        for source in sorted(in_force.keys() - other):
            out[min(in_force[source], key=near)].append(source)
        for pair, row in LATE.items():
            above, here = self.rows[pair - 1], self.rows[pair]
            same = row == (here & 0xC000) + (above & 0x3C00) + pair // 4 * 40
            assert same and row not in self.rows, f'line pair {pair}: the picture changed'
            out[pair] += range(row, row + 40)
        return out, other

    def last_steps(self, other):
        """by line pair what its last shade does besides: the operands of the sprite colour stores
        it retires, those that share their source with $d011, $d018 or anything else, and its $d011
        values"""
        retired, modes = [set() for _ in range(100)], [set() for _ in range(100)]
        found = set()
        for stores in self.runs:
            shared = {}  # by register: its store that has to go

            def close(register, end, shared=shared):
                """the next store to the register: the one before goes with the first of its pairs
                that the wave reaches. In the bottom half that is the lowest; then what the register
                had before has to go black too, for it to hold black"""
                operand, since, before = shared.pop(register)
                first = min(range(since, max(end, since + 1)), key=near)
                retired[first].add(operand)
                if first != since:
                    retired[first].add(0x8000 | before)

            last = {}  # by register the last source of a colour that gets dark
            for pair, store in stores:
                if store.pc in GREY_DOTS:
                    same = store.register == GREY_DOTS[store.pc] and store.source is not None
                    assert same, f'${store.pc:04x}: the picture changed'
                    found.add(store.pc)
                if is_colour(store.register) and store.source is not None:
                    if store.register in shared:
                        close(store.register, max(pair, 0))
                    if store.source in other or store.pc in GREY_DOTS:
                        before = last.get(store.register)
                        assert store.op in (0x8C, 0x8D, 0x8E), f'${store.pc:04x}: not absolute'
                        assert before is not None, f'${store.pc:04x}: nothing dark before it'
                        shared[store.register] = store.pc + 1, max(pair, 0), before
                    if store.source not in other:
                        last[store.register] = store.source
                # a pair's $d011 comes just before its $d018
                bitmap = store.register == 0xD011 and store.value & 0x20
                if bitmap and store.source is not None and 0 <= pair < 100:
                    modes[pair].add(store.source)
            for register in list(shared):
                close(register, 100)
        assert found == set(GREY_DOTS), f'not found: {set(GREY_DOTS) - found}'
        self.modes_last(modes)
        return retired, modes

    def modes_last(self, modes):
        """a $d011 value that is a $d018 value too, where bit 6 moves the screen: with whichever of
        its pairs goes black last"""
        for pair in range(100):
            for source in list(modes[pair]):
                for stores in self.runs:
                    for other_pair, store in stores:
                        if store.source != source or is_colour(store.register):
                            continue
                        both = store.register in (0xD011, 0xD018)
                        assert both, f'${source:04x}: also to ${store.register:04x}'
                        later = max(other_pair, 0)
                        if store.register == 0xD018 and near(later) > near(pair):
                            modes[pair].discard(source)
                            modes[later].add(source)


def schedule():
    """the order the line pairs take their shades: at time t a pair at distance d from the nearer
    edge (0-49) takes shade k (0 to STEPS - 1) when t = d + k * GAP, the top pair first; its last
    one is 128 + the pair (then its final steps too). fade.s makes the same order as it goes"""
    out = []
    for t in range(50 + STEPS * GAP):
        for k in range(STEPS):
            d = t - k * GAP
            if 0 <= d < 50:
                out += [d, 99 - d] if k < STEPS - 1 else [128 + d, 128 + 99 - d]
    assert len(out) == STEPS * 100
    return out


def words(values):
    """sorted 16-bit words, and 0"""
    return b''.join(v.to_bytes(2, 'little') for v in sorted(values)) + b'\0\0'


def main(argv):
    path = Path(argv[0]) if argv else ROOT / 'build' / 'driveby' / 'driveby_nuflix.prg'
    data = path.read_bytes()
    assert data[:2] == b'\x00\x10'
    picture = Picture(data[2:])
    darkened, other = picture.colour_sources()
    retired, modes = picture.last_steps(other)
    # a screen row that two pairs show: the first one the wave reaches darkens it
    owner = {}
    for pair in sorted(range(100), key=near):
        owner.setdefault(picture.rows[pair], pair)
    records, places = b'', []
    for pair, row in enumerate(picture.rows):
        places.append(FADET_AT + RECORDS + len(records))
        record = (row if owner[row] == pair else 0).to_bytes(2, 'little')
        record += words(darkened[pair]) + words(retired[pair]) + words(modes[pair])
        assert len(record) < 256, f'line pair {pair}: its record is {len(record)} bytes'
        records += record
    dark = bytes(DARK[v >> 4] << 4 | DARK[v & 15] for v in range(256))
    out = dark + bytes(a & 255 for a in places) + bytes(a >> 8 for a in places)
    assert len(out) == RECORDS
    OUT.write_bytes(out + records)
    counts = [sum(map(len, by_pair)) for by_pair in (darkened, retired, modes)]
    print(
        f'{counts[0]} colour sources, {counts[1]} shared stores retired, {counts[2]} $d011 values, '
        f'{len(schedule())} steps: {OUT} ({len(out + records)} bytes)'
    )


if __name__ == '__main__':
    main(sys.argv[1:])
