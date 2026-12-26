"""The starting grid, exactly: the model of voice.s, frame by frame and byte for byte, and the data it
needs. It is what the C64 shows while the intro's 14-second digi plays: the voice calls "start your
disk drives".

      o      o      o      o     the starter's lights in the open upper border
    [==8=] [  9 ] [ 10 ] [ 11 ]  the four 1581s on the grid (grid.py). Drive 8 runs, its light
                                 follows the voice; the voice revs up the outlines of the others
    ||||||||||||||||||||||||||   the voice: bars mirrored about a centre line, its loudness at the
    --------------------------   middle, rippling outward; the lower half is a reflection
    ''''''''''''''''''''''''''
      jack tramiel               large words follow the speech, a small line above two of them
    ########################     the chequered flag runs in the lower border

The bars and the words are cut out of black characters: the player changes the background colour
every second line (glow.py), so they glow in the colours of the starter's lights.

The loudness comes from the digi itself, decoded as the player plays it (digi_player.s): each $d418
value's output level (parts/film/d418_levels.json), 156 samples a PAL frame, and their RMS. The main
loop times itself by the raster: the only interrupt is the one that plays the samples.

    python3 parts/intro/voice/voice.py [first last]    -> build/intro/voice.png
"""

import json
import sys
from pathlib import Path

import glow
import grid
import letters
import numpy as np
import race

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

DIGI = ROOT / 'parts' / 'intro' / 'assets' / 'C64-6581-c4.digidata2'
LEVELS = ROOT / 'parts' / 'film' / 'd418_levels.json'
OUT = ROOT / 'build' / 'intro'

# ---- the layout (screen rows)
MID = 14  # the bars: rows 9-13 up from the centre line, 14-18 down
HMAX = 36  # a bar's height above the line, pixels (4.5 rows)

# ---- the charset (codes)
BLANK = 0
SOLID = glow.SOLID  # black: around the bars and the spoken words, which show the background colour
BU = 1  # 8: a bar's top cell, 1-8 pixels filled from the bottom
BD = 9  # 8: the reflection's cell, 1-8 pixels filled from the top
# 40-127: the starting grid (grid.py CODE on)
# 52: the lines above the names, a character a column (the drive checks have others there)
SUBS = grid.FACE_CODE[0]
BAR = 0x3C  # four pixels across, two for the reflection
PK_MA = 152  # 8: a bar's peak cap alone in its cell, at pixel row y (0 the top)
# 21: the cap over the bar's top in the same cell (its a pixels, a 1-6; the cap a row above them at
# least: y <= 6 - a)
PK_CB = PK_MA + 8
SUB_R = race.SUB_R  # their row; from the name's cue on, SUB_LAG frames later
SUB_LAG = 13
SUB = {
    'jack tramiel': 'for the masses, not the classes',
    'commodore 64': 'since 1982 and still running',
}
TXT = 208  # 32: the drive checks' line of text, a character a column (letters.py), after the words

RAMP = [6, 4, 3]  # a column's colours as a line lights up, then its own


# ---- the voice
def voice():
    """Measure one height per complete PAL frame of SID output."""
    d = DIGI.read_bytes()
    veclen = d[0]
    cb = [d[3 + p * 256 : 3 + (p + 1) * 256] for p in range(veclen)]
    stream = d[3 + veclen * 256 :]  # physical end, as in driveby_start.s
    lv = json.loads(LEVELS.read_text())
    x = np.array([lv['%02x' % cb[p][b]] for b in stream for p in range(veclen)], float)
    x -= np.convolve(x, np.ones(801) / 801, mode='same')
    nf = len(x) // 156
    fr = x[: nf * 156].reshape(nf, 156)
    rms = np.sqrt((fr**2).mean(1))
    # Smooth a single-frame spike without moving a consonant off its cue.
    h = np.clip((rms / 30.0) ** 0.75, 0, 1) * HMAX
    h[rms < 3.0] = 0
    return np.rint(np.convolve(h, [0.125, 0.75, 0.125], mode='same')).astype(int).tolist()


PK_HOLD = 10  # a peak cap: held this many frames, then 1 pixel a frame down
PK_MIN = 4  # no cap under this: the line alone
WAKE, WOKEN = 12, 18  # drive 8 starts: a white flash from the first of these frames to the second
TALK = 12  # the voice (its height) that lights drive 8's activity light
REV_FROM = 1  # from this stage of the starter (race.stage) on the drives that are off rev up
REV = [6, 6, 4, 3, 1]  # their outlines' colour by the voice (its height >> 3)
ON_MARK, OFF_MARK = 3, 6  # the grid's marks before a running drive and before one that is off


def pk_codes():
    """{(a, y): code}: the peak caps' characters (a 0: alone)"""
    out = {(0, y): PK_MA + y for y in range(8)}
    n = PK_CB
    for a in range(1, 7):
        for y in range(0, 7 - a):
            out[(a, y)] = n
            n += 1
    assert n <= race.SLOTS[0]
    return out


def sub_code(text):
    """the character of a line above a name in column 0, if it went so far: one a column, a line's
    after the other's"""
    at = SUBS
    for s in SUB.values():
        first, end = letters.columns(s)
        if s == text:
            return at - first
        at += end - first


def drive(scr, col, i, state, ink=None):
    """drive i's box: state 0 running (its own colours, but for the lights, off), 1 an outline, 2
    the white flash; its number's plate and the marks before it with it. ink: the outline's
    colour"""
    _, maps, *_ = grid.art()
    inks = grid.running()[1]
    px, py = grid.PLATE
    for r in range(grid.ROWS):
        for c in range(grid.COLS):
            at = 40 * (grid.ROW0 + r) + 10 * i + c
            plate = px <= c < px + 2 and py <= r < py + 2
            if plate and state != 2:
                scr[at] = grid.CODE + 4 * i + 2 * (r - py) + c - px
                col[at] = int(inks[r, c]) if state == 0 else ink
            else:
                scr[at] = maps[state][r][c]
                col[at] = int(inks[r, c]) if state == 0 else 1 if state == 2 else ink
    if state == 0 and i == 0:  # disk 1: the intro came from it
        for c, r in grid.SLOT_CELLS:
            col[40 * (grid.ROW0 + r) + c] = grid.DISKIN
    for c in range(grid.COLS):
        col[40 * grid.MARKS + 10 * i + c] = OFF_MARK if state == 1 else ON_MARK


def cut(glyph):
    """a character inverted: its pixels show the background colour"""
    return bytes(b ^ 255 for b in glyph)


def setup():
    """(charset 2048, screen 1000, colour 1000)"""
    cs = race.artwork()[0].copy()
    for a in range(1, 9):  # the row at the line full: one line
        cs[(BU + a - 1) * 8 : (BU + a) * 8] = cut([0] * (8 - a) + [BAR] * (a - 1) + [0xFF])
        cs[(BD + a - 1) * 8 : (BD + a) * 8] = cut([0x18] * a + [0] * (8 - a))
    cs[SOLID * 8 : SOLID * 8 + 8] = cut([0] * 8)
    words = slice(race.SLOTS[0] * 8, race.SLOTS[-1] * 8 + 8)
    cs[words] = cut(cs[words])
    glyphs, maps, marks, line, _ = grid.art()
    cs[grid.CODE * 8 : (grid.CODE + len(glyphs)) * 8] = b''.join(glyphs)
    for s in SUB.values():
        for c, glyph in letters.cells(s).items():
            cs[8 * (sub_code(s) + c) : 8 * (sub_code(s) + c) + 8] = glyph
    for (a, y), code in pk_codes().items():  # the peak caps: over a bar's top (BU a)
        g = bytearray(cs[(BU + a - 1) * 8 : (BU + a) * 8]) if a else bytearray(cut([0] * 8))
        g[y] = BAR ^ 255
        cs[code * 8 : code * 8 + 8] = g
    scr, col = bytearray(1000), bytearray(1000)
    for r in (*range(9, 18), *range(race.ROW, race.ROW + 4)):
        scr[40 * r : 40 * r + 40] = bytes([SOLID] * 40)
    for i in range(4):
        drive(scr, col, i, 1, OFF_MARK)
        scr[40 * grid.MARKS + 10 * i : 40 * grid.MARKS + 10 * i + 10] = bytes(marks)
    scr[40 * grid.LINE : 40 * grid.LINE + 40] = bytes([line] * 40)
    col[40 * grid.LINE : 40 * grid.LINE + 40] = bytes([OFF_MARK] * 40)
    return cs, scr, col


# colours under 8: hires; only the running drives' boxes are multicolour


# ---- the frames: the tables, the engine
GROW = 20  # the centre line grows out from the middle over these frames
END = 20  # the line shrinks back to the middle over the last frames


def tables(H):
    """the 6502's tables (the engine below reads only these)"""
    T = {}
    T['HB'] = bytes(H)
    T['SCL'] = bytes(max(1, min(HMAX, v * (64 - 9 * c) // 64)) for c in range(5) for v in range(64))
    T['RF'] = bytes(0 if v == 0 else max(1, v * 3 // 4) for v in range(64))
    T['TU'] = bytes(
        (SOLID if a <= 0 else BU + min(a, 8) - 1)
        for k in range(5)
        for v in range(64)
        for a in [v - 8 * k]
    )
    T['TD'] = bytes(
        (SOLID if a <= 0 else BD + min(a, 8) - 1)
        for k in range(5)
        for v in range(64)
        for a in [v - 8 * k]
    )
    return T


class Engine:
    """the C64's state and its frame (voice.s), on the setup()'s memory"""

    def __init__(self, H):
        self.H = H
        self.nf = len(H)
        self.T = tables(H)
        self.cs, self.scr, self.col = (bytearray(v) for v in setup())
        self.hist = [0] * 32
        self.glow = [glow.heat(0)] * 32
        self.pk, self.hd = [0] * 20, [0] * 20  # the bars' peaks (pixels), their hold
        self.pkc = pk_codes()
        self.glass = self.rotor = self.f = 0
        self.ink = OFF_MARK  # the outlines' colour
        self.bg = bytearray(160)  # the player's colours (digi_player.s DIGI_BG)

    def outlines(self, ink):
        """drives 9-11's boxes, off: their colour"""
        self.ink = ink
        for r in range(grid.ROW0, grid.ROW0 + grid.ROWS):
            self.col[40 * r + 10 : 40 * r + 40] = bytes([ink] * 30)

    def colours(self, f):
        """the background's colours for the next frame (voice.s voice_t)"""
        ramp = glow.ramps()
        for d in range(glow.CENTRE + 1):  # each voice keeps the colours of its own time
            q = self.glow[(f - d) & 31]
            self.bg[glow.place(glow.BARS + 2 * (glow.CENTRE - d))] = ramp[glow.UP[d] + q]
            if 0 < d < len(glow.DOWN):
                self.bg[glow.place(glow.BARS + 2 * (glow.CENTRE + d))] = ramp[glow.DOWN[d] + q]
        k = race.cue(f)
        for i, c in enumerate(glow.glint(f - race.CUES[k][0], glow.scheme(race.stage(f)))):
            self.bg[glow.place(glow.WORD + 2 * i)] = c

    def background(self):
        """the colour of each of the screen's 200 lines"""
        out = [0] * 200
        for y in range(glow.TOP + 1 - 51, 200):
            line = 51 + y
            out[y] = self.bg[glow.place(line - (line - 1 - glow.TOP) % 2)]
        return out

    def subtitle(self, f):
        """the line above a name: its codes, then its columns light up from the left"""
        k = race.cue(f)
        text = SUB.get(race.CUES[k][1])
        if not text:
            return
        t = f - race.CUES[k][0] - SUB_LAG
        first, end = letters.columns(text)
        if t == -1:  # dark first: a frame for each, both would be long
            self.col[40 * SUB_R : 40 * SUB_R + 40] = bytes(40)
        if t == 0:
            for c in range(first, end):
                self.scr[40 * SUB_R + c] = sub_code(text) + c
        for d, ink in enumerate((6, 4, 3)):
            if t >= 0 and first <= first + t - 1 - d < end:
                self.col[40 * SUB_R + first + t - 1 - d] = ink

    def step(self):
        f, T = self.f, self.T
        # The digi can end partway through the next frame. v_hb has a zero tail.
        hb = T['HB'][f] if f < self.nf else 0
        self.hist[f & 31] = hb
        self.glow[f & 31] = glow.RAMP * glow.scheme(race.stage(f - 1)) + glow.heat(hb)
        before = self.rotor
        self.rotor = (self.rotor + 1 + (sum(self.hist[(f - i) & 31] for i in range(4)) >> 6)) & 255
        self.glass = race.camber(before)
        # drive 8 starts, then its light follows the voice; the others rev up with it
        if f in (WAKE, WOKEN):
            drive(self.scr, self.col, 0, 2 if f == WAKE else 0)
        elif f > WOKEN:
            c, r = grid.BUSY_CELL
            self.col[40 * (grid.ROW0 + r) + c] = grid.GREEN if hb >= TALK else grid.NODISK
        if race.stage(f - 1) >= REV_FROM:  # voice.s arms the starter after the drives
            self.outlines(REV[hb >> 3])
        # the bars: half the columns (mirrored), the voice i frames ago at i columns out
        for i in range(20):
            hv = self.hist[(f - i) & 31]
            v = T['SCL'][(i >> 2) * 64 + hv]
            if (f < GROW and i > f) or (f >= self.nf - END and i > self.nf - 1 - f):
                v = 0
                self.pk[i] = 0  # out of the line: no cap either
            for k in range(5):
                up, dn = T['TU'][k * 64 + v], T['TD'][k * 64 + T['RF'][v]]
                for c in (19 - i, 20 + i):
                    self.scr[(MID - 1 - k) * 40 + c] = up
                    if k < 4:  # the reflection is three quarters as high
                        self.scr[(MID + k) * 40 + c] = dn
            # its peak: held, then falling a pixel a frame; its cap 2 pixels over it
            if v >= self.pk[i]:
                self.pk[i], self.hd[i] = v, PK_HOLD
            elif self.hd[i]:
                self.hd[i] -= 1
            else:
                self.pk[i] -= 1
            p = self.pk[i]
            if p >= PK_MIN:
                m = p + 2
                km = (m - 1) >> 3
                y = 8 * km + 8 - m
                a = v - 8 * km if v > 8 * km else 0
                code = self.pkc[(a, y)]
                for c in (19 - i, 20 + i):
                    self.scr[(MID - 1 - km) * 40 + c] = code
        race.paint(self.scr, f)
        self.subtitle(f)
        self.colours(f)
        self.f += 1


# ---- the drive checks (gate.s): their screen from the C64's own state, for the tests
RUNS, TEXT_R, WAVES = 7, SUB_R, 56  # gate.s VS_RUN, VS_TEXT_R, VS_WAVES
GO = 11  # VST_GO
LINES = {
    1: (1, 'switch on drive 9.'), 2: (1, 'switch on drive 10.'),
    3: (1, 'switch on drives 9 and 10.'), 4: (1, 'switch on drive 11.'),
    5: (1, 'switch on drives 9 and 11.'), 6: (1, 'switch on drives 10 and 11.'),
    7: (1, 'switch on drives 9, 10 and 11.'), 8: (1, 'disk 2 in drive 9.'),
    9: (1, 'disk 3 in drive 10.'), 10: (1, 'disk 2 in drive 9, disk 3 in drive 10.'),
    GO: (5, 'gentlemen, your drives are started.'), 12: (2, 'disk or loader error. restart.'),
    13: (3, 'legacy floppies rise again.'),
}  # fmt: skip
# sides.s
SIDES = {
    1: (7, 'this vice runs its drives one by one.'),
    2: (7, 'please update vice to version 3.11.'),
}


def text_chars(s):
    """{code: 8 bytes}: a line's characters, once it is all there"""
    return {TXT + c - letters.COL0: g for c, g in letters.cells(s).items()}


def asm_lines(path, lines, label):
    """the lines of text for gate.s or sides.s (64tass source): a macro each"""
    out = [
        '; generated by parts/intro/voice/voice.py: do not edit',
        '; a line: its colour, its first pixel from column 4 on, the number of its letters, their codes',
    ]
    for k, (ink, s) in lines.items():
        letters.check(s)
        out += [
            f'{label}{k} .macro',
            '        .byte ' + ', '.join(map(str, [ink, *letters.asm(s)])) + f'      ; {s}',
            '        .endm',
        ]
    Path(path).write_text('\n'.join(out) + '\n')


def checks(dst, oink, led, step, cur, rvf, rv1):
    """rows 0-19 of the screen and the colour RAM, and the characters of the two disks ({code: 8
    bytes}): dst, oink, led the four drives' (gate.s vs_dst, vs_oink, vs_led), step the disks' (255:
    not shown), the text's line and reveal"""
    scr, col = bytearray(800), bytearray(800)
    glyphs, maps, marks, line, _ = grid.art()
    for i in range(4):
        scr[40 * grid.MARKS + 10 * i : 40 * grid.MARKS + 10 * i + 10] = bytes(marks)
        drive(scr, col, i, 1 if not dst[i] else 0 if dst[i] == RUNS else 2, oink[i])
        if dst[i] == RUNS:
            col[40 * (grid.ROW0 + grid.BUSY_CELL[1]) + 10 * i + grid.BUSY_CELL[0]] = led[i]
            if i in (1, 2) and step[i - 1] == grid.STEPS:
                for c, r in grid.SLOT_CELLS:
                    col[40 * (grid.ROW0 + r) + 10 * i + c] = grid.DISKIN
    scr[40 * grid.LINE : 40 * grid.LINE + 40] = bytes([line] * 40)
    col[40 * grid.LINE : 40 * grid.LINE + 40] = bytes([OFF_MARK] * 40)
    chars = {}
    for k in (0, 1):
        if step[k] == 255:
            continue
        top, first = grid.disk_place(step[k])
        for c, column in enumerate(grid.disk_columns(k + 2)):
            for r in range(grid.WINDOW):
                code = grid.DISK_CODE[k] + grid.WINDOW * c + r
                if step[k] < grid.STEPS and grid.CLIP <= top + r < grid.DISK_ROW + 4:
                    chars[code] = column[first + 8 * r : first + 8 * r + 8]
                    scr[40 * (top + r) + grid.DISK_COL[k] + c] = code
                    col[40 * (top + r) + grid.DISK_COL[k] + c] = 3
        if grid.FACE_FROM <= step[k] < grid.STEPS:  # in front of its drive
            for c, column in enumerate(grid.over(step[k], k + 2)):
                for r in range(3):
                    code = grid.FACE_CODE[k] + 3 * c + r
                    chars[code] = column[8 * r : 8 * r + 8]
                    scr[40 * (grid.FACE_ROW + r) + grid.DISK_COL[k] + c] = code
                    col[40 * (grid.FACE_ROW + r) + grid.DISK_COL[k] + c] = grid.DISKIN
    if cur in LINES:
        ink, s = LINES[cur]
        glyphs = text_chars(s)
        for c in range(40):  # its characters stand there for good, black where it has none
            scr[40 * TEXT_R + c] = TXT + c - letters.COL0
        for c in range(*letters.columns(s)):
            behind = rvf - c
            col[40 * TEXT_R + c] = (
                ink if not rv1 or behind >= 3 else RAMP[behind] if behind >= 0 else 0
            )
            if not rv1 or behind >= 0:  # put together before they show
                chars[TXT + c - letters.COL0] = glyphs[TXT + c - letters.COL0]
    return scr, col, chars


# ---- 6502 data and unrolled drawing routines in voice_data.s
class Source:
    """64tass source under construction: constants and tables"""

    def __init__(self):
        self.lines = ['; generated by parts/intro/voice/voice.py: do not edit']

    def constant(self, name, value):
        self.lines.append(f'VC_{name} = {value}')

    def table(self, name, data, per=16):
        self.lines.append(name)
        for i in range(0, len(data), per):
            self.lines.append(' .byte ' + ', '.join(str(int(v)) for v in data[i : i + per]))


def asm_constants(source, frames):
    tiles, _, _, line, arrow = grid.art()
    constants = dict(
        NF=frames, MID=MID, TITLE=race.ROW, LIGHT_Y=race.LIGHT_Y, FLAG_Y=race.FLAG_Y, HMAX=HMAX,
        BLANK=BLANK, SOLID=SOLID, TOP=glow.TOP, GLINT=glow.GLINT, SHINE=glow.SHINE, AGES=glow.AGES,
        AGAIN=glow.AGAIN, BU=BU, BD=BD, GROW=GROW, END=END, CASE=grid.LIGHT, SHADE=grid.DARK,
        GRID=grid.CODE, NGRID=8 * len(tiles), BOX_R=grid.ROW0, MARK_R=grid.MARKS, LINE_R=grid.LINE,
        STARTLINE=line, PLATE_AT=40 * (grid.ROW0 + grid.PLATE[1]) + grid.PLATE[0],
        LIGHTS_X=tuple(race.LIGHTS_X), ON_MARK=ON_MARK, OFF_MARK=OFF_MARK, GREEN=grid.GREEN,
        NODISK=grid.NODISK, DISKIN=grid.DISKIN,
        BUSY=40 * (grid.ROW0 + grid.BUSY_CELL[1]) + grid.BUSY_CELL[0],
        SLOT=40 * (grid.ROW0 + grid.SLOT_CELLS[0][1]) + grid.SLOT_CELLS[0][0],
        NSLOT=len(grid.SLOT_CELLS), ARROW=arrow[0], WAKE=WAKE, WOKEN=WOKEN, TALK=TALK,
        REV_FROM=REV_FROM, SUB_R=SUB_R, SUB_LAG=SUB_LAG, DISK_R=grid.DISK_ROW,
        ARROW_R=grid.ARROW_ROW, CLIP_R=grid.CLIP, DISK_STEPS=grid.STEPS, DISK_SPEED=grid.SPEED,
        DISK_W=grid.WINDOW, DISK_CODE=grid.DISK_CODE, DISK_COL=grid.DISK_COL, FACE_R=grid.FACE_ROW,
        FACE_CODE=grid.FACE_CODE, FACE_FROM=grid.FACE_FROM, FACE_C=grid.DISK_COL[0] % grid.COLS,
        SLOT_LINE=grid.SLOT_LINE, TXT=TXT, TXT_C=letters.COL0, TYPE=race.SLOTS[0], PK_MA=PK_MA,
        NPK=len(pk_codes()), PK_HOLD=PK_HOLD, RAMP0=RAMP[0], RAMP1=RAMP[1], RAMP2=RAMP[2],
    )  # fmt: skip
    for name, value in constants.items():
        source.constant(name, value)


def asm_grid(source):
    """the starting grid: its characters, the drives' boxes on, off and in the flash, the marks"""
    tiles, maps, marks, _, _ = grid.art()
    source.table('v_gridch', b''.join(tiles))
    for name, cells in zip(('v_boxon', 'v_boxoff', 'v_boxfl'), maps):
        source.table(name, [c for row in cells for c in row], 10)
    source.table('v_boxink', grid.running()[1].reshape(-1).tolist(), 10)
    source.table('v_boxmark', marks)
    source.table('v_rev', REV)


def asm_colours(source):
    """glow.py: a voice height's heat, the ramps, the words' colours and the places of their
    glint"""
    # what voice.s's v_tgen makes by itself
    assert glow.UP == [d + (d >= 10) for d in range(20)] and glow.FIRST == 0
    assert glow.DOWN == [(3 * d + 1) >> 1 for d in range(17)]
    source.table('v_heat', [glow.heat(v) for v in range(64)])
    source.table('v_ramps', glow.ramps(), glow.RAMP)
    source.table('v_words', [c for chrome in glow.CHROME for c in chrome])
    words = [glow.place(glow.WORD + 2 * k) for k in range(16)]
    nowhere = 159  # a place never shown
    before, after = glow.GLINT + glow.SHINE - 1, glow.SHINE + 1
    source.table('v_glint', [nowhere] * before + words + [nowhere] * after)
    schemes = [glow.scheme(stage) for stage in range(len(race.LIGHTS) + 1)]
    source.table('v_flagof', [8 * scheme for scheme in schemes])
    source.table('v_rampof', [glow.RAMP * scheme for scheme in schemes])

    def sample(line):
        return (line - 1 - glow.TOP) // 2

    source.constant('MIDDLE', sample(glow.BARS) + glow.CENTRE)  # the centre line's sample
    source.constant('WORDS', sample(glow.WORD))  # that of the words' first line


def asm_subtitles(source):
    """the small lines above two of the words: their characters, their places by cue (0: none)"""
    subs = list(SUB.values())
    assert sub_code(subs[-1]) + letters.columns(subs[-1])[1] <= SOLID
    for k, text in enumerate(subs):
        letters.check(text, len(text))
        first, end = letters.columns(text)
        source.table(f'v_sub{k}', letters.asm(text))
        source.constant(f'SUB{k}_C', first)
        source.constant(f'SUB{k}_N', end - first)
        source.constant(f'SUB{k}_AT', sub_code(text) + first)
    by_cue = [SUB.get(text) for _, text in race.CUES]
    source.table('v_subx', [letters.columns(text)[0] if text else 0 for text in by_cue])
    source.table('v_subend', [letters.columns(text)[1] if text else 0 for text in by_cue])
    places = [sub_code(text) + letters.columns(text)[0] if text else 0 for text in by_cue]
    source.table('v_subat', places)


def asm_bar_rows(source, loudness, T):
    """by column how many rows its bar ever fills, up and down. A cap can outlive its bar, so its
    clearance of two pixels counts"""
    frames = len(loudness)
    highest = [
        max(T['SCL'][(i // 4) * 64 + loudness[f - i]] for f in range(i, frames - i))
        for i in range(20)
    ]
    source.table('v_upper', [(h + 2 + 7) // 8 for h in highest])
    source.table('v_lower', [(T['RF'][h] + 7) // 8 for h in highest])


def asm_race(source):
    """the starter: the frames of his lights and of the words, his lights' inks, the words' strips,
    the flag, whose every second section voice.s's v_load_art makes from the two beside it"""
    _, posters = race.artwork()
    stages = range(len(race.LIGHTS) + 1)
    for name, frames in (('times', race.LIGHTS), ('cue', [at for at, _ in race.CUES])):
        source.table(f'v_{name}_lo', [at & 255 for at in frames] + [255])
        source.table(f'v_{name}_hi', [at >> 8 for at in frames] + [255])
    inks = [ink for stage in stages for ink in race.lights(stage)]
    source.table('v_starters', inks)
    source.table('v_chrome', [14 if ink == 11 else 1 for ink in inks])
    source.table('v_flagink', [ink for wave in glow.FLAG for ink in wave])
    for half, name in (('<', 'v_strip_lo'), ('>', 'v_strip_hi')):
        strips = (f'{half}v_strip{posters.index(strip)}' for strip in posters)
        source.lines += [name, ' .byte ' + ', '.join(strips)]
    for k, strip in enumerate(posters):
        if strip not in posters[:k]:
            source.table(f'v_strip{k}', strip)
    source.table('v_beacon', race.signal())
    wave = [race.pennant(k) for k in (0, 2, 4, 6, 0)]
    for k in range(4):
        for y in range(0, 63, 3):
            both = int.from_bytes(wave[k][y : y + 3] + wave[k + 1][y : y + 3], 'big')
            halfway = (both >> 12 & 0xFFFFFF).to_bytes(3, 'big')
            assert halfway == race.pennant(2 * k + 1)[y : y + 3]
    source.table('v_cloth', b''.join(wave[:4]))
    assert len(race.SLOTS) == 64
    letters_ = race.artwork()[0]
    source.table('v_type', letters_[race.SLOTS[0] * 8 : race.SLOTS[-1] * 8 + 8])


def asm_caps(source, T):
    """the caps on the bars (voice.s v_peaks), by their height: the row, as an offset from row 9;
    the height at which the bar's top cell begins there; the place in the table of codes, by the
    cap's pixel row and then the bar's height in the cell"""
    codes = pk_codes()
    rows, bases, places = [4 * 40] * PK_MIN, [0] * PK_MIN, [56] * PK_MIN  # no cap: the line's cell
    for height in range(PK_MIN, HMAX + 1):
        cell = (height + 1) >> 3
        rows.append((4 - cell) * 40)
        bases.append(8 * cell)
        places.append((8 * cell + 6 - height) * 7)
    by_place = [codes.get((bar, y), codes[0, y]) for y in range(8) for bar in range(7)]
    source.table('v_prow', rows)
    source.table('v_plim', bases)
    source.table('v_pbase', places)
    source.table('v_pcode', by_place + list(T['TU'][: HMAX + 1]))
    source.table('v_pkga', [bar * 8 + y for bar, y in sorted(codes, key=codes.get)])


def asm_disks(source):
    """the disks that rise in the drive checks, as columns of bytes with 8 empty lines at both ends
    (gate.s vs_disk), and the drive's face behind them: the outer columns and the inner, for disk 3
    again 96 bytes on"""
    for n in (2, 3):
        source.table(f'v_disk{n}', b''.join(grid.disk_columns(n)))
    face = grid.face()
    assert face[0] == face[3] and face[1] == face[2]
    source.table('v_face', face[0] + face[1] + bytes(48) + face[0] + face[1], 24)


def asm_data(path):
    """the constants and tables voice.s assembles with, and the lines of text"""
    loudness = voice()
    T, characters, source = tables(loudness), setup()[0], Source()
    asm_constants(source, len(loudness))
    source.table('v_hb', list(T['HB']) + [0] * 8)
    source.table('v_barch', characters[BU * 8 : (BD + 8) * 8])
    asm_grid(source)
    asm_colours(source)
    asm_subtitles(source)
    asm_bar_rows(source, loudness, T)
    asm_race(source)
    asm_caps(source, T)
    asm_disks(source)
    offsets, masks = zip(*race.facets())
    assert len(offsets) == 9
    source.constant('FACETS', offsets)
    source.constant('STEPS', len(masks[0]))
    source.lines.append(' .align $100')
    source.table('v_camber', [race.camber(t) for t in range(256)])
    source.table('v_specular', [mask for row in masks for mask in row])
    glyphs, widths = letters.font()
    source.table('v_font', glyphs, 8)
    source.table('v_fontw', widths)
    Path(path).write_text('\n'.join(source.lines) + '\n')
    asm_lines(Path(path).with_name('voice_lines.s'), LINES, 'vs_ln')


# ---- the picture: the VIC's view
def pixels(e):
    """Expand the 40 × 25 mixed-mode screen to VIC inks."""
    ink = np.frombuffer(e.col, np.uint8).reshape(25, 40).repeat(8, axis=0).repeat(8, axis=1)
    back = np.array(e.background(), np.uint8)[:, None].repeat(320, axis=1)
    glyphs = np.frombuffer(e.cs, np.uint8).reshape(256, 8).copy()
    cells = glyphs[np.frombuffer(e.scr, np.uint8)].reshape(25, 40, 8)
    rows = cells.transpose(0, 2, 1).reshape(200, 40)
    hires = np.where(np.unpackbits(rows, axis=1), ink, back)
    pairs = ((rows[:, :, None] >> [6, 4, 2, 0]) & 3).reshape(200, 160)
    multi = np.choose(pairs.repeat(2, axis=1), [back, grid.LIGHT, grid.DARK, ink & 7])
    return np.where(ink & 8, multi, hires).astype(np.uint8)


def display(e):
    """A complete PAL frame just after the flag, before the next top border."""
    if not e.f:  # the display still blank
        return np.zeros((272, 384), np.uint8)
    frame = race.border_frame(e.f)
    # The flag is armed below the drives, the next starter after the flag.
    frame[:35] = race.border_frame(e.f - 1, e.glass)[:35]
    frame[35:235, 32:352] = pixels(e)
    return frame


def render(e):
    import pictures

    return np.array(pictures.PAL, np.uint8)[display(e)]


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT / 'parts' / 'film'))
    from PIL import Image

    H = voice()
    e = Engine(H)
    print(len(H), 'frames')
    shots = [int(v) for v in sys.argv[1:]] or [80, 155, 210, 345, 469, 535, 586, 630, 678, 710]
    frames = []
    width, height = 768, 544
    for f in range(len(H) + 1):
        if f in shots:
            frames.append(Image.fromarray(render(e)).resize((width, height), Image.NEAREST))
        e.step()
    OUT.mkdir(parents=True, exist_ok=True)
    sheet = Image.new('RGB', (2 * (width + 4), ((len(frames) + 1) // 2) * (height + 4)))
    for i, im in enumerate(frames):
        sheet.paste(im, ((i % 2) * (width + 4), (i // 2) * (height + 4)))
    sheet.save(OUT / 'voice.png')
    print('->', OUT / 'voice.png')
