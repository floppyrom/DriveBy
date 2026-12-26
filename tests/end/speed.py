"""Measure the standalone end part without TESTF instrumentation in PAL x64sc.

    . .tools/env.sh && python3 tests/end/speed.py

Check trimming in py65 first. Stop the release program at the same instruction
at 0, 768 and 2000 completed pictures. The PAL counter excludes monitor time.
"""

import re
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'parts/end'), str(ROOT / 'wulf64/tools'), str(ROOT / 'tests')]
import build as B
import model as M
import sidmodel
from mon import Mon


def check_trim(prg, labels):
    """Check all squash transitions in both buffers, including untouched bytes."""
    cpu = MPU()
    mem = cpu.memory
    addr = int.from_bytes(prg[:2], 'little')
    mem[addr : addr + len(prg) - 2] = prg[2:]
    trim = labels['trim']
    mem[0x0200:0x0203] = [0x20, trim & 255, trim >> 8]
    maps = [M.live_offsets(q) for q in range(4)]
    for buf in range(2):
        for old in range(8):
            for new in range(8):
                # The gather has already replaced every live byte. Only the bytes that just fell
                # outside the lens need clearing.
                expected = bytearray([0xA5] * 512)
                mem[0x7000:0x7200] = expected
                mem[labels['zpbuf']] = buf
                mem[labels['zlevp']] = new
                for q, offsets in enumerate(maps):
                    prev, now = M.NT[q][old], M.NT[q][new]
                    mem[labels['trfirst'] + (q & 2) + buf] = len(offsets) - prev
                    for i in offsets[len(offsets) - prev : len(offsets) - now]:
                        expected[256 * buf + 64 * q + i] = 0
                cpu.pc = 0x0200
                for _ in range(2000):
                    cpu.step()
                    if cpu.pc == 0x0203:
                        break
                assert cpu.pc == 0x0203 and bytes(mem[0x7000:0x7200]) == expected, (buf, old, new)
                for q in (0, 2):
                    assert mem[labels['trfirst'] + q + buf] == len(maps[q]) - M.NT[q][new]
    print('PASS: 128 lens buffer transitions')


def main():
    program = B.host()
    labels = {
        key: int(value, 16 if prefix else 10)
        for key, prefix, value in re.findall(
            r'(?m)^(\w+)\s*=\s*(\$?)([0-9a-fA-F]+)$', (B.OUT / 'host.lbl').read_text()
        )
    }
    check_trim(program.read_bytes(), labels)
    m = Mon(
        drives={d: '1581' for d in range(8, 12)},
        autostart=str(program),
        inject=True,
        extra=sidmodel.args(),
    )
    try:
        pc = labels['mkpar']
        bp = re.search(r'BREAK:\s+(\d+)', m.c(f'break c:{pc:04x}'))[1]
        previous = 0
        for pictures in (0, 768, 2000):
            if pictures:
                m.c(f'ignore {bp} ${pictures - previous - 1:x}')
            m.c('x', 240)
            assert m.pc() == pc and int.from_bytes(m.mem(0x342, 2), 'little') == pictures
            frames = int.from_bytes(m.mem(labels['zfc'], 2), 'little')
            if not pictures:
                start = frames
            else:
                elapsed = (frames - start) & 0xFFFF
                print(
                    f'{pictures} pictures in {elapsed} PAL frames: {50 * pictures / elapsed:.2f} pictures/s'
                )
            previous = pictures
    finally:
        m.close()


if __name__ == '__main__':
    main()
