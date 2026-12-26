"""A faster player for a tune, and the proof that it plays the same.

A part's player.s stands in for the part of a tune's player that runs at every call; the rest stays
the player's own code, on the same variables, some of which move to zero page. build() runs the
whole song once with the tune's own player and notes where every instruction of it reads and writes,
points those that use a variable that moves to its new place, and puts player.s's code over the
image and beside it. Then both players run the whole song, call by call: each call must write the
same values to the same SID registers in the same order. The song is over when the tune's own player
is in a state it has been in before (REPEAT: the calls before the first and the second time): from
there on it does what it did. The new one must be back in its state too, in every byte it reads. So
the two play the same for ever."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'wulf64' / 'tools'))
import demotools as T
from mpu6502x import MPU
from py65.disassembler import Disassembler

# the instructions with an absolute address: how it is indexed
MODES = {
    op: ''
    for op in (
        0xAD, 0x8D, 0xEE, 0xCE, 0x0D, 0x6D, 0xCD, 0xAC, 0xAE, 0x8C, 0x8E, 0x2D, 0x4D, 0xED, 0x2C,
        0xEC, 0xCC, 0x0E, 0x4E, 0x6E, 0x2E,
    )
}  # fmt: skip
MODES |= {
    op: 'x'
    for op in (
        0xBD, 0x9D, 0xFE, 0xDE, 0x7D, 0xDD, 0x3D, 0x1D, 0x5D, 0xFD, 0xBC, 0x5E, 0x7E, 0x1E, 0x3E,
    )
}  # fmt: skip
MODES |= {op: 'y' for op in (0xB9, 0x99, 0x79, 0xD9, 0x39, 0x19, 0x59, 0xF9, 0xBE)}
LENGTH = Disassembler(MPU())


def psid(path):
    """a PSID file: its image, where it goes, its init, its play"""
    d = Path(path).read_bytes()
    off, load, init, play = (d[i] << 8 | d[i + 1] for i in (6, 8, 10, 12))
    if load == 0:
        load, off = d[off] | d[off + 1] << 8, off + 2
    return d[off:], load, init, play


class Memory(list):
    """64K that notes the writes to the SID and, of the rest, what is read and written"""

    def __init__(self, blocks):
        super().__init__([0] * 0x10000)
        for at, b in blocks:
            self[at : at + len(b)] = b
        self.sid, self.read, self.written = [], set(), set()

    def __getitem__(self, a):
        if isinstance(a, int):
            self.read.add(a)
        return list.__getitem__(self, a)

    def __setitem__(self, a, v):
        if isinstance(a, int):
            if 0xD400 <= a <= 0xD418:
                self.sid.append((a, v))
            self.written.add(a)
        list.__setitem__(self, a, v)

    peek = list.__getitem__


def call(q, pc, seen=None):
    """one call of the tune, to its rts; its cycles. seen: by instruction the addresses it uses"""
    m = q.memory
    list.__setitem__(m, 0x1FE, 255), list.__setitem__(m, 0x1FF, 255)
    q.sp, q.pc, q.a, q.x, q.y, was = 0xFD, pc, 0, 0, 0, q.processorCycles
    while q.pc:
        if seen is not None:
            p = q.pc
            at, mode = seen.setdefault(p, set()), MODES.get(m.peek(p))
            if mode is not None:
                at.add(
                    (m.peek(p + 1) | m.peek(p + 2) << 8)
                    + (q.x if mode == 'x' else q.y if mode == 'y' else 0)
                )
        q.step()
    return q.processorCycles - was


def machine(blocks):
    q = MPU()
    q.memory = Memory(blocks)
    return q


def assemble(src, out, defines):
    """player.s: its pieces (address, bytes), its labels"""
    binary = Path(f'{out}.bin')
    labels = T.tass(src, binary, defines, flags=['-n', '-L', f'{out}.lst'])
    return T.ranges(binary), labels


def table(src, lab, name):
    """a list of (old place, new place) in player.s: PLVOICE, PLTUNE"""
    rows = re.findall(rf'(?m)^{name}\s*(?::|\.\.)=\s*\[(.*)\]$', Path(src).read_text())
    pairs = re.findall(r'\(\$(\w+), (\w+)\)', ' '.join(rows))
    return [(int(old, 16), lab[new]) for old, new in pairs]


def build(
    image,
    load,
    init,
    play,
    src,
    out,
    repeat,
    voices=(0, 7, 14),
    defines=(),
    stay=(),
    patch=(),
    restart=0,
    poke=(),
):
    """The tune (its image at load, its init and play) with player.s (src; out: where its assembler
    files go). player.s has PLVOICE and PLTUNE, the variables that move (those of PLVOICE by voice,
    at + voices), and the labels pl_init and pl_play. stay: instructions that keep their address;
    patch: (place, the bytes there, a label): an address there becomes the label. restart: the part
    starts the tune again (its init) after so many calls; poke: (a variable, its values): the part
    writes them there before the first calls after an init. Returns the image, the pieces beside it,
    player.s's labels, and by player the cycles of its calls (the init first)"""
    first, last = repeat
    hi = load + len(image)
    parts, lab = assemble(src, out, dict(defines))
    q, seen0, seen = machine([(load, image)]), {}, {}
    call(q, init, seen0)
    q.memory.written.clear()
    for _ in range(restart or last):
        call(q, play, seen)
    data = {
        a
        for p, at in seen.items()
        if q.memory.peek(p) not in (0x8D, 0x9D, 0x99, 0x8C, 0x8E)
        for a in at
    }
    moved = {a + k: z + k for a, z in table(src, lab, 'PLVOICE') for k in voices} | dict(
        table(src, lab, 'PLTUNE')
    )
    assert len(set(moved.values())) == len(moved), 'two variables at one place'
    new = bytearray(image)
    for p, at in seen.items():
        if at & set(moved) and p not in stay:
            assert p not in seen0, f'${p:04x}: the init runs it too'
            # all of an instruction's places move together
            (delta,) = {moved.get(a, 0x100000) - a for a in at}
            to = (image[p - load + 1] | image[p - load + 2] << 8) + delta
            assert 0 <= to < 0x100, f'${p:04x}'
            new[p - load + 1 : p - load + 3] = bytes((to, 0))
    for at, was, name in patch:
        assert new[at - load : at - load + 2] == bytes.fromhex(was), f'${at:04x}'
        new[at - load : at - load + 2] = lab[name].to_bytes(2, 'little')
    beside = []
    for at, b in parts:
        if load <= at < hi:
            assert at + len(b) <= hi
            new[at - load : at - load + len(b)] = b
        else:
            beside.append((at, b))
    # what the song reads as data stays (Chaos reads a note's frequency from its player's code)
    lost = [
        f'${a:04x}'
        for a in sorted(data)
        if load <= a < hi and a not in q.memory.written and new[a - load] != image[a - load]
    ]
    assert not lost, f'the song reads what the player changed: {lost}'

    old, now, state, time, runs, keep = (
        machine([(load, image)]),
        machine([(load, new), *beside]),
        {},
        ([], []),
        {},
        set(),
    )
    for n in range(last + 1):
        k = n % (restart + 1) if restart else n  # its calls since the init
        for q, cyc, pc, ran, at in (
            (old, time[0], play if k else init, None, poke and poke[0]),
            (
                now,
                time[1],
                lab['pl_play'] if k else lab['pl_init'],
                runs,
                poke and moved.get(poke[0], poke[0]),
            ),
        ):
            q.memory.sid = []
            if poke and 0 < k <= len(poke[1]):
                list.__setitem__(q.memory, at, poke[1][k - 1])
            cyc.append(call(q, pc, ran))
        assert old.memory.sid == now.memory.sid, f'the faster player differs at call {n}'
        if n in repeat:
            state[n] = [q.memory.peek(slice(0, 0x10000)) for q in (old, now)]
        if n == first:
            keep |= now.memory.read
            old.memory.read.clear(), now.memory.read.clear()  # what they read from here on
    for k, q in enumerate((old, now)):
        a, b = state[first][k], state[last][k]
        assert not [i for i in q.memory.read if a[i] != b[i] and not 0x100 <= i < 0x200], (
            'the song does not repeat there'
        )
    LENGTH._mpu = now  # what the song never touches: 0 (it packs better)
    keep |= (
        now.memory.read
        | now.memory.written
        | {a for p in runs for a in range(p, p + LENGTH.instruction_at(p)[0])}
    )
    return bytes(b if load + i in keep else 0 for i, b in enumerate(new)), beside, lab, time


def report(name, time):
    """a line on what it saves"""
    old, new = (t[1:] for t in time)
    return (
        f'{name}: {len(old)} calls, the same to the SID; cycles a call {sum(old) / len(old):.0f} before, {sum(new) / len(new):.0f} now, '
        f'the longest {max(old)} and {max(new)}'
    )
