"""Builds Dogfight: the live 3D joystick on a multicolour bitmap, drawn by four 1581s, with a
gunsight beside it.

    . .tools/env.sh && python3 parts/joystick/build.py

Into build/joystick: the drives' kernels (models/joystick/kernel.py) as one kernel set, in which
each drive finds its own cells by its role; the C64's tables; the gunsight's (gyro.py,
gunsight.py); the program (host.s): joystick.prg, host.lbl. The joystick stands SHIFT cells to the
left of the model's place, to leave room for the gunsight.
"""

import hashlib
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)
OUT = ROOT / 'build' / 'joystick'
MODEL = ROOT / 'models' / 'joystick'
sys.path[:0] = [str(HERE), str(MODEL), str(ROOT / 'tools')]
import demotools as T
import gunsight as W
import gyro as G
import joystick as M
import kernel as K
from check_kernel import joy_script as K_SCRIPT
from demotools import address, quoted

RESIDENT, SETUP = 0x6D00, 0x5C00
APBANDS = 6  # host.s apply: the dynamic rows (0-17) in bands of three
TY0 = math.isqrt(M.SL**2 - 2 * 36**2)  # the least ty
SHIFT = 8  # the joystick this many cells left of the model's place: the gyro's room
DCZP = 0xF0  # the resident's 8 bytes of zero page (the tune has $fe/$ff)
# the tune: Cheers & Tributes by Toggle (2x: two calls a PAL frame), relocated under the KERNAL
# 15 minutes: the song and its loop traced
TUNE, TUNEPAGE, TUNECALLS = HERE / 'music' / 'Cheers_and_Tributes.sid', 0xE0, 2 * 50 * 60 * 15
TUNE_VOLUME = 0xE253  # relocated: its player keeps the volume in this operand
TUNE_VOLUME_STORES = 0xE2F7, 0xEA7A  # and the song sets it with these two sta
UBYTES = M.MAXB + 1  # a drive's packet at most: its length, then up to MAXB bytes
ROLES = (0, 2, 3, 4)  # node i's role: drive i's data (1 is the coordinator's: kept out)


def byte_rows(name, values):
    out = [name]
    for i in range(0, len(values), 16):
        out.append('        .byte ' + ', '.join(f'${v & 255:02x}' for v in values[i : i + 16]))
    return '\n'.join(out) + '\n'


def tables(Tb, dyn):
    """the C64's tables: the static picture (bitmap, the cells' types), the cells of each drive,
    the shades by tilt, the cells to draw, the scene's constants"""
    bm, types = bytearray(320 * 24), []
    code, kind, _ = G.art()
    for cy in range(M.CH):
        for cx in range(M.CW):
            c = M.static_cell(cx + SHIFT, cy, Tb) if cx + SHIFT < M.CW else [0] * 9
            g = cx - G.COL, cy - G.ROW
            if g in kind:  # the gyro's case: type 0 has its greys
                assert not any(c[1:]), 'the joystick under the gyro'
                c = [0] + G.art_bytes(code, *g)
            types.append(c[0])
            bm[cy * 320 + cx * 8 : cy * 320 + cx * 8 + 8] = bytes(c[1:])
    assert not any(any(M.static_cell(cx, cy, Tb)[1:]) for cx in range(SHIFT) for cy in range(M.CH))
    assert M.colours(0) == (G.GREYS[0] << 4 | G.GREYS[1], G.GREYS[2])
    assert SHIFT <= min(c[0] for c in dyn) and max(c[0] for c in dyn) - SHIFT < G.COL, (
        "the stick's cells reach the gyro's"
    )
    (OUT / 'bitmap.bin').write_bytes(bytes(bm) + bytes(320) + G.images())
    G.asm(OUT)
    W.asm(OUT)
    src = byte_rows(
        'ctypes',
        [
            types[i] | types[i + 1] << 2 | types[i + 2] << 4 | types[i + 3] << 6
            for i in range(0, len(types), 4)
        ],
    )
    scr, col = zip(*[M.colours(t) for t in range(4)])
    src += byte_rows('tscr', scr) + byte_rows('tcol', col)
    lims = []
    for d in range(4):
        mine = [c for c in dyn if M.owner(*c) == d]
        assert len(mine) <= 128
        at = [40 * c[1] + c[0] - SHIFT for c in mine]  # host.s apply
        src += byte_rows(f'kbl{d}', [8 * n & 255 for n in at]) + byte_rows(
            f'kbh{d}', [0x20 + (n >> 5) for n in at]
        )
        rows = [c[1] for c in mine]
        assert rows == sorted(rows) and rows[-1] < 3 * APBANDS
        lims.append(
            [
                next((i for i, r in enumerate(rows) if r >= 3 * b), 128)
                for b in range(1, APBANDS + 1)
            ]
        )
    src += f'APBANDS = {APBANDS}\n' + byte_rows(
        'klim', [lims[d][b] for b in range(APBANDS) for d in range(4)]
    )
    for t in 'lh':
        src += f'kb{t}l    .byte ' + ', '.join(f'<kb{t}{d}' for d in range(4)) + '\n'
        src += f'kb{t}h    .byte ' + ', '.join(f'>kb{t}{d}' for d in range(4)) + '\n'
    l, r, t = M.boxes(Tb)  # the cells to draw, by wx and wz
    src += byte_rows('boxl', l) + byte_rows('boxr', r) + byte_rows('boxt', t)
    tys = range(TY0, M.SL + 1)  # by ty: ay's part, the shadow's run
    src += byte_rows('tyt', [(M.CEL * y >> 5) - 512 for y in tys]) + byte_rows(
        'shxt', [10 * (y + 104) >> 4 for y in tys]
    )
    src += byte_rows('shzt', [7 * (y + 104) >> 4 for y in tys])
    src += byte_rows('rt2', [2 * math.isqrt(h << 8) for h in range(12, 37)])
    src += 'lumrl   .byte ' + ', '.join(f'<(LUMT + {133 * q})' for q in range(19)) + '\n'
    src += (
        'lumrh   .byte '
        + ', '.join(f'>(LUMT + {133 * q})' for q in range(19))
        + '\n'
        + byte_rows('lum7', [7 * q for q in range(19)])
    )
    # params' press: the red classes' shades (bytes 5, 6 of the nibbles) by nibble
    src += byte_rows('presst', [max(1, (v * 11) >> 4) if v else 0 for v in range(16)])
    (OUT / 'tables.inc').write_text("; the joystick's C64 tables (parts/joystick/build.py)\n" + src)
    lum = []
    for qx in range(19):
        for qz in range(19):
            lv = Tb['lumt'][qx, qz]
            lum += [lv[1 + 2 * i] | lv[2 + 2 * i] << 4 for i in range(7)]
    (OUT / 'shades.bin').write_bytes(bytes(lum))
    const = {'SL': M.SL, 'CYAW': M.CYAW, 'SYAW': M.SYAW, 'AY0': M.AY0, 'BOXW': M.BOXW, 'TY0': TY0}
    (OUT / 'const.inc').write_text(
        "; the model's constants for the C64 (parts/joystick/build.py)\n"
        + ''.join(f'{k:8s}= {v}\n' for k, v in const.items())
    )


def joy_script(f):
    """the tests' stick (check_kernel.py's): still, then each direction, fire now and then; 32:
    F1"""
    return K_SCRIPT(f) | (32 if f % 60 == 45 else 0)


def ranges(path, split):
    """a kernel's ranges of memory (address: bytes), one that runs across split cut there"""
    out = {}
    for at, data in T.ranges(path):
        if at < split < at + len(data):
            out |= {at: data[: split - at], split: data[split - at :]}
        else:
            out[at] = data
    return out


def kernel(Tb, dyn):
    """the kernel set: the ranges all drives share (one variant each, every role) and drive d's
    data (role ROLES[d]); the low ranges last (nothing may write them after)"""
    ddata, _ = K.build(Tb, dyn)
    per = [ranges(OUT / f'kernel_{d}.bin', ddata) for d in range(4)]
    var = []
    for a in sorted(per[0]):
        if all(p.get(a) == per[0][a] for p in per):
            var.append((a, per[0][a], 0xFF))
        else:
            assert a == ddata, f'drive-specific range at ${a:04x}'
            var += [(a, per[d][a], 1 << ROLES[d]) for d in range(4)]
    assert all(set(p) == set(per[0]) for p in per)
    var.sort(key=lambda r: (r[0] < 0x0C00, -r[0]))
    o = [f'kset    .byte WF_KSET_ROLES | {len(var)}']
    for k, (_, _, roles) in enumerate(var):
        o += [
            '        .byte 1 << WF_1581',
            f'        .word kb{k}, kb{k}_end - kb{k}',
            f'        .byte ${roles:02x}',
        ]
    for k, (a, data, _) in enumerate(var):
        o += [f'kb{k}    .word ${a:04x}']
        o += [
            '        .byte ' + ', '.join(str(b) for b in data[j : j + 32])
            for j in range(0, len(data), 32)
        ]
        o += [f'kb{k}_end']
    o += ['kroles  .byte ' + ', '.join(str(r) for r in ROLES)]
    (OUT / 'kset.inc').write_text('\n'.join(o) + '\n')
    return sum(len(r[1]) for r in var)


def tune():
    """the tune relocated to page TUNEPAGE (wulf64/tools/sidreloc.py, checked call by call against
    the original; cached by the file's hash): its defines for host.s"""
    rel = T.load('sidreloc', FW / 'tools' / 'sidreloc.py')
    h = hashlib.sha1(TUNE.read_bytes()).hexdigest()[:12]
    cached = OUT / f'tune_{h}_{TUNEPAGE:02x}_{TUNECALLS}.bin'
    out, meta = cached, cached.with_suffix('.txt')
    if not (out.exists() and meta.exists()):
        new, nload, ninit, nplay, info = rel.relocate(str(TUNE), TUNEPAGE, TUNECALLS)
        assert not info['odd'], info
        assert rel.check(str(TUNE), new, nload, ninit, nplay, TUNECALLS) is None, (
            'the relocated tune plays differently'
        )
        out.write_bytes(new)
        meta.write_text(f'{nload} {ninit} {nplay}\n')
    nload, ninit, nplay = map(int, meta.read_text().split())
    return {
        'TUNEBIN': f'"{out}"',
        'TUNE_LOAD': f'${nload:04x}',
        'TUNE_INIT': f'${ninit:04x}',
        'TUNE_PLAY': f'${nplay:04x}',
        'TUNE_LEN': out.stat().st_size,
    }


def host(defines=None, stick=None):
    """the part's program; stick: the tests' stick by picture (up to 256 of them), joy_script's if
    none is given"""
    OUT.mkdir(parents=True, exist_ok=True)
    Tb = M.load()
    dyn = M.dynamic_cells(Tb)
    tables(Tb, dyn)
    kernel(Tb, dyn)
    W = T.wulf64_build()
    dc = W.build(
        str(OUT / 'wulf64'),
        RESIDENT,
        SETUP,
        DCZP,
        features=('stream', 'eor', 'park81'),
        setup_defines=(('WFF_FAMILY', 0), ('WFF_BOOT81', 1)),
    )
    defs = {
        'WF_RESIDENT': address(RESIDENT),
        'WF_SETUP': address(SETUP),
        'UBYTES': UBYTES,
        **tune(),
        'STREAMBIN': quoted(dc['stream']),
        'SETUPPRG': quoted(dc['setup']),
        'RESPRG': quoted(dc['resident']),
        **(defines or {}),
    }
    tf = int(defs.get('TFRAMES', 0))
    (OUT / 'jscript.inc').write_text(
        byte_rows('jscript', stick or [joy_script(f + 20) for f in range(min(tf, 254) + 2)])
    )
    prg = OUT / 'joystick.prg'
    listing = ['-L', str(OUT / 'host.lst')]
    T.tass(HERE / 'host.s', prg, defs, [FW / 'include', OUT], listing)
    prg.with_suffix('.lbl').replace(OUT / 'host.lbl')
    end = W.label(str(OUT / 'wulf64' / 'resident.lbl'), 'wf_resident_end')
    assert end <= 0x9240, f"the resident's variables run to ${end:04x}, into the fight"
    return prg


if __name__ == '__main__':
    p = host()
    print(p, p.stat().st_size, 'bytes')
