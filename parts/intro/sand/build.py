"""Builds the sand dissolve and disk 1, into build/sand: the boot screen crumbles into grains that
drive 8 (a 1581) moves and swallows, then the packed intro starts from RAM, all of it one LOAD.

    . .tools/env.sh && python3 parts/intro/build.py       (once: the intro's programs)
    python3 parts/intro/sand/build.py [--test [--stopat N]]

Disk 1 is build/sand/sand_08.d81: the boot file, the film's pieces and picture stream
(parts/film/launch/build.py), the demo's middle and the directory art, which goes onto disks 2 and 3
as well. --test builds the program for tests/intro/sand.py: no intro and no hand-off; --stopat N
stops it after N steps.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / 'tools')]
import demotools as T
import faceplate
import model as M
from demotools import address, quoted

FW = T.FW
OUT = ROOT / 'build' / 'sand'
INTRO = ROOT / 'build' / 'driveby' / 'driveby_intro_sfx.prg'
INTRO_START = bytes.fromhex('0b 08 42 06 9e 32 30 36 31 00')  # its BASIC line: 1602 SYS 2061

RESIDENT, SETUP, DCZP = 0x1000, 0x4000, 0xF7
ENTRY = 0x0810
STAGE, LOWEST = 0x8000, 0x7F40  # the packed intro's place: lower, to the bitmap's end, if need be
STAGE_END = 0xFFF8
IDLE = 0x7FFF  # the open border's idle byte
# free bytes above it: the boot file's own unpacking, in place, catches up with its packed data at
# the end, over the intro, and needs the slack to stay behind it
SLACK = 48


def kernel():
    """drive 8's kernel and its kernel set (ksetsand.inc); its symbols and its size"""
    symbols = T.tass(HERE / 'sandk.s', OUT / 'sandk.nl', include=FW / 'include', flags=['-n'])
    assert symbols['MAXG'] == M.MAXG
    return symbols, T.kernel_set(OUT / 'sandk.nl', OUT / 'ksetsand.inc')


def line(name, values):
    return f'{name:7} .byte ' + ', '.join(map(str, values))


def tables():
    """sandtab.inc (the funnel's walls), sandtab2.inc (the grains' order; the screen turns to gold)"""
    head = "; the sand dissolve's C64 tables (parts/intro/sand/build.py)"
    walls = line('wallt', [M.wall_row(x) for x in range(M.W)])
    (OUT / 'sandtab.inc').write_text(f'{head}\n{walls}\n')
    entries = [entry for noise in M.NOISE for entry in noise]
    offsets = [sum(map(len, M.NOISE[:k])) for k in range(9)]
    gold = [M.gold_cells(row) for row in range(25)]
    lines = [
        head,
        line('ntoff', offsets),
        line('ntd', [offset for offset, _, _ in entries]),
        line('ntr', [side << 7 | row for _, row, side in entries]),
        f'KMAX    = {M.KMAX}',
        f'LEAD    = {M.LEAD}',
        line('goldl', [left for left, _ in gold]),
        line('goldr', [right for _, right in gold]),
    ]
    (OUT / 'sandtab2.inc').write_text('\n'.join(lines) + '\n')


def stage(intro):
    """where the packed intro waits, and the byte of it that lies at $7fff, if any: the open border
    needs that one, so the hand-off puts it back"""
    size = len(intro) - 2
    assert intro[:2] == b'\x01\x08' and intro[2:12] == INTRO_START, 'no SYS 2061 at $0801'
    at = min(STAGE, STAGE_END - SLACK - size)
    assert at >= LOWEST, f'the packed intro does not fit: {size} bytes'
    return at, intro[2 + IDLE - at] if at <= IDLE else 0


def host(symbols, test, stopat=0, extra=None):
    """the C64's program, sandc.s, with the packed intro in it"""
    W = T.wulf64_build()
    framework = W.build(
        str(OUT / 'wulf64'),
        RESIDENT,
        SETUP,
        DCZP,
        features=('stream', 'eor'),
        setup_defines=(('WFF_FAMILY', 0), ('WFF_BOOT81', 1)),
    )
    intro = INTRO.read_bytes()
    at, hole = stage(intro)
    raw = OUT / ('sandtest.prg' if test else 'sandraw.prg')
    defines = {
        'WF_RESIDENT': address(RESIDENT),
        'WF_SETUP': address(SETUP),
        'WF_ZP': f'${DCZP:02x}',
        'RES_END': address(W.label(str(OUT / 'wulf64' / 'resident.lbl'), 'wf_resident_end')),
        'STREAMBIN': quoted(framework['stream']),
        'SETUPPRG': quoted(framework['setup']),
        'RESPRG': quoted(framework['resident']),
        'INTROPRG': quoted(INTRO),
        'INTROLEN': len(intro) - 2,
        'STAGE': address(at),
        'HOLE': hole,
        'K_HDR': address(symbols['HDR']),
        'K_GX': address(symbols['GX']),
        'K_GY': address(symbols['GY']),
        'K_MAXG': symbols['MAXG'],
        'SANDTEST': int(test),
        'STOPAT': stopat,
        'LEDW': faceplate.LEDW,
        'LEDX': faceplate.LEDX,
        'DX': faceplate.DX,
        'DY': faceplate.DY,
        **(extra or {}),
    }
    listing = ['-L', str(OUT / 'sandc.lst')]
    T.tass(HERE / 'sandc.s', raw, defines, [FW / 'include', OUT], listing)
    raw.with_suffix('.lbl').replace(OUT / 'sandc.lbl')
    return raw


def pack(raw):
    """the boot file: a KabutoCrunch self-extractor"""
    out = OUT / 'sand_sfx.prg'
    out.unlink(missing_ok=True)
    options = ['--speed', '2', '--sfx', str(ENTRY), '-o', str(out)]
    subprocess.run([os.environ['KCRUNCH'], *options, str(raw)], check=True, capture_output=True)
    at, body = T.program(out)
    assert at == 0x0801 and at + len(body) <= 0xD000, 'the boot file runs into the I/O area'
    return out


def disk(boot):
    """disk 1, and the directory art on all three"""
    F = T.load('launch_build', ROOT / 'parts' / 'film' / 'launch' / 'build.py')
    I = T.load('intro_build', ROOT / 'parts' / 'intro' / 'build.py')
    launch = F.build()
    same = (I.OUT / 'launch.json').read_text() == I.fingerprint(launch)
    assert same, 'the disks changed since the intro was built: run parts/intro/build.py'
    out = OUT / 'sand_08.d81'
    out.unlink(missing_ok=True)
    # behind the film's stream; cc1541 takes lower case for unshifted letters
    track = (F.OUT / 'stream.bin').stat().st_size // 10240 + 2
    header = ['-n', 'drive by', '-i', 'db']
    file = ['-r', str(track), '-f', 'drive by', '-w', str(boot)]
    subprocess.run([os.environ['CC1541'], '-q', *header, *file, str(out)], check=True)
    assert out.stat().st_size == 819200
    F.add(out, launch)
    dirart = T.load('dirart', ROOT / 'parts' / 'intro' / 'dirart' / 'dirart.py')
    for n, path in dirart.DISKS.items():
        dirart.apply(n, path)
    return out


def main(argv=None, extra=None):
    options = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    options.add_argument('--test', action='store_true')
    options.add_argument('--stopat', type=int, default=0)
    args = options.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    symbols, size = kernel()
    (OUT / 'sprites.bin').write_bytes(faceplate.sprites())
    tables()
    raw = host(symbols, args.test, args.stopat, extra)
    print(f'kernel {size} bytes; {raw} {raw.stat().st_size} bytes')
    if not args.test:
        boot = pack(raw)
        print(f'boot file {boot.stat().st_size} bytes; {disk(boot)}')
    return raw


if __name__ == '__main__':
    main()
