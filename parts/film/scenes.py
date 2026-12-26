"""The eight scenes' effects (fx.Scene), from the cue map (cues.json) and the pictures."""

import json
import math
import random
from itertools import pairwise
from pathlib import Path

import fx
import moves
import newpics
import numpy as np
import pictures
import sprites as S
import visor as V
from pictures import TOP

ROOT = Path(__file__).resolve().parents[2]
NAMES = list(pictures.FILM_ORDER)
# the scenes' first frames, and the end, on the song's events (its spectrogram and onsets): the
# drums' entry (11.6 s), the lasers' first burst (25.6), the second wave's (41.0), the siren's rise
# (64.0), the guitars (75.4), the first shout (91.0), the hardest kick after the last one (102.5)
CUTS = [0, 579, 1278, 2052, 3199, 3772, 4545, 5126, 5708]
# the four HEYs: the guitar's hit under each (90.98, 94.17, 97.36, 100.54 s: every 8 beats)
SHOUTS = [4549, 4708, 4868, 5027]
BEAT = 19.92  # the guitar's beat in the HEY section, frames: on the grid SHOUTS[0] + k BEAT
PIC = {name: i for i, name in enumerate(pictures.FILE_ORDER)}


def span(name):
    k = NAMES.index(name)
    return CUTS[k], CUTS[k + 1]


def cues():
    return json.loads((ROOT / 'build' / 'phoenix' / 'film' / 'cues.json').read_text())


def slots(pic, cell):
    """a cell's three colours: (screen high nibble, low nibble, colour RAM)"""
    _, scr, col = pic
    return [scr[cell] >> 4, scr[cell] & 15, col[cell] & 15]


def animate(sc, pic, cell, group, recolor):
    """cell's colours by level: recolor(slot, colour, L) -> its colour at level L (0-31)"""
    c = slots(pic, cell)
    tab = [[recolor(k, c[k], L) for k in range(3)] for L in range(16)]
    if any(t[0] != c[0] or t[1] != c[1] for t in tab):
        sc.cell(group, 's', cell, [t[0] << 4 | t[1] for t in tab])
    if any(t[2] != c[2] for t in tab):
        sc.cell(group, 'c', cell, [t[2] for t in tab])


def pixels_by_cell(pic, pred):
    """{cell: [(x, y, colour)]} for the fat pixels where pred(x, y, colour)"""
    pairs, scr, col = pic
    out = {}
    for y in range(160):
        for x in range(160):
            cell = (y // 8) * 40 + x // 4
            v = int(pairs[y, x])
            c = 0 if v == 0 else slots(pic, cell)[v - 1]
            if v and pred(x, y, c):
                out.setdefault(cell, []).append((x, y, c, v - 1))
    return out


def shapes(*args):
    """the fat pixels of areas(), all together"""
    return set().union(*areas(*args))


def areas(pic, colour, x0, y0, x1, y1, least):
    """the fat pixels of colour in x0-x1, y0-y1 in its connected areas (side by side or one above
    the other) of at least least pixels: a set of (x, y) for each"""
    pairs = pic[0]
    left = set()
    for y in range(y0, y1):
        for x in range(x0, x1):
            v = int(pairs[y, x])
            if v and slots(pic, (y // 8) * 40 + x // 4)[v - 1] == colour:
                left.add((x, y))
    out = []
    while left:
        part, todo = [], [left.pop()]
        while todo:
            x, y = todo.pop()
            part.append((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in left:
                    left.remove(q)
                    todo.append(q)
        if len(part) >= least:
            out.append(set(part))
    return out


def unowned(sc, cells):
    """cells (cell -> pixels) that no effect of sc writes yet"""
    owned = {cell for _, _, cell, _ in sc.cells}
    return {cell: px for cell, px in cells.items() if cell not in owned}


RAMP = [2, 8, 10, 7, 1]  # red to white: the fire
# its steps on the ramp by clock and phase, each held a while: strong, calm, and the big shapes'
# steady light
FLICKER = ((1, 1, -1, -1), (0, 0, 1, 1), (0, 0, 0, 0))
UP = {
    0: 11, 6: 4, 9: 8, 11: 12, 2: 8, 4: 14, 8: 10, 12: 15, 5: 13, 14: 3, 10: 7, 15: 1, 3: 1, 13: 1,
    7: 1, 1: 1,
}  # fmt: skip


# a colour wash: purple, light red, orange, yellow, white
WARM = {6: 4, 4: 10, 10: 8, 9: 8, 8: 7, 7: 1, 1: 1}


def warmer(c, n):
    """colour c, n steps up the warm ramp (WARM)"""
    for _ in range(n):
        c = WARM.get(c, c)
    return c


def brighter(c, n):
    """colour c, n steps up the brightness ramp"""
    for _ in range(n):
        c = UP[c]
    return c


def inks_of(pic, cell):
    """a cell's inks: {colour: its pixels}"""
    q = pic[0][cell // 40 * 8 : cell // 40 * 8 + 8, cell % 40 * 4 : cell % 40 * 4 + 4]
    out = {}
    for s, c in enumerate(slots(pic, cell), 1):
        y, x = np.nonzero(q == s)
        if len(x):
            out.setdefault(c, []).extend(
                zip((x + cell % 40 * 4).tolist(), (y + cell // 40 * 8).tolist())
            )
    return out


def shaped(sc, pic, inks, area, thin=2, cells=None):
    """The drawn shapes in inks: [(ink, its cells, its pixels)]. All of one ink in a cell has one
    colour, so a light that changed some cells of a shape and not others would show a straight cell
    edge in it. Cells whose ink touches over more than thin pixels belong together, wherever they
    are; a shape counts only if all its cells lie in area (most of their pixels do) and no other
    group has any. cells: look at these only"""
    owned = {cell for _, _, cell, _ in sc.cells} if sc else ()
    node = {
        (cell, c): px
        for cell in cells or range(800)
        for c, px in inks_of(pic, cell).items()
        if c in inks
    }
    up = {n: n for n in node}

    def root(n):
        while up[n] != n:
            up[n] = up[up[n]]
            n = up[n]
        return n

    for (cell, c), px in node.items():
        at = set(px)
        for other, dx, dy in ((cell + 1, 1, 0), (cell + 40, 0, 1)):
            if (other, c) in node and (dy or cell % 40 < 39):
                if sum((x - dx, y - dy) in at for x, y in node[other, c]) > thin:
                    up[root((other, c))] = root((cell, c))
    parts = {}
    for n in node:
        parts.setdefault(root(n), []).append(n)
    out = []
    for ns in parts.values():
        if all(
            cell not in owned and 2 * sum(area(x, y) for x, y in node[cell, c]) > len(node[cell, c])
            for cell, c in ns
        ):
            out.append((ns[0][1], [cell for cell, _ in ns], [q for n in ns for q in node[n]]))
    return sorted(out, key=lambda s: (min(s[1]), s[0]))


def light(sc, pic, group, shapes_, table):
    """Light on the drawn shapes (shaped()): table(ink, a shape's pixels) is its 16 colours by the
    group's level, or None. A cell's biggest lit ink goes to colour RAM. Returns the picture"""
    cells = {}
    for c, where, px in shapes_:
        tab = table(c, px)
        if tab and any(v != c for v in tab):
            for cell in where:
                cells.setdefault(cell, {})[c] = tab
    for cell, tabs in sorted(cells.items()):
        size = {c: len(px) for c, px in inks_of(pic, cell).items()}
        pic = pictures.recode(pic, cell, max(tabs, key=lambda c: (size[c], c)))
        hi, lo, col = slots(pic, cell)
        sc.cell(group, 'c', cell, tabs[col])
        if hi in tabs or lo in tabs:
            a, b = tabs.get(hi, [hi] * 16), tabs.get(lo, [lo] * 16)
            sc.cell(group, 's', cell, [x << 4 | y for x, y in zip(a, b)])
    return pic


def together(pic, best):
    """best (cell -> the one ink an effect changes in it) as shapes: cell -> (a number, the shape's
    pixels), the same for cells whose ink touches (shaped())"""
    out = {}
    for c in sorted(set(best.values())):
        for _, where, _ in shaped(
            None, pic, (c,), lambda x, y: True, cells={k for k, v in best.items() if v == c}
        ):
            px = [p for cell in where for p in inks_of(pic, cell)[c]]
            for cell in where:
                out[cell] = (min(where), px)
    return out


def middle(px):
    """the middle of a shape's pixels"""
    return sum(x for x, _ in px) / len(px), sum(y for _, y in px) / len(px)


def warm(steps, at, more=4):
    """a colour table by heat: steps[0] from level at on, steps[1] from at + more, ..."""

    def table(c):
        return [([c] + steps)[max(0, min(len(steps), (L - at) // more + 1))] for L in range(16)]

    return table


def swell(lines, phases, wave):
    """the ripples' values, a phase after the other: for each pair of raster lines from the first of
    lines on, wave(y, phase 0-1) in pixels to the right (0-7)"""
    return bytes(
        fx.NARROW | max(0, min(7, round(wave(r - TOP + 0.5, p / phases))))
        for p in range(phases)
        for r in lines
    )


SEA1 = (TOP + 98, TOP + 108)  # the watch's sea and the climax's: Scene.ripple's lines
SEA7 = (TOP + 146, TOP + 156)


ATTACK_ZONE = (TOP + 44, TOP + 100)  # the shock waves' lines
CONTROL_ZONE = (TOP + 36, TOP + 132)


def surge(zone, parts):
    """the ripples' values for a bulge that runs up through zone, eleven pairs of lines high, three
    pairs a frame. parts: (its height in pixels, its frames) one after the other. The values and
    each part's start"""
    n, out, legs, q = len(pairs_between(*zone)), [], [], 0
    for high, frames in parts:
        row = [0] * (n + 3 * (frames - 1))
        for i in range(11):
            at = n - 3 * q + i  # the bulge comes in from below at q = 0
            if 0 <= at < len(row):
                row[at] = round(high * math.sin(math.pi * (i + 0.5) / 11))
        legs.append((len(out), frames))
        out += row
        q += frames
    return bytes(fx.NARROW | v for v in out), legs


def shock(sc, f, zone, legs):
    for at, frames in legs:
        sc.ripple(f, *zone, at=at, step=3, n=frames)
        f += frames


def pairs_between(on, off):
    return range(on + 2, off + 2, 2)


def attack(pic, C):
    """scene 2: the jet's lasers hit the dome. Pulses run along the drawn beams on the zaps, the
    drawn explosion flickers and flares at each hit, the screen shakes, sparks fly at the loudest"""
    a, b = span('attack')
    n = b - a
    sc = fx.Scene('attack', n)
    trace_shots(sc, pic, newpics.layers('attack')['tracers'], (0, 1))
    pic = attack_glints(sc, pic)
    pic = attack_fire(sc, pic)
    sc.run(4, 0.5)
    pic = attack_reflections(sc, pic)
    zaps = [(z - a, d) for z, d in C['zaps'] if a <= z < b - 12]
    kicks = [(k - a, st) for k, st in C['kicks'] if a <= k < b - 12]
    attack_shots(sc, zaps, kicks)
    attack_embers(sc, kicks)
    big = max(zaps, key=lambda z: z[1])[0] + 6
    sc.flash(2, 18)  # the burst the scene opens on
    sc.shake(2, 2)
    sc.flash(big, 0)
    sc.burst(big, 12 + 128 - 6, TOP + 104 - 10, 3, 0)
    sc.shake(big, 3)
    sc.ramp(big, 5, 15, 0, 60)
    sc.colours(0, 7, 8)
    attack_splinters(sc, zaps, kicks)
    # the biggest hits send a shock wave up through the picture: a bulge of eleven pairs of lines,
    # three pairs a frame, weaker as it goes
    sc.waves, legs = surge(ATTACK_ZONE, ((5, 4), (4, 5), (2, 4)))
    last = -99
    for t in sorted({big} | {k + 6 for k, st in kicks if st >= 3.3}):
        if t - last >= 16 and t + 14 < n:
            shock(sc, t, ATTACK_ZONE, legs)
            last = t
    imgs = [S.mc(S.spark(k)) for k in (2, 1, 0)]
    imgs += [S.mc(S.ember(k)) for k in range(4)] + [S.hires(S.glass(k)) for k in range(5)]
    return sc, imgs, pic


def attack_glints(sc, pic):
    """each hit lights a small glint on the glass, straight from the shot's level: repeated volleys
    leave no star behind"""
    for i, (_, (x, y)) in enumerate(newpics.LASERS):
        glint = pixels_by_cell(
            pic, lambda u, v, c: x < u <= x + 7 and abs(v - y) < 6 and c in (4, 14, 15, 8, 10)
        )
        for cell, points in glint.items():
            taken = any(k == 'c' and dest == cell for _, k, dest, _ in sc.cells)
            if taken or cell % 40 >= 25:
                continue
            ink = points[0][2]
            pic = pictures.recode(pic, cell, ink)
            sc.cell(i, 'c', cell, [ink] * 11 + [7, 1, 1, 7, 10] + [ink] * 16)
    return pic


def attack_fire(sc, pic):
    """the fire right of the dome (group 2): each bright cell has its brightest fire colour in
    colour RAM, which flickers (4 phases) and flares (level 5, in 2 bands by distance)"""
    sc.group(2, 4, 3, 5, 12)  # the index: flicker & 3 | intensity & 12
    fire = pixels_by_cell(
        pic,
        lambda x, y, c: (
            x >= 100 and y >= 60 and c in RAMP and math.hypot(x - 130, (y - 110) * 0.8) < 34
        ),
    )
    best = {cell: max({c for _, _, c, _ in px}, key=RAMP.index) for cell, px in fire.items()}
    tongues = together(pic, best)
    for cell in fire:
        n, px = tongues[cell]  # its flame tongue: one flicker, one flare
        pic = pictures.recode(pic, cell, best[cell])
        phase = random.Random(n).randrange(4)
        cx, cy = middle(px)
        band = 1 if math.hypot(cx - 130, (cy - 110) * 0.8) < 22 else 0
        steps = FLICKER[2 if len(px) > 90 else n & 1]

        def colour(slot, c, L, phase=phase, band=band, steps=steps):
            if slot != 2 or c not in RAMP:
                return c
            step = steps[(L + phase) & 3] + ((L >> 2) * (2 + band)) // 3
            return RAMP[max(0, min(4, RAMP.index(c) + step))]

        animate(sc, pic, cell, 2, colour)
    return pic


def attack_reflections(sc, pic):
    """the dome's glass and the smoke above it catch each hit (group 6 on the fire's level 5): the
    panes and puffs nearest the fire first and longest"""
    sc.group(6, 5)
    glass = {1: [7], 15: [10], 14: [8], 4: [2], 6: [4]}  # each shade its own: the panes keep depth
    smoke = {8: [10, 7], 2: [8]}

    def near(px, scale):
        x, y = middle(px)
        return int(math.hypot(x - 130, (y - 100) * 0.8) / scale)

    def pane(x, y):
        return 88 <= x < 128 and 44 <= y < 98 and math.hypot((x - 125) / 36, (y - 99) / 55) < 1

    panes = shaped(sc, pic, glass, pane)
    pic = light(sc, pic, 6, panes, lambda c, px: warm(glass[c], 4 + near(px, 7), 3)(c))
    puffs = shaped(sc, pic, smoke, lambda x, y: 108 <= x < 160 and y < 66)
    return light(sc, pic, 6, puffs, lambda c, px: warm(smoke[c], 6 + near(px, 12))(c))


def attack_shots(sc, zaps, kicks):
    """the shots, the two beams in turn: on the lasers' zaps, then on the kicks, then faster and
    faster through the closing rise. Each hit flares the fire; the zaps shake the picture"""
    n = sc.frames
    shots = [(k, d, True) for k, d in zaps]
    after = zaps[-1][0] + 20 if zaps else 0
    rise = n - 110
    shots += [(k, st, False) for k, st in kicks if after <= k < rise]
    f, gap = rise, 16
    while f < n - 8:
        shots.append((f, 2.0, False))
        f += gap
        gap = max(6, gap - 2)
    shots.sort()
    # no pause longer than 0.6 s: the jet keeps firing
    times = [0, *(k for k, _, _ in shots), n]
    shots += [
        (q, 1.0, False) for k0, k1 in zip(times, times[1:]) for q in range(k0 + 24, k1 - 12, 24)
    ]
    beam, last = 0, -99
    for k, _, zap in sorted(shots):
        if k - last < 6:
            continue
        last = k
        sc.ramp(k, beam, 0, SHOT, 11)
        beam ^= 1
        hit = min(k + 6, n - 1)
        sc.ramp(hit, 5, 15 if zap else 11, 0, 30 if zap else 18)
        if zap:
            sc.shake(hit, 2)


def attack_embers(sc, kicks):
    """embers lift off the burning dome on the strong kicks (sprites 3-5 in turn), drifting with
    the smoke to the left"""
    rnd = random.Random(13)
    e, last = 0, -99
    for k, st in kicks:
        if st < 1.5 or k - last < 10 or k + 44 >= sc.frames:
            continue
        sc.sprite(
            k,
            3 + e,
            12 + 128 + rnd.randrange(-12, 12) - 6,
            TOP + 64 + rnd.randrange(-6, 8) - 10,
            3,
            (7, 1, 10)[e],
            vx=-rnd.uniform(0.15, 0.45),
            vy=-rnd.uniform(0.5, 0.9),
            g=-0.015,
            count=4,
            rate=5,
            life=34 + rnd.randrange(10),
            flags=4 | 2,
        )
        e = (e + 1) % 3
        last = k


def attack_splinters(sc, zaps, kicks):
    """splinters of the dome's glass fall on the hits (sprites 0 and 1 in turn), white, cyan, grey"""
    sc.first = 5
    rnd, last, i = random.Random(15), [-99, -99], 0
    for t in sorted({z + 6 for z, _ in zaps} | {k + 6 for k, st in kicks if st > 2.2}):
        j = next((j for j in (0, 1) if t - last[j] >= 41), None)
        if j is None or t + 42 >= sc.frames:
            continue
        last[j] = t + 2 * j
        sc.sprite(
            last[j],
            j,
            12 + rnd.randrange(104, 122) - 6,
            TOP - 1 + rnd.randrange(56, 76) - 10,
            7,
            (1, 3, 15)[i % 3],
            vx=rnd.uniform(-0.35, 0.25),
            vy=rnd.uniform(-0.7, -0.2),
            g=0.07,
            count=5,
            rate=8,
            life=40,
            flags=0,
        )
        i += 1


def dome(pic, C):
    """scene 0: the dome at night. The city's windows switch on with the beat, a sheen sweeps the
    glass on the strong kicks, the lamps glow on the snares and stars twinkle in the sky with them;
    the beacon on the antenna flashes on the kicks, and on the strongest kicks shooting stars fall
    over the dome"""
    a, b = span('dome')
    sc = fx.Scene('dome', b - a)
    sc.lead = 0  # the film's first: stepped from before the sound on
    rnd = random.Random(5)
    kicks = {k - a: s for k, s in C['kicks'] if a <= k < b}
    snares = [k - a for k, _ in C['snares'] if a <= k < b]
    strong = [k for k, s in kicks.items() if k < sc.frames - 40 and s >= 3.0]
    dome_windows(sc, pic, kicks, rnd)
    dome_sheen(sc, pic, strong)
    dome_lamps(sc, pic, snares)
    pic = dome_lights(sc, pic)
    dome_stars(sc, pic, snares, rnd)
    dome_shooting_stars(sc, sorted(strong, key=lambda k: -kicks[k]))
    dome_beacon(sc, kicks)
    dome_watchman(sc)
    sc.colours(0, 7, 8)
    imgs = [S.hires(S.star(k)) for k in range(4)]
    imgs += [S.hires(S.meteor(k)) for k in range(2)] + [S.hires(S.beacon(k)) for k in range(2)]
    imgs += [S.hires(S.watchman(k)) for k in (0, 1, 0, 2)] + [S.mc(S.lantern(k)) for k in range(2)]
    return sc, imgs, pic


def dome_windows(sc, pic, kicks, rnd):
    """warm cells in the buildings, each lit from a threshold of its own on level 0, which climbs
    with the kicks"""
    dark = {7: 9, 1: 12, 10: 8}
    windows = pixels_by_cell(pic, lambda x, y, c: 96 <= y < 144 and x < 125 and c in dark)
    for cell, px in windows.items():
        threshold = 2 * rnd.randrange(1, 8)
        slots = {s for _, _, _, s in px}

        def colour(slot, c, L, slots=slots, threshold=threshold):
            return c if slot not in slots or L >= threshold else dark.get(c, c)

        animate(sc, pic, cell, 0, colour)
    level, last = 0, -99
    for k in kicks:
        if level < 14 and k - last >= 6:
            level = min(level + (1 if level > 4 else 2), 14)
            sc.level(k, 0, level)
            last = k


def dome_sheen(sc, pic, strong):
    """the glass's frame glints as a band passes from left to right (level 2)"""
    glass = pixels_by_cell(
        pic,
        lambda x, y, c: (
            ((x - 60) / 27.0) ** 2 + ((y - 86) / 48.0) ** 2 < 1 and y < 92 and c in (14, 15, 4)
        ),
    )
    glint = {4: [4, 14, 14, 4], 14: [3, 1, 3, 14], 15: [1, 1, 1, 15]}
    for cell, px in glass.items():
        place = float(np.mean([(x - 33 + (92 - y) * 0.35) / 70.0 for x, y, _, _ in px]))
        slots = {s for _, _, _, s in px}

        def colour(slot, c, L, slots=slots, place=place):
            if slot not in slots or L == 0:
                return c
            d = int((L / 13.0 - place) * 16) + 1
            return glint[c][d] if 0 <= d < 4 else c

        animate(sc, pic, cell, 2, colour)
    last = -99
    for k in strong:
        if k - last >= 90:
            sc.ramp(k, 2, 1, 15, 26)
            sc.level(k + 27, 2, 0)
            last = k


def dome_lamps(sc, pic, snares):
    """the two lamps' heads glow on the snares (level 1)"""
    heads = pixels_by_cell(
        pic,
        lambda x, y, c: (
            (math.hypot(x - 13, (y - 42) * 0.8) < 7 or math.hypot(x - 97, (y - 45) * 0.8) < 8)
            and c in (2, 8, 10, 9)
        ),
    )
    for cell, px in heads.items():
        slots = {s for _, _, _, s in px}

        def colour(slot, c, L, slots=slots):
            return brighter(c, (L + 6) // 7) if slot in slots else c

        animate(sc, pic, cell, 1, colour)
    last = -99
    for k in snares:
        if k < sc.frames - 20 and k - last >= 10:
            sc.ramp(k, 1, 14, 0, 18)
            last = k


def dome_lights(sc, pic):
    """a silver glint rolls along the narrow reflection below the lamps (group 3); a slow band of
    moonlight spreads over the clouds, cloud after cloud and ridge after ridge, once in 2.6 s, as
    if they drifted under it (group 4, on the same clock)"""
    sc.group(3, 3, 7)
    water = pixels_by_cell(pic, lambda x, y, c: y >= 144 and x >= 128 and c == 15)
    for cell, px in water.items():
        if len(px) > 15:
            continue
        pic = pictures.recode(pic, cell, 15)
        phase = (cell % 40 + cell // 40 * 3) & 7
        sc.cell(3, 'c', cell, [1 if (v - phase) % 8 < 2 else 15 for v in range(16)])
    sc.run(3, 0.125)
    sc.group(4, 3, 15)
    bright = {6: 14, 14: 15, 15: 1}

    def moonlit(c, px):
        x, y = middle(px)
        k = int(math.hypot((x - 133) * 1.3, y - 42) / 11) & 15
        return [bright[c] if (L - k) & 15 < 3 else c for L in range(16)]

    def sky(x, y):
        above = y < 80 and x < 119 and not 8 <= x < 20 and not 91 <= x < 105
        right = 104 <= x and 70 <= y < 130 and not (x < 120 and y >= 100)
        return (above or right) and math.hypot((x - 52) / 34.0, (y - 92) / 58.0) > 1

    return light(sc, pic, 4, shaped(sc, pic, bright, sky), moonlit)


def dome_stars(sc, pic, snares, rnd):
    """stars twinkle in the black of the sky on the snares (sprites 0-3 in turn): eight places, the
    darkest spots away from the moon and the lamps"""
    pixels = pic[0]
    dark = [
        (x, y)
        for y in range(4, 72, 2)
        for x in range(4, 156, 2)
        if not pixels[y - 2 : y + 3, x - 1 : x + 2].any()
        and math.hypot((x - 133) * 2, y - 40) > 40
        and math.hypot((x - 13) * 2, y - 36) > 16
        and math.hypot((x - 95) * 2, y - 45) > 18
    ]
    places = []
    for x, y in sorted(dark, key=lambda q: rnd.random()):
        if len(places) < 8 and all(abs(x - u) + abs(y - v) > 18 for u, v in places):
            places.append((x, y))
    last, i = -99, 0
    for k in snares:
        if k < sc.frames - 14 and k - last >= 8 and places:
            x, y = places[i % len(places)]
            at, ink = (12 + x - 6, TOP + y - 10), (1, 15, 1, 7)[i & 3]
            sc.sprite(k, i % 4, *at, 0, ink, count=4, rate=3, life=12, flags=0)
            i += 1
            last = k


def dome_shooting_stars(sc, strong):
    """on the three strongest kicks, at least four seconds apart, a shooting star (sprite 7), each
    from its own place in the open sky left of the moon"""
    falls = []
    for k in strong:
        if k + 24 < sc.frames and all(abs(k - q) >= 200 for q in falls) and len(falls) < 3:
            falls.append(k)
    for k, (x, y) in zip(sorted(falls), ((30, 12), (58, 4), (16, 8))):
        at, way = (12 + x - 11, TOP + y - 17), dict(vx=2.4, vy=1.75)
        sc.sprite(k, 7, *at, 4, 1, **way, count=2, rate=2, life=22, flags=1)


def dome_beacon(sc, kicks):
    """the beacon on the antenna's tip (sprite 5, red) flashes on the kicks, then glows down"""
    at = (12 + 112 - 6, TOP + 88 - 10)
    last = -99
    for k in kicks:
        if k - last >= 24 and k < sc.frames - 10:
            sc.sprite(k, 5, *at, 6, 10, count=2, rate=5, life=10, flags=0)
            last = k


def dome_watchman(sc):
    """the watchman on his round before the dome (sprite 4), a lantern in his hand (sprite 6): from
    the right, a stop to look up at the moon, on"""

    def place(f):
        return 106 - 0.2 * (f - 20 if f < 190 else 170 if f < 260 else f - 90)

    for start in (0, 20, 190, 260, 460):
        x, walks = int(place(max(start, 20))), start not in (0, 190)
        man = dict(vx=-0.2 * walks, count=4 if walks else 1, rate=7, flags=0)
        sc.sprite(start, 4, 12 + x, TOP - 1 + 128, 8, 12, **man)
        lantern = dict(vx=-0.2 * walks, count=2, rate=7 if walks else 9, flags=4)
        sc.sprite(start, 6, 12 + x - 9, TOP - 1 + 122, 12, 1, **lantern)


SIREN = 300.0, 530.0  # the wail's pitch, lowest and highest
SWEEP = 16 / 25.0, 16 / 11.0  # the band's steps a frame: a sweep in 0.5 s, in 0.22 s


def siren(C, a, b):
    """by frame the wail's height, 0-1"""
    pitch = np.pad(np.array(C['pitch'][a:b], float), 4, mode='edge')
    pitch = np.convolve(pitch, np.ones(9) / 9, mode='valid')
    low, high = SIREN
    return np.clip((pitch - low) / (high - low), 0, 1)


def alert_letters(sc, pic, wail):
    """group 0: a bright band on the letters' fronts, one letter after the other, then a pause; the
    edges stay. It sweeps over and over: level 0 counts up, faster as the wail rises"""
    letters = sorted(areas(pic, 7, 68, 44, 160, 92, 30), key=lambda area: min(x for x, _ in area))
    assert len(letters) == 5
    for cell in newpics.layers('alert')['face']:
        x, y = cell % 40 * 4, cell // 40 * 8
        pixels = {(u, v) for u in range(x, x + 4) for v in range(y, y + 8)}
        own = max(range(5), key=lambda k: len(pixels & set(letters[k])))
        sc.cell(0, 'c', cell, [1 if step * 6 // 16 == own else 7 for step in range(16)])
    sc.group(0, 0, 15, 0, 15)  # masked: a plain group's index is not
    sc.level(0, 0, 1)
    for f in range(0, sc.frames, 8):
        slope = int((SWEEP[0] + wail[f] * (SWEEP[1] - SWEEP[0])) * 256)
        sc.at(f, fx.SLOPE + 0, slope & 255, slope >> 8, min(8, sc.frames - f))


def horn(sc, pic):
    """group 3: the horn's mouth, the ellipse inside the bell's rim, flares as each sweep leaves it:
    purple to orange, orange to white"""
    mouth = pixels_by_cell(
        pic, lambda x, y, c: ((x - 55) / 11) ** 2 + ((y - 66) / 48) ** 2 <= 1 and c in WARM
    )
    flare = [0, 2, 2, 2, 1, 1, 1, 1] + [0] * 8  # warm steps by the band's level
    for cell, pixels in mouth.items():
        slots = {slot for _, _, _, slot in pixels}

        def rec(slot, c, level, slots=slots):
            return warmer(c, flare[level]) if slot in slots else c

        animate(sc, pic, cell, 3, rec)
    sc.group(3, 0, 15, 0, 15)


def alert_bars(sc, pic):
    """group 4: a light runs along the two striped bars with every sweep, on the upper one with the
    letters' band, on the lower one against it; the picture for it"""
    sc.group(4, 0, 15, 0, 15)
    for y0, y1, back in ((0, 48, False), (84, 117, True)):
        stripes = areas(pic, 8, 68, y0, 160, y1, 12)
        stripes.sort(key=lambda area: sum(x for x, _ in area) / len(area), reverse=back)
        for i, stripe in enumerate(stripes):
            at = round(16 * i / len(stripes))
            glow = [{0: 7, 1: 7, 2: 10, 3: 10}.get((step - at) & 15, 8) for step in range(16)]
            cells = shaped(sc, pic, (8,), lambda x, y, stripe=stripe: (x, y) in stripe)
            pic = light(sc, pic, 4, cells, lambda c, pixels, glow=glow: glow)
    return pic


def sound_waves(sc, wail):
    """sprites 0-2 in turn: an arc leaves the horn's rim as every second sweep starts and widens as
    it goes right over the letters, quicker when the wail is high"""
    sweep, last, count = 0.0, -99, 0
    left, top = 12 + 66 - 4, TOP + 66 - 20
    expanded = 3
    for f in range(sc.frames - 24):
        before = sweep
        sweep += SWEEP[0] + wail[f] * (SWEEP[1] - SWEEP[0])
        if sweep // 32 > before // 32 and f - last >= 12:
            look = {'vx': 1.1 + wail[f] * 0.8, 'count': 4, 'rate': 5, 'life': 20}
            sc.sprite(f, count % 3, left, top, 0, 15, flags=expanded, **look)
            count += 1
            last = f


def city_fires(sc, pic, kicks):
    """fire behind the skyline on these frames, at three places in turn (sprites 6 and 7 side by
    side): it swells, falls back, and cools from white to red. Its pictures"""
    imgs, still = [], newpics.index_of(pic)

    def sky(x, y):
        return x >= 160 or (y >= 112 and still[y, x] not in (4, 6, 8, 10))

    for x, y, size in FIRES:
        free = np.array([[not sky(x - 12 + u, y - 20 + v) for u in range(24)] for v in range(21)])
        left, right = zip(*(S.blast(size * grown, free) for grown in (0.78, 1)))
        imgs += [S.mc(im) for im in left + right]
    for i, k in enumerate(spaced(kicks, 26)):
        x, y, _ = FIRES[i % 3]
        for j in (0, 1):
            picture = 4 + 4 * (i % 3) + 2 * j
            look = {'count': 2, 'rate': 5, 'life': 15, 'flags': 4}
            sc.sprite(k, 6 + j, x + 12 * j, TOP - 1 + y - 20, picture, 1, **look)
        for f, core, edge in ((0, 1, 7), (4, 7, 8), (8, 8, 2), (12, 2, 9)):
            sc.colours(k + f, edge, 8)
            if f:
                sc.tint(k + f, 6, core)
                sc.tint(k + f, 7, core)
    return imgs


def alert(pic, C):
    """scene 4: ALERT, the air-raid siren. Its wail drives the light: as the pitch rises a bright
    band sweeps the letters left to right, faster, and the horn's mouth flares as each sweep leaves
    it; as it falls they slow (the pitch path, cues.py, followed in short slopes)"""
    a, b = span('alert')
    sc = fx.Scene('alert', b - a)
    wail = siren(C, a, b)
    alert_letters(sc, pic, wail)
    horn(sc, pic)
    pic = alert_bars(sc, pic)
    sound_waves(sc, wail)
    kicks = [k - a for k, strength in C['kicks'] if a <= k < b - 18 and strength >= 1.9]
    imgs = [S.hires(S.wave(k)) for k in range(4)] + city_fires(sc, pic, kicks)
    return sc, imgs, pic


# their feet's middle, behind the houses, and size
FIRES = ((101, 149, 11), (150, 141, 9), (118, 146, 10))


BEAM_X = 118  # the control room's beam
BEAM_INK = {4: [3, 1, 3, 14], 14: [1, 1, 1, 3], 15: [1, 1, 1, 1], 6: [14, 3, 14, 4]}
RING_INK = {6: 14, 14: 1, 15: 1}


def beam_pulses(sc, pic):
    """groups 0 and 1, every other column: a pulse of light climbs the beam's glow with its level"""
    glow = pixels_by_cell(pic, lambda x, y, c: abs(x - BEAM_X) < 6 and y < 132 and c in BEAM_INK)
    for g in (0, 1):
        for cell, pixels in glow.items():
            if cell % 40 % 2 != g:
                continue
            height = float(np.mean([(132 - y) / 132.0 for _, y, _, _ in pixels]))
            slots = {slot for _, _, _, slot in pixels}

            def rec(slot, c, level, slots=slots, height=height):
                if slot not in slots or level == 0:
                    return c
                behind = int((level / 14.0 * 1.25 - height) * 14)
                return BEAM_INK[c][behind] if 0 <= behind < 4 else c

            animate(sc, pic, cell, g, rec)


def ring_lamps(sc, pic):
    """group 4: the lamps on the ring, the orange marks on its arc, chase round"""
    sc.group(4, 4, 3, 4, 3)
    marks = pixels_by_cell(pic, lambda x, y, c: 50 <= y < 66 and x >= 80 and c in (8, 10))
    for cell, pixels in marks.items():
        phase = cell % 40 // 2 & 3
        slots = {slot for _, _, _, slot in pixels}

        def rec(slot, c, level, slots=slots, phase=phase):
            lit = slot in slots and (level + phase) & 3 == 0
            return {8: 7, 2: 10, 10: 7}[c] if lit else c

        animate(sc, pic, cell, 4, rec)
    sc.run(4, 0.2)


def red_alert(sc, pic, kicks):
    """group 5 on level 5: the lit wall panels pulse red on these frames"""
    panels = pixels_by_cell(pic, lambda x, y, c: x < 80 and y < 140 and c == 7)
    for cell, pixels in unowned(sc, panels).items():
        slots = {slot for _, _, _, slot in pixels}

        def rec(slot, c, level, slots=slots):
            return c if slot not in slots or level < 4 else 2 if level < 9 else 10

        animate(sc, pic, cell, 5, rec)
    for k in spaced(kicks, 16):
        sc.ramp(k, 5, 15, 1, 21)  # down to 1: its rounding must not take it below 0
        sc.level(k + 22, 5, 0)


def ring_wave(sc, pic, kicks):
    """group 6 on level 6: as a pulse passes the big ring, on these frames, a wave of light runs out
    through its metal, along both rims to the sides of the picture; the picture for it"""

    def wave(c, pixels):
        near = min(math.hypot((x - BEAM_X) / 46.0, (y - 78) / 36.0) for x, y in pixels)
        at = 1 + int(near * 9)
        if at < 13:
            return [RING_INK[c] if 0 <= level - at < 3 else c for level in range(16)]

    def ring(x, y):
        inside = math.hypot((x - BEAM_X) / 50.0, (y - 76) / 36.0) < 1
        return x >= 68 and y > 40 and abs(x - BEAM_X) >= 7 and inside

    pic = light(sc, pic, 6, shaped(sc, pic, RING_INK, ring), wave)
    for k in spaced(kicks, 28):
        sc.ramp(k + 6, 6, 1, 15, 18)
        sc.level(k + 25, 6, 0)
    return pic


def spaced(frames, least):
    """the frames in order, without those too close to the one before"""
    last = -99
    for k in sorted(frames):
        if k - last >= least:
            yield k
            last = k


def control(pic, C):
    """scene 3: the control room under fire. Pulses of light climb the beam on the lasers' zaps, and
    on the kicks where those pause; the two big hits (43.4 s, 47.0 s) flash and throw sparks; the
    boom (58.7 s) whites out, shakes, throws sparks, and the beam dies down with the falling sweep
    after it. The desk's instruments show the song"""
    a, b = span('control')
    n, boom = b - a, 2933 - a
    bigs = [2170 - a, 2348 - a]
    quiet = range(boom - 6, boom + 160)
    sc = fx.Scene('control', n)
    pic = desk(pic)
    beam_pulses(sc, pic)
    ring_lamps(sc, pic)
    imgs = [S.mc(S.spark(2)), S.mc(S.spark(1)), S.mc(S.spark(0))]
    zaps = [(z - a, d) for z, d in C['zaps'] if 0 <= z - a < n - 20]
    kicks = [(k - a, strength) for k, strength in C['kicks']]
    hits = [(k, d, True) for k, d in zaps]
    for (k, _), (following, _) in pairwise(zaps):
        between = range(k + 40, min(following - 20, boom - 40))
        hits += [(q, strength, False) for q, strength in kicks if q in between]
    hits = [hit for hit in sorted(hits) if hit[0] not in quiet]
    after = range(boom + 20, n - 24)
    strong = [k for k, strength in kicks if k in after and strength >= 1.5]
    red_alert(sc, pic, bigs + strong)
    waves = [k for k in [*(k for k, _, _ in hits), *bigs, boom] if k + 30 < n]
    pic = ring_wave(sc, pic, waves)

    # the pulses take turns; those on hard zaps shake the room
    strength_at = {}
    for k, strength, zap in hits:
        strength_at.setdefault(k, (strength, zap))
    for turn, k in enumerate(spaced(strength_at, 6)):
        strength, zap = strength_at[k]
        sc.ramp(k, turn % 2, 1, 15, 14)
        sc.level(k + 15, turn % 2, 0)
        if zap and strength >= 6:
            sc.shake(k, 2)
            sc.flash(k, 18)
    left = 12 + BEAM_X - 6
    for k in bigs:
        for g in (0, 1):
            sc.ramp(k, g, 1, 15, 14)
            sc.level(k + 15, g, 0)
        sc.flash(k, 10)
        sc.shake(k, 3)
        sc.burst(k, left, TOP + 100, 3, 0)
    for g in (0, 1):
        sc.ramp(boom, g, 1, 15, 14)
        sc.ramp(boom + 14, g, 15, 1, 150)
        sc.level(boom + 165, g, 0)
    sc.flash(boom, 0)
    sc.shake(boom, 3)
    sc.burst(boom, left, TOP + 136 - 10, 3, 0)
    sc.burst(boom + 14, left, TOP + 90, 3, 0)
    sc.colours(0, 7, 1)
    # a shock wave up through the picture on the three biggest. Level 7 for moves.desk: the beam
    # dying down
    sc.first = 2
    sc.waves, legs = surge(CONTROL_ZONE, ((5, 5), (4, 5), (2, 5)))
    for k in [*bigs, boom]:
        shock(sc, k, CONTROL_ZONE, legs)
    sc.level(boom, 7, 1)
    sc.level(boom + 160, 7, 0)
    moves.desk(sc, imgs, a)
    return sc, imgs, pic


def desk(pic):
    """the control room's picture for its instruments and particles: the scope's frame as wide as
    its four cells, both screens' ink cyan in colour RAM (the bars' tops yellow), their drawings out
    (the C64 draws them); and round the beam the sky's blue in pair 01, so that a particle can pass
    behind all else"""
    pairs, scr, col = pic[0].copy(), bytearray(pic[1]), bytearray(pic[2])
    for y in (145, 146, 157):
        pairs[y, 40] = pairs[y, 41]
        pairs[y, 55] = pairs[y, 54]
    pairs[147:157, 40:56] = 0
    pairs[147:156, 60:76] = 0
    for first, top in ((moves.SCOPE, 3), (moves.BARS, 7)):
        for i in range(4):
            for cell, ink in ((first + i, top), (first + i + 40, 3)):
                assert not (
                    pairs[cell // 40 * 8 : cell // 40 * 8 + 8, cell % 40 * 4 : cell % 40 * 4 + 4]
                    == 3
                ).any()
                col[cell] = ink
    for r in range(18):
        for q in range(24, 35):
            cell = r * 40 + q
            c = [0, scr[cell] >> 4, scr[cell] & 15, col[cell] & 15]
            k = c.index(6, 1) if 6 in c[1:] else 1
            if k > 1:
                at = pairs[r * 8 : r * 8 + 8, q * 4 : q * 4 + 4]
                one, other = at == 1, at == k
                at[one], at[other] = k, 1
                c[1], c[k] = c[k], c[1]
                scr[cell], col[cell] = c[1] << 4 | c[2], c[3]
    return (pairs, bytes(scr), bytes(col)) + tuple(pic[3:])


PLUMAGE_INK = {8: 10, 10: 7, 7: 1}
# what catches the fire's light: the clouds; the dome's rim (its panes keep their blue: whole cells
# of them would show)
CLOUD_INK = {4: [8, 10], 8: [10, 7], 2: [8], 14: [10, 7]}
RIM_INK = {1: [7], 15: [7]}


def plumage(sc, pic, rnd):
    """group 0: a pulse travels up the tail, then parts at the breast, a narrow streak a cell; the
    white core and the eye stay. The picture for it"""
    sc.group(0, 1, 7, 2, 8)

    def feathers(x, y, c):
        side = abs(x - 94)
        wing = side < 72 and y < 94 - 0.46 * side
        tail = 80 <= x < 117 and 66 <= y < 148
        return (wing or tail) and c in PLUMAGE_INK and not (side <= 9 and y < 48)

    for cell, pixels in pixels_by_cell(pic, feathers).items():
        y, x = divmod(cell, 40)
        tile = pic[0][y * 8 : y * 8 + 8, x * 4 : x * 4 + 4]
        streaks = [c for _, _, c, slot in pixels if 3 <= np.count_nonzero(tile == slot + 1) <= 13]
        if not streaks:
            continue
        colour = 7 if 7 in streaks else streaks[0]
        pic = pictures.recode(pic, cell, colour)
        x, y = x * 4 + 2, y * 8 + 4
        in_tail = y > 67 and 80 <= x < 117
        travel = (65 - y) * 0.75 if in_tail else abs(x - 94) + (65 - y) * 0.3
        phase = round(travel / 10)
        lit = [(v - phase) % 8 <= (v >> 3) for v in range(16)]
        sc.cell(0, 'c', cell, [PLUMAGE_INK[colour] if on else colour for on in lit])
    sc.run(1, 0.25)
    return pic


def blaze(sc, drums, shouts):
    """level 2, the heat: from embers (0) to a steady blaze, with a flare on each drum and on the
    shouts"""

    def steady(f):
        return 4 + int(7 * f / sc.frames)

    sc.level(0, 2, 2)
    for k, following in pairwise([*drums, sc.frames]):
        sc.ramp(k, 2, 15, steady(k), 20)
        if k + 20 < following:
            sc.level(k + 20, 2, steady(k))
    for k in shouts:
        sc.ramp(k, 2, 15, steady(k), 40)
        sc.shake(k, 3)
        sc.flash(k, 10)


def fire_light(sc, pic):
    """group 3 on the heat: the clouds and the dome's bright rim catch the fire's light. On each
    drum the glow spreads out from the bird and draws back, a little less far as the fire grows. The
    picture for it"""
    sc.group(3, 2)

    def rim(c, pixels):  # the dome's right side faces the bird
        return warm(RIM_INK[c], 5 + max(0, int(76 - middle(pixels)[0]) // 5), 3)(c)

    def cloud(c, pixels):
        def away(x, y):
            body, tail = math.hypot(x - 94, (y - 60) * 0.8), math.hypot(x - 100, (y - 120) * 0.8)
            return min(body, tail + 20)

        near = min(away(x, y) for x, y in pixels) / 6.5
        steps = CLOUD_INK[c][:1] if pixels[0][0] < 40 else CLOUD_INK[c]  # the far side blushes
        return warm(steps, max(5, int(near)), 4)(c) if near < 14 else None

    def dome(x, y):
        return 44 < x < 78 and math.hypot((x - 55) / 22, (y - 122) / 34) < 1 and y < 122

    def sky(x, y):
        return (x < 36 and 48 <= y < 136) or (x >= 112 and y >= 60)

    pic = light(sc, pic, 3, shaped(sc, pic, RIM_INK, dome), rim)
    return light(sc, pic, 3, shaped(sc, pic, CLOUD_INK, sky), cloud)


def kicked_embers(sc, kicks, rnd):
    """sprites 0-3 in turn: up off the bird on the kicks, two on a strong one, each on its own
    drift"""
    n = 0
    for k, strength in kicks:
        for _ in range(2 if strength >= 3.0 else 1):
            side = rnd.choice((-1, 1))
            x = 12 + 95 + side * (8 + rnd.randrange(14)) - 6  # in the fire: not over the dome
            y = TOP + 64 + rnd.randrange(50) - 10
            drift = {'vx': side * rnd.uniform(0.1, 0.35), 'vy': -rnd.uniform(0.6, 1.2), 'g': -0.02}
            look = {'count': 4, 'rate': 4, 'life': 36 + rnd.randrange(12), 'flags': 4 | 2}
            sc.sprite(k, n, x, y, 0, (1, 7, 1, 10)[n], **drift, **look)
            n = (n + 1) & 3


def phoenix(pic, C):
    """scene 5: the phoenix rises with the guitars. Its fire flickers and grows through the scene
    and flares on the drums, embers fly up off it on the kicks"""
    a, b = span('phoenix')
    sc = fx.Scene('phoenix', b - a)
    rnd = random.Random(21)
    pic = plumage(sc, pic, rnd)
    beats = [(k - a, strength) for k, strength in C['kicks'] if a <= k < b - 8]
    beats += [(k - a, 0.0) for k, _ in C['snares'] if a <= k < b - 8]
    beats.sort()
    drums = list(spaced([k for k, _ in beats], 8))
    strength = {k: strength for k, strength in reversed(beats)}
    blaze(sc, drums, [k - a for k in C['shouts'] if a <= k < b - 8])
    pic = fire_light(sc, pic)
    imgs = [S.mc(S.ember(i)) for i in range(4)]
    kicked_embers(sc, [(k, strength[k]) for k in drums if strength[k] >= 1.5], rnd)
    sc.colours(0, 1, 2)
    moves.embers(sc, imgs)  # the air shimmers, four more embers sway up
    return sc, imgs, pic


PATH_INK = {1: [1, 15, 1, 1], 15: [15, 1, 15, 15]}
# the burning boat's light on the water by its heat, 0-3: the strokes that are there take its colour
FIRE_INK = [
    {},
    {14: 2, 15: 8, 1: 10},
    {6: 2, 14: 8, 15: 10, 1: 7},
    {6: 8, 14: 10, 15: 7, 1: 7},
]
FIRE_CELLS = {40 * row + column for row in range(12, 16) for column in range(10, 20)}
DARK_WINDOW = {7: 9, 8: 9, 10: 8, 13: 5, 1: 12, 15: 11}


def fire_ink(cell, c, heat):
    """a colour of the water in the burning boat's light: the further out the hotter it is"""
    row, column = divmod(cell, 40)
    far = abs(column * 4 + 2 - BOAT_X) - (row - 12) * 2 + 3 * (row == 12)
    return FIRE_INK[heat].get(c, c) if far < (0, 7, 10, 14)[heat] else c


def moonlit_sea(sc, pic):
    """the moon's path (group 3): its glints shimmer on level 5's clock, all together, as a phase a
    cell would show the cells. The fire's light (level 6, 0-3 in its high byte) goes over them, and
    over the water beside the path"""
    path = pixels_by_cell(
        pic,
        lambda x, y, c: newpics.HORIZON <= y < 136 and 56 <= x < 96 and c in PATH_INK,
    )
    sc.group(3, 5, 12)
    sc.group(7, 5, 12, 6, 3)
    for cell, pixels in path.items():
        slots = {slot for _, _, _, slot in pixels}
        by_fire = cell in FIRE_CELLS

        def rec(slot, c, level, slots=slots, cell=cell, by_fire=by_fire):
            glint = PATH_INK[c][level >> 2 & 3] if slot in slots and c in PATH_INK else c
            return fire_ink(cell, c, level & 3) if by_fire and level & 3 else glint

        animate(sc, pic, cell, 7 if by_fire else 3, rec)
    sc.group(6, 6, 3)
    water = pixels_by_cell(
        pic, lambda x, y, c: 98 <= y < 128 and 40 <= x < 80 and c in (6, 14, 15, 1)
    )
    for cell in unowned(sc, water):
        if cell in FIRE_CELLS:
            animate(
                sc, pic, cell, 6, lambda slot, c, level, cell=cell: fire_ink(cell, c, level & 3)
            )
    sc.run(5, 0.25)


def blackout(sc, pic, kicks):
    """group 4: the windows go dark one after the other, each at its own level, on strong kicks"""
    rnd = random.Random(7)
    windows = pixels_by_cell(pic, lambda x, y, c: y >= 138 and c in (7, 8, 10, 13))
    for cell, pixels in windows.items():
        dark = rnd.randrange(2, 15, 2)  # even levels: half the tables
        slots = {slot for _, _, _, slot in pixels}

        def rec(slot, c, level, slots=slots, dark=dark):
            return DARK_WINDOW.get(c, c) if slot in slots and level >= dark else c

        animate(sc, pic, cell, 4, rec)
    strong = [k for k, strength in kicks if k < sc.frames - 200 and strength >= 1.6]
    for i, k in enumerate(spaced(strong, 6)):
        sc.level(k, 4, min(15, i + 1))
    sc.level(sc.frames - 190, 4, 15)


def patrol(sc, jet):
    """the lamps' beams until the jet comes: twelve sweeps on the left against nine on the right,
    with turns of their own; then they follow it through the two short arcs that they can reach. The
    right one meets it at x = 268, the left one picks it up at x = 80"""
    sweeps = ((12, (4, 27, 6, 30, 1, 24, 5, 28)), (9, (27, 3, 26, 2, 25, 5, 28, 5)))
    at = []
    for lamp, (count, targets) in enumerate(sweeps):
        for i in range(count):
            begin, end = round(i * jet / count), round((i + 1) * jet / count)
            start, to = (targets[k % len(targets)] for k in (i, i + 1))
            glide(sc, lamp, begin, end - begin, start, to, set_start=i == 0, rest=3)
        at.append(to)
    glide(sc, 1, jet, 38, at[1], 30)
    glide(sc, 1, jet + 38, 12, 30, 1)
    glide(sc, 0, jet, 100, at[0], 30)
    glide(sc, 0, jet + 100, 11, 30, 1)
    glide(sc, 1, jet + 50, 100, 1, 24, set_start=False)
    glide(sc, 0, jet + 111, 39, 1, 15, set_start=False)


def watch(pic, C):
    """scene 1. Two roof lamps patrol over the blackout, a patrol boat crosses the moon's path. It
    fires at the jet that comes; the jet drops its bomb over the moon, the lamps swing after it, and
    on the song's biggest shot the boat is hit, on the next kick it blows up; it burns and sinks"""
    import searchlights

    a, b = span('watch')
    n = b - a
    jet = n - 150
    pic = searchlights.starry(pic)
    sc = fx.Scene('watch', n)
    bo = moves.boat_labels()
    up = {n: tuple(bo[f'bo_{v}{n}'] + 1 for v in 'uvw') for n in (4, 5)}
    lamps_first = f'bo_do jsr bo_lamps\n lda split_line\n beq +\n jsr ${bo["bo_up"]:04x}\n+ rts\n'
    sc.overlay = lamps_first + 'bo_lamps' + searchlights.assembly(up)
    sc.overlay_near = True
    sc.fixed = searchlights.FIXED
    for lamp in range(2):
        sc.group(lamp, lamp, 31)
    for lamp, cell, table in newpics.layers('watch')['spill']:
        sc.cell(lamp, 'c', cell, table)
    moonlit_sea(sc, pic)
    blackout(sc, pic, [(k - a, strength) for k, strength in C['kicks'] if a <= k < b])
    imgs = [S.hires(S.jet()), S.hires(S.wake(0)), S.hires(S.wake(1))]
    imgs += [None] * 21 + [S.hires(S.boat())]
    # the jet (sprite 6) flies far behind the beams (sprites 0-5); its underside catches the light
    # of the lenses between the zaps
    sc.sprite(jet, 6, 190, TOP + newpics.MOON[1] - 16, 0, 0, vx=-1.45, vy=0.15, flags=1)
    sc.level(jet + 31, 3, 1)
    sc.level(jet + 48, 3, 0)
    patrol(sc, jet)
    # a PAL line has no X positions 504-511: it skips them, to leave at the left edge smoothly
    sc.move(jet + 131, 6, -5.45, 0.15)
    sc.move(jet + 132, 6, -1.45, 0.15)
    sc.off(n - 2, 6)

    def swell_at(y, phase):
        return 1.5 + 1.5 * math.sin((y - 98) * 0.75 - 2 * math.pi * phase) * min(1, (y - 96) / 6)

    # the sea moves: five pairs of lines, a swell of 0.8 s
    sc.waves = swell(pairs_between(*SEA1), 13, swell_at)
    sc.ripple(0, *SEA1, step=5, hold=3, n=13, again=13)
    boat(sc, n, jet, [z - a for z, _ in C['zaps'] if a <= z < b])
    sc.colours(0, *searchlights.METAL)
    return sc, imgs, pic


BOAT_X = 59.5  # where the boat is hit: the jet is over it then


def boat(sc, n, j, zaps):
    """the patrol boat's part (moves.boat has its code). j: the frame the jet comes; zaps: the
    song's shots"""
    drop, hit = zaps[3], zaps[4]
    blow = hit + 9  # the kick after it
    y0 = TOP - 1

    def P(i):
        return 0xE4 + fx.place(i) & 255

    OWN = P(moves.LAMP)  # sprite 7's place once the boat has gone further down
    sc.store = [
        S.hires(im)
        for im in (
            S.muzzle(),
            S.tracer(),
            S.bomb(),
            *(S.wreck(k) for k in range(4)),
            *(S.fireball(k) for k in range(5)),
        )
    ]
    sc.store += [S.mc(S.smoke(k)) for k in range(4)] + [S.hires(S.flames(k)) for k in range(4)]
    MUZZLE, TRACER, BOMB, WRECK, BALL, SMOKE, FLAMES = 0, 1, 2, 3, 7, 12, 16
    # its cruise, right to left (sprite 6, the wake 7; a fat pixel in 8.5 frames, whole ones where
    # they start again)
    for f0, x in ((0, 140), (247, 111), (494, 82)):
        sc.sprite(f0, 6, x, y0 + 87, moves.HULL, 0, vx=-30 / 256, flags=0)
        sc.sprite(f0, 7, x, y0 + 87, moves.WAKE, 15, vx=-30 / 256, count=2, rate=25, flags=0)
    put = moves.boat(sc, zaps[0])
    first = zaps[0]
    sc.off(first, 6)
    sc.off(first, 7)
    sc.poke(first, moves.SPLIT_LINE, moves.SPLIT)
    # it fires on the first shots
    for z in zaps[:3]:
        x = 12 + BOAT_X - 6 + 30 / 256 * (hit - z)
        sc.copy(z, MUZZLE, OWN)
        sc.sprite(z, 7, x + 7, y0 + 88, moves.LAMP, 1, life=4, flags=0)
        sc.copy(z + 3, TRACER, OWN)
        sc.sprite(z + 3, 7, x + 8, y0 + 80, moves.LAMP, 7, vx=4, vy=-1.45 * 2, life=14, flags=0)
    # the bomb: from under the jet's middle, with the jet's own speed and a fall, onto the deck
    x = 190 - 1.45 * (drop - j)
    sc.copy(drop, BOMB, OWN)
    sc.sprite(
        drop, 7, x + 10, y0 + 71, moves.LAMP, 0, vx=-1.45, g=29 / 256, life=hit - drop + 1, flags=0
    )
    # the hit (sprite 4 the wreck, 5 the fire's heart, 7 the fire; two pictures' places in turn)
    A, B, W = OWN, P(moves.WAKE), P(moves.HULL)
    left = 24 + 2 * 60 - 24
    sc.copy(hit, BALL, A)
    sc.copy(hit + 2, WRECK, W)
    for name, v in (
        ('go', 0), ('x4', left + 11), ('x5', left), ('y5', y0 + 70), ('p5', A), ('c5', 1),
        ('e5', 0x20), ('e6', 0x20),
    ):  # fmt: skip
        sc.poke(hit, put[name], v)
    sc.sprite(hit, 7, 60, y0 + 68, moves.LAMP, 7, life=blow + 24 - hit, flags=3)
    ptr7 = 0x7FFF
    sc.copy(hit + 1, BALL + 1, B)
    sc.poke(hit + 1, ptr7, B)
    sc.poke(hit + 3, put['p5'], B)
    sc.copy(hit + 3, BALL + 2, A)
    sc.poke(hit + 3, ptr7, A)
    sc.tint(blow, 7, 1)  # the magazine goes up
    sc.move(blow, 7, 0, -0.22)
    sc.poke(blow + 2, put['p5'], A)
    sc.copy(blow + 2, BALL + 3, B)
    sc.poke(blow + 2, ptr7, B)
    sc.tint(blow + 2, 7, 7)
    sc.tint(blow + 5, 7, 8)
    sc.poke(blow + 7, put['c5'], 7)
    sc.poke(blow + 13, put['y5'], 0)
    sc.copy(blow + 13, BALL + 4, A)
    sc.poke(blow + 13, ptr7, A)
    sc.tint(blow + 13, 7, 2)
    sc.tint(blow + 18, 7, 11)
    # it burns and sinks
    burn = blow + 24
    for i, f in enumerate(range(burn, n - 1, 5)):
        sc.copy(f, SMOKE + (i & 3), A)
        sc.copy(f + 1, FLAMES + (i & 3), B)  # a picture a frame
    sc.sprite(burn, 7, 66, y0 + 63, moves.LAMP, 8, flags=4 | 2)
    for name, v in (('p5', B), ('c5', 7), ('e5', 0), ('e6', 0), ('x5', left + 18), ('y5', y0 + 92)):
        sc.poke(burn + 1, put[name], v)
    for k, f in ((1, hit + 16), (2, hit + 30), (3, hit + 45)):
        sc.copy(f, WRECK + k, W)
    # the light: a flash of the sky, on the water, on the jet's belly
    sc.flash(hit, 14)
    sc.flash(blow, 12)
    sc.shake(blow, 2)
    for f, c in ((hit, 2), (hit + 2, 0), (blow, 8), (blow + 2, 2), (blow + 4, 0)):
        sc.poke(f, put['sky'], c)
    for f, c in ((hit, 8), (hit + 2, 2), (blow, 8), (blow + 4, 2), (blow + 15, 0)):
        sc.tint(f, 6, c)
    for f, h in ((hit, 3), (hit + 3, 2), (blow, 3), (blow + 9, 2)):
        sc.level(f, 6, h)
    rnd = random.Random(4)
    for f in range(burn + 6, n - 4, 7):
        sc.level(f, 6, 2 if rnd.random() < 0.5 else 1)


def glide(sc, n, f, frames, start, end, set_start=True, rest=0):
    """Ease each turn without lingering at the stops. The outer quarters of
    the time each cover a sixth of the travel. Consecutive glides can retain
    their fractional position by setting set_start=False. The last rest frames it
    stands still, so the picture it turns at is not there for a single frame."""
    q = frames // 4
    a, b = start + (end - start) / 6.0, end - (end - start) / 6.0

    def lv(v):
        return int(round(v * 256))

    for f0, n0, v0, v1 in (
        (f, q, start, a),
        (f + q, frames - 2 * q, a, b),
        (f + frames - q, q - rest, b, end),
    ):
        slope = int(round((lv(v1) - lv(v0)) / max(1, n0)))
        sc.at(
            f0,
            fx.LEVEL + n,
            lv(v0) >> 8,
            fx.SLOPE + n,
            slope & 255,
            (slope >> 8) & 255,
            min(255, n0),
        ) if f0 == f and set_start else sc.at(
            f0, fx.SLOPE + n, slope & 255, (slope >> 8) & 255, min(255, n0)
        )


TRAIL_W = 3.0  # the afterburners: fire this near a trail's line, in pixels


def climax(pic, C):
    """scene 7, the last: the hero's jets at dusk, the enemy ship exploding in front of the setting
    sun. The afterburners flicker and flare on the kicks; tracer pulses run from the jet to the ship
    on the snares; the explosion grows, flares and throws sparks on the big hits; the sun's
    reflection shimmers on the sea and glints on the jets' canopies. On the strongest kick (112.9 s)
    the ship blows apart: sparks, a white flash, a shake, then the fire cools"""
    a, b = span('climax')
    n = b - a
    sc = fx.Scene('climax', n)
    pic, wings = formation(pic)
    rnd = random.Random(31)
    kicks = sorted((k - a, st) for k, st in C['kicks'] if a <= k < b)
    snares = sorted((k - a, st) for k, st in C['snares'] if a <= k < b)
    meet = max(kicks, key=lambda ks: ks[1])[0]  # the strongest kick
    sc.run(9, 0.5)  # the clock of everything that flickers
    climax_fires(sc, pic, rnd)
    trace_shots(sc, pic, newpics.layers('climax')['tracers'], (3, 8))
    climax_reflection(sc, pic, rnd)
    pic = climax_flares(sc, pic)
    sc.first = 4  # sprites 0-3 are the wingmen
    climax_timing(sc, kicks, snares, meet)
    # the finale: the ship blows apart
    sc.ramp(meet, 6, 15, 1, n - meet - 2)
    sc.level(meet, 13, 15)
    sc.ramp(meet, 2, 15, 6, 30)
    sc.flash(meet, 0)
    sc.flash(meet + 7, 0)
    sc.shake(meet, 3)
    imgs = [S.mc(S.spark(k)) for k in (2, 1, 0)] + [S.hires(S.star(k)) for k in range(4)]
    climax_glints(sc, snares, meet)
    climax_far_lights(sc, pic, rnd)
    climax_sea(sc, meet)
    sc.colours(0, 7, 8)
    moves.wingmen(sc, imgs, *wings, meet + 10)
    the_end(sc, imgs, pic, meet)
    return sc, imgs, pic


def near_trail(x, y):
    """on one of the jets' exhaust trails, not the lit clouds or the jets' orange stripes"""
    for (x0, y0), (x1, y1) in newpics.FLAME_SEGS:
        dx, dy = (x1 - x0) * 2.0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * 2.0 * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
        if math.hypot((x - x0) * 2.0 - dx * t, y - y0 - dy * t) < TRAIL_W * 2:
            return True
    return False


def climax_fires(sc, pic, rnd):
    """the afterburners' trails (group 0, their heat level 2) and the explosion (group 4, on level
    13: level 6's heat, until the ship is gone)"""
    bx, by = newpics.BLAST

    def at_nozzle(x, y):
        nozzles = newpics.FLAMES + newpics.WING_FLAMES
        return any(math.hypot((x - u) * 2.0, y - v) < 12 for u, v in nozzles)

    def in_blast(x, y, c):  # the sun's own white would flicker in blocks
        fiery = c in (7, 2) or c == 1 and newpics.sun_e(x, y) > 1.05
        return fiery and math.hypot((x - bx) * 2.0, y - by) < 34

    sc.group(0, 9, 3, 2, 12)  # the index: flicker & 3 | heat & 12
    sc.group(4, 9, 3, 13, 12)
    trails = pixels_by_cell(pic, lambda x, y, c: c in (1, 7, 10, 8) and near_trail(x, y))
    flicker(sc, pic, 0, trails, rnd, at_nozzle)
    flicker(sc, pic, 4, pixels_by_cell(pic, in_blast), rnd, lambda x, y: True)


def flicker(sc, pic, group, cells, rnd, hot):
    """fire in the cells: a flame tongue flickers as one. Yellow, and white where it is drawn, only
    at the hot parts; else from red to light red"""
    brightest = {cell: max({c for _, _, c, _ in px}, key=RAMP.index) for cell, px in cells.items()}
    tongues = together(pic, brightest)
    for cell, px in cells.items():
        rnd.randrange(4)  # not used: the draws after it must stay the same
        tongue = tongues[cell][0]
        phase = random.Random(tongue).randrange(4)
        slots = {s for _, _, _, s in px}
        cap = 4 if hot(np.mean([p[0] for p in px]), np.mean([p[1] for p in px])) else 2

        def colour(slot, c, L, slots=slots, phase=phase, cap=cap, steps=FLICKER[tongue & 1]):
            if slot not in slots or c not in RAMP:
                return c
            step = max(-1, min(1, steps[(L + phase) & 3] + (L >> 2) - 1))
            top = max(min(cap, 4 if c == 1 else 3), RAMP.index(c))
            return RAMP[max(0, min(top, RAMP.index(c) + step))]

        animate(sc, pic, cell, group, colour)


def climax_reflection(sc, pic, rnd):
    """the sun's streaks on the sea shimmer all together (group 7, on the clock)"""
    shimmer = {10: [10, 10, 1, 10], 1: [1, 1, 10, 1]}
    sea = pixels_by_cell(pic, lambda x, y, c: y >= newpics.SEA and 100 <= x < 150 and c in shimmer)
    sc.group(7, 9, 12)
    for cell, px in sea.items():
        rnd.randrange(4)  # not used: the draws after it must stay the same
        slots = {s for _, _, _, s in px}

        def colour(slot, c, L, slots=slots):
            return shimmer[c][(L >> 2) & 3] if slot in slots and c in shimmer else c

        animate(sc, pic, cell, 7, colour)


def climax_flares(sc, pic):
    """the clouds all over the sky and the hero's cockpit catch each blast (group 11, on its heat)"""
    bx, by = newpics.BLAST
    sc.group(11, 6)
    clouds = {4: [10, 7], 8: [10, 7], 6: [4, 10]}
    metal = {15: [7], 1: [7], 14: [10, 7]}

    def flare(c, px):
        if c in metal:
            return warm(metal[c], 11)(c)
        at = 8 + int(min(math.hypot((x - bx) * 1.1, y - by) for x, y in px) / 13)
        steps = clouds[c] if len(px) < 400 else clouds[c][:1]  # a broad band only blushes
        return warm(steps, at, 3)(c) if at < 14 else None

    sky = shaped(sc, pic, (4, 8), lambda x, y: y < 134 and newpics.sun_e(x, y) > 1.05)
    pic = light(sc, pic, 11, sky, flare)
    cockpit = shaped(sc, pic, metal, lambda x, y: 62 <= x < 96 and 72 <= y < 94)
    return light(sc, pic, 11, cockpit, flare)


def climax_timing(sc, kicks, snares, meet):
    """until the ship is hit: the flames' and the fire's heat rises; the afterburners flare on the
    kicks, the explosion flares and throws sparks on the big hits, tracer pulses run on the snares"""

    def base(f):
        return 4 + int(6 * min(f, meet) / meet)

    sc.level(0, 2, 6)
    sc.level(0, 6, 4)
    sc.level(0, 13, 4)
    last = -99
    for k, _ in kicks:
        if k - last >= 8 and k < sc.frames - 4:
            sc.ramp(k, 2, 15, base(k), 16)
            last = k
    big = [k for k, st in kicks if st >= 3.0] + [k for k, st in snares if st >= 5.0]
    last = -99
    for k in sorted(big):
        if k - last >= 20 and k < meet - 10:
            sc.ramp(k, 6, 15, base(k), 22)
            sc.ramp(k, 13, 15, base(k), 22)
            sc.burst(k, 12 + newpics.BLAST[0], TOP + newpics.BLAST[1], 3, 0)
            last = k
    group, last = 3, -99
    for k, st in snares:
        if st >= 2.0 and k - last >= 10 and k < meet - 6:
            sc.ramp(k, group, 0, SHOT, 13)
            group = 11 - group
            last = k


def climax_glints(sc, snares, meet):
    """the sun glints on the canopies on every other snare, the hero's and the wingmen's in turn
    (sprites 5 and 6: the bursts take the slots in turn, and now and then one cuts a glint short)"""
    canopies = ((75, 82, True), (37, 62, False), (75, 82, True), (28, 79, False))
    for i, (k, _) in enumerate(snares[::2]):
        if k + 14 < sc.frames and k < meet - 14:
            x, y, big = canopies[i % 4]
            at = (12 + x - 12, TOP + y - 20) if big else (12 + x - 6, TOP + y - 10)
            sc.sprite(k, 5 + (i & 1), *at, 3, 1, count=4, rate=3, life=12, flags=3 * big)


def climax_far_lights(sc, pic, rnd):
    """the far city's lights and some of the stars twinkle (group 10, on level 10), in four phases:
    the cells share tables"""
    cells = pixels_by_cell(
        pic, lambda x, y, c: x < 55 and y >= 115 and c in (7, 10) or y < 9 and c == 14
    )
    for cell, px in unowned(sc, cells).items():
        phase = 4 * rnd.randrange(4)
        slots = {s for _, _, _, s in px}

        def colour(slot, c, L, slots=slots, phase=phase):
            d = (L - phase) & 15
            return c if slot not in slots or d > 1 else 1 if d == 0 else brighter(c, 1)

        animate(sc, pic, cell, 10, colour)
    sc.group(10, 10, 15, 10, 15)  # masked: the level runs on
    sc.run(10, 0.4)
    sc.apart = 10


def climax_sea(sc, meet):
    """the sea moves: five pairs of lines. When the ship goes, a shock wave takes their place for a
    moment"""
    sea = swell(
        pairs_between(*SEA7), 14, lambda y, p: 1 + math.sin((y - 144) * 0.8 - 2 * math.pi * p)
    )
    waves, legs = surge(CLIMAX_ZONE, ((5, 4), (4, 5), (2, 4)))
    sc.waves = sea + waves
    sc.ripple(0, *SEA7, step=5, hold=3, n=14, again=14)
    shock(sc, meet, CLIMAX_ZONE, [(len(sea) + at, frames) for at, frames in legs])
    sc.ripple(meet + 13, *SEA7, step=5, hold=3, n=14, again=14)


def inks(pic):
    return newpics.index_of(pic)


def formation(pic):
    """the climax without the two wingmen, who fly by themselves: (the picture, (their four sprites,
    two each side by side, multicolour, and each one's place as the VIC's)"""
    old = inks(pic)
    shade = {0: 2, 1: 1, 7: 1, 15: 3, 10: 3, 8: 3, 2: 3, 14: 3}  # black, yellow, orange
    pics, places = [], []
    for x, y, h in ((19, 51, 15), (13, 69, 15)):
        img = np.zeros((21, 24), np.uint8)
        img[:h] = np.vectorize(lambda c: shade.get(c, 0))(old[y : y + h, x : x + 24])
        pics += [S.mc(img[:, :12]), S.mc(img[:, 12:])]
        places.append((24 + 2 * x, TOP - 1 + y))
    new = old.copy()
    for x0, y0, x1, y1 in ((8, 50, 45, 67), (8, 69, 38, 84)):
        box = new[y0:y1, x0:x1]
        box[~np.isin(box, (4, 6))] = 6
    pairs, scr, col = pic[0].copy(), bytearray(pic[1]), bytearray(pic[2])
    for cell, code, c in repaint(pic, old, new):
        pairs[cell // 40 * 8 : cell // 40 * 8 + 8, cell % 40 * 4 : cell % 40 * 4 + 4] = code
        scr[cell], col[cell] = c[0] << 4 | c[1], c[2]
    return (pairs, bytes(scr), bytes(col)) + tuple(pic[3:]), (pics, places)


def repaint(pic, old, new, free=()):
    """the cells whose inks change from old to new: (cell, its 8 x 4 pairs, its three inks). An ink
    the cell has keeps its place; one it has no more makes room; a place without a use gets the
    cell's commonest ink. free: the cells that may choose their places anew"""
    for cell in range(800):
        r, q = divmod(cell, 40)
        box = np.s_[r * 8 : r * 8 + 8, q * 4 : q * 4 + 4]
        if (old[box] == new[box]).all():
            continue
        have = slots(pic, cell)
        n = np.bincount(new[box].ravel(), minlength=16)
        n[0] = 0
        want = [int(v) for v in np.argsort(-n) if n[v]]
        assert len(want) <= 3, (cell, want)
        place = {} if cell in free else {v: have.index(v) for v in want if v in have}
        left = [i for i in range(3) if i not in place.values()]
        for v in want:
            if v not in place:
                place[v] = left.pop(0)
        out = [want[0] if want else 0] * 3
        if cell not in free:  # a place that is not needed keeps its ink
            out = [v if i in left else w for i, (v, w) in enumerate(zip(have, out))]
        for v, i in place.items():
            out[i] = v
        code = np.zeros((8, 4), np.uint8)
        for v, i in place.items():
            code[new[box] == v] = i + 1
        yield cell, code, out


CLIMAX_ZONE = (TOP + 42, TOP + 92)


def the_end(sc, imgs, pic, meet):
    """the ship blows apart: under the flashes and the fire that flies out (sprites 4-7) the picture
    loses it, cell by cell from the middle out: the whole sun, the sky; then torn pieces of it fall.
    All of it waits in the other buffer, which has no picture to come any more"""
    old = inks(pic)
    new = old.copy()
    for y in range(38, 92):
        for x in range(82, 156):
            if newpics.sun_e(x, y) < 1:
                new[y, x] = 1
            elif old[y, x] not in (4, 6):
                new[y, x] = old[y, x - 44] if old[y, x - 44] in (4, 6) else 6
    new[74:92, 82:96] = old[74:92, 82:96]  # the hero's nose stays
    tip = new[31:38, 139:150]  # the fire's tip goes too
    tip[np.isin(tip, (2, 8))] = 6
    for y in range(66, 82):  # nor the shot that hit it
        for x in range(70, 118):
            if old[y, x] in (7, 8, 9) and newpics.sun_e(x, y) >= 1 and (y < 78 or x > 92):
                new[y, x] = 6
    fire = {c for g, _, c, _ in sc.cells if g == 4}
    changed = sorted(
        repaint(pic, old, new, fire),
        key=lambda c: math.hypot((c[0] % 40 * 4 + 2 - 124) * 2, c[0] // 40 * 8 + 4 - 64),
    )
    gone = meet + 5
    sc.level(gone, 13, 0)
    sc.level(gone + 1, 12, 1)
    # the fire's own cells take the new inks as its heat drops to nothing (group 4, index 0-3), the
    # others that need one a frame later (group 12)
    cells = {(k, c): t for g, k, c, t in sc.cells if g == 4}
    sc.cells = [c for c in sc.cells if c[0] != 4]
    for cell, _, c in changed:
        now = slots(pic, cell)
        for kind, v, was in (('s', c[0] << 4 | c[1], now[0] << 4 | now[1]), ('c', c[2], now[2])):
            if cell in fire:
                cells[kind, cell] = bytes([v] * 4) + bytes(
                    cells.get((kind, cell), bytes([was] * 16))[4:]
                )
            elif v != was:
                sc.cell(12, kind, cell, [v] * 16, before=was)
    sc.cells += [(4, k, c, t) for (k, c), t in cells.items()]

    def pack(code):
        return bytes(int(p[0]) << 6 | int(p[1]) << 4 | int(p[2]) << 2 | int(p[3]) for p in code)

    sc.patches = [(cell, pack(code)) for cell, code, _ in changed]
    sc.patches_at = 0xE000
    for f in range(0, len(changed), 9):
        sc.patch(gone + f // 9, min(9, len(changed) - f))
    # the blast, ten steps of two frames; then the pieces, a picture every three frames
    imgs += [None] * (32 - len(imgs))
    steps = [S.blast_ring(i) for i in range(10)]
    for s in range(4):
        imgs += [S.hires(st[s]) for st in steps]
    t0 = 20
    for i in range(4):
        imgs += [S.mc(S.debris(i, t0 + 3 * k + 1)) for k in range(18)]
    for s in range(4):
        sc.sprite(
            meet + 1,
            4 + s,
            112 + 24 * (s & 1),
            TOP - 1 + 23 + 42 * (s >> 1),
            32 + 10 * s,
            1,
            count=10,
            rate=2,
            life=20,
            flags=3,
        )
        for t, c in ((3, 7), (8, 10), (11, 8), (15, 2)):
            sc.tint(meet + 1 + t, 4 + s, c)
        _, x, y, vx, vy, _ = S.PIECES[s]
        sc.sprite(
            meet + 1 + t0,
            4 + s,
            12 + x + vx * t0 - 6,
            TOP - 1 + y + vy * t0 + S.FALL * t0 * t0 - 10,
            72 + 18 * s,
            0,
            vx=vx,
            vy=vy + 2 * S.FALL * t0,
            g=2 * S.FALL,
            count=18,
            rate=3,
            life=54,
            flags=4,
        )

    def data(c, d):
        return bytes([0x5FFE + 8 * c & 255, 0x5FFE + 8 * c >> 8]) + d

    sc.extra = [
        (0x4000, b''.join(imgs[32:]), 'sprites'),
        (sc.patches_at, b''.join(data(*p) for p in sc.patches), 'patches'),
        (0xC400, bytes(4), 'none'),
    ]
    sc.extra_by = meet + 1  # the first frame that needs it


def empty(k):
    def make(pic, C):
        return fx.Scene(NAMES[k], CUTS[k + 1] - CUTS[k]), [], pic

    return make


def author(k):
    """scene k's maker: (its picture, the cues) -> (Scene, sprite images, picture as recoded)"""
    return globals().get(NAMES[k], empty(k))


def make(k, pics, C):
    """scene k (the film's order) from pictures.load()'s pictures: its script, its sprites, its
    picture with the effects' cells as they are in its first frame"""
    sc, imgs, pic = author(k)(pics[PIC[NAMES[k]]], C)
    sc.pairs0 = pic[0]
    pic = sc.bake(pic)
    return sc, imgs, pic


SHOT = 19  # a shot's last level: past the end of its path


def trace_shots(sc, pic, paths, groups):
    """Only the reserved pixels in each cell can light up. Keep the two
    tracks independent even in the last few cells near the target."""
    for g, path in zip(groups, paths):
        sc.group(g, g, 31)
        cells = {}
        for (x, y), t in path.items():
            cells.setdefault(y // 8 * 40 + x // 4, []).append(t)
        for cell, points in cells.items():
            start = round(12 * np.mean(points))
            idle = pic[2][cell]
            sc.cell(
                g,
                'c',
                cell,
                [
                    idle if not l or l < start else (1, 1, 7, 7, 10, 10, idle)[min(6, l - start)]
                    for l in range(32)
                ],
            )


def hey(pic, C):
    """scene 6: the pilot, HEY! on the four shouts. A steady stare; on the third the visor comes
    down and locks, and the phoenix rises in its glass, kick by kick. The letters dark until the
    first shout; each shout slams them in white (a flash, a shake, sparks off the letters) and they
    settle to a warm glow that beats with the guitar; after the last shout the glow beats on, sparks
    every other beat, until the cut to the climax."""
    a, b = span('hey')
    n = b - a
    sc = fx.Scene('hey', n)
    imgs = [S.mc(S.spark(2)), S.mc(S.spark(1)), S.mc(S.spark(0))]
    heat = [0, 2, 8, 8, 10, 10, 7, 7, 7, 7, 1, 1, 1, 1, 1, 1]
    for cell in newpics.layers('hey')['face']:
        sc.cell(0, 'c', cell, heat)
    # A single glint tracks the visor rim on the four vocal attacks.
    rim = pixels_by_cell(
        pic,
        lambda x, y, c: (
            6 < x < 84 and 26 < y < 55 and c in (14, 15) and abs(y - 35 - 0.009 * (x - 37) ** 2) < 6
        ),
    )
    for cell, px in rim.items():
        y, x = divmod(cell, 40)
        tile = pic[0][y * 8 : y * 8 + 8, x * 4 : x * 4 + 4]
        chosen = next((c for _, _, c, s in px if 2 <= np.count_nonzero(tile == s + 1) <= 15), None)
        if chosen is None:
            continue
        pic = pictures.recode(pic, cell, chosen)
        phase = 2 + x // 2
        sc.cell(
            1,
            'c',
            cell,
            [
                1 if v == phase else 3 if abs(v - phase) == 1 and chosen == 14 else chosen
                for v in range(16)
            ],
        )
    sc.level(0, 0, 0)
    shouts = [s_ - a for s_ in SHOUTS if a <= s_ < b - 6]
    REST = 7
    beats = [round(SHOUTS[0] + k * BEAT) - a for k in range(int((b - SHOUTS[0]) / BEAT) + 1)]
    beats = [k for k in beats if 0 <= k < n]  # the guitar's beat: the glow pulses on it
    cool = n  # no cooling: the climax follows on a hit
    for i, s_ in enumerate(shouts):
        last = i == len(shouts) - 1
        sc.ramp(s_, 0, 15, REST, 16)  # the slam on the guitar's hit, then the glow
        sc.shake(s_, 3 if i >= 2 else 2)  # the flash and the shake with it
        sc.flash(s_, 18 if last else 19)
        if i != 2:  # on the third the visor has the sprites
            sc.burst(s_ + 1, 12 + 128, TOP + 60, 3, 0)
        sc.ramp(s_ + 3, 1, 1, 15, 23)
    # the pilot's eyes (group 3 on level 3) flash on the first two shouts
    LIT = {14: 1, 6: 3, 15: 1, 7: 1}
    eyes = unowned(
        sc,
        pixels_by_cell(
            pic, lambda x, y, c: (18 <= x < 32 or 48 <= x < 60) and 74 <= y < 85 and c in LIT
        ),
    )
    for cell, px in eyes.items():
        lc = {s for _, _, _, s in px}
        animate(
            sc, pic, cell, 3, lambda slot, c, L, lc=lc: LIT.get(c, c) if L and slot in lc else c
        )
    for s_ in shouts[:2]:
        sc.level(s_, 3, 1)
        sc.level(s_ + 14, 3, 0)
    # between and after the shouts the glow beats with the guitar
    for k in beats:
        if any(0 <= k - s_ < 20 for s_ in shouts) or k < shouts[0] or k >= cool - 16:
            continue
        sc.ramp(k, 0, REST + 4, REST, 8)
    # after the last shout, every other beat: sparks off the letters
    last, side = shouts[-1] + 30, 0
    for k in beats[::2]:
        if k - last < 30 or k >= cool - 20:
            continue
        sc.burst(k, 12 + (104 if side else 136), TOP + (50 if side else 70), 3, 0)
        side ^= 1
        last = k
    # a gleam runs up the speed streaks, left to right, twice a second (group 2 on level 2)
    streaks = unowned(
        sc, pixels_by_cell(pic, lambda x, y, c: x >= 88 and y >= 80 and c in (1, 8, 10, 7))
    )
    GLEAM = {8: 7, 10: 7, 7: 1, 2: 8}
    for cell, px in streaks.items():
        cx = float(np.mean([x for x, _, _, _ in px]))
        cy = float(np.mean([y for _, y, _, _ in px]))
        ph = int((cx - 88) / 5 + (160 - cy) / 10) & 15
        lc = {s for _, _, c, s in px if c != 1}
        if not lc:
            continue

        def rec(slot, c, L, lc=lc, ph=ph):
            return GLEAM.get(c, c) if slot in lc and (L - ph) & 15 < 2 else c

        animate(sc, pic, cell, 2, rec)
    sc.group(2, 2, 15, 2, 15)  # masked: the level runs on
    sc.run(2, 0.5)
    visor(sc, imgs, pic, shouts, beats, [k - a for k, _ in C['kicks'] if a <= k < b])
    return sc, imgs, pic


def visor(sc, imgs, pic, shouts, beats, kicks):
    """the visor comes down on the third shout, its edge a line of light (sprites 0-2); while the
    glass is dark the phoenix is drawn into it, then its fire comes up on the kicks (group 7, level
    7: 0 the picture, 1-6 visor.STAGES) and flares on the beat and on the last shout"""
    land, last = shouts[2], shouts[3]
    cells, patches = V.plan(pic, {c for g, _, c, _ in sc.cells if g != 3})
    for cell, scr, col in cells:
        for kind, v in (('s', scr), ('c', col)):
            if len(set(v)) > 1:
                sc.cell(7, kind, cell, v + [v[-1]] * (16 - len(v)), before=v[0])
    EDGE, STAR, SHEEN = 3, 6, 10
    imgs += (
        [S.hires(V.edge(i)) for i in range(3)]
        + [S.hires(S.star(k)) for k in range(4)]
        + [S.hires(S.sheen())]
    )
    # the last patches and the wipe's tables lie in sprite pictures' places, the first patches in
    # the buffer
    n = len(patches) - 6
    last_ones = b''.join(
        bytes([0x3FFE + 8 * c & 255, 0x3FFE + 8 * c >> 8]) + d for c, d in patches[n:]
    )
    (rest,) = moves.stash(imgs, 0, last_ones)
    vi_up = moves.visor(sc, *moves.stash(imgs, 0, moves.visor_tables()))
    sc.patches, sc.patches_here = patches, n
    y = TOP - 1 + 86
    for i, up in enumerate(V.UPS):
        f = land - len(V.UPS) + 1 + i
        sc.poke(f, vi_up, up + 1)
        for s in range(3):
            on = 2 if s == 1 else 1  # once they are under the helmet's rim
            if i == on:
                sc.sprite(f, s, 12 + 3 + 24 * s, y - up, EDGE + s, 1, flags=3)
            elif i > on:
                sc.poke(f, 0x88 + s, y - up)
    # drawn in: first the edge under the sprites' light, then what is dark yet
    sc.level(land + 1, 7, 1)
    f, done = land + 2, 0
    while done < len(patches):
        if done < sum(c // 40 >= 10 for c, _ in patches):
            lock = f + 1
        if done == n:
            sc.poke(f, 0x0C, rest & 255)
            sc.poke(f, 0x0D, rest >> 8)
        k = min(9, (n if done < n else len(patches)) - done)
        sc.patch(f, k)
        done += k
        f += 1
    for s in range(3):
        sc.off(lock, s)
    up = [k for k in kicks if k >= land + 12]
    first = next(k for k in up if k >= f)
    # it locks: a glint at the rim, light runs over the glass
    sc.sprite(lock, 0, 12 + 63 - 6, TOP - 1 + 47 - 10, STAR, 1, count=4, rate=3, life=12, flags=0)
    sc.sprite(lock, 1, 12 + 6, TOP - 1 + 52, SHEEN, 14, vx=3.7, life=12, flags=2)
    for i, v in enumerate(((1.4, -1.5), (-1.1, -2))):  # the shout's sparks: two
        sc.sprite(
            land + 1,
            6 + i,
            12 + 128,
            TOP + 60,
            0,
            (7, 1)[i],
            vx=v[0] / 4,
            vy=v[1],
            g=0.125,
            count=3,
            rate=6,
            life=26,
            flags=4,
        )
    at = [first, first + 12, first + 26, first + 38]
    for i, k in enumerate(at):
        sc.level(k, 7, 2 + i)
    for k in beats:
        if k > at[-1] + 6 and k + 4 < min(last, sc.frames) or k > last + 20 and k + 4 < sc.frames:
            sc.level(k, 7, 6)
            sc.level(k + 4, 7, 5)
    sc.level(last, 7, 6)
    sc.level(last + 14, 7, 5)
    sc.sprite(last, 1, 12 + 15 - 6, TOP - 1 + 88 - 10, STAR, 1, count=4, rate=3, life=12, flags=0)
