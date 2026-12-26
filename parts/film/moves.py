"""The scenes' own code (fx.Scene.overlay: src/fx.s runs it each frame after the sprites), each with
its model (Scene.model, on fx.Engine): what the command stream cannot say, or not in so few
bytes."""

import json
import math
import random
import sys
import tempfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import cues
import demotools as T
import fx
import numpy as np
import searchlights
import sprites as S
import visor as V
from pictures import TOP


def table(name, values):
    v = list(values)
    return '\n'.join(
        [name]
        + [' .byte ' + ', '.join(str(int(x)) for x in v[i : i + 16]) for i in range(0, len(v), 16)]
    )


def stash(imgs, b1, *data):
    """tables in sprite pictures' places the scene does not need, one after the other (b1: buffer
    1): their addresses"""
    blob, at = b''.join(data), []
    need = (len(blob) + 63) // 64
    k = len(imgs) if len(imgs) + need <= 12 or len(imgs) >= 12 else 12
    imgs += [None] * (k - len(imgs)) + [
        blob[i : i + 64].ljust(64, b'\0') for i in range(0, len(blob), 64)
    ]
    assert len(imgs) <= 14
    a = fx.address(k, b1)
    for d in data:
        at.append(a)
        a += len(d)
    return at


def assembled(source):
    """64tass source: its bytes and its labels"""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'code.s'
        path.write_text(f'{fx.NAMES}\n{source}\n')
        labels = T.tass(path, path.with_suffix('.bin'), flags=['-a', '-B', '-b'])
        return path.with_suffix('.bin').read_bytes(), labels


def chunk(imgs, b1, k, room, src):
    """code (64tass source) in sprite pictures' places k on, room of them: its labels"""
    at = fx.address(k, b1)
    code, labels = assembled(f'*=${at:04x}\n{src}')
    assert len(code) <= 64 * room, f'{len(code)} bytes at ${at:04x} (room for {64 * room})'
    imgs += [None] * (k + room - len(imgs))
    for i in range(room):
        if code[64 * i : 64 * i + 64]:
            assert imgs[k + i] is None
            imgs[k + i] = code[64 * i : 64 * i + 64].ljust(64, b'\0')
    return labels


# ---- the phoenix: the air shimmers with the fire's heat, embers sway up through it
SHIMMER = (TOP + 98, TOP + 140)  # from the bird's breast down to its feet


EMBER_PATH = 96  # its frames, a line each
EMBER_BURNT = 60  # small from here on
EMBER_FOOT = TOP + 128
SHIMMER_TURN = 19  # a wave's lines: 19 pairs
EMBER_CODE = """        .for n = 0, n < 2, n += 1
        ldy pe_t+n
        iny
        cpy #96
        bcc +
        ldx pe_next             ; a new one, from the next place
        lda pe_xl,x
        sta pe_x+n
        lda pe_xh,x
        sta pe_h+n
        inx
        txa
        and #15
        sta pe_next
        ldy #0
+       sty pe_t+n
        ldx #pe_big             ; big, then burnt down
        cpy #60
        bcc +
        inx
+       stx $7ffc+n
        lda pe_tint,y
        sta $d02b+n
        lda pe_sway,y
        clc
        adc pe_x+n
        sta $d008+2*n
        lda pe_h+n
        adc #0
        lsr
        ror zt
        tya
        eor #$ff
        clc
        adc #pe_foot
        sta $d009+2*n
        .next
        lda zt
        lsr
        lsr
        and #$30
        sta fxmsb
        lda $d010
        and #$cf
        ora fxmsb
        sta $d010
        lda vmask
        ora #$30
        sta $d015
        ldx pe_phase            ; the shimmer: the waves' place, one on every other frame
        inx
        cpx #pe_turn
        bcc +
        ldx #0
+       stx pe_phase
        ldy lev+2
        lda pe_heat,y
        beq +
        sta zt
        txa
        lsr
        clc
        adc zt
        sta z_at
        lda #pe_off
        sta z_off
        lda #pe_on
+       sta z_on
        rts
pe_phase .byte 0
pe_next .byte 2
"""


def shimmer_waves(sc):
    """waves of 1, 2 or 3 pixels for the picture's ripples, and for each value of the song's level 2
    (its heat) which one: its place, 0 for none"""
    lines = (SHIMMER[1] - SHIMMER[0]) // 2 + SHIMMER_TURN - 1
    sc.waves = bytes(
        fx.NARROW | round(height * (1 + math.sin(4 * math.pi * i / SHIMMER_TURN)))
        for height in (0.5, 1, 1.5)
        for i in range(lines)
    )
    small, middle, big = (0x20 + lines * k for k in range(3))
    return [0] * 7 + [small] * 2 + [middle] * 4 + [big] * 3


def embers(sc, imgs):
    """the phoenix: sc's overlay and its model. Level 2's heat chooses the shimmer, waves that climb
    through the lines; four embers rise a line a frame on one path, two in each of sprites 4 and 5:
    with the four on the kicks that is all that may be on where the picture ripples, or their
    fetches hold up $d016"""
    big, small = len(imgs), len(imgs) + 1
    imgs += [S.hires(S.cinder(0)), S.hires(S.cinder(1))]
    waves = shimmer_waves(sc)
    sway = [round(8 + 8 * math.sin(t * 0.11)) for t in range(EMBER_PATH)]
    tint = [(1, 7, 10, 8, 2)[min(4, t // 20)] for t in range(EMBER_PATH)]
    at_sway, at_tint = stash(imgs, 1, bytes(sway), bytes(tint))
    rnd = random.Random(8)
    xs = [24 + 2 * rnd.randrange(62, 114) for _ in range(16)]
    first = [0, 51]
    sc.fixed = 0x30
    constants = {
        'pe_big': 0xE4 + fx.place(big) & 255,
        'pe_foot': EMBER_FOOT,
        'pe_turn': 2 * SHIMMER_TURN,
        'pe_off': SHIMMER[1],
        'pe_on': SHIMMER[0],
        'pe_sway': at_sway,
        'pe_tint': at_tint,
    }
    tables = {
        'pe_t': first,
        'pe_x': [x & 255 for x in xs[:2]],
        'pe_h': [x >> 8 for x in xs[:2]],
        'pe_xl': [x & 255 for x in xs],
        'pe_xh': [x >> 8 for x in xs],
        'pe_heat': waves,
    }
    lines = [f'{name} = {value}' for name, value in constants.items()]
    sc.overlay = EMBER_CODE + '\n'.join(lines + [table(*item) for item in tables.items()])
    state = {}

    def ember(n):
        """an ember's next step; its sprite"""
        state['t'][n] += 1
        if state['t'][n] == EMBER_PATH:
            state['t'][n] = 0
            state['x'][n] = xs[state['next']]
            state['next'] = state['next'] + 1 & 15
        t = state['t'][n]
        look = fx.place(big if t < EMBER_BURNT else small)
        return state['x'][n] + sway[t], EMBER_FOOT - 1 - t, look, tint[t], 0

    def model(eng):
        if eng.f == 1:
            state.update(t=list(first), x=xs[:2], next=2, phase=0)
        eng.extra = {4 + n: [ember(n)] for n in range(2)}
        state['phase'] = (state['phase'] + 1) % (2 * SHIMMER_TURN)
        wave = waves[eng.lev[2] >> 8]
        still = dict.fromkeys(('step', 'hold', 'n', 'again', 'first'), 0)
        at = wave + state['phase'] // 2
        eng.rip = (
            {'on': SHIMMER[0], 'off': SHIMMER[1], 'at': at, 'h': 999, **still} if wave else None
        )

    sc.model = model


# ---- the control room: particles wind up round the beam; the desk's scope and bars show the song itself
@lru_cache(None)
def rows_of(scale=34):
    """each $D418 value's line on the scope, 0-9. The two SIDs' values for the song
    (tools/digimap.py) are not the same, but for a few: one table does for both"""
    import digimap

    d = json.loads((Path(__file__).parent / 'd418_levels.json').read_text())
    lev = {int(k, 16): v for k, v in d.items()}
    song = cues.sid_bytes()
    n = Counter(song)
    mean = sum(lev[v] * c for v, c in n.items()) / len(song)
    out = [5] * 256
    for sid in ('8580', '6581'):  # the 6581's last: right where both have a value
        m, seen = digimap.song_map(sid), defaultdict(Counter)
        for v, c in n.items():
            seen[m[v]][round(4.5 - max(-1, min(1, (lev[v] - mean) / scale)) * 4.4)] += c
        for v, c in seen.items():
            out[v] = c.most_common(1)[0][0]
    return bytes(out)


@lru_cache(None)
def played(sid='6581'):
    import digimap

    return (
        cues.sid_bytes().translate(digimap.song_map(sid)).ljust(len(cues.sid_bytes()) + 512, b'\0')
    )


SCOPE, BARS = 18 * 40 + 10, 18 * 40 + 15  # their first cells: four across, two rows
CLIMB = 134  # a particle's frames, a line each, from the beam's foot
STARTS = [round(i * CLIMB / 6) for i in range(6)]  # how far up the six are at first
FOOT = TOP - 1 + 136 - 10
MOTE_INKS = (1, 3, 14)
# a sample's line on the scope as a bar's height
BAR_HEIGHT = (7, 6, 4, 3, 1, 1, 3, 4, 6, 7)


def desk(sc, imgs, first):
    """the control room: sc's overlay and its model. Six particles (sprites 0-5, where no spark
    needs one) climb a sixth of the way apart on one path round the beam; every fourth frame the
    desk's scope is drawn, two after it the bars, both from the page of the song now playing.
    first: the scene's first frame"""
    motes = len(imgs)
    imgs += [S.hires(S.mote(k)) for k in range(3)]
    climb = particles(sc, motes)
    level = rows_of()
    level_at = sc.keep(0, level, page=True)
    scope = scope_code(imgs, level_at)
    sc.overlay = bars_code(imgs, level_at, scope)
    heights = [0] * 8

    def model(eng):
        if eng.f == 1:
            heights[:] = [0] * 8
        climb(eng)
        now = 156 * (first + eng.f - 1) + 105
        page, sample = played()[now & ~255 :], now & 255
        if eng.f % 4 == 0:
            put(eng, 147, 40, scope_picture(level, page, sample))
        elif eng.f % 4 == 2:
            put(eng, 149, 60, bars_picture(level, page, sample, heights))

    sc.model = model


def particle_path():
    """by frame a particle's x and its look: bit 7 x's bit 8, bit 6 behind the beam, 0-1 which
    picture (nearest first)"""
    xs, looks = [], []
    for t in range(CLIMB):
        radius, angle = 12 + 5 * math.sin(t / CLIMB * math.pi), 0.125 * t
        depth = math.sin(angle)
        x = round(24 + 2 * (117 + radius * math.cos(angle)) - 12)
        picture = 2 if depth > 0.35 else 1 if depth > -0.4 else 0
        xs.append(x & 255)
        looks.append((x >> 8) << 7 | (depth < 0) << 6 | picture)
    return xs, looks


def particles(sc, motes):
    """their code (sc.near) and their step in the model; motes: their first picture"""
    xs, looks = particle_path()
    at_x = sc.keep(0, xs)
    # over the colour: bit 8 of x, behind, which picture
    at_look = sc.keep(1, [v & 0xC0 | (v & 3) << 4 | MOTE_INKS[v & 3] for v in looks])
    sc.near = f"""
pa_go   ldx #1                  ; slower while the beam dies down
        lda lev+7
        beq +
        lda pa_odd
        eor #1
        sta pa_odd
        tax
+       lda #0
        sta zp                  ; their bits of $d010, $d01b
        sta zp+1
        clc
        .for n = 5, n >= 0, n -= 1
        .block
        txa
        adc pt+n
        cmp #{CLIMB}
        bcc +
        sbc #{CLIMB}
        clc
+       sta pt+n
        tay
        lda vmask
        and #1 << n
        bne own                 ; a spark has it
        lda ${at_x:04x},y
        sta $d000+2*n
        tya
        eor #$ff
        adc #{FOOT + 1}
        sta $d001+2*n
        lda ${at_look:04x},y
        sta $d027+n
        and #$30
        lsr
        lsr
        lsr
        lsr
        adc #{0xE4 + motes & 255}
        sta $7ff8+n
        lda ${at_look:04x},y
        asl
        rol zp
        asl
        rol zp+1
        bcc on
own     asl zp
        asl zp+1
on
        .endblock
        .next
        lda vmask
        sta $d01c
        ora #$3f
        sta $d015
        lda zp+1
        sta $d01b
        lda $d010
        and vmask
        ora zp
        sta $d010
        rts
pa_odd  .byte 0
pt      .byte {', '.join(map(str, STARTS))}
"""
    state = {}

    def step(eng):
        if eng.f == 1:
            state.update(t=STARTS[:], odd=0)
        by = 1
        if eng.lev[7] >> 8:
            state['odd'] ^= 1
            by = state['odd']
        eng.extra = {}
        for i in range(6):
            t = state['t'][i] = (state['t'][i] + by) % CLIMB
            if eng.spr[i]:
                continue
            look = looks[t]
            x, picture = xs[t] | (look >> 7) << 8, look & 3
            sprite = fx.place(motes + picture), MOTE_INKS[picture], 8 * (look >> 6 & 1)
            eng.extra[i] = [(x, FOOT - t, *sprite)]

    return step


def bitmap_line(cell, y):
    """the address of a line of the picture in a cell"""
    return 0x6000 + 8 * (cell + 40 * (y // 8 - 18)) + y % 8


def scope_code(imgs, level_at):
    """the scope: from the page of the song now playing, up to 24 samples on to where it rises
    through its middle, 17 samples, five apart: a line a column. Returns its address"""
    column = ''.join(
        f"""
        pla
        cmp zt2
        ldx zt2
        sta zt2
        bcs +
        lda sd+1,x
        eor #${mask:02x}
        sta sd+1,x
        ldx zt2
        lda sd,x
        eor #${mask:02x}
        sta sd,x
        jmp ++
+       lda sd,x
        eor #${mask:02x}
        sta sd,x
        ldx zt2
        lda sd+1,x
        eor #${mask:02x}
        sta sd+1,x
+"""
        for mask in (0x03, 0x0C, 0x30, 0xC0)
    )
    fill = '\n'.join(
        f' eor sd+{i}\n sta ${bitmap_line(SCOPE, 147 + i):04x},x\n sty sd+{i}' for i in range(10)
    )
    labels = chunk(
        imgs,
        1,
        6,
        6,
        f"""
sd = ${fx.address(12, 1):04x}
so_go   lda now+1
        sta zp+1
        lda #0
        sta zp
        lda now                 ; a sample more or less: odd
        sec
        sbc #1
        ora #1
        cmp #147
        bcc +
        lda #145
+       tay
        lda #12
        sta zt
-       lax (zp),y              ; the trigger: below the middle,
        iny
        iny
        dec zt
        beq so_on
        lda ${level_at:04x},x
        cmp #5
        bcc -
-       lax (zp),y              ; then above it
        iny
        iny
        dec zt
        beq so_on
        lda ${level_at:04x},x
        cmp #5
        bcs -
so_on   lda #17
        sta zt
-       lax (zp),y
        lda ${level_at:04x},x
        pha
        tya
        clc
        adc #5
        tay
        dec zt
        bne -
        pla
        sta zt2
        lda #24
so_c    sta zt                  ; four columns of cells from the right: each column of pixels a line from its
{column}
        ldx zt                  ; neighbour's height to its own: marked where it starts and past its end,
        ldy #0                  ; filled in going down
        tya
{fill}
        sty sd+10
        txa
        sec
        sbc #8
        bcs so_c
        rts
""",
    )
    return labels['so_go']


def scope_picture(level, page, sample):
    """the scope's 10 x 16 pixels, as scope_code draws them"""
    y, left, low = min(sample, 145), 12, False
    while True:
        v = level[page[y]]
        y += 2
        left -= 1
        if not left or low and v < 5:
            break
        low = low or v >= 5
    heights = [level[page[y + 5 * i]] for i in range(17)]
    out = np.zeros((10, 16), np.uint8)
    for i, (a, b) in enumerate(zip(heights, heights[1:])):
        out[min(a, b) : max(a, b) + 1, i] = 3
    return out


def bars_code(imgs, level_at, scope):
    """the overlay itself: the particles, then in turn the scope and the bars. A bar is the loudest
    of two samples, falling by one"""
    masks = [m * (j >= 7) for m in (0x30, 0x03) for j in range(14)]  # a bar's lines, left and right
    imgs += [None, bytes([*BAR_HEIGHT, *masks]).ljust(64, b'\0')]
    collect = '\n'.join(f' lda co_l+{i},x\n ora co_r+{i},y\n pha' for i in range(7))
    draw = '\n'.join(f' pla\n sta ${bitmap_line(BARS, 149 + i):04x},x' for i in range(6, -1, -1))
    return f"""
        jsr pa_go
        ldx co_n
        dex
        bpl +
        ldx #3
+       stx co_n
        bne +
        jmp ${scope:04x}
+       cpx #2
        beq +
        rts
+       lda now+1
        sta zp+1
        lda #0
        sta zp
        lda now
        sec
        sbc #1
        ora #1
        cmp #117
        bcc +
        lda #115
+       tay
        lda #6
        sta zt2
-       lax (zp),y
        lda ${level_at:04x},x
        tax
        lda co_d,x
        sta zt
        tya
        clc
        adc #11
        tay
        lax (zp),y
        lda ${level_at:04x},x
        tax
        lda co_d,x
        cmp zt
        bcc +
        sta zt
+       tya
        clc
        adc #9
        tay
        ldx zt2
        lda co_h,x
        sec
        sbc #1
        cmp zt
        bcs +
        lda zt
+       sta co_h,x
        dec zt2
        bpl -
        lda #24
-       sta zt
        lsr
        lsr
        tax
        ldy co_h+1,x
        lda co_h,x
        tax
{collect}
        ldx zt
{draw}
        txa
        sec
        sbc #8
        bcs -
        rts
co_n    .byte 0
co_h    .byte 1, 1, 1, 1, 1, 1, 1, 0
co_d = ${fx.address(13, 1):04x}
co_l = co_d + 10
co_r = co_l + 14
"""


def bars_picture(level, page, sample, heights):
    """the seven bars' 7 x 16 pixels, as bars_code draws them; heights: what they were"""
    y = min(sample, 115)
    for i in range(6, -1, -1):
        loudest = max(BAR_HEIGHT[level[page[y + d]]] for d in (0, 11))
        heights[i] = max(heights[i] - 1, loudest)
        y += 20
    out = np.zeros((7, 16), np.uint8)
    for i in range(7):
        out[7 - heights[i] :, 1 + 2 * i] = 3
    return out


def put(eng, y, x, pairs):
    """the model's bitmap, changed"""
    if eng.pairs is None:
        eng.pairs = eng.scene.pairs0.copy()
    h, w = pairs.shape
    eng.pairs[y : y + h, x : x + w] = pairs


# ---- the watch: the patrol boat. Till it fires it has sprites 6 and 7; then the jet needs them, and the
# far ends of the beams (sprites 4 and 5), over by line 131, serve it further down: the hull and its
# wake, later the wreck, the fireball's heart, the flames'. An interrupt on line 133 sets them; the
# frame's work sets them back
BOAT_AT, SPLIT = 0xC2E0, TOP + 66
HULL, WAKE, LAMP = 24, 1, 2  # the three places its pictures have


def boat_code():
    """in the program, after the lamps' tables"""
    stars = searchlights.stars()
    fill = ''.join(
        f"""
        ldx #{n}
-       sta ${0x7C00 + c - 1:04x},x
        sta ${0xD800 + c - 1:04x},x
        dex
        bne -"""
        for c, n in HIDING
    )  # the colours take the low nibble

    def p(i):
        return 0xE4 + fx.place(i) & 255

    return f"""*=${BOAT_AT:04x}
bo_split sta bo_a+1
        lda #1
        sta $d019
bo_y4   lda #{TOP + 86}
        sta $d009
bo_y5   lda #{TOP + 86}
        sta $d00b
bo_p4   lda #{p(HULL)}
        sta $7ffc
bo_p5   lda #{p(WAKE)}
        sta $7ffd
bo_x4   lda #152
        sta $d008
bo_x5   lda #152
        sta $d00a
bo_c4   lda #0
        sta $d02b
bo_c5   lda #15
        sta $d02c
        lda $d010
        and #$cf
        sta $d010
        lda $d01d
        and #$cf
bo_e5   ora #0                  ; sprite 5 at double size
        sta $d01d
        lda $d017
        and #$cf
bo_e6   ora #0
        sta $d017
        lda #{TOP + 98}
        sta $d012
        lda to_rip
        sta $fffe
bo_a    lda #0
        rti
bo_up                           ; the far ends again
bo_u4   lda #0
        sta $d008
bo_v4   lda #0
        sta $d009
bo_w4   lda #0
        sta $7ffc
bo_u5   lda #0
        sta $d00a
bo_v5   lda #0
        sta $d00b
bo_w5   lda #0
        sta $7ffd
        lda #1
        sta $d02b
        sta $d02c
        lda $d01d
        ora #$30
        sta $d01d
        lda $d017
        ora #$30
        sta $d017
        lda $d010
        and #$cf
        sta zt
        lda fxmsb
        and #$30
        ora zt
        sta $d010
bo_go   lda #1                  ; the boat sails on
        beq +
bo_l    lda #0
        sec
        sbc #30
        sta bo_l+1
        bcs +
        dec bo_x4+1
        dec bo_x4+1
        dec bo_x5+1
        dec bo_x5+1
+
bo_sky  lda #0                  ; a flash: the cells that hide sprite pictures have its colour, too
bo_was  cmp #0
        beq +
        sta bo_was+1
        sta zt
        asl
        asl
        asl
        asl
        ora zt{fill}
        lda bo_was+1
        bne +
        ldx #{len(stars) - 1}
-       ldy bo_star,x           ; over: the stars again
        lda bo_star+{len(stars)},x
        sta $7c00,y
        dex
        bpl -
+       rts
{table('bo_star', [s[i] for i in (0, 4) for s in stars])}
        .cerror * > $c400, "the boat's code runs into the colour staging"
"""


@lru_cache(None)
def boat_labels():
    return assembled(boat_code())[1]


SPLIT_LINE = 0x3C79
HIDING = [(0, searchlights.DARK), (152, 8)]  # the black cells that hide sprite pictures


def boat(sc, first):
    """the split's sprites in the model. first: the frame of the first shot"""
    b = boat_labels()

    def val(n):
        return b[n] + 1

    sc.split = (0, f'${b["bo_split"]:04x}')
    start = {
        'x4': 152, 'x5': 152, 'y4': TOP + 86, 'y5': TOP + 86, 'p4': 0xE4 + fx.place(HULL) & 255,
        'p5': 0xE4 + fx.place(WAKE), 'c4': 0, 'c5': 15, 'e5': 0, 'e6': 0,
    }  # fmt: skip
    state = {}

    def model(eng):
        if eng.f == 1:
            state.update(start, l=0)
        eng.extra = {}
        for n in start:
            if val('bo_' + n) in eng.poked:
                state[n] = eng.poked.pop(val('bo_' + n))
        c = eng.poked.get(val('bo_sky'), 0)  # in a flash the hiding cells have its colour
        eng.hiding = {q: c for at, n in HIDING for q in range(at, at + n)}
        for q, _, _, _, lit in searchlights.stars():
            del eng.hiding[q]
            eng.scr[q], eng.cram[q] = (c * 17, c) if c else (lit, 0)
        if eng.poked.get(SPLIT_LINE):
            if eng.poked.get(val('bo_go'), 1):
                state['l'] -= 30
                if state['l'] < 0:
                    state['l'] += 256
                    state['x4'] -= 2
                    state['x5'] -= 2
            eng.extra = {
                4: [(state['x4'], state['y4'], state['p4'] - 0xE4 & 255, state['c4'], 0)],
                5: [
                    (
                        state['x5'],
                        state['y5'],
                        state['p5'] - 0xE4 & 255,
                        state['c5'],
                        (state['e5'] >> 5) | (state['e6'] >> 5) << 1,
                    )
                ],
            }

    sc.model = model
    return {n: val('bo_' + n) for n in (*start, 'go', 'sky')}


# ---- HEY: the visor comes down. Its lower edge (visor.bottom) takes the picture with it, column by column of
# cells: whole lines out down to the edge's highest point there, then the few lines it crosses,
# masked


def visor_tables():
    """each column's highest place of the edge, its first line under the rim, its first mask; the
    masks"""
    es = [[V.bottom(x) for x in range(4 * q, 4 * q + 4)] for q in V.COLUMNS]
    tops = [max(math.ceil(V.top(x)) for x in range(4 * q, 4 * q + 4)) for q in V.COLUMNS]
    masks, start = [], []
    for e in es:
        start.append(len(masks))
        for k in range(1, max(e) - min(e) + 1):
            masks.append(sum((0 if min(e) + k <= e[i] else 3) << (6 - 2 * i) for i in range(4)))
    start.append(len(masks))
    return bytes(min(e) for e in es) + bytes(tops) + bytes(start) + bytes(masks)


def visor(sc, at_tables):
    """sc.far: the wipe (vi_do), its tables at at_tables. A poke of vi_up (the way still to go plus
    one) starts a step: the address to poke"""
    n = len(V.COLUMNS)
    low, top_, first, mask = at_tables, at_tables + n, at_tables + 2 * n, at_tables + 3 * n + 1
    rows = range(5, 14)
    addr = [0x4000 + 320 * r + 8 * V.COLUMNS[0] for r in rows]
    sc.far = f"""
vi_do   lda #0                  ; the way still to go + 1; 0: no step
vi_up = vi_do + 1
        beq vi_x
        sec
        sbc #1
        sta vi_u
        ldx #{n - 1}
vi_c    stx vi_k
        lda ${low:04x},x        ; this column's last whole line now
        sec
        sbc vi_u
        sta zt2
        lda ${low:04x},x        ; the one after the last step's
vi_b    sbc #88                 ; carry set; the first time it gives a line above the rim
        clc
        adc #1
        cmp ${top_:04x},x
        bcs +
        lda ${top_:04x},x
+       sta zt
        lsr
        lsr
        lsr
        tay
        txa
        asl
        asl
        asl
        clc
        adc vi_lo-{rows[0]},y
        sta zp
        lda vi_hi-{rows[0]},y
        adc #0
        sta zp+1
        lda zt
        and #7
        tay
        lda zt2                 ; the whole lines
        sec
        sbc zt
        bcc vi_s
        tax
        lda #0
-       sta (zp),y
        iny
        cpy #8
        beq vi_r
vi_q    dex
        bpl -
        ldx vi_k
        lda ${first:04x},x
        jmp vi_t
vi_r    jsr vi_n
        lda #0
        beq vi_q
vi_s    lda zt                  ; none: the edge's first lines are under the rim
        clc
        sbc zt2
        ldx vi_k
        clc
        adc ${first:04x},x
vi_t    sta zt                  ; and those the edge crosses
        lda ${first + 1:04x},x
        sta vi_e+1
        ldx zt
vi_e    cpx #0
        bcs +
        lda (zp),y
        and ${mask:04x},x
        sta (zp),y
        inx
        iny
        cpy #8
        bne vi_e
        jsr vi_n
        beq vi_e
+       ldx vi_k
        dex
        bpl vi_c
        lda vi_u
        sta vi_b+1
        lda #0
        sta vi_up
vi_x    rts
vi_n    lda zp                  ; the next row of cells
        clc
        adc #<320
        sta zp
        lda zp+1
        adc #>320
        sta zp+1
        ldy #0
        rts
vi_u    .byte 0
vi_k    .byte 0
vi_lo   .byte {', '.join(str(a & 255) for a in addr)}
vi_hi   .byte {', '.join(str(a >> 8) for a in addr)}
"""
    for i in (0, 1):  # the frame's last work: fx.s to_late
        sc.poke(0, 0x3C7B + i, fx.NEAR >> 8 * i & 255)
    at, before = fx.NEAR + 1, [100]

    def model(eng):
        if eng.f == 1:
            before[0] = 100
        go = eng.poked.pop(at, 0)
        if go:
            if eng.pairs is None:
                eng.pairs = eng.scene.pairs0.copy()
            V.wipe(eng.pairs, go - 1, before[0])
            before[0] = go - 1

    sc.model = model
    return at


# ---- the climax: the two wingmen (sprites 0-3, two each) hover beside the hero, and climb away at the end
WING_LATE = ((0, 0), (82, 53))  # where in the swing each is, across and up


def wingman_code(n, late, place, across, away, lift, up):
    """a jet's place: its own, the swing (across, lift), and the way it leaves on (away, up: by the
    frames since). The tables by their addresses"""
    (late, late_up), (x, y) = late, place
    return f"""
        lda wm_a+1
        clc
        adc #{late}
        lsr
        lsr
        tay
        lda {across},y
        clc
        adc #{x - 3}
        clc
        adc {away},x
        sta $d000+{4 * n}
        ror zt
        clc
        adc #24
        sta $d002+{4 * n}
        lda #0
        adc #0
        lsr
        ror zt
        lda zt
        and #$40
        beq +
        lda zt
        ora #$80
        sta zt
+
        lda wm_b+1
        clc
        adc #{late_up}
        lsr
        lsr
        tay
        lda {lift},y
        clc
        adc #{y - 2}
        sec
        sbc {up},x
        sta $d001+{4 * n}
        sta $d003+{4 * n}
"""


def wingmen_code(picture, jets):
    return f"""
wm_i    lda #0
        bne wm_a
        inc wm_i+1
        lda #0
        ldx #3
-       sta $d027,x
        dex
        bpl -
        .for n = 0, n < 4, n += 1
        lda #{0xE4 + picture}+n
        sta $7ff8+n
        .next
        lda $d01c
        ora #$0f
        sta $d01c
wm_a    lda #0                  ; the swing
        clc
        adc #2
        sta wm_a+1
wm_b    lda #0
        clc
        adc #3
        sta wm_b+1
wm_q    ldx #0                  ; the frames since they left
wm_g    lda lev+14
        beq +
        inx
        stx wm_q+1
+{jets}
        lda zt
        lsr
        lsr
        lsr
        lsr
        sta fxmsb
        lda $d010
        and #$f0
        ora fxmsb
        sta $d010
        lda vmask
        ora #$0f
        sta $d015
        rts
"""


def wingmen(sc, imgs, pictures_, places, leave):
    """sc's overlay and its model. pictures_: their four pictures; places: each one's x and y as the
    VIC's; leave: the frame they go"""
    k = len(imgs)
    imgs += pictures_
    sc.level(leave, 14, 1)
    side = [round(3 + 3.2 * math.sin(i / 32 * math.pi)) for i in range(64)]
    lift = [round(2 + 1.8 * math.sin(i / 32 * math.pi)) for i in range(64)]
    away = [[min(255, round(a * q * q)) for q in range(80)] for a in (0.1, 0.07)]
    up = [[min(98, round(a * q * q)) for q in range(80)] for a in (0.045, 0.02)]
    # the tables wherever there is room
    at_side, at_lift = (f'${stash(imgs, 1, bytes(t))[0]:04x}' for t in (side, lift))
    at_away = [f'${sc.keep(1, t):04x}' for t in away]
    at_up = [f'${sc.keep(1, up[0]):04x}', 'wm_up']
    sc.far = table('wm_up', up[1])
    sc.fixed, sc.overlay_near = 0x0F, True
    jets = [
        wingman_code(n, WING_LATE[n], places[n], at_side, at_away[n], at_lift, at_up[n])
        for n in (0, 1)
    ]
    sc.overlay = wingmen_code(k, ''.join(jets))
    state = {}

    def model(eng):
        if eng.f == 1:
            state.update(across=0, up=0, gone=0)
        state['across'] = state['across'] + 2 & 255
        state['up'] = state['up'] + 3 & 255
        state['gone'] += eng.lev[14] >> 8
        eng.extra = {}
        for n, ((late, late_up), (x, y)) in enumerate(zip(WING_LATE, places)):
            x += side[(state['across'] + late & 255) >> 2] + away[n][state['gone']] - 3
            y += lift[(state['up'] + late_up & 255) >> 2] - up[n][state['gone']] - 2
            for half in (0, 1):
                number = 2 * n + half
                eng.extra[number] = [(x + 24 * half, y & 255, fx.place(k + number), 0, 4)]

    sc.model = model
