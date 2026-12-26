"""Picks the characters for the cells where a jelly lies on the rock (draw.py: ROCK, GONE, RANGE),
writes rocktab.py. It plays the game with the pilot and with a wild stick, counts how often each
edge comes over each ground character and how often each touch variant is needed, then gives K
characters to the pairs where they save the most (greedy) and takes them from the touch variants
missed least.

    python3 models/jelly/rock.py [pictures a game] [K]        (2 minutes; only when the outlines,
    the crater or the game change)
"""

import multiprocessing
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import draw as D
import volcano as V

ROOM = 850  # bytes for the rows of the C64's table (host.s GROWS)


def play(job):
    """a game: (pictures, how often each (ground character, edge) is asked for, each shape between
    two jellies)"""
    seed, n = job
    rnd, held = random.Random(seed), [0]

    def stick(f):
        if seed & 1 and f % 9 == 0:
            held[0] = rnd.choice([0, 0, 4, 8, 4, 8, 16, 20, 24, 1, 5, 9])
        return held[0]

    rock, touch = Counter(), Counter()
    for g, new, old, rows in V.play(n, stick, V.Game((0x5A ^ seed, 0x33, 0xC7, seed))):
        cells = {}
        for k in range(4) if new else ():
            for r, (left, codes, _) in rows[k].items():
                for i, c in enumerate(codes):
                    if c:
                        cells.setdefault(40 * r + left + i, []).append(c)
        for p, l in cells.items():
            k = D.BG[p] - D.GCODE0
            if 0 <= k < len(D.GCHARS):
                rock[k, l[0]] += 1
            s = None
            for a, b in zip(l, l[1:]):  # draw.merge
                if D.COV[a] + D.COV[b] >= D.MEET:
                    s = TOUCH[b] if D.COV[b] >= D.HALF else COMP[b]
                else:
                    s = TOUCH[b] if D.COV[b] >= D.COV[a] else TOUCH[a]
            if s is not None and s >= D.GSELN:
                touch[s] += 1
    return n, rock, touch


TOUCH, COMP = {D.FULL: D.FULL}, {D.FULL: D.FULL}  # the shapes, all 91 variants there
for a in range(D.QA):
    for j in range(len(D.OFFS)):
        TOUCH[D.GLYPH[0][a][j]] = D.GLYPH[1][a][j]
        COMP[D.GLYPH[0][a][j]] = D.GLYPH[1][(a + D.QA // 2) % D.QA][len(D.OFFS) - 1 - j]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 48
    tot, rock, touch = 0, Counter(), Counter()
    with multiprocessing.Pool(4) as pool:
        for a, b, c in pool.imap(play, [(s, n) for s in range(1, 9)]):
            tot, rock, touch = tot + a, rock + b, touch + c
    M = np.array(D.MISS) / 10

    def cost(want, got):
        return M[want[:, None], got[None]].sum(-1)

    shapes, ground = (np.array([D._pairs(c) for c in l]) for l in (D.SHAPES, D.GCHARS))
    # the touch variants: the one whose loss costs least goes, count times
    t = np.arange(D.GSELN, len(shapes))
    w = np.array([touch[c] for c in t]) / tot
    c = cost(shapes[t], shapes)
    alive = np.ones(len(shapes), bool)
    for _ in range(count):
        best = None
        for q in t[alive[t]]:
            alive[q] = False
            v = (c[:, alive].min(1) * w).sum()
            alive[q] = True
            if best is None or v < best[0]:
                best = v, q
        alive[best[1]] = False
    gone = [int(q) - D.GSELN for q in t[~alive[t]]]
    # the pairs: the one whose own character saves the most gets it, count times
    pairs = sorted(q for q in rock if q[1] != D.FULL)
    want = np.array([D.both(*q) for q in pairs])
    w = np.array([rock[q] for q in pairs]) / tot
    now = cost(want, np.concatenate([shapes[alive], ground])).min(1)
    first, c, own = (now * w).sum(), cost(want, want), []
    for _ in range(count):
        q = int(((now[:, None] - np.minimum(now[:, None], c)) * w[:, None]).sum(0).argmax())
        now = np.minimum(now, c[:, q])
        own.append(pairs[q])
    # the rows of the table: as much of each as saves the most, ROOM bytes in all
    stay = cost(want, shapes)[np.arange(len(pairs)), [q[1] for q in pairs]]
    save = np.zeros((len(ground), D.GSELN))
    for (k, g), v in zip(pairs, (stay - now) * w):
        save[k, g] = v
    span = []
    for k in range(len(ground)):
        g = int(save[k].argmax())
        span.append([g, g + 1])
    while (room := ROOM - sum(b - a for a, b in span)) > 0:
        # the stretch to the left or to the right that saves the most a byte
        best = None
        for k, (a, b) in enumerate(span):
            for lo, hi in [(v, b) for v in range(2, a)] + [
                (a, v) for v in range(b + 1, D.GSELN + 1)
            ]:
                l = hi - lo - (b - a)
                v = save[k, lo:hi].sum() - save[k, a:b].sum()
                if l <= room and v > 0 and (best is None or v / l > best[0]):
                    best = v / l, k, lo, hi
        if best is None:
            break
        span[best[1]] = [best[2], best[3]]
    left = save.sum() - sum(save[k, a:b].sum() for k, (a, b) in enumerate(span))

    def line(v):
        return ''.join(f'    {str(v[i : i + 12])[1:-1]},\n' for i in range(0, len(v), 12))

    (HERE / 'rocktab.py').write_text(
        f'"""Written by rock.py from {tot} pictures of the game: the characters where a jelly lies on the rock (draw.py)."""\n'
        f'ROCK = [                                # (ground character, edge): a character of their own\n{line(sorted(own))}]\n'
        f'GONE = [                                # the touch variants without one\n{line(gone)}]\n'
        f"RANGE = [                               # by ground character the edges the C64's table has\n{line([tuple(v) for v in span])}]\n"
    )
    print(
        f'{tot} pictures, {len(pairs)} pairs of an edge and the ground, {sum(rock[q] for q in pairs) / tot:.1f} cells a picture. What is wrong, weighted, a picture:'
    )
    print(
        f'as it was (the edge or the ground) {(np.minimum(stay, cost(want, ground)[np.arange(len(pairs)), [q[0] for q in pairs]]) * w).sum():.1f}; '
        f'the closest character {first:.1f}, with {count} of their own {(now * w).sum():.1f} (+ {left:.2f} beyond the table, {sum(b - a for a, b in span)} bytes); '
        f'the touch variants without one {(cost(shapes[t], shapes[alive]).min(1) * [touch[q] / tot for q in t]).sum():.2f}'
    )


if __name__ == '__main__':
    main()
