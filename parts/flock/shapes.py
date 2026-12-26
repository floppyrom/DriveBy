"""The formations' shapes: a point a bird (bird b flies to point b): offsets from the roost in
field pixels (x: 4/5 of a hires pixel, y: lines), spread evenly along strokes, and a depth (the
C64 adds an offset each step: the heart beats, the others sway). The nearest birds are the
sprites: every 8th point a little nearer spreads them along a shape of one depth. The phoenix is
the film's (parts/film/launch): the demo's story, legacy floppies rising again."""

import math

import flock
from PIL import Image, ImageDraw

NPTS = flock.N


def ellipse(cx, cy, rx, ry, a0, a1, n=64):
    return [
        (
            cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
        )
        for i in range(n + 1)
    ]


def spread(strokes, n=NPTS):
    """n points evenly along the strokes (each a polyline), in stroke order"""
    segs = []
    for st in strokes:
        for p, q in zip(st, st[1:]):
            segs.append((p, q, math.dist(p, q)))
    total = sum(s[2] for s in segs)
    out = []
    for i in range(n):
        d = (i + 0.5) * total / n
        for p, q, L in segs:
            if d <= L:
                f = d / L if L else 0
                out.append((round(p[0] + (q[0] - p[0]) * f), round(p[1] + (q[1] - p[1]) * f)))
                break
            d -= L
    return out


def commodore():
    """the Commodore logo: the C ring (open on the right, its ends cut on the flags' left edge)
    and the two flags, their right ends cut at 45 degrees towards the gap between them"""
    # lines: outer and inner radius, the cut's x, half the gap, a flag's height
    R, r, cut, gap, top = 46, 27, 6, 3, 23
    sx = 0.8  # field x: 4/5 of a hires pixel (round on the screen)

    def P(pts):
        return [(x * sx, y) for x, y in pts]

    ao = math.degrees(math.acos(cut / R))
    ai = math.degrees(math.acos(cut / r))
    outer = ellipse(0, 0, R, R, ao, 360 - ao, 96)
    inner = ellipse(0, 0, r, r, 360 - ai, ai, 64)
    ring = (
        outer
        + [(cut, -math.sqrt(r * r - cut * cut))]
        + inner
        + [(cut, math.sqrt(R * R - cut * cut))]
    )
    x0, x1 = cut + 4, R + 2
    up = [(x0, -gap), (x0, -gap - top), (x1, -gap - top), (x1 - top, -gap), (x0, -gap)]
    down = [(x0, gap), (x0, gap + top), (x1, gap + top), (x1 - top, gap), (x0, gap)]
    # tilted: the left nearer
    return [(x, y, 45 + round(0.4 * x)) for x, y in spread([P(ring), P(up), P(down)])]


def heart():
    pts = []
    for i in range(129):
        t = 2 * math.pi * i / 128
        pts.append(
            (
                3.4 * 16 * math.sin(t) ** 3,
                -3.0
                * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
                - 4,
            )
        )
    return [(x, y, 46 - (i % 8 == 0)) for i, (x, y) in enumerate(spread([pts]))]


def silhouette():
    """the phoenix as a filled shape in field units (x: 4/5 hires px, y: lines), 1 = inside"""
    W, H, cx, cy = 140, 130, 70, 60
    im = Image.new('L', (W * 4, H * 4), 0)
    d = ImageDraw.Draw(im)

    def P(pts):
        return [((cx + x) * 4, (cy + y) * 4) for x, y in pts]

    for s in (-1, 1):
        # a raised wing: the leading edge up and out to the tip, the feathers' scallops back down
        d.polygon(
            P(
                [
                    (s * 4, -12), (s * 18, -30), (s * 36, -44), (s * 60, -54), (s * 58, -40),
                    (s * 52, -42), (s * 50, -26), (s * 43, -29), (s * 40, -12), (s * 32, -15),
                    (s * 28, 0), (s * 20, -3), (s * 14, 10), (s * 6, 8),
                ]
            ),
            fill=255,
        )  # fmt: skip
    d.ellipse(P([(-7, -16), (7, 14)]), fill=255)  # the breast
    d.ellipse(P([(-5, -27), (5, -17)]), fill=255)  # the head
    d.polygon(P([(3, -25), (10, -22), (3, -20)]), fill=255)  # the beak
    d.polygon(
        P(
            [
                (-4, 10),
                (-14, 30),
                (-22, 46),
                (-13, 42),
                (-8, 52),
                (0, 44),
                (8, 52),
                (13, 42),
                (22, 46),
                (14, 30),
                (4, 10),
            ]
        ),
        fill=255,
    )  # the tail fan
    im = im.resize((W, H), Image.BOX)
    return [(x - cx, y - cy) for y in range(H) for x in range(W) if im.getpixel((x, y)) > 127]


def sample(cells, n=NPTS):
    """n of the cells spread evenly: farthest point sampling from the topmost"""
    pts = [min(cells, key=lambda p: (p[1], p[0]))]
    dist = {c: math.dist(c, pts[0]) for c in cells}
    while len(pts) < n:
        c = max(cells, key=lambda q: (dist[q], -q[1], -q[0]))
        pts.append(c)
        for q in cells:
            dq = math.dist(q, c)
            if dq < dist[q]:
                dist[q] = dq
    return pts


def phoenix():
    """the film's phoenix rising (parts/film/launch): a filled silhouette, the wings raised wide,
    the tail a fan, its points spread evenly over it (dots read as a body, not as lines); the wing
    tips nearer"""
    sx = 0.8
    pts = sample(silhouette())
    k = 1.2  # a little larger than drawn: presence
    return [
        (
            round(x * sx * k),
            round(y * k),
            round(70 - 0.35 * abs(x) - 0.15 * max(0, -y)) - (i % 8 == 0),
        )
        for i, (x, y) in enumerate(pts)
    ]


# the phoenix first: when nobody plays the demo shows one formation
SHAPES = [phoenix(), commodore(), heart()]
HEART = 2  # it beats: host.s
