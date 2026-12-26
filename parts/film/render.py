"""A frame of the film as the VIC shows it, from a picture and the engine's state (fx.Engine):
the screen and colour RAM as the cell routine wrote them, the background ($d021: the flash), the
shake (horizontal fine scroll), the sprites. 320 x 160 RGB."""

import fx
import numpy as np
from pictures import PAL, TOP

P = np.array(PAL, np.uint8)


def sprite_pixels(data, mc):
    """64 bytes -> 21 x 24 values (0 transparent; multicolour: 1 $d025, 2 own, 3 $d026, doubled)"""
    b = np.frombuffer(bytes(data[:63]), np.uint8).reshape(21, 3)
    bits = np.unpackbits(b, axis=1)
    if not mc:
        return bits * 2  # own colour
    pairs = bits[:, 0::2] * 2 + bits[:, 1::2]  # 0, 1 $d025, 2 own, 3 $d026
    return np.repeat(pairs, 2, axis=1)


def frame(pic, eng, sprites, *, indexed=False, late=False, step=True, around=None):
    """sprites: the scene's pictures (a list, as scenes.make gives it). late: the ripples as shifts
    has them; step: the flash moves on (False: the same frame again); around: a black screen (272
    lines, raster line 16 on) that gets the sprites too: what shows above and below the picture"""
    from scenes import NAMES, span

    pairs, _, col0 = pic
    if eng.pairs is not None:
        pairs = eng.pairs
    scr = eng.scr
    cram = bytearray(col0)
    for c, v in eng.cram.items():
        cram[c] = v
    place = eng.flash
    bg = eng.bg()
    if not step:
        eng.flash = place
    s = np.frombuffer(bytes(scr), np.uint8).reshape(20, 40)
    k = np.frombuffer(bytes(cram), np.uint8).reshape(20, 40) & 15
    lut = np.zeros((20, 40, 4), np.uint8)
    lut[..., 0] = bg
    lut[..., 1] = s >> 4
    lut[..., 2] = s & 15
    lut[..., 3] = k
    cell = lut[np.arange(160)[:, None] // 8, np.arange(160)[None, :] // 4]
    idx = np.take_along_axis(cell, pairs[..., None].astype(np.int64), 2)[..., 0]
    out = np.repeat(idx, 2, axis=1)
    fg = np.repeat(pairs >= 2, 2, axis=1)
    # The fine scroll, line by line: the shake alternates on the film clock, which keeps running
    # across cuts, including the odd-frame starts of the last shots; the ripples from their own
    # lines.
    sound = span(eng.name)[0] + eng.f - (eng.name == NAMES[0])  # the song's frame, 156 samples each
    shift = shifts(eng, eng.shake if sound & 1 else 0, sound, late)
    for y in np.nonzero(shift)[0]:
        d = shift[y]
        out[y] = np.concatenate([np.full(d, bg, np.uint8), out[y, : 320 - d]])
        fg[y] = np.concatenate([np.zeros(d, bool), fg[y, : 320 - d]])
    # fx_scene disables every sprite until the first fx_frame
    lights = eng.name == 'watch' and eng.f
    images, plain = {**fx.pool(sprites), **eng.drawn}, out.copy()
    for i in range(7, -1, -1):  # sprite 0 on top
        sp = eng.spr[i]
        if lights and i == 7 and eng.lev[3] >> 8:
            jet = eng.spr[6]
            assert jet and sp is None
            sp = dict(jet, y=jet['y'] + 256, col=15)
        here = (
            [
                (
                    2 * (sp['x'] >> 8),
                    sp['y'] >> 8,
                    sp['ptr'] + sp['step'] & 255,
                    sp['col'],
                    sp['flags'],
                )
            ]
            if sp
            else []
        )
        for x, y, ptr, col, flags in here + list(eng.extra.get(i, ())):
            sprite(out, plain, fg, images[ptr], x, y, col, flags, eng.mc)
            if around is not None:
                sprite(
                    around, 0 * around, around > 99, images[ptr], x, y, col, flags, eng.mc, first=16
                )
    if lights:  # the searchlights, sprites 0-5, in front of the jet
        import searchlights

        searchlights.paint(out, eng.lev, fg)
    if fx.columns(eng.name) == fx.NARROW:  # the side borders
        for im in (out,) if around is None else (out, around):
            im[:, :7] = im[:, 311:] = 0
    return out if indexed else P[out]


def shifts(eng, base, sound, late=False):
    """each line's fine scroll. Between the ripples' lines every sample (the even raster lines) sets
    it for the next two, but for the one that ends a page of the song: it only moves on. late: where
    the new value may come later on the C64, if many sprites hold up the CPU: a line (or some
    characters) later on a bad line; two lines on the pair after it (its sample comes before the
    last one's is through: it takes the same value); and right after the ripples"""
    out = np.full(160, base, int)
    z = eng.rip
    if z:
        now, at = base, z['at']
        for r in range(z['on'] + 1, z['off'], 2):
            old = now
            if (156 * sound + (r - TOP + 49) // 2) & 255 != 255:
                now = eng.scene.waves[(at & 255) - fx.WAVES] & 7
            at += 1
            out[r + 1 - TOP] = old if late and r + 1 & 7 in (3, 5) else now
            out[r + 2 - TOP] = old if late and r + 1 & 7 == 5 else now
        out[z['off'] + 1 - TOP :] = base
        if late:
            out[z['off'] + 1 - TOP] = out[z['off'] - TOP]
    return out


def sprite(out, plain, fg, data, x, y, col, flags, mcs, first=TOP):
    """one sprite over out (its first line: raster line first): x, y as in the VIC's registers;
    plain: the picture alone. One behind the picture hides the sprites under it even where the
    picture covers it. The VIC fetches a sprite on the Y match, displaying it one line later. X
    wraps at 63 * 8 pixels on PAL, not at a power of two."""
    img = sprite_pixels(data, flags & 4)
    if flags & 1:
        img = np.repeat(img, 2, axis=1)
    if flags & 2:
        img = np.repeat(img, 2, axis=0)
    x0 = x - 24
    if 504 - img.shape[1] <= x0 + 24 < 504:
        x0 -= 504
    y0 = y + 1 - first
    h, w = img.shape
    ys, xs = slice(max(0, y0), min(len(out), y0 + h)), slice(max(0, x0), min(320, x0 + w))
    if ys.start >= ys.stop or xs.start >= xs.stop:
        return
    sub = img[ys.start - y0 : ys.stop - y0, xs.start - x0 : xs.stop - x0]
    mask = sub > 0
    region = out[ys, xs]
    region[mask] = np.array([0, mcs[0], col, mcs[1]], np.uint8)[sub[mask]]
    if flags & 8:
        mask &= fg[ys, xs]
        region[mask] = plain[ys, xs][mask]
