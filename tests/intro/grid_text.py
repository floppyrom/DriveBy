"""For the tests: is a line of text on the starting grid (parts/intro/voice/gate.s vs_text), all of
its letters, coloured?"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'parts' / 'intro' / 'voice'))
import voice


def shown(m, text):
    first, end = voice.letters.columns(text)
    at = 40 * voice.TEXT_R + first
    m.c('bank ram')  # the screen and its characters lie under the KERNAL
    try:
        cells = m.mem(0xE000 + at, end - first) == bytes(
            voice.TXT - voice.letters.COL0 + c for c in range(first, end)
        )
        cells = cells and all(
            m.mem(0xE800 + 8 * code, 8) == g for code, g in voice.text_chars(text).items()
        )
    finally:
        m.c('bank cpu')
    return cells and all(c & 15 for c in m.mem(0xD800 + at, end - first))
