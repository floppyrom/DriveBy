"""The demo's middle on one disk: build/demo/demo.d81, for drive 8 (a 1581) with three more 1581s
at devices 9-11.

    . .tools/env.sh && python3 parts/demo/build.py

BOOT, a stand-in for the intro and the film, starts the framework's loader and loads Dogfight
(parts/joystick) from the raw tracks. Space there loads Soft landing (parts/jelly), space there
First sunset (parts/flock), space there the end part (parts/end). Each comes through the
framework's loader while the part before still plays its tune (parts/demo/README.md).

Every part's exit needs to know where the next one lies on the disk, so they are built from the
last to the first.

The tests' space hook is $035e: 4 leaves Dogfight, 1 Soft landing, 3 First sunset.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(HERE)]
import demotools as T
import movetune
import tease
from demotools import address, quoted

FW = T.FW
OUT = ROOT / 'build' / 'demo'
JELLY = OUT / 'jelly'

RAW_T0 = 61  # the framework's loader reads tracks 61-80 raw (wulf64/src/drive/ldr81.s)
END_TRACK = 12  # the end part's pieces start this many tracks further on
EXIT_LOADER = 0x0400  # where the loader's C64 side goes
CARDT = 0xBA00  # xmusic.inc XM_CARDT
# two of the 6502's opcodes; the second, an undocumented one, reads and does nothing
STA_ABS, NOP_ABS = 0x8D, 0x0C
HELD_PAGES = 10  # under the I/O beside a teaser: $d200-$dbff
JELLY_PLAYER = ROOT / 'build' / 'jelly-part' / 'player.bin'  # 64tass --nonlinear
IO, IO_END, VECTORS = 0xD000, 0xE000, 0xFFFA


class Request(NamedTuple):
    """a piece on the raw tracks, as the loader is asked for it"""

    track: int
    sector: int
    size: int
    at: int

    def defines(self, name):
        parts = (self.track, self.sector, self.size, address(self.at))
        return {f'{name}_{k}': v for k, v in zip(('T', 'S', 'N', 'AT'), parts)}

    def table(self, label):
        """as the scripts endgo.s and flockgo.s read it"""
        return (
            f'{label:7} .byte {self.track}, {self.sector}\n'
            f'        .word {self.size}, {address(self.at)}\n'
        )


class Raw:
    """the raw tracks: one piece after the other, each from a sector's start"""

    def __init__(self, first=0):
        self.first = first  # the first sector, counted from RAW_T0's
        self.data = bytearray()

    def add(self, program, at=None):
        """a program with its load address; at: another place for it"""
        k = self.first + len(self.data) // 256
        body = program[2:]
        self.data += body + bytes(-len(body) % 256)
        assert self.first * 256 + len(self.data) <= 20 * 40 * 256, 'the raw tracks are full'
        return Request(RAW_T0 + k // 40, k % 40, len(body), at or start_of(program))

    def write(self, d81):
        """into a D81 that cc1541 wrote; the tracks, which must be free, are taken in the BAM"""
        image = bytearray(Path(d81).read_bytes())
        T.take_tracks(image, RAW_T0 + self.first // 40, self.data)
        Path(d81).write_bytes(image)


def write_raw(d81):
    """build/demo/raw.bin onto another D81 (the intro's disk 1), at the same place"""
    raw = Raw()
    raw.data = bytearray((OUT / 'raw.bin').read_bytes())
    raw.write(d81)


# ---- programs and their packed pieces ----
def start_of(program):
    return program[0] | program[1] << 8


def end_of(program):
    return start_of(program) + len(program) - 2


def covered(prg, *pieces):
    """stops the build if a byte of prg that is not 0 lies outside its pieces (from, to): the demo
    would run without it, while the part by itself has it all"""
    program = Path(prg).read_bytes()
    left = [
        at
        for at, value in enumerate(program[2:], start_of(program))
        if value and not any(lo <= at < hi for lo, hi in pieces)
    ]
    assert not left, f'{Path(prg).name}: {len(left)} bytes in no piece, from {address(left[0])} on'


def cut(program, lo, hi):
    """a program's bytes from lo to hi"""
    return program[2 + lo - start_of(program) : 2 + hi - start_of(program)]


def side_by_side(*pieces):
    """one program of pieces (address, bytes), zeros between them"""
    first = pieces[0][0]
    out = bytearray(first.to_bytes(2, 'little'))
    for at, data in pieces:
        assert end_of(out) <= at, f'the piece for {address(at)} has no room'
        out += bytes(at - end_of(out)) + data
    return bytes(out)


def pack(prg, name, lo=None, hi=None, to=None):
    """prg, or its bytes from lo to hi, packed for the framework's loader (TSCrunch, in place): it
    loads near its end and unpacks forward (to: unpacked there instead)"""
    program = Path(prg).read_bytes()
    at = start_of(program)
    lo, hi = lo or at, hi or end_of(program)
    to = to or lo
    piece, packed = OUT / f'{name}.pk.in', OUT / f'{name}.pk.prg'
    piece.write_bytes(bytes([to & 255, to >> 8]) + program[2 + lo - at : 2 + hi - at])
    command = [os.environ['TSCRUNCH'], '-q', '-i', str(piece), str(packed)]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = packed.read_bytes()
    assert end_of(out) <= hi + to - lo + 16, f'{name} ends at {address(end_of(out))}'
    return out


def pack_loose(data, at, name):
    """data for address at, packed so that it unpacks from anywhere and writes nothing behind its end:
    TSCrunch's plain format with the header of the one in place, which are the address, a run's length
    and the last byte. (A file packed in place may end in bytes that already lie where they belong)"""
    piece, packed = OUT / f'{name}.pk.in', OUT / f'{name}.pk.prg'
    to = bytes([at & 255, at >> 8])
    piece.write_bytes(to + data[:-1])
    command = [os.environ['TSCRUNCH'], '-q', '-p', str(piece), str(packed)]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run, *tokens = packed.read_bytes()
    out = to + to + bytes([run, data[-1], *tokens])
    packed.write_bytes(out)
    return out


def clear_of_io(pieces):
    """the loader writes with the I/O in, and must leave the vectors alone"""
    for name, piece in pieces.items():
        at, end = start_of(piece), end_of(piece)
        bad = at < IO_END and end > IO or end > VECTORS
        assert not bad, f'{name}: {address(at)}-{address(end)}'


# ---- the framework's loader ----
def drive_loader():
    """drive 8's program, with the boot receiver it parks into"""
    boot, loader = OUT / 'boot81.bin', OUT / 'ldr81.bin'
    T.tass(FW / 'src' / 'drive' / 'boot81.s', boot, flags=['-b'])
    T.tass(FW / 'src' / 'drive' / 'ldr81.s', loader, {'BOOT81BIN': quoted(boot)}, flags=['-b'])
    return loader


def c64_loader(at):
    """its C64 side at an address: the defines of the part that carries it"""
    prg = OUT / f'ldr_{at:04x}.prg'
    T.tass(FW / 'src' / 'c64' / 'ldr.s', prg, {'LDR_AT': address(at)})
    return {'LDRPRG': quoted(prg), 'LDRLEN': prg.stat().st_size - 2, 'LDR_AT': address(at)}


# ---- the parts ----
def teaser(name, data, tune=None, **more):
    """a teaser screen between two parts (tease.py, tease.s), packed: it unpacks to tease.STAGE and
    copies itself to its places in VIC bank 3, while the tune of the part before plays on (tune: its
    SID_ defines)"""
    prg, stage = OUT / f'{name}.prg', tease.stage(name)
    defines = {
        'KEEP': int(name != 'tease0'),
        'TEASE': quoted(data),
        'STAGE': address(stage),
        'TZP': f'${tease.zp(name):02x}',
        **more,
    }
    T.tass(HERE / 'tease.s', prg, defines, OUT)
    if name == 'tease3':  # a part of the flock's player lies behind it
        assert stage + prg.stat().st_size + 0x100 < int(tune['SID_VOICES'][1:], 16)
    return pack(prg, name)


def tune_numbers(part):
    """the SID_ defines of a part's tune.inc"""
    text = (ROOT / 'build' / part / 'tune.inc').read_text()
    return dict(re.findall(r'(?m)^(SID_\w+) = (\$[0-9a-f]+)$', text))


class Fade(NamedTuple):
    data: bytes
    labels: dict


def fade_code(tune, at, **defines):
    """fade.inc's code for a tune (its SID_ defines), at that address"""
    prg = OUT / f'fade_{at:04x}.prg'
    numbers = {'FD_PLAY': tune['SID_PLAY'], 'FD_VOL': tune['SID_VOL'], 'AT': address(at)}
    labels = T.tass(HERE / 'fade.s', prg, {**numbers, **defines}, HERE)
    return Fade(T.program(prg)[1], labels)


def jelly_player(at):
    """the jelly's tune has a page of its player where the flock loads (V1AT there): that page for
    another place, and the bytes to change in the rest of the player, as flockgo.s reads them"""
    source = (ROOT / 'parts' / 'jelly' / 'player.s').read_text()
    moved = OUT / 'player_moved.s'
    for old, new in (('PLV1    = $9f00', f'PLV1    = {address(at)}'), ('$a000', address(at + 256))):
        assert old in source
        source = source.replace(old, new)
    moved.write_text(source)
    T.tass(moved, moved.with_suffix('.bin'), flags=['-n'])

    def memory(path):
        return {a + i: v for a, data in T.ranges(path) for i, v in enumerate(data)}

    was, now = memory(JELLY_PLAYER), memory(moved.with_suffix('.bin'))
    page = bytes(now.get(at + i, 0) for i in range(256))
    rest = {a: v for a, v in now.items() if not at <= a < at + 256}
    assert set(rest) == {a for a in was if not 0x9F00 <= a < 0xA000}
    moves = sorted((a, v) for a, v in rest.items() if was[a] != v)
    lines = [f'MOVEN   = {len(moves)}']
    lines += ['movelo  .byte ' + ', '.join(f'${a & 255:02x}' for a, _ in moves)]
    lines += ['movehi  .byte ' + ', '.join(f'${a >> 8:02x}' for a, _ in moves)]
    lines += ['moveto  .byte ' + ', '.join(f'${v:02x}' for _, v in moves)]
    return page, '\n'.join(lines) + '\n'


def script(name, requests, defines, raw, more=''):
    """a script that a part's exit loads to $0800: it loads the next part's pieces. Returns its
    request as the exit's defines, and its size"""
    for suffix, group in requests.items():
        text = ''.join(r.table(k) for k, r in group.items())
        (OUT / f'{name}_{suffix}.inc').write_text(text + (more if suffix == 'rq' else ''))
    labels = T.tass(HERE / f'{name}.s', OUT / f'{name}.prg', defines, OUT)
    program = (OUT / f'{name}.prg').read_bytes()
    assert start_of(program) == labels['go']
    request = raw.add(program).defines('LDSCRIPT')
    del request['LDSCRIPT_AT']
    return {**request, 'NEXTSCRIPT': address(labels['go'])}, len(program)


LOW = 0xB500  # the end part's shift tables below it wait: the flock's player is there


def end_part(teaser, raw):
    """the end part (parts/end): its exit defines for the flock, and its packed size"""
    E = T.load('end_build', ROOT / 'parts' / 'end' / 'build.py')
    prg = Path(E.host({'STANDALONE': 0, 'MUSIC': 1}))
    labels = T.syms(E.OUT / 'host.lbl')
    # for tests/demo/chain.py
    (OUT / 'end.prg').write_bytes(prg.read_bytes())
    (OUT / 'end.lbl').write_bytes((E.OUT / 'host.lbl').read_bytes())
    pieces = {
        'enda': (labels['start'], labels['xlend']),
        'endb': (0x4000, 0x8000),
        'endc': (0x8000, labels['WFRES_END']),
        'endd': (LOW, labels['htend']),
    }
    covered(prg, *pieces.values(), (0xB000, LOW))
    files = {'tease3': teaser, **{name: pack(prg, name, *span) for name, span in pieces.items()}}
    # the tune last and still packed: its place is under the teaser's bitmap, the part unpacks it
    tune = E.tune()
    song = Path(tune['TUNEBIN'].strip('"')).read_bytes()[: tune['TUNE_TAIL']]
    tables = pack_loose(cut(Path(prg).read_bytes(), 0xB000, LOW), 0xB000, 'endv')
    for split in range(len(song) - 256, 0, -64):  # in two: no room is large enough for all of it
        files['endt'] = pack_loose(song[:split], labels['TUNETMP'], 'endt')
        if len(files['endt']) - 2 <= 0xB000 - labels['TUNEAT']:
            break
    rest = pack_loose(song[split:], labels['TUNETMP'] + split, 'endu')
    files['endx'] = side_by_side((labels['TUNEAT2'], rest[2:]), (labels['SHRAT'], tables[2:]))
    assert end_of(files['endx']) <= 0x0FC0, "the flock's tune is there"
    clear_of_io(files)
    requests = {
        'rq_' + ('s' if name == 'tease3' else name[3]): raw.add(
            piece, labels['TUNEAT'] if name == 'endt' else None
        )
        for name, piece in files.items()
    }
    defines = {
        'RQINC': quoted(OUT / 'endgo_rq.inc'),
        'LDR_AT': address(EXIT_LOADER),
        'TEASEGO': address(tease.stage('tease3')),
        'SID_VOL': tune_numbers('flock')['SID_VOL'],
        'SID_RAMP': tune_numbers('flock')['SID_RAMP'],
    }
    exit_defines, size = script('endgo', {'rq': requests}, defines, raw)
    exit_defines['NEXTGO'] = address(labels['start'])
    return exit_defines, size + sum(map(len, files.values()))


def flock_part(teaser, raw, exit_defines):
    """First sunset (parts/flock) with its exit: the exit defines for the jelly part, and its packed
    size. Its build script runs in an interpreter of its own"""
    subprocess.run(
        [sys.executable, 'build.py', '--chain', json.dumps(exit_defines)],
        cwd=ROOT / 'parts' / 'flock',
        check=True,
        stdout=subprocess.DEVNULL,
    )
    folder = OUT / 'flock'  # for tests/demo/chain.py
    folder.mkdir(parents=True, exist_ok=True)
    prg = folder / 'flock.prg'
    prg.write_bytes((ROOT / 'build' / 'flock' / 'flockch.prg').read_bytes())
    label_file = ROOT / 'build' / 'flock' / 'flockch.lbl'
    (folder / 'flock.lbl').write_bytes(label_file.read_bytes())
    labels = T.syms(label_file)
    program = prg.read_bytes()
    shapes, end = labels['SHPAT'], end_of(program)
    assert start_of(program) == 0x0801 and shapes < end <= VECTORS
    assert end - shapes <= labels['SHPN'] * 256
    covered(prg, (0x0801, IO), (shapes, end))
    picture, behind = labels['L_BMP'], labels['XLOAD']
    page, moves = jelly_player(labels['V1AT'])
    low = min(at for at, _ in T.ranges(JELLY_PLAYER))
    fade = fade_code(tune_numbers('jelly-part'), labels['V1AT'] + len(page), FD_STEP=22)
    bitmap = pack_loose(cut(program, picture, behind), labels['BITMAP'], 'flockh')
    tune = pack_loose(cut(program, low, 0x2400), low, 'flockt')
    waiting = side_by_side(
        (labels['V1AT'], page + fade.data),
        (labels['BMPAT'], bitmap[2:]),
        (labels['TUNEAT'], tune[2:]),
    )
    assert end_of(waiting) <= behind
    # the shapes, at a spare place first; the piece over the script last
    files = {
        'flocke': pack(prg, 'flocke', shapes, end, 0x4000),
        'flockx': waiting,
        'flockb': pack(prg, 'flockb', 0x2400, picture),
        'flockd': pack(prg, 'flockd', behind, 0xC000),
        'flockc': pack(prg, 'flockc', 0xC000, IO),
        'flocka': pack(prg, 'flocka', 0x0801, low),
    }
    assert end_of(files['flockb']) <= labels['V1AT']
    clear_of_io(files)
    requests = {'rq_s': raw.add(teaser)}
    requests |= {'rq_' + name[-1]: raw.add(piece) for name, piece in files.items()}
    last = {'rq_a': requests.pop('rq_a')}
    defines = {
        'RQINC': quoted(OUT / 'flockgo_rq.inc'),
        'RQLAST': quoted(OUT / 'flockgo_last.inc'),
        'LDR_AT': address(EXIT_LOADER),
        'TEASEGO': address(tease.stage('tease2')),
        'SHPTMP': address(labels['SHPTMP']),
        'SHPN': labels['SHPN'],
        'TUNELO': address(low),
        'fplay': address(fade.labels['fplay']),
    }
    out, size = script('flockgo', {'rq': requests, 'last': last}, defines, raw, moves)
    out['NEXTGO'] = address(labels['start'])
    return out, size + sum(map(len, files.values()))


def jelly_part(card, raw, exit_defines):
    """Soft landing (parts/jelly) with its exit: the exit defines for the joystick part, and its
    packed size"""
    JELLY.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, str(ROOT / 'parts' / 'jelly' / 'build.py'), '2'],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    W = T.wulf64_build()
    resident, setup = 0x6000, 0x5000
    framework = W.build(
        str(JELLY / 'wulf64'),
        resident,
        setup,
        0x58,
        features=('eor', 'park81'),
        setup_defines=(('WFF_FAMILY', 0), ('WFF_BOOT81', 1)),
    )
    resident_labels = JELLY / 'wulf64' / 'resident.lbl'
    end = T.syms(resident_labels)['wf_resident_end']
    assert end <= 0x8138, f"the framework runs into the volcano's tables: {address(end)}"
    prg = JELLY / 'jelly.prg'
    labels = T.tass(
        ROOT / 'parts' / 'jelly' / 'host.s',
        prg,
        {
            'WF_RESIDENT': address(resident),
            'WF_SETUP': address(setup),
            'TEST': 0,
            'VERIFY': 0,
            'SPACEX': 1,
            'NEXTLDR': 1,
            'SETUPPRG': quoted(framework['setup']),
            'RESPRG': quoted(framework['resident']),
            # host.s WF_SIGNAL: where wf_frame calls x_signal
            'WF_SIGNAL': W.label(str(resident_labels), 'fr_end') + 3,
            'WF_XSIGNAL': W.label(str(resident_labels), 'x_signal'),
            **exit_defines,
        },
        [FW / 'include', ROOT / 'build' / 'jelly-part'],
    )
    covered(prg, (0, IO))
    J = joystick()
    song = J.tune()
    lo, hi = labels['physkc_end'], labels['ptab1a']  # tables, but for the tune's time
    place = int(song['TUNE_LOAD'][1:], 16)
    to = lo + (place - lo) % 256
    assert to + song['TUNE_LEN'] <= hi
    held = pack_loose(cut(prg.read_bytes(), lo, hi), lo, 'jellyh')
    assert len(held) - 2 <= HELD_PAGES * 256
    files = {
        'jellya': pack(prg, 'jellya', hi=lo),
        'jellyc': pack(prg, 'jellyc', lo=hi, hi=0xC000),
        'jellyb': pack(prg, 'jellyb', lo=0xC000, hi=IO),
    }
    assert end_of(files['jellya']) <= to
    clear_of_io(files)
    requests = {'rq_' + name[-1]: raw.add(piece) for name, piece in files.items()}
    requests['rq_h'] = raw.add(held, 0x4000)
    (OUT / 'jellygo_rq.inc').write_text(''.join(r.table(k) for k, r in requests.items()))
    moved = tune_moved(J.TUNE, place, to, 'away')
    away = to - place
    stores = J.TUNE_VOLUME_STORES
    body = Path(song['TUNEBIN'].strip('"')).read_bytes()
    assert all(body[a - place] == STA_ABS for a in stores)
    defines = {
        'RQINC': quoted(OUT / 'jellygo_rq.inc'),
        'LDR_AT': address(EXIT_LOADER),
        'HELDAT': address(labels['HELDAT']),
        'HELDN': HELD_PAGES,
        'FD_PLAY': address(int(song['TUNE_PLAY'][1:], 16) + away),
        'FD_VOL': address(J.TUNE_VOLUME + away),
        'FD_STILL': f'[{", ".join(f"({address(a + away)}, {NOP_ABS})" for a in stores)}]',
        'FD_WAIT': 60,
        'FD_STEP': 12,
    }
    goes = OUT / 'jellygo.bin'
    at = T.tass(HERE / 'jellygo.s', goes, defines, HERE, ['-b'])['go']
    more = {'MOVE': 1, 'MOVETUNE': quoted(moved), 'GOES': quoted(goes), 'GOESAT': address(at)}
    first = teaser('tease1', card, **more)  # behind the pieces: it has their places
    out = {
        **raw.add(first).defines('LDTEASE'),
        'NEXTSCRIPT': address(at),
        'NEXTGO': address(labels['start']),
    }
    return out, sum(len(f) for f in (*files.values(), held, first))


def joystick():
    return T.load('joystick_build', ROOT / 'parts' / 'joystick' / 'build.py')


def tune_parts(path):
    """movetune.py's parts of a tune (kept: it follows the whole song)"""
    sources = path.read_bytes() + Path(movetune.__file__).read_bytes()
    kept = OUT / f'tune_parts_{hashlib.sha1(sources).hexdigest()[:12]}.json'
    if not kept.exists():
        for old in OUT.glob('tune_parts_*.json'):
            old.unlink()
        kept.write_text(json.dumps(movetune.parts(path)))
    return movetune.Parts(*json.loads(kept.read_text()))


def tune_moved(path, at, to, name):
    """movetune.inc's lines for that tune"""
    lines = OUT / f'movetune_{name}.inc'
    lines.write_text(movetune.source(tune_parts(path), at, to))
    return lines


def joystick_part(teaser, raw, exit_defines):
    """Dogfight (parts/joystick) with its exit: BOOT's defines. Its tune comes first and starts under
    the teaser, in the place of the part's picture; the picture waits packed behind tunehome.s"""
    J = joystick()
    program = J.host({'SPACEX': 1, **exit_defines})
    # for the tests: the part's own build has others there
    labels = T.syms(shutil.copy(J.OUT / 'host.lbl', OUT / 'joystick.lbl'))
    song = J.tune()
    place = int(song['TUNE_LOAD'][1:], 16)
    early = labels['BITMAP'] + place % 256
    # what waits: the picture where the tune is, and room for what a file packed in place has behind it
    picture, behind = early - 16, early + song['TUNE_LEN']
    assert labels['BITMAP'] <= picture and behind <= labels['KIMG']
    away = early - place
    first = OUT / 'joytune.prg'
    data = Path(song['TUNEBIN'].strip('"')).read_bytes()
    moved = movetune.placed(tune_parts(J.TUNE), data, away // 256)
    first.write_bytes(early.to_bytes(2, 'little') + moved)
    pack_loose(cut(Path(program).read_bytes(), picture, behind), picture, 'joypic')
    home = OUT / 'tunehome.prg'
    defines = {
        'AT': address(labels['KIMG']),
        'LDR_AT': address(EXIT_LOADER),
        'MOVETUNE': quoted(tune_moved(J.TUNE, early, place, 'home')),
        'PICTURE': quoted(OUT / 'joypic.pk.prg'),
    }
    T.tass(HERE / 'tunehome.s', home, defines, HERE)
    requests = {
        'rq_tz': raw.add(teaser),
        'rq_tune': raw.add(pack(first, 'joytune')),
        'rq_joyb': raw.add(pack(program, 'joyb', lo=behind)),
        'rq_home': raw.add(home.read_bytes(), CARDT),
    }
    last = raw.add(pack(program, 'joya', hi=picture))
    lines = ''.join(r.table(k) for k, r in requests.items())
    macro = f'rq_joya .segment\n{last.table("")}        .endsegment\n'
    (OUT / 'boot_rq.inc').write_text(lines + macro)
    return {
        'RQINC': quoted(OUT / 'boot_rq.inc'),
        'JOYGO': address(labels['start']),
        'TUNE_INIT': address(int(song['TUNE_INIT'][1:], 16) + away),
        'TUNE_PLAY': address(int(song['TUNE_PLAY'][1:], 16) + away),
        'TZGO': address(tease.stage('tease0')),
    }


def boot(defines):
    """BOOT for this disk, and BOOTQ, which the film keeps in RAM and starts at its end"""
    T.tass(HERE / 'boot.s', OUT / 'boot.prg', defines, OUT)
    T.tass(HERE / 'boot.s', OUT / 'bootq.prg', {**defines, 'STASH': 1}, OUT)


def write_disk(raw):
    """demo.d81 with BOOT and the raw tracks, which the intro's disk 1 takes too (write_raw)"""
    (OUT / 'raw.bin').write_bytes(raw.data)
    d81 = OUT / 'demo.d81'
    d81.unlink(missing_ok=True)
    header = [os.environ['CC1541'], '-q', '-n', 'demo', '-i', 'dc']
    files = ['-f', 'boot', '-w', str(OUT / 'boot.prg')]
    subprocess.run([*header, *files, str(d81)], check=True, stdout=subprocess.DEVNULL)
    raw.write(d81)
    return d81


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cards = tease.build(OUT, T.character_set())
    flock_tune = tune_numbers('flock')
    loader81 = {'LDR81BIN': quoted(drive_loader())}
    on_screen = c64_loader(EXIT_LOADER)  # the part before is off the screen by then
    assert on_screen['LDRLEN'] <= 0x0380, "the loader runs into the exits' trampolines at $0780"
    exit_loader = {**loader81, **on_screen}
    direct = {'NEXTLDR': 1, 'TEASEGO': address(tease.STAGE)}

    raw, raw_end = Raw(), Raw(END_TRACK * 40)
    to_end, end_size = end_part(teaser('tease3', cards['tease3'], flock_tune), raw_end)
    to_flock, flock_size = flock_part(
        teaser('tease2', cards['tease2']), raw, {**exit_loader, **to_end}
    )
    to_jelly, jelly_size = jelly_part(cards['tease1'], raw, {**exit_loader, **direct, **to_flock})
    to_joystick = joystick_part(
        teaser('tease0', cards['tease0']), raw, {**exit_loader, **direct, **to_jelly}
    )
    boot81 = {'BOOT81BIN': quoted(OUT / 'boot81.bin')}
    boot({**loader81, **on_screen, **boot81, **to_joystick})

    gap = END_TRACK * 40 * 256 - len(raw.data)
    assert gap >= 0, "the raw tracks run into the end part's"
    raw.data += bytes(gap) + raw_end.data
    d81 = write_disk(raw)
    print(f'{d81}: packed on the raw tracks, in bytes: the jelly {jelly_size}, ', end='')
    print(f'the flock {flock_size}, the end part {end_size}; the raw tracks {len(raw.data)}')


if __name__ == '__main__':
    main()
