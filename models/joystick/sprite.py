"""The joystick's shape, rendered once at build time: a pistol-grip stick on a square base, a red
fire bar on its head and a red trigger, as signed distances, seen from a fixed place.

Two layers at the multicolour screen's resolution (160 x 192): the static one (the base, its
collar and its feet) and the stick upright, as the sprite the drives turn. A sprite pixel holds
no colour but a class of surface normal, so the drives can light the stick for any tilt.

    python3 models/joystick/sprite.py

Writes build/joystick/sprite.npz, which joystick.py's tables are made from.
"""

import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build' / 'joystick'

# the view
W, H = 320, 192
YAW, EL = math.radians(-38), math.radians(22)
FWD = np.array([0, -math.sin(EL), -math.cos(EL)])
RIGHT = np.array([1.0, 0, 0])
UP = np.cross(RIGHT, FWD)
RAISE = 8  # the picture sits a character row higher, clear of the text line below
CENTRE = np.array([0.0, 74.0 - RAISE / math.cos(EL), 0.0])

# the light, and the grey and red ramps: (C64 colour, brightness)
LIGHT = np.array([-0.5, 0.8, 0.35]) / np.linalg.norm([-0.5, 0.8, 0.35])
HALF = (LIGHT - FWD) / np.linalg.norm(LIGHT - FWD)
GRAMP = [(0, 0.0), (11, 0.30), (12, 0.46), (15, 0.64), (1, 1.0)]
RRAMP = [(0, 0.0), (9, 0.22), (2, 0.36), (10, 0.62), (1, 1.0)]
DARK = 0.72

# object space, in pixels: y up, the base's centre on the floor at the origin, +z the front
BA, BB, BH, BR = 54, 50, 30, 11  # the base: half width, half depth, height, corner radius
CA, CH = 24, 5  # the collar on its top: half size, height
GLEN = 92  # the grip's length along the stick
PIVOT = np.array([0.0, BH + CH, 0.0])

NONE, BASE, GRIP, RED, FOOT = range(5)
NCLASS = 15  # normal classes: 0 the ink, 1 to NGREY grey, the rest red
NGREY = 10


def sd_rbox(p, half, r):
    """the signed distance of the points p to a rounded box"""
    q = np.abs(p) - half + r
    outside = np.linalg.norm(np.maximum(q, 0), axis=-1)
    return outside + np.minimum(np.max(q, axis=-1), 0) - r


def rot_y(p, a):
    c, s = math.cos(a), math.sin(a)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    return np.stack([c * x - s * z, y, s * x + c * z], -1)


def base_parts(o):
    """the distances to the base with its collar, and to its four feet"""
    base = sd_rbox(o - np.array([0, BH / 2 + 3, 0]), np.array([BA, BH / 2, BB]), BR)
    base = np.maximum(base, -(o[..., 1] - 2))  # a flat bottom
    collar = sd_rbox(o - np.array([0, BH + CH / 2 - 1, 0]), np.array([CA, CH / 2 + 1, CA]), 8)
    base = np.minimum(base, collar)
    feet = np.full(base.shape, 1e9)
    for fx in (-1, 1):
        for fz in (-1, 1):
            q = o - np.array([fx * (BA - 10), -1, fz * (BB - 10)])
            feet = np.minimum(feet, sd_rbox(q, np.array([9, 3, 9]), 3))
    return base, feet


def stick_parts(o):
    """the distances to the upright stick's grey grip and to its red bar and trigger"""
    s = o - PIVOT
    u, v, w = s[..., 0], s[..., 1], s[..., 2]
    t = np.clip(v / GLEN, 0, 1)
    wc = -12 * t * t + 6 * t  # the grip bends back as it rises
    ridge = np.maximum(np.cos(2 * math.pi * (v - 18) / 15), 0)
    ridge = np.where((v > 18) & (v < 78), 3.2 * ridge, 0)
    aw = 15 + 3 * t + np.where(w > wc, ridge, 0)  # half its depth, ridged at the front
    au = 13 + 2 * t
    e = np.sqrt((u / au) ** 2 + ((w - wc) / aw) ** 2)
    body = (e - 1) * np.minimum(au, aw)
    body = np.maximum(body, np.abs(v - GLEN / 2) - GLEN / 2)
    head = sd_rbox(np.stack([u, v - (GLEN + 4), w - 4], -1), np.array([15.5, 11, 28]), 5)
    bar = sd_rbox(np.stack([u, v - (GLEN + 16), w - 4], -1), np.array([12, 4, 25]), 2.5)
    trigger = sd_rbox(np.stack([u, v - (GLEN - 13), w - 22], -1), np.array([8, 7, 6]), 3)
    return np.minimum(body, head), np.minimum(bar, trigger)


def scene(p, layer):
    """the distance to a layer (BASE or GRIP) and the object there, for the points p"""
    o = rot_y(p, -YAW)
    base, feet = base_parts(o)
    if layer == BASE:
        return np.minimum(base, feet), np.where(feet < base, FOOT, BASE)
    ds = np.stack([base, *stick_parts(o), feet], 0)
    d, obj = np.min(ds, 0), np.array([BASE, GRIP, RED, FOOT])[np.argmin(ds, 0)]
    # where the base is the nearest, the stick is at least as far: no hit there
    return np.where((obj == GRIP) | (obj == RED), d, np.maximum(d, 1.0) + 50), obj


def march(layer):
    """a layer seen through every pixel of a 320 x 192 screen: the object, its normal, the point,
    and whether the pixel is ink (an edge between two objects, or a fold)"""
    x, y = np.meshgrid(np.arange(W) - W / 2 + 0.5, H / 2 - np.arange(H) - 0.5)
    o = CENTRE + x[..., None] * RIGHT + y[..., None] * UP - FWD * 400
    t, hit = np.zeros(x.shape), np.zeros(x.shape, bool)
    for _ in range(130):
        d, _ = scene(o + FWD * t[..., None], layer)
        hit |= d < 0.03
        t = np.where(hit, t, t + np.maximum(d, 0.03))
    p = o + FWD * t[..., None]
    _, obj = scene(p, layer)
    obj = np.where(hit, obj, NONE)

    steps = np.eye(3) * 0.3
    n = np.stack([scene(p + e, layer)[0] - scene(p - e, layer)[0] for e in steps], -1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    ink = np.zeros(x.shape, bool)
    ink[:, :-1] |= (obj[:, :-1] != obj[:, 1:]) & (obj[:, 1:] != NONE) & (obj[:, :-1] != NONE)
    ink[:-1, :] |= (obj[:-1, :] != obj[1:, :]) & (obj[1:, :] != NONE) & (obj[:-1, :] != NONE)
    fold = np.zeros(x.shape)
    fold[:, :-1] = np.maximum(fold[:, :-1], 1 - (n[:, :-1] * n[:, 1:]).sum(-1))
    fold[:-1, :] = np.maximum(fold[:-1, :], 1 - (n[:-1, :] * n[1:, :]).sum(-1))
    ink |= (fold > 0.35) & hit
    return obj, n, p, ink


def lum_of(n):
    """the brightness of the normals n: ambient, diffuse and a highlight"""
    diff = np.maximum((n * LIGHT).sum(-1), 0)
    spec = np.maximum((n * HALF).sum(-1), 0) ** 40
    return 0.14 + 0.62 * diff + 0.8 * spec


def kmeans(v, k, rounds=30, seed=1):
    """k classes of the unit vectors v: their centres, and the class of each vector"""

    def nearest(c):
        return np.argmin(((v[:, None] - c[None]) ** 2).sum(-1), 1)

    c = v[np.random.default_rng(seed).choice(len(v), k, replace=False)]
    for _ in range(rounds):
        label = nearest(c)
        for j in range(k):
            if (label == j).any():
                c[j] = v[label == j].mean(0)
        c /= np.linalg.norm(c, axis=1, keepdims=True)
    return c, nearest(c)


def pairs(a, join):
    """a 320-pixel row's pixels joined two by two"""
    return join(a[:, 0::2], a[:, 1::2])


def static_layer():
    """the base: its brightness, its object, ink, where its flat top is, and that top's height"""
    obj, n, p, ink = march(BASE)
    solid = obj != NONE
    lum = np.where(solid, lum_of(n), 0)
    top = (obj == BASE) & (n[..., 1] > 0.95)
    return dict(
        slum=pairs(lum, np.add) / np.maximum(pairs(solid.astype(int), np.add), 1),
        sobj=np.where(pairs(solid, np.logical_or), pairs(obj, np.maximum), NONE),
        sink=pairs(ink, np.logical_or),
        top=pairs(top, np.logical_and),
        ytop=p[top][:, 1].mean(),
    )


def stick_sprite():
    """the upright stick: where it covers, and each pixel's class of normal (0: ink)"""
    obj, n, _, ink = march(GRIP)
    covered = pairs(obj != NONE, np.logical_or)
    ink, red = pairs(ink, np.logical_or), pairs(obj == RED, np.logical_or)
    n = pairs(np.where((obj != NONE)[..., None], n, 0), np.add)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    grey, red = covered & ~red & ~ink, covered & red & ~ink
    cls = np.zeros(covered.shape, int)
    grey_normals, label = kmeans(n[grey], NGREY)
    cls[grey] = 1 + label
    red_normals, label = kmeans(n[red], NCLASS - 1 - NGREY)
    cls[red] = 1 + NGREY + label
    normals = np.concatenate([np.zeros((1, 3)), grey_normals, red_normals])
    return dict(gcov=covered, gcls=cls, normals=normals)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / 'sprite.npz', **static_layer(), **stick_sprite())
    print(OUT / 'sprite.npz')


if __name__ == '__main__':
    main()
