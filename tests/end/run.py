"""The end part (parts/end) in x64sc on four 1581s against its model (model.py).

    . .tools/env.sh && python3 tests/end/run.py [pictures] [--png FILE] [-D NAME=VALUE ...]

After so many pictures every frame block that the C64 sent must be the model's, the last picture that
it gathered the model's four lens quarters, the letters of every line of text on the screen the
model's, and the four drives in the bottom border as drawn, pixel by pixel. -D: defines for host.s.
"""

import argparse
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'parts' / 'end'), str(ROOT / 'wulf64' / 'tools')]
import art as A
import build as B
import model as M
import text as TX
from mon import Mon

LOG = 0xD000  # under the I/O: the frame blocks, a ring of 256, frame f at + 16 (f & 255)
RES, DONE, FAILED = 0x0340, 0xAA, 0xEE
# five charsets of three line slots (host.s): a line's slot 3 b + s is at CSET + $800 b + 8 + 640 s,
# its column c at + 16 c
CSET, NSLOT = 0x4000, 15


def slot_check(cset, S, laid):
    """the lines with glyph rows on the screen at scroll S: their slots against the model"""
    import font as F

    pix = M.text_pixels(laid)
    nl, bad = len(laid), 0
    for L in range(max(0, (S - M.ROW0 - F.HEIGHT) // M.LINE), (S + 191) // M.LINE + 1):
        if M.LINE * L + M.ROW0 + F.HEIGHT <= S or M.LINE * L + M.ROW0 > S + 191:
            continue
        want = bytearray(640)
        for r in range(M.ROW0, M.ROW0 + F.HEIGHT):
            for x, _ in pix.get(M.LINE * (L % nl) + r, []):
                want[16 * (x >> 3) + r] |= 0x80 >> (x & 7)
        b, sl = (L % NSLOT) // 3, (L % NSLOT) % 3
        base = 0x800 * b + 8 + 640 * sl
        got = cset[base : base + 640]
        diff = [
            k for k in range(640) if M.ROW0 <= (k & 15) < M.ROW0 + F.HEIGHT and got[k] != want[k]
        ]
        if diff:
            bad += 1
            print(
                f'line {L} (text line {L % nl}: {laid[L % nl][1][:30]!r}): {len(diff)} bytes differ, '
                f'the first at column {diff[0] >> 4}, row {diff[0] & 15}'
            )
    return bad


def check_drives(m):
    """Check all four pairs of sprites after the scroll has reused the charsets."""
    if m.mem(0x67C0, 64) != A.drive_case():
        sys.exit('FAIL: drive case overwritten')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'border.bmp'
        m.c(f'screenshot "{path}" 0', 2.0)
        with Image.open(path) as image:
            # x64sc's PAL BMP uses the VIC colour indices directly. A capture can straddle frames,
            # so accept either state of each busy lamp.
            for k, x in enumerate(A.DRIVE_X):
                plate = A.drive_plate(k + 8)
                if m.mem(0x7F00 + 64 * k, 64) != plate:
                    sys.exit(f'FAIL: drive {k + 8} detail sprite overwritten')
                x, y = x + 32, A.DRIVE_Y - 16
                got = image.crop((x, y, x + 48, y + 21)).tobytes()
                for led in (A.DRIVES['led_on'], A.DRIVES['led_off']):
                    want = bytearray(48 * 21)

                    def put(u, v, colour):
                        want[v * 48 + u] = colour

                    colours = (A.DRIVES['c1'], led, A.DRIVES['c3'])
                    A.draw_mc(put, A.drive_case(), 0, 0, colours, xexp=True)
                    A.draw_hi(put, plate, 0, 0, A.DRIVES['shade'], xexp=True)
                    if got == want:
                        break
                else:
                    sys.exit(f'FAIL: drive {k + 8} differs on screen')
    print('four drive faces: all pixels match')


def word(data, i):
    return data[i] | data[i + 1] << 8


def capture(pictures, defines, shot):
    """the part for so many pictures: its results, its frame blocks by number, the last lenses, the
    character sets"""
    program = B.host({'TESTF': pictures, **defines})
    m = Mon(drives={d: '1581' for d in range(8, 12)}, autostart=str(program), inject=True)
    blocks, results, end = {}, b'\0', time.time() + 600
    try:
        while time.time() < end and results[0] not in (DONE, FAILED):
            m.run(0.5)  # some 45 pictures in warp mode: the ring holds 256
            results = m.mem(RES, 48)
            m.c('bank ram')
            ring = m.mem(LOG, 4096)
            m.c('bank cpu')
            for k in range(256):
                block = bytes(ring[16 * k : 16 * k + 16])
                f = word(block, 0)  # written last: with the right number the block is whole
                if f & 255 == k and f < pictures:
                    blocks.setdefault(f, block)
        if results[0] != DONE:
            sys.exit(f'FAIL: status {results[0]:02x}, error {results[1]}, at ${m.pc() or 0:04x}')
        if shot:
            m.c(f'screenshot "{shot.with_suffix(".bmp")}" 0', 2.0)
            Image.open(shot.with_suffix('.bmp')).save(shot)
        check_drives(m)
        return results, blocks, m.mem(0x7000, 512), m.mem(CSET, 0x800 * (NSLOT // 3))
    finally:
        m.close()


def report(results):
    """the pace, and where the time goes"""
    pictures, frames = word(results, 2), word(results, 4) - word(results, 16)
    slack = word(results, 6)
    gather, wait = (int.from_bytes(results[i : i + 3], 'little') / pictures for i in (8, 11))
    print(
        f'{pictures} pictures in {frames} PAL frames, {50 * pictures / max(frames, 1):.2f} a second'
    )
    print(f'the main loop has {word(results, 14) * 17 / 16:.0f} cycles a frame before the stream')
    print(f'a picture: {gather:.0f} raster lines to gather it, {wait:.0f} waiting for its frame')
    print(f'the least slack of a line drawn: {slack - 0x10000 * (slack >> 15)} frames', flush=True)


def check_blocks(blocks, pictures, text):
    """every frame's parameters against the model's feeder, which gives the text bytes for the
    scroll that the C64 sent; the scroll by picture, carried on from its low bytes as the drives
    do"""
    missing = [p for p in range(pictures) if p not in blocks]
    if missing:
        sys.exit(f'FAIL: frame blocks not logged: {missing[:8]}')
    feeder, scroll, scrolls, wrong = M.Feeder(text), 0, [], 0
    for p in range(pictures):
        sent = list(blocks[p][2 : 2 + M.NPAR])
        scroll += (sent[0] - scroll) & 255
        scrolls.append(scroll)
        want = feeder.params(scroll, (sent[1] + M.XMIN // 16, sent[2], sent[3]))
        if want != sent:
            wrong += 1
            if wrong <= 3:
                print(f'picture {p}: sent {sent}, model {want}')
    return scrolls, wrong


def check_lens(block, lens, scroll, text):
    """the last picture gathered: its four quarters, the bytes that the lens cannot reach 0"""
    wrong = 0
    for quarter in range(4):
        want = M.quarter(quarter, block[3] + M.XMIN // 16, block[4], block[5], scroll, text)
        got = lens[64 * quarter : 64 * quarter + 63]
        if got != want:
            wrong += 1
            k = next(k for k in range(63) if got[k] != want[k])
            print(f'quarter {quarter}, byte {k}: {got[k:].hex(" ")} for {want[k:].hex(" ")}')
    return wrong


def main():
    options = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    options.add_argument('pictures', nargs='?', type=int, default=100)
    options.add_argument('--png', type=Path)
    options.add_argument('-D', dest='defines', action='append', default=[])
    args = options.parse_args()
    defines = dict(define.split('=') for define in args.defines)
    results, blocks, lenses, characters = capture(args.pictures, defines, args.png)
    report(results)
    lines = M.lead(M.layout(TX.LINES))
    text = M.Text(lines)
    scrolls, wrong = check_blocks(blocks, args.pictures, text)
    # frame N - 1, the last one, gathers picture N - 2
    p = args.pictures - 2
    lens = lenses[256 * (p & 1) :][:256]
    wrong += check_lens(blocks[p], lens, scrolls[p], text)
    scroll = word(results, 46)
    wrong += slot_check(characters, scroll, lines)
    print(f'the frame blocks, the last lens, the text at scroll {scroll}: {wrong} differ')
    print('FAIL' if wrong else 'PASS')
    sys.exit(bool(wrong))


if __name__ == '__main__':
    main()
