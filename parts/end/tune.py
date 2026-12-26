"""The end part's tune: "Saturday Night" by Dane (Booze Design), 4 calls a PAL frame, relocated to
$e000, with a faster player (player.s) and a way to start it again exactly as the first time.

Every step is proven on the whole song in py65 and kept in build/end by what it was made from: the
relocated tune plays as the published one, and the faster player writes the same values to the SID,
in the same order, at every call.
"""

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'build' / 'end'
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'wulf64' / 'tools')]
import demotools as T
import sidreloc
from demotools import address, quoted
from fastsid import MODES
from mpu6502x import MPU
from py65.disassembler import Disassembler

SID, PAGE = HERE / 'music' / 'Saturday_Night.sid', 0xE0
CALLS = 4 * 50 * 60 * 15  # 15 minutes: the song and its loop
LOOP = 0xA300  # the calls before host.s (tplay) starts the tune again

# the faster player's variables in zero page (host.s PZV, PZF), by their places in the image: three
# bytes each, one a voice (player.s ZVA), then three single ones
ZV, ZF = 0xB1, 0x0E
VOICE_VARS = [
    0x0014, 0x0017, 0x000C, 0x000F, 0x001A, 0x0898, 0x0895, 0x08A1, 0x089B, 0x089E, 0x08AD, 0x086B,
    0x0854, 0x08B0, 0x08B3, 0x085F, 0x085C, 0x08E0, 0x08D7, 0x08DA,
]  # fmt: skip
SINGLE_VARS = [0x08A4, 0x08A5, 0x08A6]
# commands of the player's that this song does not have: player.s has code there
GAPS = [(0x0328, 0x0344), (0x0348, 0x0364)]
INDIRECT = (0xB1, 0x91, 0x11, 0x31, 0x51, 0x71, 0xD1, 0xF1)  # the opcodes of (zp),y


# ---- running a player ----
def machine(image, load):
    cpu = MPU()
    cpu.memory = [0] * load + list(image) + [0] * (0x10000 - load - len(image))
    return cpu


def call(cpu, address, seen=None):
    """a subroutine to its end; seen: by instruction, every address it read or wrote"""
    m = cpu.memory
    m[0x1FE] = m[0x1FF] = 0xFF
    cpu.sp, cpu.pc, cpu.a, cpu.x, cpu.y = 0xFD, address, 0, 0, 0
    while cpu.pc:
        if seen is not None:
            seen.setdefault(cpu.pc, set()).update(operand(cpu))
        cpu.step()


def operand(cpu):
    """the address the next instruction reads or writes, when it names one"""
    m, p = cpu.memory, cpu.pc
    if m[p] in INDIRECT:
        zp = m[p + 1]
        return [(m[zp] | m[zp + 1 & 255] << 8) + cpu.y]
    mode = MODES.get(m[p])
    if mode is None:
        return []
    return [(m[p + 1] | m[p + 2] << 8) + {'x': cpu.x, 'y': cpu.y, '': 0}[mode]]


class SidLog(list):
    """a memory that notes every write to the SID"""

    def __setitem__(self, at, value):
        if isinstance(at, int) and 0xD400 <= at <= 0xD418:
            self.log.append((at, value))
        list.__setitem__(self, at, value)


# ---- the faster player ----
def moved_operands(image, load, init, play):
    """the image up to its play entry, its last code, with every operand that names one of the
    variables above pointed to that one's place in zero page"""
    cpu, first, ran = machine(image, load), {}, {}
    call(cpu, init, first)
    for _ in range(LOOP):
        call(cpu, play, ran)
    assert not set(first) & set(ran), 'the init and the play code share instructions'
    in_gap = [p for p in ran for a, b in GAPS if load + a <= p < load + b]
    assert not in_gap, 'the song needs the code of a gap'
    zp = {load + a + k: ZV + 3 * i + k for i, a in enumerate(VOICE_VARS) for k in range(3)}
    zp |= {load + a: ZV + 3 * len(VOICE_VARS) + i for i, a in enumerate(SINGLE_VARS)}
    out = bytearray(image[: play - load])
    for p, places in ran.items():
        if places & set(zp):
            (delta,) = {zp.get(a, 0x100000) - a for a in places}  # they all move together
            at = p - load + 1
            new = (image[at] | image[at + 1] << 8) + delta
            assert 0 <= new < 0x100
            out[at : at + 2] = bytes((new, 0))
    return out


def without_unused(image, load, init, play):
    """the image with 0 in every byte that neither the song nor its restart touches: it packs
    better"""
    cpu, used = machine(image, load), {}
    for n in range(LOOP):
        call(cpu, play if n else init, used)
    disassembler = Disassembler(cpu)
    keep = set()
    for p, places in used.items():
        keep |= places | set(range(p, p + disassembler.instruction_at(p)[0]))
    return bytes(v if load + k in keep else 0 for k, v in enumerate(image))


def assert_same(load, *players):
    """the players, (image, init, play) each, write the same to the SID at every call"""
    cpus = []
    for image, init, play in players:
        cpu = machine(image, load)
        cpu.memory = SidLog(cpu.memory)
        cpus.append((cpu, init, play))
    for n in range(LOOP):
        for cpu, init, play in cpus:
            cpu.memory.log = []
            call(cpu, play if n else init)
        a, b = (cpu.memory.log for cpu, _, _ in cpus)
        assert a == b, f'the faster player differs at call {n}'


def faster(image, load, init, play):
    """the relocated tune with player.s, which does the work of every call faster: it goes over the
    code it stands for, and after the image. Returns the image, its init and its play"""
    new = moved_operands(image, load, init, play)
    defines = {'T': address(load), 'ZV': f'${ZV:02x}', 'tkf': f'${ZF:02x}', 'TAIL': address(play)}
    flags = ['-n', '-L', str(OUT / 'player.lst')]
    labels = T.tass(HERE / 'player.s', OUT / 'player.bin', defines, flags=flags)
    new += bytes(labels['pl_end'] - play)
    for at, code in T.ranges(OUT / 'player.bin'):
        new[at - load : at - load + len(code)] = code
    entries = labels['init'], labels['play']
    new = without_unused(new, load, *entries)
    assert_same(load, (image, init, play), (new, *entries))
    return new, *entries


# ---- the restart ----
def written_bytes(image, load, init, play):
    """the bytes of its own image that the tune writes in a whole song"""
    written = set()

    class Watch(list):
        def __setitem__(self, at, value):
            if isinstance(at, int) and load <= at < load + len(image):
                written.add(at)
            list.__setitem__(self, at, value)

    cpu = machine(image, load)
    cpu.memory = Watch(cpu.memory)
    for n in range(LOOP + 1):
        call(cpu, play if n else init)
    return sorted(written)


def restore_code(image, load, written):
    """trestore: puts those bytes back as loaded. The tune changes its own code and data and its
    init does not set all of it again: 50 bytes differ after a song, and the start sounded wrong"""
    runs = []
    for at in written:  # joined over gaps of up to 8 bytes: a run's loop costs about that
        if runs and at - runs[-1][1] <= 8:
            runs[-1][1] = at
        else:
            runs.append([at, at])
    runs = [(a, min(a + 127, end)) for start, end in runs for a in range(start, end + 1, 128)]
    code = ["; trest.inc (parts/end/tune.py): the bytes of the tune's image that its player writes"]
    code.append('trestore')
    data = []
    for k, (a, b) in enumerate(runs):
        values = image[a - load : b - load + 1]
        if len(values) <= 2:  # stores are cheaper than a loop
            for i, v in enumerate(values):
                code += [f'        lda #${v:02x}', f'        sta {address(a + i)}']
            continue
        code += [
            f'        ldx #{len(values) - 1}',
            f'-       lda trd{k},x',
            f'        sta {address(a)},x',
            '        dex',
            '        bpl -',
        ]
        data.append(f'trd{k}')
        for i in range(0, len(values), 16):
            row = ', '.join(f'${v:02x}' for v in values[i : i + 16])
            data.append(f'        .byte {row}')
    return '\n'.join([*code, '        rts', *data]) + '\n'


# ---- all of it, kept in build/end ----
def kept(path, make):
    """a tune's image and its addresses (load, init, play), made once"""
    numbers = path.with_suffix('.txt')
    if not (path.exists() and numbers.exists()):
        image, *addresses = make()
        path.write_bytes(image)
        numbers.write_text(' '.join(map(str, addresses)) + '\n')
    return path.read_bytes(), *map(int, numbers.read_text().split())


def relocated():
    image, load, init, play, info = sidreloc.relocate(str(SID), PAGE, CALLS)
    assert not info['odd'], info
    difference = sidreloc.check(str(SID), image, load, init, play, CALLS)
    assert difference is None, 'the relocated tune plays differently'
    return image, load, init, play


def digest(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()[:12]


def tune():
    """host.s's defines for the tune; writes trest.inc"""
    name = f'tune_{digest(SID)}_{PAGE:02x}_{CALLS}'
    image, load, init, play = kept(OUT / f'{name}.bin', relocated)
    tail = play - load  # where player.s's last part starts

    def make():
        new, new_init, new_play = faster(image, load, init, play)
        return new, load, new_init, new_play

    path = OUT / f'{name}_{digest(HERE / "player.s")}.bin'
    image, load, init, play = kept(path, make)
    restore = path.with_suffix(f'.trest_{LOOP:04x}')
    if not restore.exists():
        written = written_bytes(image, load, init, play)
        restore.write_text(restore_code(image, load, written))
    (OUT / 'trest.inc').write_text(restore.read_text())
    return {
        'TUNEBIN': quoted(path),
        'TUNE_LOAD': address(load),
        'TUNE_INIT': address(init),
        'TUNE_PLAY': address(play),
        'TUNE_LEN': len(image),
        'TUNE_LOOP': address(LOOP),
        'TUNE_TAIL': tail,
    }
