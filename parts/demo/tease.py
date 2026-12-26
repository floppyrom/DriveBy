"""The teaser screens between the demo's parts (parts/demo/build.py): a multicolor bitmap with hires
sprites over it (teaseart.py draws and converts them), shown while the next part loads. A teaser is
one file, packed in place, loaded and unpacked to STAGE by the framework's loader; its code
(tease.s) copies the pieces to their places in VIC bank 3 and shows them: the bitmap at $e000 (under
the KERNAL), the screen at $dc00 and the sprites at $d000 (under the I/O). The next part loads to
$cfff meanwhile; what goes over the teaser comes last, the teaser off (the film's title card,
teaseart.py's 'film', is parts/film/launch's):

  TEASE0 after the intro's film (BOOTQ shows it), then the joystick part
  TEASE1 then the jelly creatures
  TEASE2 then the flock
  TEASE3 then the end part
Each stays until the part's drives are ready.

    python3 parts/demo/tease.py [chargen.bin] [preview dir]   (previews: PNG)
"""

import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools')]
import teaseart as A

BITMAP, SCREEN, SPRITES = 0xE000, 0xDC00, 0xD000
STAGE = 0x4000  # where they unpack, unless LAYOUT has another place
LAYOUT = {
    'tease0': dict(stage=0x8000),
    'tease1': {},
    'tease2': {},
    'tease3': dict(zp=0x28, stage=0x8000),
}


def build_one(name, rom, out):
    img, sprites = A.art(name, rom)
    assert len(sprites) <= 8, f'{name}: {len(sprites)} sprites'
    bitmap, screen, colram, shown = A.convert(img)
    scr = bytearray(screen) + bytearray(24)
    slot0 = (SPRITES - 0xC000) // 64
    spr = bytearray()
    for i, (X, Y, c, data) in enumerate(sprites):
        scr[1016 + i] = slot0 + i
        spr += data + b'\0'
    # the $01 to copy with, $34: the RAM under the I/O; destination, data
    blocks = [
        (0x34, SCREEN, bytes(scr)),
        (0x34, BITMAP, bytes(bitmap)),
        (0x35, 0xD800, bytes(colram)),
        (0x34, SPRITES, bytes(spr)),
    ]
    d018 = ((SCREEN - 0xC000) >> 6) & 0xF0 | ((BITMAP - 0xC000) >> 10) & 0x08
    regs = [
        (0x20, 0), (0x21, 0), (0x16, 0x18), (0x18, d018), (0x1C, 0), (0x17, 0), (0x1D, 0),
        (0x1B, 0),
    ]  # fmt: skip
    hi = 0
    for i, (X, Y, c, data) in enumerate(sprites):
        regs += [(2 * i, X & 255), (2 * i + 1, Y), (0x27 + i, c)]
        hi |= (X >> 8 & 1) << i
    regs += [(0x10, hi), (0x15, (1 << len(sprites)) - 1), (0x11, 0x3B)]
    lines = ['blocks']
    for k, (bank, dst, data) in enumerate(blocks):
        p = Path(out) / f'{name}_b{k}.bin'
        p.write_bytes(data)
        lines.append(f'        .byte ${bank:02x}\n        .word blk{k}, ${dst:04x}, {len(data)}')
    lines.append('        .byte 0\nregs')
    lines += [f'        .byte ${r:02x}, ${v:02x}' for r, v in regs]
    lines.append('        .byte $ff')
    for k in range(len(blocks)):
        lines.append(f'blk{k}    .binary "{Path(out) / f"{name}_b{k}.bin"}"')
    (Path(out) / f'{name}.inc').write_text('\n'.join(lines) + '\n')
    return shown, sprites


def preview(shown, sprites, path):
    """a PNG as the VIC shows it (the border 32 pixels): the bitmap's double-wide pixels, the hires
    sprites over them"""
    w, h = 320 + 64, 200 + 64
    img = [[(0, 0, 0)] * w for _ in range(h)]
    for y in range(200):
        for x in range(320):
            img[y + 32][x + 32] = A.PALETTE[shown[y][x // 2]]
    for X, Y, c, data in reversed(sprites):
        for sy in range(21):
            for sx in range(24):
                if data[sy * 3 + sx // 8] & (0x80 >> (sx % 8)):
                    px, py = X - 24 + 32 + sx, Y - 50 + 32 + sy
                    if 0 <= px < w and 0 <= py < h:
                        img[py][px] = A.PALETTE[c]
    rows = [b'\0' + bytes(c for p in r for c in p) for r in img]

    def ch(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 0xFFFFFFFF)

    Path(path).write_bytes(
        b'\x89PNG\r\n\x1a\n'
        + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
        + ch(b'IDAT', zlib.compress(b''.join(rows)))
        + ch(b'IEND', b'')
    )


def zp(name):
    """tease.s's zero page for that teaser (TZP)"""
    return LAYOUT[name].get('zp', 0x04)


def stage(name):
    """where that teaser unpacks"""
    return LAYOUT[name].get('stage', STAGE)


def build(out, rom, previews=None):
    """out/<name>.inc (the copy table, the VIC's registers, the pieces) for tease.s"""
    paths = {}
    for name in LAYOUT:
        shown, sprites = build_one(name, rom, out)
        paths[name] = Path(out) / f'{name}.inc'
        if previews:
            preview(shown, sprites, Path(previews) / f'{name}.png')
    return paths


if __name__ == '__main__':
    rom = Path(sys.argv[1]).read_bytes()[:2048]
    d = Path(sys.argv[2])
    d.mkdir(parents=True, exist_ok=True)
    for n, p in build(d, rom, d).items():
        print(n, p)
