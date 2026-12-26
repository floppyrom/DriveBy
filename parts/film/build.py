"""Build the Wulf64 film player, seven streamed pictures and the split digi.

    . .tools/env.sh && python3 parts/film/build.py

parts/film/launch/build.py takes film_host.prg, film_host.lbl, film8.d81
and phoenix-raw-{9,10}.d81 from build/phoenix/film. The first picture
is resident. Each following picture is the packed bitmap block, effects and
staging colours for the hidden bank (see blob); the last blob is what the ship's
end needs, for the other buffer.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cues as CU
import fx
import pictures
import scenes
import tsunpack

ROOT = HERE.parents[1]
OUT = ROOT / 'build' / 'phoenix' / 'film'
FW = ROOT / 'wulf64'
sys.path.insert(0, str(ROOT / 'tools'))
import demotools as T
import digimap  # the song's volume on either SID: its map, applied in drives 9 and 10

sys.path.insert(0, str(FW / 'tools'))
import diskimg

# Start at track 12 to cross the directory at the end of the alert, a light scene, when the next
# picture is in. A ten-page stagger is half a 1581 side.
STARTS = (11 * 40, 11 * 40 + 10)
DIRECTORY = 39 * 40
RESERVED = 5
AUDIO_PAGES = (CU.SAMPLES + 511) // 512
BUS = diskimg.bus_constant(2)
BUF = [
    dict(bm=0x40, scr=0x5C, col=0xC4, spr=0x59, fx=0xE0, sptr=(0x5900 - 0x4000) // 64),
    dict(bm=0x60, scr=0x7C, col=0xC8, spr=0x79, fx=0xF0, sptr=(0x7900 - 0x4000) // 64),
]
AWAYMAX = 0xD000 - fx.AWAY
FXMAX = [0x1000, 0x0F40]  # buffer 1 ends at $ff40: the vectors


def assemble(src, stem, **defines):
    folders = [HERE / 'src', OUT, FW / 'include']
    return T.tass(src, OUT / f'{stem}.prg', defines, folders, ['-a', '-B'])


def effects(k, sc, stem):
    """scene k's effects assembled (stem.s, .bin): (its buffer's bytes, those at fx.AWAY). A byte is
    worth what loading it costs (fx.WEIGHT; less in the program), more where the buffer is too
    small"""
    b, base = BUF[k & 1], BUF[k & 1]['fx'] << 8
    away = fx.AWAY if k & 1 else None  # buffer 1: the script, and the watch's lamps, outside
    low = away or (fx.NEAR if sc.waves or getattr(sc, 'far', '') else None)
    limit = FXMAX[k & 1]
    for weight in [20] * (k < 1) + [round(fx.WEIGHT * 1.15**i) for i in range(20)]:
        src = fx.buffer(
            sc,
            base,
            b['scr'] << 8,
            b['sptr'],
            mc=getattr(sc, 'mc', (7, 8)),
            weight=weight,
            away=away,
        )
        (OUT / f'{stem}.s').write_text(src)
        flags = ['-a', '-B', '-b', '-Wno-wrap-pc', '-Wno-wrap-mem']
        T.tass(OUT / f'{stem}.s', OUT / f'{stem}.bin', flags=flags)
        out = (OUT / f'{stem}.bin').read_bytes()
        if sc.apart is not None:  # a group's code outside the buffer
            at, end = fx.SPARE[0]
            sc.spare[0], out = out[: end - at].rstrip(b'\0'), out[(low or base) - at :]
        far, out = (
            (out[: base - low].rstrip(b'\0') + b'\0', out[base - low :]) if low else (b'', out)
        )
        most = AWAYMAX if away else 224
        assert len(far) <= most, f'scene {k}: {len(far)} bytes at ${low:04x} (limit {most})'
        if len(out) <= limit:
            return out, far
    raise SystemExit(f'scene {k}: its effect buffer is {len(out)} bytes (limit {limit})')


def scene_data(k, pics, C):
    """scene k: its picture's pages (bitmap, screen, colour), its sprites (768 bytes), its effect
    buffer's bytes"""
    b = BUF[k & 1]
    sc, imgs, pic = scenes.make(k, pics, C)
    fxb, far = effects(k, sc, f'fx{k}')
    bm, scr, spr = pictures.bitmap(pic[0]), bytes(pic[1]) + bytes(224), bytes(768)
    mem = bytearray(bm + spr + scr)  # the sprites' places: fx.place
    for i, d in enumerate(imgs[:32]):  # from 32 on: the other buffer's, Scene.extra
        if d:
            at = fx.address(i, k & 1) - (b['bm'] << 8)
            assert not any(mem[at : at + 64]), f'scene {k}: sprite picture {i} over the picture'
            if 13 < i:  # under black cells: those no effect may touch
                under = set(range(at // 8, at // 8 + 8))
                assert not any(pic[1][c] or pic[2][c] for c in under) and not under & {
                    c[2] for c in sc.cells
                }, (k, i)
            mem[at : at + 64] = d
    bm, spr, scr = bytes(mem[:6400]), bytes(mem[6400:7168]), bytes(mem[7168:])
    if k == 1:
        import searchlights

        bm, scr, spr = searchlights.pack(bm, scr, pic[2], spr)
    assert (b['col'] << 8) + 800 == (fx.AWAY if k & 1 else fx.NEAR)
    # its far bytes after its colours
    return dict(
        bm=bm, scr=scr, col=bytes(pic[2]) + (far or bytes(224)), spr=spr, fx=fxb, sc=sc, imgs=imgs
    )


def store(pics):
    """the watch's sprite pictures for fx.s's copies, in fx.SPARE, as 64tass source: the directory
    (PICDIR: each one's address, its first byte that is not 0, the number of its last), then only
    what is drawn"""
    (start, end), *gaps = fx.SPARE
    at, dirs, out = start + 4 * len(pics), [], []
    for d in sorted(range(len(pics)), key=lambda i: -len(pics[i].strip(b'\0'))):
        body = pics[d][:63]
        first = next(i for i, v in enumerate(body) if v)
        body = body[first:].rstrip(b'\0')
        while at + len(body) > end:
            at, end = gaps.pop(0)
        dirs.append((d, at, first, len(body) - 1))
        out.append(f'*=${at:04x}\n .byte ' + ', '.join(map(str, body)))
        at += len(body)
    rows = [f' .byte ${a & 255:02x}, ${a >> 8:02x}, {f}, {n}' for _, a, f, n in sorted(dirs)]
    return '\n'.join([f'*=${start:04x}'] + rows + out) + '\n'


def crunched(data, at, stem):
    """data (to go at at) packed in place (tscrunch -i): (its first address, its bytes); they end
    where the data ends, and unpack forwards over themselves (the film's ts_unpack)"""
    src, dst = OUT / f'{stem}.raw.prg', OUT / f'{stem}.tsc.prg'
    src.write_bytes(bytes([at & 255, at >> 8]) + bytes(data))
    subprocess.run([os.environ['TSCRUNCH'], '-q', '-i', str(src), str(dst)], check=True)
    out = dst.read_bytes()
    start = out[0] | out[1] << 8
    assert start + len(out) - 2 == at + len(data), (stem, hex(start), len(out), hex(at), len(data))
    return start, out[2:]


def blob(k, d):
    """Scene k's picture: its parts packed in place (bitmap with sprites and screen to the hidden
    buffer, effects, colour to its staging, what it has in fx.SPARE), one after the other, padded to
    a whole page. The film unpacks them straight from the ring as the pages come (film_host
    fs_pump): each part names its own destination and ends in TSCrunch's end mark, the next part
    right after it."""
    b = BUF[k & 1]
    block = d['bm'][:6400] + d['spr'][:768] + d['scr'][:1024]
    col = d['col'] if any(d['col'][800:]) else d['col'][:800]  # with what lies behind the colours
    return packed(
        f'blob{k}',
        [(b['bm'] << 8, block, 'block'), (b['fx'] << 8, d['fx'], 'fx'), (b['col'] << 8, col, 'col')]
        + [(at, raw, f'spare{i}') for i, (at, raw) in enumerate(d['sc'].spares())],
    )


def packed(stem, parts):
    """the parts (address, bytes, name) as one blob"""
    body = bytearray()
    for at, raw, name in parts:
        part = tsunpack.streamed(crunched(raw, at, f'{stem}_{name}')[1], raw)
        assert tsunpack.decode(part)[0] == at
        body += part
    return bytes(body + bytes(-len(body) % 256))


def sound():
    """Interleave the original samples in pages. Wulf64 reads contiguous
    sectors, so leave a gap for header, BAM and the two directory sectors."""
    assert 0 < CU.SAMPLES % 512 < 256, 'the song must end on a short even page'
    song = CU.sid_bytes().ljust((2 * AUDIO_PAGES - 1) * 256, b'\x00')
    for parity, start in enumerate(STARTS):
        payload = b''.join(song[i : i + 256] for i in range(parity * 256, len(song), 512))
        gap = (DIRECTORY - start) * 256
        assert 0 < gap < len(payload)
        data = diskimg.xor_data(payload, BUS)
        image = bytes(start * 256) + data[:gap] + bytes(RESERVED * 256) + data[gap:]
        assert len(image) <= 819200
        (OUT / f'phoenix-raw-{9 + parity}.d81').write_bytes(image.ljust(819200, b'\0'))


def player(pages):
    """Assemble the host with the exact picture stream length."""
    out = OUT / 'wf'
    # park81: wf_park, so that the launcher hands the 1581s straight to the next part; diskmap: the
    # sound drives put the song through a map for the SID as they read it (tools/digimap.py; the
    # disks hold the bytes xored with BUS, so the drives' table maps stored bytes: m[r ^ BUS] ^
    # BUS). The package has the 6581's; on an 8580 the player puts the other one in its place before
    # wf_job
    out.mkdir(parents=True, exist_ok=True)
    maps, W = {}, T.wulf64_build()
    for model in ('6581', '8580'):
        m = digimap.song_map(model)
        maps[model] = bytes(m[r ^ BUS] ^ BUS for r in range(256))
        (out / f'map{model}.bin').write_bytes(maps[model])
    W.build(
        str(out),
        resident=0xB200,
        setup=0x1800,
        zp=0xF8,
        allow_rom=True,
        features=('diskonly', 'diskprio', 'diskxor', 'diskmap', 'park81'),
        setup_defines=(('WFF_FAMILY', 0), ('WFF_BOOT81', 1)),
        disk_idle=str(HERE / 'src' / 'compute.inc'),
        disk_map=str(out / 'map6581.bin'),
    )
    package = (out / 'wfdisk.bin').read_bytes()
    assert package.count(maps['6581']) == 1, 'the map in the package'
    # The resident has additional workspace beyond the PRG.
    end = W.label(out / 'resident.lbl', 'wf_resident_end')
    import searchlights

    assert end <= searchlights.TABLES_AT, (
        "resident reaches the watch's searchlight tables (searchlights.TABLES_AT)"
    )
    defines = {f'CUT{k}': scenes.CUTS[k] for k in range(1, len(scenes.NAMES))}
    defines |= {
        'COLS': '[' + ','.join(str(fx.columns(name)) for name in scenes.NAMES) + ']',
        'TOP': pictures.TOP,
        'TABLES_AT': T.address(searchlights.TABLES_AT),
        'PIC_PAGES': pages,
        'SOUND_PAGES': AUDIO_PAGES,
        'RESERVED': RESERVED,
        'START_A': STARTS[0],
        'START_B': STARTS[1],
        'DIRECTORY': DIRECTORY,
        'TAIL': CU.SAMPLES % 256,
        'MAP_IN_PACKAGE': package.index(maps['6581']),
    }
    assemble(HERE / 'src' / 'film_host.s', 'film_host', **defines)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'cues.json').write_text(json.dumps(CU.analyse()))
    C = scenes.cues()
    pics = pictures.load()
    n = len(scenes.NAMES)
    data = [scene_data(k, pics, C) for k in range(n)]
    import searchlights  # the watch's searchlight tables, in the program

    (OUT / 'scene1_lights.s').write_text(searchlights.tables())
    lamps = OUT / 'scene1_lights.s'
    T.tass(lamps, lamps.with_suffix('.bin'), flags=['-a', '-B', '-b'])
    (OUT / 'store.inc').write_text(store(data[1]['sc'].store))
    for k in (0,):  # scene 0: in the program
        for key in ('bm', 'scr', 'col', 'spr', 'fx'):
            name = {'bm': 'bitmap', 'scr': 'screen', 'col': 'color', 'spr': 'sprites', 'fx': 'fx'}[
                key
            ]
            (OUT / f'scene{k}_{name}.bin').write_bytes(
                data[k][key][: {'scr': 1024, 'col': None if k else 800}.get(key, len(data[k][key]))]
            )
    blobs = [blob(k, data[k]) for k in range(1, n)] + [packed('blob_end', data[-1]['sc'].extra)]
    (OUT / 'blob_pages.inc').write_text(
        '.byte ' + ', '.join(str(len(b) // 256) for b in blobs) + '\n'
    )
    (OUT / 'blob_parts.inc').write_text(
        '.byte ' + ', '.join([str(3 + len(d['sc'].spares())) for d in data[1:]] + ['3']) + '\n'
    )
    stream = b''.join(blobs)
    assert len(stream) % 256 == 0 and len(stream) <= DIRECTORY * 256
    (OUT / 'film8.d81').write_bytes(diskimg.xor_data(stream, BUS).ljust(819200, b'\0'))
    sound()
    player(len(stream) // 256)
    print(
        f'film: stream {len(stream)} bytes ({len(stream) // 256} pages), effects '
        + ', '.join(f'{len(d["fx"])}' for d in data)
    )
    return OUT


if __name__ == '__main__':
    build()
