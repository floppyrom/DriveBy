"""Race graphics for the spoken introduction. Run python3 parts/intro/voice/voice.py for a preview.

The call to the start lights the starter's four lenses, one red one a word: GENTLEMEN, START, YOUR,
DISK. On DRIVES all four turn green. The chequered pennant speeds up at START."""

from functools import lru_cache
from math import cos, pi, sin

import glow
import letters
import numpy as np

# The wipe takes ten PAL frames. Start just before the two names, the
# call to the audience and the four staccato attacks in the recording. It says DRIVE BY first and
# last; the screen does not: the picture after the grid brings the name.
CUES = (
    (0, ''), (194, 'jack tramiel'), (318, 'commodore 64'), (452, 'gentlemen'), (518, 'start'),
    (564, 'your'), (610, 'disk'), (649, 'drives'), (695, ''),
)  # fmt: skip
# Each light comes with its word, once the first columns of it are there. Programs run after the
# raster has passed, so a light is armed one frame before it is seen.
LIGHTS = (456, 522, 568, 614, 653)
ROW = 20
SUB_R = 18  # the line above a name (voice.py SUB)
LIGHTS_X = [52, 132, 212, 292]  # the lenses' sprites, one over each drive
LIGHT_Y, FLAG_Y = 24, 255


def board(text):
    """A word's pixels in four rows of screen characters (letters.py), in the middle; short ones
    between raked strokes."""
    pixels = np.zeros((32, 320), np.uint8)
    if text:
        face = letters.word(text)
        w = face.shape[1] // 8
        start = (40 - w) // 2
        pixels[:, 8 * start : 8 * (start + w)] = face
        if len(text) < 10:
            # The same two glyphs form all six narrow strokes.
            for c in (start - 4, start + w + 1):
                for y in range(16):
                    row = np.roll([1, 1, 1, 1, 0, 0, 0, 0], (15 - y) // 4)
                    pixels[8 + y, 8 * c : 8 * c + 24] = np.tile(row, 3)
    return pixels


def tiles(text):
    a = board(text).reshape(4, 8, 40, 8).transpose(2, 0, 1, 3)
    return [bytes(np.packbits(tile, axis=1)) for tile in a.reshape(-1, 8, 8)]


# The words' characters, two pages of them. The drive checks take some for their line of text
# (voice.py TXT).
SLOTS = range(181, 245)


@lru_cache(maxsize=1)
def artwork():
    charset = bytearray(2048)
    codes = {bytes(8): 0}
    maps = []
    for _, text in reversed(CUES):
        strip = bytearray()
        for glyph in tiles(text):
            if glyph not in codes:
                if len(codes) > len(SLOTS):
                    raise ValueError(f'No glyph left for {text!r}')
                slot = SLOTS[len(codes) - 1]
                codes[glyph] = slot
                charset[slot * 8 : slot * 8 + 8] = glyph
            strip.append(codes[glyph])
        maps.append(strip)
    return charset, maps[::-1]


def camber(rotor):
    return round(5 - 5 * cos(rotor * pi / 64))


@lru_cache(maxsize=11)
def signal(step=0):
    """The rotating chrome throws a curved catchlight across all four visors."""
    y, x = np.indices((21, 24))
    r2 = (2 * x - 23) ** 2 + (2 * y - 20) ** 2
    rim = (r2 <= 441) & (r2 > 332) & (abs(y - 10) > 1)
    lens = r2 <= 245
    # The reflection follows the curvature of the glass, narrowing at the edges.
    u = 2 * x - 23
    glint = (u * u + (2 * y - 21) ** 2 <= 210) & (u * u + (2 * y - 24) ** 2 > 212)
    rim |= glint & (abs(u - 2 * step + 10) <= 6) & (y < 8)
    rim |= (y == 15) & (abs(2 * x - 28 + 2 * (step // 2)) <= 1)
    lens &= ~((y > 10) & (((y + x) & 1) != 0) & (r2 > 151))
    return np.packbits(rim).tobytes() + b'\0' + np.packbits(lens).tobytes() + b'\0'


def facets():
    """Only these sprite bytes change during playback."""
    return [
        (n, row) for n, row in enumerate(zip(*(signal(t) for t in range(11)))) if len(set(row)) > 1
    ]


def pennant(t):
    """One of eight overlapping 24-pixel sections of a continuous 96-pixel wave."""
    a = np.zeros((21, 24), np.uint8)
    for x in range(24):
        phase = (x + 12 * t) * pi / 48
        y0 = 10 + round(3 * sin(phase) + 0.6 * sin(2 * phase))
        for y in range(y0 - 7, y0 + 8):
            row = (y - y0 + 7) // 5
            a[y, x] = (row + (x + (y - y0) // 2 + round(1.3 * sin(phase))) // 6) & 1
    return np.packbits(a).tobytes() + b'\0'


def lights(index):
    if index == len(LIGHTS):
        return [5] * 4
    return [2] * index + [11] * (4 - index)


def stage(f):
    return sum(f >= onset for onset in LIGHTS)


def flag_inks(f):
    """(armed before the starter: voice.s voice_a)"""
    return glow.FLAG[glow.scheme(stage(f - 1))]


def flag_phase(f):
    return (f if f > CUES[4][0] else f // 2) & 7


def finish(elapsed):
    """Four pairs of checks unfurl outwards, with a white leading edge."""
    if not 0 <= elapsed < 56:
        return 0, [0] * 8
    phase = elapsed // 4
    ramp = [1, 13, 5, 13, 3, 1, 3, 13, 5, 13, 1]
    colours = [
        ramp[phase - d] if 0 <= phase - d < len(ramp) else 0 for d in (3, 2, 1, 0, 0, 1, 2, 3)
    ]
    return sum(1 << i for i, c in enumerate(colours) if c), colours


RED = (8, 16, 24, 32)  # the frames, once all is there, at which each light comes on (gate.s vs_red)


def start_lights(ready, green):
    """the lenses' inks in the frames before the start"""
    return [5] * 4 if green else [2 if ready >= at else 11 for at in RED]


def start_border(f, elapsed, inks, glass):
    """both borders at the start: the lights (inks: None before all is there; glass: their two
    sprites), the flag"""
    frame = finish_border(f, elapsed)
    if inks:
        front, lens = (
            np.unpackbits(np.frombuffer(glass[k : k + 63], dtype=np.uint8)).reshape(21, 24)
            for k in (0, 64)
        )
        for x, colour in zip(LIGHTS_X, inks):
            y = LIGHT_Y - 15
            frame[y : y + 21, x + 8 : x + 32] = np.where(
                front, 14 if colour == 11 else 1, lens * colour
            )
    return frame


def finish_border(f, elapsed):
    frame = np.zeros((272, 384), np.uint8)
    for i, ink in enumerate(finish(elapsed)[1]):
        shape = pennant((f + 2 * i) & 7)
        x, y = 96 + 24 * i, FLAG_Y - 15
        bits = np.unpackbits(np.frombuffer(shape[:63], dtype=np.uint8))
        frame[y : y + 21, x : x + 24] = bits.reshape(21, 24) * ink
    return frame


def border_frame(f, step=0):
    """The sprite pixels in VICE's normal 384 × 272 PAL viewport, in VIC inks."""
    frame = np.zeros((272, 384), np.uint8)

    def bits(sprite):
        return np.unpackbits(np.frombuffer(sprite[:63], dtype=np.uint8)).reshape(21, 24)

    # The four front sprites cut the reflection into the lenses.
    front, glass = bits(signal(step)), bits(signal(step)[64:])
    y = LIGHT_Y - 15
    for i, colour in enumerate(lights(stage(f))):
        x = LIGHTS_X[i] + 8
        frame[y : y + 21, x : x + 24] = np.where(front, 14 if colour == 11 else 1, glass * colour)
    if not f:  # the display still blank; its lights show above the first picture
        return frame
    # Eight adjacent sprites sample the same wave a quarter cycle apart.
    y = FLAG_Y - 15
    for i, ink in enumerate(flag_inks(f)):
        x = 96 + 24 * i
        frame[y : y + 21, x : x + 24] = bits(pennant((flag_phase(f) + 2 * i) & 7)) * ink
    return frame


def cue(f):
    return max(i for i, (start, _) in enumerate(CUES) if start <= f)


def paint(scr, f):
    """A word comes four columns a frame."""
    k = cue(f)
    age = f - CUES[k][0]
    strip = artwork()[1][k]
    for x in range(40):
        if age >= x // 4:
            for r in range(4):
                scr[(ROW + r) * 40 + x] = strip[4 * x + r] or glow.SOLID
    if k + 1 < len(CUES):
        remaining = CUES[k + 1][0] - f
        if remaining <= 5:
            n = 8 * (6 - remaining)
            scr[SUB_R * 40 : SUB_R * 40 + n] = bytes(n)
            for r in range(ROW, ROW + 4):
                scr[r * 40 : r * 40 + n] = bytes([glow.SOLID] * n)
