"""Check the eight film pictures and the whole Phoenix digi from the boot disk in PAL x64sc.

    . .tools/env.sh && python3 tests/intro/film_playback.py [--pictures | --film | --audio]
                                                           [--shots DIR] [--sid 8580]

With no selector, run the full film and audio checks, one emulator at a time. Use --pictures for
just the night watch. The audio trace needs about 120 MB of temporary space. Use the same VICE
palette indices as the picture. --sid 8580: on the 8580, with that chip's map (tools/digimap.py;
drives 9 and 10 apply it)."""

import argparse
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'parts' / 'film'))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import cues
import demotools as T
import digimap
import film_timing
import fx
import numpy as np
import pictures
import render
from film_timing import PHX, ROOT, Mon, boot, check_status, resume, scenes
from PIL import Image


def check_geometry(pic):
    """Cover both stops even if a particular song cue never reaches them."""
    import newpics
    import searchlights as lights

    pic = lights.starry(pic)
    still = np.repeat(newpics.index_of(pic), 2, axis=1)
    foreground = np.repeat(pic[0] >= 2, 2, axis=1)
    # Use the packed picture too. Even a pattern in an all-black cell can punch holes in a sprite
    # behind it if their scanlines overlap.
    bitmap = pictures.bitmap(pic[0])
    packed, _, _ = lights.pack(bitmap, pic[1] + bytes(224), pic[2] + bytes(224), bytes(768))
    actual_fg = np.repeat(pictures.pairs_of(packed) >= 2, 2, axis=1)
    edges = [[], []]
    widths = []
    for level in range(64):
        values = [level << 7, level << 7, 0]
        image = still.copy()
        lights.paint(image, values, foreground)
        assert np.all(image[still == 1] == 1), f'white highlight dimmed at {level}'
        actual = still.copy()
        lights.paint(actual, values, actual_fg)
        np.testing.assert_array_equal(actual, image, err_msg=f'hidden sprite ink at {level}')
        for lamp in range(2):
            cx, cy = lights.lens(lamp, level)
            beam = np.zeros_like(foreground)
            for layer in range(3):
                x, y, ptr = lights.placement(lamp, level, layer)
                if layer == 1:  # the housing: its lens rim under the beam's foot
                    assert 0 <= x <= 320 - 24 and 20 <= y <= 160 - 21
                    housing = np.repeat(lights.drum(lamp, lights.pose(lamp, level)), 2, axis=1)
                    assert housing[cy - y, cx - x - 2 : cx - x + 2].any(), 'beam off the lens'
                    continue
                assert 0 <= x <= 320 - 48 and 20 <= y <= 160 - 42
                mask = np.repeat(np.repeat(lights.masks()[ptr], 2, axis=0), 2, axis=1)
                beam[y : y + 42, x : x + 48] |= mask
            widths.append(beam[cy - 32].sum())
            assert beam[cy, cx] and beam[cy - 60 : cy].any(axis=1).all(), 'detached shaft'
            _, columns = np.nonzero(beam)
            edges[lamp].extend((columns.min(), columns.max()))
    assert min(widths) >= 16, 'thin centre of cone'
    print(f'Beam coverage 32 lines above the lens: {min(widths)}..{max(widths)} pixels')
    # Comparing extrema covers all 64 x 64 combinations, including opposite stops.
    assert max(edges[0]) < min(edges[1]), 'lamp paths overlap'


def check_raster(m, folder, shots, name, frame, expected=None, late=None, bg=0, around=None):
    """the screen now against the model: the picture's 160 lines (expected, or black) and all above
    and below them (around: black but for sprites)"""
    path = folder / name
    m.c(f'screenshot "{path}" 0', 3)
    with Image.open(path) as im:
        assert im.mode == 'P' and im.size == (384, 272)
        screen = np.array(im)[:, 32:352]
    actual = screen[pictures.TOP - 16 : pictures.TOP + 144].copy()
    if shots:
        shutil.copyfile(path, shots / name)
    if expected is None:
        expected = np.zeros_like(actual)
    if late is not None:  # the ripples: render.shifts
        moved = (late != expected).any(axis=1)
        expected = np.where(actual == late, late, expected)
        # A new fine scroll that comes inside a line: the VIC shows the background there, up to 7
        # pixels.
        for y in np.nonzero(moved & (actual != expected).any(axis=1))[0]:
            x = np.nonzero(actual[y] != expected[y])[0]
            if x[-1] - x[0] < 7 and (actual[y, x] == bg).all():
                expected[y, x] = bg
    np.testing.assert_array_equal(actual, expected, err_msg=f'film frame {frame}')
    around = np.zeros_like(screen) if around is None else around
    around[: 51 - 16] = around[251 - 16 :] = 0  # the borders
    for im in (screen, around):
        im[pictures.TOP - 16 : pictures.TOP + 144] = 0
    np.testing.assert_array_equal(
        screen, around, err_msg=f'film frame {frame}, above or below the picture'
    )


def check_pictures(m, host, folder, shots=None, full=False):
    """Compare every visible colour index. An fx_frame stop is at the
    bottom of the picture, before the next update of the colour tables.
    """
    plates = pictures.load()
    check_geometry(plates[scenes.PIC['watch']])
    events = scenes.cues()
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    if full:
        end = host['film_exit']
        m.c(f'break {end:04x}')
        m.c(f'break {host["colour_done"]:04x}')
        k, first = 0, 0
    else:
        m.c(f'break {host["fx_scene"]:04x}')
        resume(m, host['fx_scene'])
        assert m.mem(host['film_scene'], 1) == b'\x01'
        k, first = 1, scenes.CUTS[1] + 1
    m.c(f'break {host["fx_frame"]:04x}')
    checked = 0
    while k < len(scenes.NAMES):
        sc, imgs, pic = scenes.make(k, plates, events)
        eng = fx.Engine(sc, pic[1])
        if k == 0:  # its first step runs before the sound: film_host.s
            eng.step()
            first = 1
        frame = first
        last = k == len(scenes.NAMES) - 1
        # Stop only once the final partial audio page has actually played.
        while last or frame <= scenes.CUTS[k + 1] - 4:
            assert frame < scenes.CUTS[-1] + 80, 'sound did not stop at the end of the song'
            reply = m.c('x', 15)
            if last and f'(C:${end:04x})' in reply:
                assert frame >= scenes.CUTS[-1], 'film stopped before the last cue'
                break
            assert f'(C:${host["fx_frame"]:04x})' in reply, reply[-240:]
            actual_frame = int.from_bytes(m.mem(host['graphics_frames'], 2), 'little')
            assert actual_frame == frame, (k, actual_frame, frame)
            if frame == first:
                assert m.mem(host['film_scene'], 1)[0] == k
            # The four colour copies are the only blank frames, and the one after them: the picture
            # comes up with its sprites.
            name = f'f{frame:04d}.bmp' if full else f'sky{frame - first:03d}.bmp'
            late = (
                render.frame(pic, eng, imgs, indexed=True, late=True, step=False)
                if eng.rip
                else None
            )
            flash = eng.flash
            bg = eng.bg()
            eng.flash = flash
            around = np.zeros((272, 320), np.uint8)
            expected = render.frame(pic, eng, imgs, indexed=True, around=around)
            if k and frame == first:
                expected = late = around = None
            check_raster(m, folder, shots, name, frame, expected, late, bg, around)
            checked += expected is not None
            eng.step()
            frame += 1
        print(f'PASS {sc.name}, frames {first} to {frame - 1}', flush=True)
        if not full:
            resume(m, host['fx_scene'], 10)
            assert m.mem(host['film_scene'], 1) == b'\x02'
            break
        if not last:
            for i in range(frame, scenes.CUTS[k + 1] + 1):
                resume(m, host['colour_done'], 10)
                assert int.from_bytes(m.mem(host['graphics_frames'], 2), 'little') == i
                check_raster(m, folder, shots, f'f{i:04d}.bmp', i)
        k += 1
        first = scenes.CUTS[k] + 1
    if full:
        check_status(m, host)
    print(
        f'PASS {checked} complete pictures, all 320 x 160 palette indices, and the lines above and below them'
    )


def check_samples(log, sid_write):
    """Compare every STA $D418 value and reject missing or badly delayed NMIs."""
    rx = re.compile(rb'(?i)^\.C:%04x\s+.+?STA \$D418 .+?A:([0-9a-f]{2}) .+?\s(\d+)\s*$' % sid_write)
    sid, times = bytearray(), []
    with log.open('rb') as trace:
        for line in trace:
            hit = rx.match(line)
            if hit:
                sid.append(int(hit[1], 16))
                times.append(int(hit[2]))
    # No directory, padding, or stale samples may reach the SID.
    ref = cues.sid_bytes().translate(digimap.song_map(film_timing.SID))  # drives 9 and 10 do this
    assert len(sid) == len(ref), f'played {len(sid)} samples, expected {len(ref)}'
    if sid[: len(ref)] != ref:
        i = next(i for i, v in enumerate(ref) if sid[i] != v)
        raise AssertionError(f'sample {i}: got ${sid[i]:02x}, expected ${ref[i]:02x}')
    phase = np.asarray(times) - times[0] - 126 * np.arange(len(times))
    span = int(np.ptp(phase))
    assert span <= 7, f'SID phase spread {span} cycles exceeds the original 7'
    print(
        f'PASS digi: {len(ref)} sample bytes, phase spread {span} cycles, '
        f'standard deviation {phase.std():.3f} cycles'
    )


def check_audio(m, host, folder):
    log = folder / 'film.trace'
    end = host['film_off']  # SEI after the final sample, in the lower border
    assert m.mem(end, 3) == b'\x78\xa9\x7f'
    m.c(f'break {end:04x}')
    assert 'TRACE:' in m.c(f'trace exec c:{host["sid_write"]:04x}')
    m.c(f'logname "{log}"')
    m.c('log on')
    resume(m, end, 480)
    m.c('log off')
    check_status(m, host)
    check_samples(log, host['sid_write'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--pictures', action='store_true')
    modes.add_argument('--film', action='store_true')
    modes.add_argument('--audio', action='store_true')
    parser.add_argument('--shots', type=Path)
    parser.add_argument('--sid', choices=('6581', '8580'), default='6581')
    args = parser.parse_args()
    film_timing.SID = args.sid
    host = T.syms(PHX / 'film' / 'film_host.lbl')
    disk = {
        8: str(ROOT / 'build' / 'sand' / 'sand_08.d81'),
        9: str(PHX / 'disk2.d81'),
        10: str(PHX / 'disk3.d81'),
    }
    with TemporaryDirectory() as tmp:
        for pictures_only in (True, False):
            if (pictures_only and args.audio) or (
                not pictures_only and (args.pictures or args.film)
            ):
                continue
            m = Mon(
                drives={d: '1581' for d in range(8, 12)},
                disks=disk,
                autostart=disk[8],
                extra=film_timing.sid_args(),
            )
            try:
                boot(m, host)
                if pictures_only:
                    check_pictures(m, host, Path(tmp), args.shots, full=not args.pictures)
                else:
                    check_audio(m, host, Path(tmp))
            finally:
                m.close()


if __name__ == '__main__':
    main()
