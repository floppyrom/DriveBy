"""Builds the end part: the glass jelly over the Wulf64 scroller (host.s, kernel.s), into build/end.

    . .tools/env.sh && python3 parts/end/build.py [KEY=VALUE ...]

The defines on the command line go to host.s, those that start with K to kernel.s without it
(KKFAST=1: KFAST=1).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools')]
import art as A
import demotools as T
import font as F
import ktab
import model as M
import text as TX
from demotools import address, quoted
from tune import tune

FW = T.FW
OUT = ROOT / 'build' / 'end'

RESIDENT, SETUP = 0x8000, 0x5800
DCZP = 0xF0  # the resident's 8 bytes of zero page (the tune has $fb, $fc, $ff)
KIMG = 0x4000  # the kernel set's place (wf_kernel only; the charsets after)
SPRITES = 0x7200


def rows(name, values):
    """a table as .byte lines of 16, below its label"""
    lines = [name]
    for i in range(0, len(values), 16):
        lines.append('        .byte ' + ', '.join(f'${v & 255:02x}' for v in values[i : i + 16]))
    return '\n'.join(lines) + '\n'


def line(name, values):
    """a small table on one line"""
    return f'{name:7} .byte ' + ', '.join(map(str, values))


def kernel(defines=None):
    """the drive kernel and its kernel set, kset.inc"""
    ktab.write(OUT)
    folders = [FW / 'include', OUT, FW / 'src' / 'drive']
    flags = ['-n', '-L', str(OUT / 'kernel.lst')]
    T.tass(HERE / 'kernel.s', OUT / 'kernel.bin', defines, folders, flags)
    return T.kernel_set(OUT / 'kernel.bin', OUT / 'kset.inc')


def sprites():
    """case.bin for $67c0 (the drives' case) and sprites.bin for $7200-$7fff"""
    (OUT / 'case.bin').write_bytes(A.drive_case())
    image = bytearray(0x8000 - SPRITES)
    for at, block in A.blocks().items():
        image[at - SPRITES : at - SPRITES + 64] = block
    assert image[-1] == 0, '$7fff: the idle byte'
    (OUT / 'sprites.bin').write_bytes(image)


# ---- the text ----
def line_tables(laid):
    """the lines: x, the characters, 0. One that comes again, the blank ones above all, is there
    once"""
    first, out = {}, []
    for n, (x0, text, _) in enumerate(laid):
        if first.setdefault((x0, text), n) == n:
            out.append(f'tl{n}    .byte ' + ', '.join(map(str, [x0, *map(ord, text), 0])))
    at = [first[x0, text] for x0, text, _ in laid]
    return [
        *out,
        'tll     .byte ' + ', '.join(f'<tl{n}' for n in at),
        'tlh     .byte ' + ', '.join(f'>tl{n}' for n in at),
    ]


def font_tables(laid):
    """by character 32-127 its width and its glyph's address: 11 bytes, only for the characters the
    text has (the others share the space's). A glyph starts in the end of the ones before it as far
    as its first rows match them: blank rows above one and below another overlap"""
    codes = range(32, 128)
    glyphs = {c: F.bits(chr(c)) if chr(c) in F.GLYPHS else bytes(F.HEIGHT) for c in codes}
    widths = [F.SPACE if c == 32 else F.width(chr(c)) if chr(c) in F.GLYPHS else 0 for c in codes]
    data, at = [], {}
    used = {ord(c) for _, text, _ in laid for c in text}
    for c in sorted(used | {32}):
        glyph = list(glyphs[c])
        most = min(len(glyph), len(data))
        overlap = next(n for n in range(most, -1, -1) if data[len(data) - n :] == glyph[:n])
        at[c] = len(data) - overlap
        data += glyph[overlap:]
    places = [at.get(c, at[32]) for c in codes]
    return [
        rows('cgw', widths),
        rows('cgf', data),
        'cgfl    .byte ' + ', '.join(f'<(cgf + {p})' for p in places),
        'cgfh    .byte ' + ', '.join(f'>(cgf + {p})' for p in places),
    ]


def text_tables(laid):
    """htext.inc: the lines and the font; shift.bin: a byte shifted right by 0 to 7, and what falls
    out of it on the right"""
    head = "; the end part's text and font for the C64 (parts/end/build.py)"
    lines = [head, *line_tables(laid), *font_tables(laid)]
    (OUT / 'htext.inc').write_text('\n'.join(lines) + '\n')
    right = [v >> s for s in range(8) for v in range(256)]
    left = [(v << (8 - s)) & 255 if s else 0 for s in range(8) for v in range(256)]
    (OUT / 'shift.bin').write_bytes(bytes(right + left))


# ---- the C64's constants and generated stores ----
LOGO_XS, DRIVE_XS = ([x + 24 for x in xs] for xs in (A.LOGO_X, A.DRIVE_X))
LOGO_MSB = sum(1 << k for k, x in enumerate(LOGO_XS) if x > 255)
DRIVE_MSB = sum(0x11 << k for k, x in enumerate(DRIVE_XS) if x > 255)


def constants(laid):
    """hconst.inc: host.s's constants and small tables from the model and the art"""
    assert M.LEAD % M.NS == 0
    # host.s trim uses the left quarter's received length for both sides
    assert M.NT[0] == M.NT[1] and M.NT[2] == M.NT[3], 'lens halves need equal lengths'
    assert all(a == b for a, b in M.KIND.values()), 'one colour a line (host.s colrows)'
    numbers = {
        'NL': len(laid), 'LEAD': M.LEAD, 'YLO': M.YLO, 'LOGO_Y': A.LOGO_Y, 'DRIVE_Y': A.DRIVE_Y,
        'JC1': A.JELLY['c1'], 'JC3': A.JELLY['c3'], 'JBODY': A.JELLY['body'],
        'JFACE': A.JELLY['face'], 'JLENS': A.JELLY['lens'], 'LOGOC': A.LOGO['own'],
        'SPARKC': A.SPARK, 'DC1': A.DRIVES['c1'], 'DSHADE': A.DRIVES['shade'],
        'DC3': A.DRIVES['c3'], 'LEDON': A.DRIVES['led_on'], 'LEDOFF': A.DRIVES['led_off'],
    }  # fmt: skip
    neon_line, neon_cells = M.neon(laid)  # the neon line, its glow and its flicker (host.s neon)
    out = [
        "; the end part's constants for the C64 (parts/end/build.py)",
        *(f'{k:8s}= {v}' for k, v in numbers.items()),
        line('facey', [A.face_y(level) for level in range(8)]),
        line('logoxl', [x & 255 for x in LOGO_XS]),
        f'LOGOMSB = {LOGO_MSB}',
        line('drivexl', [x & 255 for x in DRIVE_XS]),
        f'DRVMSB  = {DRIVE_MSB}',
        # by level: the first byte of the order that a half's quarters send
        line('trt', [M.NLIVE[0] - v for v in M.NT[0]]),
        line('trb', [M.NLIVE[1] - v for v in M.NT[2]]),
        # the gather's maps (wfxloop.inc XL_MAP): a unit's byte's place
        *(line(f'xmap{q}', M.live_offsets(q)) for q in range(4)),
        f'NEONL   = {neon_line}',
        f'NEONC   = {neon_cells}',
        f'NEONON  = {M.NEONON}',
        # $ff: an empty line, any colour
        rows('tcol', [M.KIND[kind][0] if text else 255 for _, text, kind in laid]),
    ]
    (OUT / 'hconst.inc').write_text('\n'.join(out) + '\n')


def neon_flicker():
    """hneon.inc: the tube's two ways to flicker, 64 steps each"""
    on, out, weak, flash = M.NEONON, 0, 2, 1
    short = [(on, 20), (out, 2), (on, 3), (out, 1), (flash, 1), (on, 10), (weak, 2), (on, 25)]
    long = [(on, 6), (out, 3), (on, 2), (out, 6), (flash, 1), (on, 4), (out, 2)]
    long += [(weak, 3), (on, 12), (out, 1), (on, 8), (out, 4), (flash, 1), (on, 11)]
    lines = []
    for name, runs in (('nfl0', short), ('nfl1', long)):
        steps = [colour for colour, n in runs for _ in range(n)]
        assert len(steps) == 64
        lines.append(line(name, steps) + '\n')
    (OUT / 'hneon.inc').write_text(''.join(lines))


def stores(pairs):
    """(address, value) pairs as code: one lda a value"""
    by_value = {}
    for at, value in pairs:
        by_value.setdefault(value, []).append(at)
    out = []
    for value, places in by_value.items():
        out += [f'        lda #{value}', *(f'        sta {at}' for at in places)]
    return out


def sprite_places(xs, y):
    """the registers of eight sprites at a line, the positions xs (once more from the first on)"""
    out = [(address(0xD001 + 2 * k), y & 255) for k in range(8)]
    return out + [(address(0xD000 + 2 * k), xs[k % len(xs)] & 255) for k in range(8)]


SPARKLES = """
        lda zfc                 ; the sparkles: by the frame count
        and #8
        lsr a
        lsr a
        lsr a
        adc #LOGOB + 6          ; (C = 0)
        sta SCRA + $3fe
        sta SCRB + $3fe
        eor #1
        sta SCRA + $3ff
        sta SCRB + $3ff
        lda zfc
        lsr a
        lsr a
        lsr a
        and #7
        tax
        lda sparkx,x
        sta $d00c
        lda sparkx + 8,x
        sta $d00e
"""


def logo_code():
    """hlogo.inc (host.s e1): the logo in the upper border"""
    ys, xs = (sprite_places(LOGO_XS, A.LOGO_Y - 1)[i : i + 8] for i in (0, 8))
    pairs = ys + [(at, 0x3F) for at in ('$d01c', '$d01d', '$d017')] + xs[: len(LOGO_XS)]
    pairs.append(('$d010', LOGO_MSB))
    pairs += [(address(0xD027 + k), A.LOGO['own'] if k < 6 else A.SPARK) for k in range(8)]
    pairs += [('$d025', A.JELLY['c1']), ('$d026', A.JELLY['c3'])]
    pairs += [(f'{s} + $3f8 + {k}', f'LOGOB + {k}') for k in range(6) for s in ('SCRA', 'SCRB')]
    head = '; the logo (host.s e1, parts/end/build.py)\n'
    (OUT / 'hlogo.inc').write_text(head + '\n'.join(stores(pairs)) + SPARKLES)


def drives_code():
    """hdrives.inc (host.s e7): the four drives in the lower border, two sprites each"""

    def pointers(screen):
        images = [f'DRVB + {k}' if k < 4 else '(DCASE - CSET) / 64' for k in range(8)]
        return stores([(f'{screen} + $3f8 + {k}', image) for k, image in enumerate(images)])

    pairs = [(address(0xD001 + 2 * k), (A.DRIVE_Y - 1) & 255) for k in range(8)]
    for k, x in enumerate(DRIVE_XS):
        pairs += [(address(0xD000 + 2 * k + 8 * half), x & 255) for half in (0, 1)]
    pairs += [(address(0xD027 + k), A.DRIVES['shade']) for k in range(4)]
    pairs += [('$d010', DRIVE_MSB), ('$d01d', 0xFF), ('$d01c', 0xF0)]
    lines = ['; the drives (host.s e7, parts/end/build.py)', *stores(pairs)]
    lines += ['        lda zfront', '        bne +', *pointers('SCRA')]
    lines += ['        jmp ++', '+', *pointers('SCRB'), '+']
    (OUT / 'hdrives.inc').write_text('\n'.join(lines) + '\n')


# ---- the part ----
def host(defines=None):
    """the part's program: build/end/end.prg, host.lbl"""
    OUT.mkdir(parents=True, exist_ok=True)
    defines = defines or {}
    kernel_defines = {k[1:]: v for k, v in defines.items() if k.startswith('K')}
    size = kernel(kernel_defines)
    laid = M.lead(M.layout(TX.LINES))
    sprites()
    text_tables(laid)
    constants(laid)
    neon_flicker()
    logo_code()
    drives_code()
    W = T.wulf64_build()
    framework = W.build(
        str(OUT / 'wulf64'),
        RESIDENT,
        SETUP,
        DCZP,
        allow_rom=True,
        features=('eor',),
        setup_defines=(('WFF_FAMILY', 0), ('WFF_BOOT81', 1)),
    )
    end = W.label(str(OUT / 'wulf64' / 'resident.lbl'), 'wf_resident_end')
    prg = OUT / 'end.prg'
    T.tass(
        HERE / 'host.s',
        prg,
        {
            'WF_RESIDENT': address(RESIDENT),
            'WF_SETUP': address(SETUP),
            'WFRES_END': address(end),
            **tune(),
            'STREAMBIN': quoted(framework['stream']),
            'SETUPPRG': quoted(framework['setup']),
            'RESPRG': quoted(framework['resident']),
            'KIMG': address(KIMG),
            **{k: v for k, v in defines.items() if not k.startswith('K')},
        },
        [FW / 'include', OUT, ROOT / 'parts' / 'demo'],
        ['-L', str(OUT / 'host.lst')],
    )
    (OUT / 'end.lbl').replace(OUT / 'host.lbl')
    print(f'kernel {size} bytes, resident to {address(end)}, {len(laid)} lines')
    return prg


if __name__ == '__main__':
    program = host(dict(a.split('=', 1) for a in sys.argv[1:]))
    print(program, program.stat().st_size, 'bytes')
