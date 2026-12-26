"""Previews: a scene's frames (fx.Engine on its compiled stream, render.frame) as a GIF and stills.

python3 parts/film/preview.py attack [first last]   -> build/phoenix/film/
"""

import sys

import fx
import pictures
import render
import scenes
from PIL import Image

OUT = scenes.ROOT / 'build' / 'phoenix' / 'film'


def run(name, f0=None, f1=None, step=2):
    sc, imgs, pic = scenes.make(scenes.NAMES.index(name), pictures.load(), scenes.cues())
    eng = fx.Engine(sc, pic[1])
    f0, f1 = f0 or 0, f1 or sc.frames
    frames = []
    for f in range(f1):
        eng.step()
        im = render.frame(pic, eng, imgs)
        if f >= f0 and (f - f0) % step == 0:
            frames.append(Image.fromarray(im).resize((640, 320), Image.NEAREST))
    OUT.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        OUT / f'{name}.gif', save_all=True, append_images=frames[1:], duration=20 * step, loop=0
    )
    print(f'{name}: {len(sc.cells)} cells, stream {len(sc.stream())} bytes, {len(frames)} frames')
    return frames


if __name__ == '__main__':
    a = sys.argv[1:]
    run(a[0], *(int(v) for v in a[1:3]))
