"""Packs the film and its title card, and prepares disks 2 and 3 and disk 1's raw tracks.

    . .tools/env.sh && python3 parts/film/launch/build.py

Needs parts/demo (BOOT, which the film carries under the I/O area and starts at its end) and
parts/intro (the title picture's file); it builds parts/film itself.

The intro's boot file holds PHXL, the framework's loader in its small build. From the raw tracks of
disk 1 it loads PHX1 (the launcher, launch.s) and DBLOGO (the title picture). Under that picture the
launcher loads the rest: its second half, the title card and the film's program, packed in pieces
that share PHXA, PHXC (with the picture's fade) and PHXB.

Disk 1 also has the film's picture stream, from its first track on. Disks 2 and 3 hold the song's
pages; five sectors of track 40, between them, keep the disk's name and ID, for the drive checks,
and its directory art.
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'parts' / 'demo')]
import demotools as T
import teaseart
from demotools import address, quoted

FW = T.FW
OUT = ROOT / 'build' / 'phoenix'
DEMO = ROOT / 'build' / 'demo'
FILM = T.load('film_build', HERE.parent / 'build.py')

FILM_AT = 0x0A00  # the film's program, up to $ffff
IO, IO_END = 0xD000, 0xE000
LAUNCH, LAUNCH2 = 0x8200, 0x8400  # the launcher, its second half
# the packed pieces under the title picture: 16 KB from $8400, then the fade's data, and $e000
LOW, LOW_SIZE = LAUNCH2, 0x4000
HIGH, HIGH_SIZE = 0xE000, 0x1F40
PHXA_SIZE = 0x3C00  # the first 15 KB of the 16
FADE_AT, FADE_CODE = LOW + LOW_SIZE, 0xA40  # fade_scan.py's data, and fade.s this far behind
LDRAT, LDR_C64 = 0x0B00, 0x0F00  # PHXL: drive 8's loader program, and the C64 side
RAW_T0 = 41  # the raw pieces' first track

# the title card in VIC bank 1: its colours, screen, bitmap and sprites (three at most)
CARD, CARD_SCREEN, CARD_BITMAP, CARD_SPRITES = 0x5800, 0x5C00, 0x6000, 0x7F40


class Launch(NamedTuple):
    """what the intro needs of all this"""

    requests: dict  # by piece: its track, sector, size and address
    signatures: dict  # by drive, 9 and 10: its disk's header, for the drive checks
    raw: bytes  # the raw tracks' contents
    loader: Path  # PHXL
    loader_size: int  # drive 8's part of it


def write(name, at, body):
    path = OUT / name
    path.write_bytes(bytes((at & 255, at >> 8)) + bytes(body))
    return path


# ---- the loader ----
def small_loader():
    """PHXL: drive 8's loader program, then the C64 side's small build, which runs at $8100. Its
    path, drive 8's part's size, and where the C64 side keeps the command byte that the launcher
    turns into a park"""
    drive, c64 = OUT / 'ldr81.bin', OUT / 'ldr_8100.prg'
    boot81 = {'BOOT81BIN': quoted(DEMO / 'boot81.bin')}
    T.tass(FW / 'src' / 'drive' / 'ldr81.s', drive, boot81, flags=['-b'])
    defines = {'LDR_MINI': 1, 'LDR_AT': '$8100', 'LDR_ZP': '$10'}
    command = T.tass(FW / 'src' / 'c64' / 'ldr.s', c64, defines)['ld_dos'] + 4
    drive, (at, c64) = drive.read_bytes(), T.program(c64)
    assert c64[command - at - 1 : command - at + 1] == b'\xa9D', "ld_dos's command byte has moved"
    assert len(drive) <= LDR_C64 - LDRAT and len(c64) <= 256
    body = drive.ljust(LDR_C64 - LDRAT, b'\0') + c64
    return write('phxl.prg', LDRAT, body), len(drive), command


# ---- the title card ----
def card():
    """the card before the film: its colours, screen, bitmap and sprites as they lie from CARD on;
    its VIC registers go into card.inc"""
    image, sprites = teaseart.art('film', T.character_set())
    bitmap, screen, colours, _ = teaseart.convert(image)
    assert CARD_SPRITES + 64 * len(sprites) <= 0x8000
    memory = bytearray(0x8000 - CARD)

    def put(at, data):
        memory[at - CARD : at - CARD + len(data)] = data

    put(CARD, colours)
    put(CARD_SCREEN, screen)
    put(CARD_BITMAP, bitmap)
    registers = [(0x16, 0x18), (0x18, 0x78), (0x1B, 0), (0x1C, 0), (0x17, 0), (0x1D, 0)]
    high = 0
    for i, (x, y, colour, data) in enumerate(sprites):
        at = CARD_SPRITES + 64 * i
        put(at, data)
        put(CARD_SCREEN + 0x3F8 + i, [(at - 0x4000) // 64])
        registers += [(2 * i, x & 255), (2 * i + 1, y), (0x27 + i, colour)]
        high |= (x >> 8) << i
    registers += [(0x10, high), (0x15, (1 << len(sprites)) - 1)]
    lines = ['regs', *(f'        .byte ${r:02x}, ${v:02x}' for r, v in registers)]
    (OUT / 'card.inc').write_text('\n'.join([*lines, '        .byte $ff']) + '\n')
    return bytes(memory)


# ---- the packed pieces ----
class Pieces(NamedTuple):
    order: list  # the places of the five packed pieces, in the order in which they unpack
    low: bytearray  # LOW's 16 KB, with room for the launcher's second half at the start
    high: bytes  # what goes to HIGH
    report: str


def pieces(film, head):
    """the card and the film, packed, and their places under the picture (head: the size of the
    launcher's second half). Each piece unpacks where nothing packed lies any more: first the card,
    from HIGH; below it the film's first two parts, whose border is wherever all of it fits, the
    upper one from HIGH too, the other from LOW's end; then from $b000 on, where that one was; last
    from $d000 on, over HIGH"""

    def pack(at, data, name):
        return FILM.tsunpack.streamed(FILM.crunched(data, at, name)[1], bytes(data))

    def part(a, b):
        return film[a - FILM_AT : b - FILM_AT]

    top = CARD_SCREEN  # its first screen lies at $cc00 meanwhile: film_host.s SCREEN0
    assert not any(part(top, 0xB000)), 'the film has something between $5c00 and $b000'
    last = pack(IO, part(IO, 0x10000), 'film_d')
    middle = pack(0xB000, part(0xB000, IO), 'film_b')
    title = pack(CARD, card(), 'card')
    for border in range(0x5000, 0x2000, -256):
        upper = pack(border, part(border, top), 'film_4')
        lower = pack(FILM_AT, part(FILM_AT, border), 'film_0')
        in_low = head + len(last) + len(middle) + len(lower)
        if len(title) + len(upper) <= HIGH_SIZE and in_low <= LOW_SIZE:
            break
    else:
        raise SystemExit(f'the film does not fit under the picture: {in_low} bytes at $8400')
    last_at, middle_at = LOW + head, LOW + head + len(last)
    lower_at = LOW + LOW_SIZE - len(lower)
    assert middle_at + len(middle) <= 0xB000
    low = bytearray(LOW_SIZE)
    for at, data in ((last_at, last), (middle_at, middle), (lower_at, lower)):
        low[at - LOW : at - LOW + len(data)] = data
    size = len(upper) + len(lower) + len(middle) + len(last)
    free = HIGH_SIZE - len(title) - len(upper), LOW_SIZE - in_low
    return Pieces(
        [HIGH, HIGH + len(title), lower_at, middle_at, last_at],
        low,
        bytes(title + upper),
        f'packed {size}, its card {len(title)} (free: {free[0]} at $e000, {free[1]} at $8400)',
    )


def launcher(defines, places, requests=None):
    """launch.s: its first half into PHX1; its second half and its symbols"""
    listed = '[' + ', '.join(address(at) for at in places) + ']'
    where = {f'RQ{k[3]}': tuple(v) for k, v in (requests or {}).items() if k in PACKED}
    prg = OUT / 'launch.prg'
    symbols = T.tass(HERE / 'launch.s', prg, {**defines, 'PIECES': listed, **where}, OUT, ['-a'])
    at, code = T.program(prg)
    assert at == LAUNCH
    write('phx1.prg', LAUNCH, code[: LAUNCH2 - LAUNCH])
    return code[LAUNCH2 - LAUNCH :], symbols


def fade():
    """the title picture's fade: fade_scan.py's data, then fade.s"""
    data = (ROOT / 'parts' / 'intro' / 'assets' / 'nuflix_fade.bin').read_bytes()
    assert len(data) <= FADE_CODE, f'the fade data: {len(data)} bytes'
    flags = ['-b', '-L', str(OUT / 'fade.lst')]
    T.tass(HERE / 'fade.s', OUT / 'fade.bin', {'FADET': address(FADE_AT)}, flags=flags)
    out = data.ljust(FADE_CODE, b'\0') + (OUT / 'fade.bin').read_bytes()
    assert FADE_AT + len(out) <= IO, 'the fade runs into the I/O area'
    return out


# ---- disk 1's raw tracks ----
PACKED = ('PHXA', 'PHXB', 'PHXC')


def requests_for(files):
    """the pieces one after the other from track RAW_T0 on, each from a sector's start: their
    requests, and the tracks' contents"""
    requests, data = {}, bytearray()
    for name, path in files.items():
        at, body = T.program(path)
        sector = len(data) // 256
        data += body + bytes(-len(body) % 256)
        requests[name] = (RAW_T0 + sector // 40, sector % 40, len(body), at)
    assert len(data) <= 20 * 10240, 'the raw tracks are full'
    return requests, bytes(data)


def side_test():
    """the test whether the drives run side by side (parts/intro/sides.s)"""
    sys.path.insert(0, str(ROOT / 'parts' / 'intro' / 'voice'))
    import voice

    voice.asm_lines(OUT / 'sides_lines.s', voice.SIDES, 'sd_say')
    T.tass(ROOT / 'parts' / 'intro' / 'sides.s', OUT / 'sides.prg', include=OUT)
    return OUT / 'sides.prg'


# ---- disks 2 and 3 ----
def sound_disk(source, n):
    """disk n from the song's pages: a header of its own on track 40, with one sector free for DART.
    Returns the header's name and ID"""
    image = bytearray(source.read_bytes())
    assert len(image) == 819200
    directory = slice(39 * 10240, 39 * 10240 + 5 * 256)
    assert not any(image[directory])
    blank = OUT / f'blank{n}.d81'
    blank.unlink(missing_ok=True)
    name = ['-n', f'drive by disk {n}', '-i', f'd{n}']
    subprocess.run([os.environ['CC1541'], '-q', *name, str(blank)], check=True)
    image[directory] = blank.read_bytes()[directory]
    for track in range(1, 81):
        entry = T.bam_entry(track)
        image[entry : entry + 6] = bytes((1, 16, 0, 0, 0, 0)) if track == 40 else bytes(6)
    (OUT / f'disk{n}.d81').write_bytes(image)
    return image[directory.start + 4 : directory.start + 24]


# ---- all of it ----
def with_boot(film, boot):
    """the film with BOOT in the RAM under the I/O area, which it has free and never writes"""
    at = IO - FILM_AT
    assert not any(film[at : at + IO_END - IO]), 'the film uses the RAM under the I/O area'
    assert len(boot) <= IO_END - IO, 'BOOT is more than the 4 KB under the I/O area'
    return film[:at] + boot + film[at + len(boot) :]


def build():
    """everything into build/phoenix; what the intro needs of it"""
    results = FILM.build()
    OUT.mkdir(parents=True, exist_ok=True)
    loader, loader_size, command = small_loader()
    boot, (boot_at, boot_code) = T.syms(DEMO / 'bootq.lbl'), T.program(DEMO / 'bootq.prg')
    host, (at, film) = T.syms(results / 'film_host.lbl'), T.program(results / 'film_host.prg')
    assert at == FILM_AT
    defines = {
        'LDR_DCMD': address(command),
        'FADET': address(FADE_AT),
        'HEAD': address(LAUNCH2),
        'PARK': address(host['wf_park']),
        'BOOT_LDR': address(boot['ldr8d']),
        'BOOTGO': address(boot['start']),
        'BOOTAT': address(boot_at),
        'BOOTLEN': len(boot_code),
    }
    card()
    second, symbols = launcher(defines, [HIGH] * 5)  # for its length and the end's address
    assert symbols['fin'] == host['FILM_RETURN'], "the launcher's return address changed"
    film = with_boot(film, boot_code)
    write('film_host_end.prg', FILM_AT, film)
    packed = pieces(film, len(second))
    fade_data = fade()

    def files(low):
        """the pieces as files, in their order on the disk"""
        phxc = low[PHXA_SIZE:] + fade_data
        return {
            'PHXA': write('phxa.prg', LOW, low[:PHXA_SIZE]),
            'DBLOGO': ROOT / 'build' / 'driveby' / 'driveby_logo_sfx.prg',
            'PHXB': write('phxb.prg', HIGH, packed.high),
            'PHXC': write('phxc.prg', LOW + PHXA_SIZE, phxc),
        }

    # the launcher's second half has the requests of the pieces, itself in one of them
    requests, _ = requests_for(files(packed.low))
    final, final_symbols = launcher(defines, packed.order, requests)
    assert len(final) == len(second)
    moved = {k for k in symbols if final_symbols[k] != symbols[k]}
    assert not moved, f'the launcher has moved: {moved}'
    packed.low[: len(final)] = final
    last = {'PHX1': OUT / 'phx1.prg', 'SIDES': side_test()}
    placed, raw = requests_for({**files(packed.low), **last})
    assert all(placed[name] == request for name, request in requests.items())

    signatures = {d: sound_disk(results / f'phoenix-raw-{d}.d81', d - 7) for d in (9, 10)}
    pictures, size = (results / 'film8.d81').read_bytes(), host['PIC_PAGES'] * 256
    assert 0 < size <= 39 * 10240 and not any(pictures[size:])
    (OUT / 'stream.bin').write_bytes(pictures[:size])
    print(f'the film: {len(film)} bytes, {packed.report}; picture stream {size} bytes', flush=True)
    return Launch(placed, signatures, raw, loader, loader_size)


def add(d81, launch):
    """onto disk 1, a D81 that cc1541 wrote: the film's picture stream from track 1 on, the raw
    pieces, and the raw tracks of the demo's middle"""
    image = bytearray(Path(d81).read_bytes())
    stream = (OUT / 'stream.bin').read_bytes()
    for k in range(len(stream) // 256):
        track, sector = k // 40 + 1, k % 40
        entry = T.bam_entry(track)
        at, bit = entry + 1 + sector // 8, 1 << (sector % 8)
        assert image[at] & bit, f'track {track} sector {sector} is used'
        image[entry] -= 1
        image[at] &= ~bit & 255
    image[: len(stream)] = stream
    T.take_tracks(image, RAW_T0, launch.raw)
    Path(d81).write_bytes(image)
    T.load('demo_build', ROOT / 'parts' / 'demo' / 'build.py').write_raw(d81)


if __name__ == '__main__':
    build()
