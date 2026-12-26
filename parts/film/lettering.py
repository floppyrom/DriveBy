"""Native face masks for ALERT and HEY! in the 160-column bitmap.
The front, rim and extrusion have independent VIC colours. Only the front
uses colour RAM, so timing a sweep never bleaches the sign or the pilot.
"""

import numpy as np


def letter(ch, u, v):
    """Normalised strokes. The long diagonals are sampled at the ink's final size."""
    if ch == 'A':
        distance = abs(u - 0.5)
        return (distance < 0.2 + 0.31 * v) & (
            (distance > 0.31 * v - 0.09) | ((v > 0.59) & (v < 0.77))
        )
    if ch == 'L':
        return (u < 0.32) | (v > 0.8)
    if ch == 'E':
        return (u < 0.31) | (v < 0.19) | (v > 0.81) | ((abs(v - 0.49) < 0.091) & (u < 0.87))
    if ch == 'R':
        bowl = (v < 0.6) & (u < 1 - np.maximum(0, abs(v - 0.3) - 0.18) * 1.7)
        hole = (u < 0.68) & (abs(v - 0.30) < 0.112)
        leg = (v > 0.49) & (abs(u - (0.45 + (v - 0.49) * 0.78)) < 0.17)
        return (u < 0.31) | (bowl & ~hole) | leg
    if ch == 'T':
        return (v < 0.2) | (abs(u - 0.5) < 0.17)
    if ch == 'H':
        return (u < 0.31) | (u >= 0.69) | (abs(v - 0.48) < 0.1)
    if ch == 'Y':
        return abs(abs(u - 0.5) - np.maximum(0, 0.35 - 0.71 * v)) < 0.157
    if ch == '!':
        return ((v < 0.71) & (abs(u - 0.5) < 0.48 - 0.21 * v)) | (
            ((u - 0.5) * 2) ** 2 + ((v - 0.89) * 9) ** 2 < 1
        )
    raise ValueError(ch)


def trim(face):
    """The sign climbs a line every 7 pixels. A letter or a stripe that ends just after a step keeps a
    stump of 1 or 2 pixels of it, above its top edge or below its lower one: off with them. Returns
    where they were."""
    lone = np.zeros_like(face)
    above, below = np.roll(face, 1, axis=0), np.roll(face, -1, axis=0)
    for y, row in enumerate(face):
        ends = np.flatnonzero(np.diff(row.astype(int), prepend=0, append=0))
        for a, b in ends.reshape(-1, 2):
            at_edge = b == row.size  # the screen's edge cuts it off
            if b - a <= 2 and not (at_edge or above[y, a:b].any() and below[y, a:b].any()):
                lone[y, a:b] = True
    face &= ~lone
    return lone


def compose(img, live, sign):
    y, x = np.indices(img.shape)
    if sign:
        # Keep the two rails at the same angle as the baseline.
        word, widths, gap = 'ALERT', (16, 13, 13, 14, 14), 2
        top = 53 - (x - 70) * 0.14
        v = (y - top) / 39
        u = x - 70 - 7 * (1 - v)
        img[(x >= 66) & (y < top + 67)] = 0
        for offset in (-25, 45):
            t = y - top - offset
            rail = (x > 67) & (t >= 0) & (t < 16)
            stripe = rail & ((2 * x + y) % 28 < 14)
            stumps = trim(stripe)
            img[stripe] = 8
            img[stripe & ((t < 2) | np.roll(stumps, 2, axis=0))] = 7
    else:
        word, widths, gap = 'HEY!', (16, 15, 17, 7), 2
        top = 59 - (x - 92) * 0.49
        v = (y - top) / 64
        u = x - 88 - 9 * (1 - v)
        # Leave the painted motion streaks below the lettering.
        img[(x >= np.where(y < 96, 90, 87)) & (y < top + 73)] = 0  # the helmet's rim ends at 89
    face = np.zeros_like(live)
    for ch, width in zip(word, widths):
        s = u / width
        face |= (s >= 0) & (s < 1) & (v >= 0) & (v < 1) & letter(ch, s, v)
        u -= width + gap
    if sign:
        trim(face)
    # Narrow hot leading edge, warm shadow on the trailing edge.
    depth = np.roll(face, (3, 1), axis=(0, 1))
    img[depth] = 2
    img[face] = 7 if sign else 1
    rim = face & ~np.roll(face, 2, axis=0)
    img[rim] = 1 if sign else 7
    live[face & ~rim] = True
    assert not face[:, -1].any()
