"""The flock's caption (parts/flock/host.s txt, capt, params) in x64sc on four 1581s, the hawk
flying by itself, for 90 s of the C64's time: every page the picture shows is that page's text
(build.py PAGES, the catches' digits aside); WELCOME TO EARTH comes once the birds are in the heart,
only then, and goes with it.

    . .tools/env.sh && python3 tests/flock/captions.py

x64sc-validated only.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT / 'parts' / 'flock'),
    str(ROOT / 'tests' / 'flock'),
    str(ROOT / 'wulf64' / 'tools'),
]
import build as B
import shapes
from mon import Mon

HEART = len(B.PAGES)


def main():
    prg = B.host()
    H = B.T.syms(B.OUT / 'host.lbl')
    texts = [B.text_pages([t]) for t in B.PAGES + [B.HEARTPAGE]]
    digits = range(B.first_digit() * 8, B.first_digit() * 8 + 24)
    seen, wrong, heart, on = set(), [], 0, 0
    m = Mon(drives={8 + i: '1581' for i in range(4)}, autostart=str(prg), inject=True)
    try:
        step = 0
        for _ in range(2000):
            m.run(0.02)
            fnum = m.mem(H['fnum'], 2)
            step = fnum[0] | fnum[1] << 8
            if step > 0x7FFF or step < 8:  # not started
                continue
            page, colour, shape = (m.mem(H[k], 1)[0] for k in ('tpage', 'tcol', 'shpi'))
            if m.mem(H['tchunk'], 1)[0] or not colour:
                continue  # black: a page going in
            row = m.mem(0xE000 + 24 * 320, 320)
            seen.add(page)
            bad = page > HEART or any(
                a != b
                for i, (a, b) in enumerate(zip(row, texts[page]))
                if page != HEART - 1 or i not in digits
            )
            in_heart = shape == shapes.HEART and 140 <= step & 255 < 244 + 10  # 10: its fade
            if bad or page == HEART and not in_heart:
                wrong.append((step, page))
            if in_heart and 150 <= step & 255 < 190:
                # from 190 on the hawk may strike: the catches' page
                heart += 1
                on += page == HEART
            if step >= 900:
                break
    finally:
        m.close()
    good = not wrong and seen == set(range(HEART + 1)) and heart and on == heart
    print(
        f'{"PASS" if good else "FAIL"} {step} steps: pages {sorted(seen)} seen, wrong {wrong[:8]}; '
        f'with the heart WELCOME TO EARTH in {on} of {heart} looks'
    )
    sys.exit(0 if good else 1)


if __name__ == '__main__':
    main()
