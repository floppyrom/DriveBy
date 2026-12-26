"""x64sc's chips for the tests that run the intro or the film. The SID: the 6581, or the 8580 (--sid
8580), always with sound on (into a WAV in build/). The demo tells the two apart by reading voice 3
back, which x64sc emulates only with sound on: without it, it reads no 6581 and the intro and the
film take their 8580 paths (tools/digimap.py). The VIC: the 6569, or with VIC=8565 in the
environment the C64C's, which shows a grey dot where a colour register is written while its colour
is on the screen. And VSP, which no part uses, would corrupt the memory as on the C64s that suffer
from it (docs/how-it-works.md)."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def args(model='6581'):
    """x64sc's arguments for that SID and the environment's VIC"""
    vic = os.environ.get('VIC', '6569')
    assert model in ('6581', '8580') and vic in ('6569', '8565'), (model, vic)
    (ROOT / 'build').mkdir(exist_ok=True)
    return (
        '-sidmodel',
        '1' if model == '8580' else '0',
        '-sound',
        '-sounddev',
        'wav',
        '-soundarg',
        str(ROOT / 'build' / f'x64sc_{model}_{vic}.wav'),
        '-VICIImodel',
        vic,
        '-VICIIvspbug',
    )
