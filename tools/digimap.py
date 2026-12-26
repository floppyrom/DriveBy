"""The two digis' sound maps, one for each SID: from the $D418 values in the data to the ones that
are played.

Both digis (the intro's voice, the film's song) were converted for the 6581, and quietly: their RMS
is a tenth of full scale. The map for each chip takes a value's sample level, raises it (GAIN: on
the 6581 as loud as the demo's tunes; on the 8580, whose volume register is quieter, 2 to 6 dB below
them; the few peaks that would not fit are bent over softly) and plays the new level with that
chip's own $D418 values. The film's drives apply the map as they read the song (Wulf64's diskmap);
the intro's builder puts the 6581's into the digi's codebook, and on an 8580 the intro rewrites
that.

Each table below takes a sample level (0-255) to the $D418 value that plays it on that model: Pex
"Mahoney" Tufvesson's volume tables, as Digi Converter V3.0 carries them.

Louder is cleaner too: a $D418 value plays a few levels off, whatever the sound's level. On the
8580, more than this bends enough peaks to lose it again. tests/intro/digi_sound.py measures both
digis in x64sc."""

import math

GAIN = {'6581': 4, '8580': 9}  # dB
KNEE = 0.75  # straight up to this part of full scale, then a tanh

T6581 = [
    159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159, 159,
    158, 158, 158, 158, 158, 157, 157, 157, 157, 157, 157, 156, 156, 156, 156, 156, 156, 155, 155,
    155, 155, 155, 220, 220, 154, 154, 154, 154, 219, 153, 153, 153, 153, 153, 153, 218, 152, 152,
    152, 152, 152, 217, 186, 186, 151, 151, 151, 151, 151, 151, 151, 151, 215, 215, 150, 150, 150,
    150, 214, 214, 214, 149, 149, 149, 149, 149, 213, 213, 213, 148, 148, 148, 148, 181, 212, 212,
    212, 180, 180, 147, 147, 244, 211, 211, 179, 179, 179, 146, 146, 146, 210, 210, 178, 178, 242,
    242, 145, 145, 145, 209, 177, 241, 241, 18, 81, 81, 113, 144, 48, 0, 161, 162, 163, 164, 164,
    165, 65, 97, 33, 33, 1, 1, 66, 66, 66, 98, 98, 34, 34, 34, 34, 67, 67, 99, 99, 99, 35, 35, 35,
    35, 68, 100, 100, 100, 69, 69, 69, 36, 36, 36, 36, 101, 70, 70, 70, 70, 37, 37, 37, 71, 71, 71,
    103, 103, 38, 38, 38, 38, 72, 72, 72, 104, 104, 39, 39, 39, 73, 73, 105, 105, 74, 74, 74, 74,
    40, 40, 40, 40, 75, 75, 107, 41, 41, 41, 41, 41, 108, 108, 42, 42, 42, 42, 42, 42, 78, 78, 43,
    43, 43, 43, 43, 43, 44, 44, 44, 44, 44, 44, 44, 45, 45, 45, 45, 45, 45, 45, 46, 46, 46, 46, 46,
    46, 14, 47, 47, 47, 47,
]  # fmt: skip
T8580 = [
    159, 159, 223, 223, 223, 223, 223, 158, 158, 158, 158, 158, 222, 222, 222, 222, 222, 157, 157,
    157, 157, 157, 157, 221, 221, 221, 221, 221, 156, 156, 156, 156, 156, 220, 220, 220, 220, 220,
    155, 155, 155, 155, 155, 155, 219, 219, 219, 219, 219, 154, 154, 154, 154, 154, 218, 218, 218,
    218, 218, 153, 153, 153, 153, 153, 153, 217, 217, 217, 217, 217, 152, 152, 152, 152, 152, 216,
    216, 216, 216, 216, 216, 63, 63, 63, 63, 151, 151, 151, 215, 215, 62, 62, 126, 126, 126, 61, 61,
    125, 125, 125, 60, 60, 124, 124, 124, 59, 59, 123, 123, 123, 58, 58, 122, 122, 122, 57, 57, 57,
    121, 121, 24, 24, 88, 88, 88, 120, 23, 23, 55, 87, 119, 22, 22, 22, 86, 86, 86, 21, 21, 85, 85,
    85, 20, 20, 20, 84, 84, 19, 19, 19, 83, 83, 83, 18, 18, 18, 82, 82, 17, 17, 17, 81, 81, 240,
    144, 128, 128, 128, 128, 1, 1, 1, 65, 65, 65, 2, 2, 66, 66, 66, 3, 3, 3, 3, 67, 67, 4, 4, 4, 4,
    68, 68, 68, 5, 5, 5, 69, 69, 6, 6, 6, 6, 70, 70, 7, 7, 7, 7, 71, 71, 71, 40, 8, 8, 8, 72, 72,
    41, 9, 9, 9, 73, 73, 10, 10, 10, 10, 74, 74, 11, 11, 11, 75, 75, 75, 44, 12, 12, 12, 76, 76, 45,
    13, 13, 77, 77, 77, 46, 14, 14, 78, 78, 78, 47, 15, 15,
]  # fmt: skip


TABLE = {'6581': T6581, '8580': T8580}


def levels():
    """{$D418 value: the level it stands for on the 6581, the middle of its run in the table}"""
    runs = {}
    for level, v in enumerate(T6581):
        runs.setdefault(v, []).append(level)
    return {v: sum(l) / len(l) for v, l in runs.items()}


def louder(level, model):
    """a sample level (0-255) with the model's gain"""
    y = (level - 127.5) / 127.5 * 10 ** (GAIN[model] / 20)
    a = abs(y)
    if a > KNEE:
        a = KNEE + (1 - KNEE) * math.tanh((a - KNEE) / (1 - KNEE))
    return 127.5 + 127.5 * math.copysign(a, y)


def play(level, model):
    """the $D418 value for a sample level of the data"""
    return TABLE[model][min(255, max(0, round(louder(level, model))))]


def song_map(model):
    """256 bytes: the data's $D418 values to the played ones; 0 for each value that is not in the
    data"""
    out = [0] * 256
    for v, level in levels().items():
        out[v] = play(level, model)
    return bytes(out)


def codebook(book):
    """the intro's codebook for the 6581, and the map from its values to the 8580's (the others as
    the one before: they pack well). Two values of the source that the 6581 plays the same meet in
    the middle on the 8580"""
    lv, meet = levels(), {}
    for v in set(book):
        meet.setdefault(play(lv[v], '6581'), []).append(lv[v])
    to8580 = bytearray(256)
    for v in range(256):
        to8580[v] = play(sum(meet[v]) / len(meet[v]), '8580') if v in meet else to8580[v - 1]
    m = song_map('6581')
    return bytes(m[v] for v in book), bytes(to8580)


def arrange(book, stream):
    """The codebook's 256 vectors in the order of their samples, and the stream with their new
    numbers: the same sound, but equal samples stand together, and that packs better."""
    vectors = [book[i::256] for i in range(256)]
    order = sorted(range(256), key=lambda i: vectors[i])
    place = {old: new for new, old in enumerate(order)}
    return b''.join(bytes(vectors[i][p] for i in order) for p in range(len(book) // 256)), bytes(
        place[b] for b in stream
    )


def asm(table):
    rows = [', '.join(f'${b:02x}' for b in table[i : i + 16]) for i in range(0, 256, 16)]
    return "; tools/digimap.py: the codebook's $D418 values to the 8580's\n" + ''.join(
        f' .byte {r}\n' for r in rows
    )
