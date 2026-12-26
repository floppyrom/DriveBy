"""The speech's colours, line by line. The bars and the spoken words are cut out of black
characters, so they show the background colour, and the sample player changes that every second line
(digi_player.s): the voice glows outwards from the bars' centre line, the words are chrome with a
glint. The colours follow the starter's lights: cool while they are dark, for the dedications, hot
from GENTLEMEN to DISK, green on DRIVES. The flag wears them too.

voice.py paints with them and puts the tables in asm_data; voice.s voice_t writes them for the
player."""

SOLID = 149  # the black character between the letters and around the bars
COOL, HOT, GO = range(3)
RAMPS = (  # from the centre line outwards
    [1, 1, 1, 3, 1, 3, 3, 3, 3, 14, 3, 14, 14, 14, 4, 14, 4, 4, 4, 4],
    [1, 1, 7, 1, 7, 7, 7, 10, 7, 10, 10, 10, 8, 10, 8, 8, 2, 8, 2, 2],
    [1, 1, 13, 1, 13, 13, 13, 13, 5, 13, 5, 13, 5, 5, 5, 5, 5, 5, 5, 5],
)
CHROME = (  # a word from top to bottom: its letters' bodies are the middle eight
    [14, 14, 14, 14, 3, 3, 1, 1, 4, 4, 14, 3, 14, 14, 3, 3],
    [8, 8, 10, 10, 7, 7, 1, 1, 8, 8, 10, 7, 10, 10, 7, 7],
    [5, 5, 5, 13, 13, 13, 1, 1, 5, 5, 5, 13, 5, 5, 13, 13],
)
FLAG = (  # the eight sprites of the flag
    (6, 14, 3, 1, 1, 3, 14, 6),
    (2, 8, 7, 1, 1, 7, 8, 2),
    (5, 5, 13, 1, 1, 13, 5, 5),
)

TOP = 102  # the line of the first sample after the player's tables start over
FIRST = 0  # the handler that plays it
# the bars' first line, their pairs of lines, the pair with the centre line
BARS, PAIRS, CENTRE = 123, 36, 19
WORD = 211  # the words' first line (16 pairs)
# a pair's place in the ramp, by its distance:
UP = [(21 * d + 10) // 20 for d in range(CENTRE + 1)]
DOWN = [(3 * d + 1) // 2 for d in range(PAIRS - CENTRE)]  # above the centre line and below it
HEAT = 4  # the voice shifts it by this much at most
assert max(UP + DOWN) + 2 * HEAT < 40
# the glint starts this many frames after the word's cue and is this many pairs of lines high
GLINT, SHINE = 4, 4
AGES = GLINT + 16 + SHINE + 1  # over; then it comes again
AGAIN = 72  # every so many frames


def scheme(stage):
    return COOL if stage < 1 else HOT if stage < 5 else GO


def heat(v):
    """a voice height's shift: 2 HEAT the coolest, 0 the hottest"""
    return min(2 * HEAT, max(0, HEAT - round((v - 16) * 0.22)))


RAMP = 40  # bytes a ramp in the table


def ramps():
    """the three ramps, their ends drawn out: [RAMP kind + heat() + place]"""
    return [r[min(19, max(0, i - HEAT))] for r in RAMPS for i in range(RAMP)]


def glint(age, kind):
    """a word's 16 pairs at an age: chrome, a white band passing down it"""
    age %= AGAIN
    return [1 if age - GLINT - SHINE < k <= age - GLINT else c for k, c in enumerate(CHROME[kind])]


def sample(line):
    """the sample whose colour shows on this line and the next: (handler, its place in that
    handler's table)"""
    s = (line - 1 - TOP) // 2
    assert not (line - 1 - TOP) & 1
    return (FIRST + s) & 3, s >> 2


def place(line):
    """its offset from DIGI_BG"""
    k, j = sample(line)
    return 40 * k + j
