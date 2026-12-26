"""A d81's directory as LOAD"$",8 and LIST show it (the upper case set, light blue on blue),
into a PNG: python3 preview.py disk.d81 out.png (tests/intro/dirart.py: x64sc-validated)."""

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__)) + '/../../..'
FG, BG, BORDER = (0x6C, 0x5E, 0xB5), (0x35, 0x28, 0x79), (0x6C, 0x5E, 0xB5)


def chargen():
    p = (
        os.environ.get('VICE_ROMS', ROOT + '/.tools/vice-3.11/share/vice')
        + '/C64/chargen-901225-01.bin'
    )
    return open(p, 'rb').read()


def sc(p):
    """PETSCII to a screen code as the editor prints it in quote mode ((code, reversed))"""
    if p < 0x20:
        return p + 0x40, True
    if p < 0x40:
        return p, False
    if p < 0x60:
        return p - 0x40, False
    if p < 0x80:
        return p - 0x20, False
    if p < 0xA0:
        return p - 0x40, True
    if p == 0xA0:
        return 0x20, False  # a shifted space shows as a space
    if p < 0xC0:
        return p - 0x40, False
    if p < 0xFF:
        return p - 0x80, False
    return 0x5E, False


def off(t, s):
    return ((t - 1) * 40 + s) * 256


def listing(path):
    """the rows (lists of (screen code, reversed)) LIST prints"""
    d = open(path, 'rb').read()
    h = d[off(40, 0) : off(40, 0) + 256]

    def put(row, bs, rev=False):
        row += [(sc(b)[0], sc(b)[1] ^ rev) for b in bs]

    rows = []
    r = [(48, False), (32, False)]
    put(r, b'"' + h[4:20] + b'" ' + h[22:24] + b' ' + h[25:27], rev=True)
    rows.append(r)
    t, s = h[0], h[1]
    while t:
        b = d[off(t, s) : off(t, s) + 256]
        for i in range(8):
            e = b[i * 32 : i * 32 + 32]
            if not e[2]:
                continue
            n = e[30] | e[31] << 8
            name = e[5:21]
            end = name.find(0xA0)
            shown, rest = (name, b'') if end < 0 else (name[:end], name[end:])
            ty = ['DEL', 'SEQ', 'PRG', 'USR', 'REL', 'CBM'][e[2] & 7]
            line = (
                str(n).encode()
                + b' '
                + b' ' * (4 - len(str(n)))
                + b'"'
                + shown
                + b'"'
                + bytes(0x20 for _ in rest)
                + (b'*' if not e[2] & 0x80 else b' ')
                + ty.encode()
                + (b'<' if e[2] & 0x40 else b'')
            )
            r = []
            put(r, line)
            rows.append(r)
        t, s = b[0], b[1]
    free = 0
    for bs in (1, 2):
        b = d[off(40, bs) : off(40, bs) + 256]
        for k in range(40):
            if bs == 1 and k == 39:
                continue
            free += b[16 + 6 * k]
    r = []
    put(r, f'{free} BLOCKS FREE.'.encode())
    rows.append(r)
    return rows


def png(path, out, scale=2):
    cg = chargen()
    rows = listing(path)
    rows = [[(18, 0), (5, 0), (1, 0), (4, 0), (25, 0), (46, 0)]] + rows
    H = max(25, len(rows) + 1)
    im = Image.new('RGB', (40 * 8 + 64, H * 8 + 70), BORDER)
    px = im.load()
    for y in range(H * 8):
        for x in range(320):
            px[32 + x, 35 + y] = BG
    for cy, r in enumerate(rows):
        for cx, (c, rev) in enumerate(r[:40]):
            for y in range(8):
                bits = cg[c * 8 + y] ^ (0xFF if rev else 0)
                for x in range(8):
                    if bits >> (7 - x) & 1:
                        px[32 + cx * 8 + x, 35 + cy * 8 + y] = FG
    im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(out)


if __name__ == '__main__':
    png(sys.argv[1], sys.argv[2])
