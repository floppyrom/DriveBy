"""Builds the intro's two self-extracting programs, into build/driveby: the digi with its drive
checks (driveby_intro_sfx.prg) and the title picture (driveby_logo_sfx.prg).

    . .tools/env.sh && python3 parts/intro/build.py

One KabutoCrunch file holds the 8-bit digi player, the whole digi and the drive checks, all
unpacked before the first sample plays: the digi needs no second load. sand/build.py puts it behind
the sand dissolve in the boot file, and the picture goes onto disk 1's raw tracks
(parts/film/launch/build.py).
"""

import base64
import hashlib
import json
import lzma
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(HERE / 'voice')]
import demotools as T
import digimap
import voice
from demotools import address, quoted

FW = T.FW
OUT = ROOT / 'build' / 'driveby'
ASSETS = HERE / 'assets'

PICTURE_SHA256 = 'b571622e022c0c91277d4d2f7590fe7d450bd048b810eddfc3812a3e1d02d74a'
PICTURE_SFX, INTRO_SFX = 12288, 2064  # where the unpacked programs start
RESIDENT, SETUP = 0x8000, 0x6000  # Wulf64's places here

# the digi, four samples a vector: a 3-byte head, the codebook, the vectors
DIGI = ASSETS / 'C64-6581-c4.digidata2'
DIGI_HEAD, CODEBOOK = 3, 4 * 256
CODEBOOK_AT = 0x2000

# The drives' activity lamps in the picture, one group a drive: upper left, upper right, lower left,
# lower right. Only these pixels change: NUFLIX's sprites cover the whole screen, so nothing else
# could be drawn over it.
LAMPS = (
    [(14, 48), (15, 48), (16, 48)],
    [(236, 51), (237, 51), (238, 51)],
    [(14, 141), (15, 141), (16, 141)],
    [(237, 147), (238, 147)],
)
LIT_WHEN_CHANGED = {2}  # drawn dark: lit is the changed picture, off the drawn one


def self_extractor(source, out, start, *options):
    """a program packed with KabutoCrunch; the address its BASIC line jumps to"""
    command = [os.environ['KCRUNCH'], *options, '--sfx', str(start), '-o', str(out), str(source)]
    subprocess.run(command, check=True)
    at, body = T.program(out)
    assert at == 0x0801 and len(body) <= 0xB7FF, f'{out.name} does not load below $c000'
    return int(re.search(rb'\x9e\s*([0-9]{4,5})', body[:96])[1])


# ---- the title picture ----
class Patcher:
    """a program's bytes by their addresses"""

    def __init__(self, path):
        self.data = bytearray(path.read_bytes())
        self.base = self.data[0] | self.data[1] << 8

    def __getitem__(self, at):
        return self.data[2 + at - self.base]

    def replace(self, at, old, new):
        i = 2 + at - self.base
        assert self.data[i : i + len(old)] == old, f'the displayer has changed at ${at:04x}'
        self.data[i : i + len(new)] = new


def picture():
    """the NUFLIX picture as NUFLIX Studio saved it, its displayer included"""
    path = OUT / 'driveby_nuflix.prg'
    packed = (ASSETS / 'driveby_nuflix_source.xz.b64').read_text()
    path.write_bytes(lzma.decompress(base64.b64decode(packed)))
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PICTURE_SHA256
    return path


def patched_displayer(path):
    """its frame loop goes through the film's launcher ($8203, parts/film/launch/launch.s), and both
    raster interrupts, which end below the picture, through the lamps' hook at $8000: the lamps blink
    while the film loads. Its $dd00 write would let go of the serial lines, which the framework's
    loader holds through $dd02"""
    p = Patcher(path)
    p.replace(0x4104, b'\x4c\xf0\x40', b'\x4c\x03\x82')
    for end in (0x312C, 0x320B):
        p.replace(end, b'\x4c\x81\xea', b'\x4c\x00\x80')
    p.replace(0x307D, b'\x29\xfc', b'\x29\x00')
    out = OUT / 'driveby_nuflix_leds.prg'
    out.write_bytes(p.data)
    return out, p


def lamp_tables(p):
    """led_*.bin for the lamps' hook (driveby_start.s): by byte of the bitmap its address, its value
    with the lamp lit and off, and the bit of its drive"""
    masks = {}
    for group, pixels in enumerate(LAMPS):
        for x, y in pixels:
            top, base = (0, 0x6000) if y < 128 else (128, 0x3400)
            at = base + (y - top) // 8 * 320 + x // 8 * 8 + y % 8
            masks[group, at] = masks.get((group, at), 0) | 0x80 >> x % 8
    places = [at for _, at in masks]
    assert len(set(places)) == len(places) <= 18
    rows = []
    for (group, at), mask in masks.items():
        drawn, changed = p[at], p[at] ^ mask
        lit, off = (changed, drawn) if group in LIT_WHEN_CHANGED else (drawn, changed)
        rows.append((at & 255, at >> 8, lit, off, 1 << group))
    for name, values in zip(('lo', 'hi', 'on', 'off', 'group'), zip(*rows)):
        (OUT / f'led_{name}.bin').write_bytes(bytes(values))


# ---- the digi and the drive checks ----
def detector():
    """Wulf64's drive detection alone (embedded_wfsetup.bin): the intro never installs a job. The
    address of its scan for drives 9-11"""
    folder = ROOT / 'build' / 'wulf64'
    defines = (('WFF_INSTALL', 0),)
    T.wulf64_build().build(str(folder), RESIDENT, SETUP, setup_defines=defines)
    at, code = T.program(folder / 'wfsetup-c64.prg')
    assert at == SETUP
    (OUT / 'embedded_wfsetup.bin').write_bytes(code)
    return T.syms(folder / 'setup.lbl')['wf_detect_followers_']


def digi():
    """the digi with a louder codebook, its vectors in the player's order (voice.digidata2), and the
    codebook's map for the 8580 (digimap.s). The codebook and the vectors"""
    data = DIGI.read_bytes()
    assert len(data) == 28929 and data[0] == 4, 'four samples a vector'
    start = DIGI_HEAD + CODEBOOK
    book, to_8580 = digimap.codebook(data[DIGI_HEAD:start])
    book, vectors = digimap.arrange(book, data[start:])
    (OUT / 'voice.digidata2').write_bytes(data[:DIGI_HEAD] + book + vectors)
    (OUT / 'digimap.s').write_text(digimap.asm(to_8580))
    return book, vectors


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    displayer, patcher = patched_displayer(picture())
    lamp_tables(patcher)
    picture_entry = self_extractor(displayer, OUT / 'driveby_logo_sfx.prg', PICTURE_SFX)

    followers = detector()
    book, vectors = digi()
    voice.asm_data(OUT / 'voice_data.s')
    # disk 1's raw pieces and the sound disks' headers; sand/build.py checks that they are the same
    F = T.load('launch_build', ROOT / 'parts' / 'film' / 'launch' / 'build.py')
    launch = F.build()
    (OUT / 'launch.json').write_text(fingerprint(launch))
    defines = {
        'VOICE_VECTORS': len(vectors),
        'LDRAT': address(F.LDRAT),
        'LDR81LEN': launch.loader_size,
        'PHXLPRG': quoted(launch.loader),
        'BOOT81BIN': quoted(ROOT / 'build' / 'demo' / 'boot81.bin'),
        'RQA': launch.requests['PHXA'],
        'RQL': launch.requests['DBLOGO'],
        'RQ1': launch.requests['PHX1'],
        'RQS': launch.requests['SIDES'],
        'SIG9': tuple(launch.signatures[9]),
        'SIG10': tuple(launch.signatures[10]),
        'WF_FOLLOWERS': address(followers),
        'LOGO_SFX_ENTRY': address(picture_entry),
    }
    raw = OUT / 'driveby_intro.prg'
    T.tass(HERE / 'driveby_start.s', raw, defines, [HERE, FW / 'src' / 'c64', OUT], ['-a'])
    at, body = T.program(raw)
    assert at == 0x0801 and len(body) <= 0xC7FF, 'the intro runs past $d000'
    # the vectors end with a page
    end = CODEBOOK_AT + CODEBOOK + len(vectors)
    end += -end % 256
    assert body[CODEBOOK_AT - at :][:CODEBOOK] == book
    assert body[end - len(vectors) - at : end - at] == vectors
    # the slowest to unpack is the smallest: the sand dissolve holds it from $8000 to $fff7
    boot = OUT / 'driveby_intro_sfx.prg'
    self_extractor(raw, boot, INTRO_SFX, '--speed', '0')
    print(boot, boot.stat().st_size, 'bytes')


def fingerprint(launch):
    """what the intro's program has of the disks"""
    headers = {drive: bytes(header).hex() for drive, header in launch.signatures.items()}
    return json.dumps([launch.requests, headers])


if __name__ == '__main__':
    main()
