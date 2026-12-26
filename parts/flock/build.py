"""Builds First sunset: its drive kernel (kernel.s, with tables from flock.py), its tune with a
faster player (player.s) and the C64's part (host.s), into build/flock.

    . .tools/env.sh && python3 parts/flock/build.py
"""

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools')]
import backdrop
import demotools as T
import dusk
import fastsid
import flock as F
import shapes
import sprites
import tables
from demotools import address, quoted

FW = T.FW
OUT = ROOT / 'build' / 'flock'

RESIDENT, SETUP, DCZP = 0x8000, 0xC000, 0x10
SID = HERE / 'music' / 'Hyperclass.sid'
TUNE_LOOP = 20313  # its calls to its end, faded out: host.s starts it again
# the volume at the first calls (host.s tplay): its setup calls are silent, the gates open on call 9
INTROVOL = (1, 3, 5, 7, 9, 11, 12, 15)
PAGES = [
    'THEIR FIRST SUNSET ON EARTH',
    '4 DRIVES FLY 192 BIRDS, 48 EACH',
    'THE DRIVES THINK, THE C64 JUST DRAWS',
    'PORT 2: YOU ARE THE HAWK',
    'FIRE + DOWN: STRIKE - 000 CAUGHT',  # host.s counts the catches here
]
HEARTPAGE = 'WELCOME TO EARTH'  # with the heart (host.s params)

# numbers that host.s shares
B_SIZE = 71  # a dot's code
FAR = 4.5  # a dot's move this long, in hires pixels, is made in two halves
PLOT, KERNAT = 0x4000, 0xA200  # the birds' code; the kernel's image
DUMMY = 0xC600  # where dots outside the picture go
SPRP = 64  # the first bird image's sprite pointer
CY = 118  # the projection's centre line in the field


def kernel():
    """build/flock/kernel.bin, with the drives' exchange at one and at two bits a clock"""
    OUT.mkdir(parents=True, exist_ok=True)
    tables.inc(str(OUT / 'flocktab.inc'))
    W = T.wulf64_build()
    talk, listen = W.xchg(str(OUT))
    talk2, listen2 = W.xchg2(str(OUT))
    defines = {
        'WF_TYPE': 4,
        'XCHG_TALK': quoted(talk),
        'XCHG_LIST': quoted(listen),
        'XCHG_2BIT': 1,
        'XCHG_TALK2': quoted(talk2),
        'XCHG_LIST2': quoted(listen2),
    }
    out = OUT / 'kernel.bin'
    folders = [FW / 'include', FW / 'src' / 'drive', OUT, HERE]
    listing = ['-L', str(OUT / 'kernel.lst')]
    T.tass(HERE / 'kernel.s', out, defines, folders, listing)
    return out


# ---- the caption ----
def glyph(c):
    """a character's 8 bytes in the caption: the C64's upper case font, a line lower. The row's
    first line is then black in hires and in multicolour, so the split to hires may come late"""
    code = ord(c) - 64 if 'A' <= c <= 'Z' else ord(c) if c in ' 0123456789:,.-!+' else 32
    rows = list(T.character_set()[code * 8 : code * 8 + 8])
    if rows[7]:  # a descender, the comma: its first line is blank already
        assert rows[0] == 0, c
        return rows
    return [0, *rows[:7]]


def text_pages(pages):
    """each page as picture row 24 in hires: 40 cells of 8 bytes, the text in the middle"""
    out = []
    for text in pages:
        cells = (' ' * ((40 - len(text)) // 2) + text).ljust(40)
        for c in cells:
            out += glyph(c)
    return bytes(out)


def first_digit():
    """the cell of the first digit of the catches, on the last page"""
    text = PAGES[-1]
    return (40 - len(text)) // 2 + text.index('000')


# ---- the C64's tables ----
def rows(name, values):
    """a table as .byte lines of 16"""
    out = []
    for i in range(0, len(values), 16):
        label = f'{name:8s}' if i == 0 else ' ' * 8
        out.append(f'{label} .byte ' + ', '.join(str(v & 255) for v in values[i : i + 16]))
    return out


def constants():
    out = [
        '; made by parts/flock/build.py: do not edit',
        f'F_W = {F.W}',
        f'F_H = {F.H}',
        f'F_TOP = {F.TOP}',
        f'F_GMAX = {F.GMAX}',
        f'F_FZ = {F.FZ}',
        f'NSHAPES = {len(shapes.SHAPES)}',
        f'SH_HEART = {shapes.HEART}',
        f'DIGX = {first_digit()}',
        f'F_BPN = {F.BPN}',
        f'F_N = {F.N}',
        f'F_BLK = {F.BLOCK}',
        f'F_PARAMS = {F.PARAMS}',
        f'B_SIZE = {B_SIZE}',
    ]
    for i, name in enumerate(('AT', 'L', 'R', 'X')):  # host.s gaze
        out.append(f'EYES_{name} = {[eye[i] for eye in backdrop.eyes()]}')
    out += [f'EYEY = {backdrop.EYEY + F.TOP}', f'CROSS = {backdrop.CROSS}']
    sunset = dict(
        TICK=dusk.TICK,
        FIRST=dusk.FIRST,
        SUN0=dusk.SUN0,
        SUN1=dusk.SUN1,
        STAR0=dusk.STAR0,
        SX=dusk.SX,
        SY=dusk.SY,
        SR=dusk.SR,
        BOT=max(dusk.FLOOR),
        STARY=[y for _, y in dusk.STARS],
        BM=[3 << 6 - 2 * x for _, x in dusk.BX],
        PAIR=dusk.PAIR,
        TWINKLE=[dusk.COLOURS[0] << 4 | c for c in dusk.TWINKLE],
    )
    return out + [f'DK_{k} = {v}' for k, v in sunset.items()]


def dot_tables():
    """the dots' moves by the drives' byte (dx + 8, dy + 8 in its nibbles), as the birds' code takes
    them (dy + 8, dx - 1): at a step's first visit all of a short move, half of a long one (host.s
    mkmv2 makes the second visit's); then each field line's and column's place in the bitmap"""

    def first_visit(b):
        dx, dy = (b & 15) - 8, (b >> 4) - 8
        if (1.25 * dx) ** 2 + dy**2 >= FAR**2:  # 5 hires pixels in 4
            return int(dx / 2), int(dy / 2)
        return dx, dy

    moves = [first_visit(b) for b in range(256)]

    def row_address(y):
        """outside the picture, or on the caption's row, where a dot would light the text's ink:
        DUMMY"""
        line = y - F.TOP
        if not 0 <= line < 192 or y > F.H - 1:
            return DUMMY + (y & 7)
        return 0xE000 + (line >> 3) * 320 + (line & 7)

    lines = [row_address(y) for y in range(256)]
    columns = [((x * 5 >> 3) >> 2) * 8 for x in range(256)]
    return [
        '        .cerror * & 255, "not on a page"',
        *rows('MV1Y', [dy + 8 for _, dy in moves]),
        *rows('MV1X', [dx - 1 for dx, _ in moves]),
        *rows('ROWLO', [a & 255 for a in lines]),
        *rows('ROWHI', [a >> 8 for a in lines]),
        *rows('COLLO', [a & 255 for a in columns]),
        *rows('COLHI', [a >> 8 for a in columns]),
    ]


def shape_tables():
    """the formations' points, x offsets, y offsets, then depths; and the heart's beat, a depth
    offset by the step"""
    out = []
    for k, shape in enumerate(shapes.SHAPES):
        out += rows('SHP' if k == 0 else '', [point[i] for i in range(3) for point in shape])
    beat = [-3 * i if i <= 10 else 3 * i - 60 if i <= 20 else 0 for i in range(32)]
    return out + rows('ZBEAT', beat)


def main_tables():
    """the sprite birds' (a list entry's byte is row, size and bank; their moves projected, and each
    move's part by the phase), the gather's, the caption's digits, the flights' circles"""
    entries = [(c // 15, c // 5 % 3, c % 5) for c in range(120)]

    def projected(scale):
        steps = [(F.ZREP[r], n - 8) for r in range(8) for n in range(16)]
        return [round(n * scale[z] / 128) for z, n in steps]

    by_phase = [int((v - 64 if v > 31 else v) * (f + 1) / 5) for f in range(5) for v in range(64)]
    roost = [F.path(i)[1] for i in range(256)]
    circle = [2 * math.pi * i / 256 for i in range(256)]
    return [
        *rows('C_PB', [SPRP + 20 * size + 4 * bank for _, size, bank in entries]),
        *rows('C_SZ', [size for _, size, _ in entries]),
        *rows('C_ROW', [row << 4 for row, _, _ in entries]),
        *rows('PMX', projected(F.PKX)),
        *rows('PMY', projected(F.PKY)),
        *rows('QS', by_phase),
        *rows('RAWOF', [b // F.BPN * F.BLOCK + b % F.BPN for b in range(F.N)]),
        *rows('DIG', [b for d in '0123456789' for b in glyph(d)]),
        *rows('t_rx', [x for x, _, _ in roost]),
        *rows('t_ry', [y for _, y, _ in roost]),
        *rows('t_rz', [z for _, _, z in roost]),
        *rows('t_hx', [128 + round(110 * math.cos(a)) for a in circle]),
        *rows('t_hy', [100 + round(70 * math.sin(2 * a)) for a in circle]),
    ]


def host_tables():
    """hosttab.inc (the constants), and the tables where host.s has room for them: hosttab_plot.inc
    (the dots', page aligned), _birds, _dusk and _sun (theirs and the dusk's), _main (with the
    code), _shp and _shpd (the formations' shapes, with labels and without)"""
    assert F.NODES == 4 and SPRP % 4 == 0 and F.CY == CY
    code = [PLOT + b * B_SIZE for b in range(F.N)]
    shape_rows = shape_tables()
    files = {
        '': constants(),
        '_plot': dot_tables(),
        '_birds': [
            *rows('CL', [a & 255 for a in code]),
            *rows('CH', [a >> 8 for a in code]),
            *rows('LAST', dusk.LAST),
            *rows('ROWB', dusk.ROWB),
            *rows('DONE', dusk.DONE),
        ],
        '_dusk': [
            *rows('LINE', dusk.LINE),
            *rows('NEXT', dusk.NEXT),
            *rows('RATE', dusk.RATE),
        ],
        '_sun': [
            *rows('WID', [w + 1 for w in dusk.WID] + [0]),
            *rows('FLOOR', dusk.FLOOR),
            *rows('STARX', [x for x, _ in dusk.STARS]),
            *rows('STARY', [y for _, y in dusk.STARS]),
        ],
        '_main': main_tables(),
        '_shp': shape_rows,
        '_shpd': [' ' * 8 + row[8:] for row in shape_rows],
    }
    for name, lines in files.items():
        (OUT / f'hosttab{name}.inc').write_text('\n'.join(lines) + '\n')


# ---- the tune ----
def tune():
    """the tune with the faster player (player.s): tools/fastsid.py plays the whole song twice with
    both, as host.s does. Its image (tune.bin), its voices' code (voices.bin), its addresses for
    host.s (tune.inc)"""
    player = HERE / 'player.s'
    sources = (SID, player, Path(__file__), Path(fastsid.__file__))
    key = hashlib.sha1(b''.join(f.read_bytes() for f in sources)).hexdigest()
    done = OUT / 'tune.key'
    if done.exists() and done.read_text() == key:
        return
    image, load, init, play = fastsid.psid(SID)
    new, ((at, voices),), labels, cycles = fastsid.build(
        image,
        load,
        init,
        play,
        player,
        OUT / 'player',
        (TUNE_LOOP, 2 * TUNE_LOOP + 1),
        restart=TUNE_LOOP,
        poke=(0x1082, INTROVOL),
        patch=(
            (0x118D, 'fe11', 'pl_sw'),
            (0x12E8, '2b12', 'pl_fs'),
            (0x12FD, '2b12', 'pl_fs'),
            (0x1413, '9515', 'pl_off'),
        ),
    )
    (OUT / 'tune.bin').write_bytes(new)
    (OUT / 'voices.bin').write_bytes(voices)
    addresses = {
        'SID_LOAD': load,
        'SID_INIT': labels['pl_init'],
        'SID_PLAY': labels['pl_go'],
        'SID_VOICES': at,
        # parts/demo/fade.inc fades the tune out through these two
        'SID_VOL': labels['z_vol'],
        'SID_RAMP': labels['pl_out'],
    }
    lines = [
        '; generated by parts/flock/build.py',
        f'TUNE = {quoted(OUT / "tune.bin")}',
        f'VOICES = {quoted(OUT / "voices.bin")}',
        *(f'{k} = {address(v)}' for k, v in addresses.items()),
        f'TUNE_LOOP = {TUNE_LOOP}',
        f'INTROVOL = {list(INTROVOL)}',
    ]
    (OUT / 'tune.inc').write_text('\n'.join(lines) + '\n')
    print(fastsid.report(SID.name, cycles))
    done.write_text(key)


# ---- the part ----
def host(defines=None, chain=None):
    """the part's program and its labels (host.lbl); chain: the demo's defines for its exit to the
    next part (parts/demo/build.py), then it is flockch.prg, and the drives come from the part
    before"""
    image = kernel()
    tune()
    host_tables()
    data = {
        'BMPBIN': ('bitmap.bin', backdrop.bitmap()),
        'SCRBIN': ('screen.bin', backdrop.screen()),
        'SPRBIN': ('sprites.bin', sprites.birds()),
        'TXTBIN': ('text.bin', text_pages(PAGES)),
        'HEARTBIN': ('heart.bin', text_pages([HEARTPAGE])),
        'HAWKBIN': ('hawk.bin', sprites.hawk()),
    }
    for name, content in data.values():
        (OUT / name).write_bytes(content)
    W = T.wulf64_build()
    folder = OUT / ('wulf64c' if chain else 'wulf64')
    framework = W.build(
        str(folder),
        RESIDENT,
        SETUP,
        DCZP,
        features=('eor', 'park81') if chain else ('eor',),
        setup_defines=(('WFF_FAMILY', 0), ('WFF_BOOT81', 1)),
        allow_rom=True,  # host.s start: BASIC is out
    )
    end = W.label(str(folder / 'resident.lbl'), 'wf_resident_end')
    assert end <= KERNAT, f"Wulf64's variables run into the kernel's image: {address(end)}"
    prg = OUT / ('flockch.prg' if chain else 'flock.prg')
    T.tass(
        HERE / 'host.s',
        prg,
        {
            'RESEND': address(end),
            'WF_RESIDENT': address(RESIDENT),
            'WF_SETUP': address(SETUP),
            'KERNBIN': quoted(image),
            **{k: quoted(OUT / name) for k, (name, _) in data.items()},
            'NPAGES': len(PAGES),
            'SETUPPRG': quoted(framework['setup']),
            'RESPRG': quoted(framework['resident']),
            **(defines or {}),
            **({**chain, 'CHAIN': 1} if chain else {}),
        },
        [FW / 'include', OUT, ROOT / 'parts' / 'demo'],
        ['-C', '-L', str(prg.with_suffix('.lst'))],
    )
    if not chain:
        for suffix in ('.lbl', '.lst'):
            prg.with_suffix(suffix).replace(OUT / f'host{suffix}')
    return prg


def main():
    chain = json.loads(sys.argv[2]) if sys.argv[1:2] == ['--chain'] else None
    prg = host({'MUSIC': 1} if chain else None, chain)
    print(prg, prg.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
