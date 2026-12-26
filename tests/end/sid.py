"""Check every end-part SID write in PAL x64sc against Saturday Night at its original address.

    . .tools/env.sh && python3 tests/end/sid.py

Four 1581s, one song, the two restart ticks and the first 256 calls of the next song.
The monitor log needs about 130 MiB of temporary space.
"""

import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'parts' / 'end'), str(ROOT / 'wulf64' / 'tools')]
import build as B
import tune
from mon import Mon
from mpu6502x import MPU
from sidreloc import psid

REPLAY = 256


def player():
    """Run the original player in isolation. Keep repeated writes and their order."""
    image, base, init, play = psid(tune.SID)
    writes = bytearray()

    class Memory(list):
        def __setitem__(self, addr, value):
            if 0xD400 <= addr <= 0xD418:
                writes.extend((addr - 0xD400, value))
            super().__setitem__(addr, value)

    cpu = MPU()
    cpu.memory[base : base + len(image)] = image
    cpu.memory = Memory(cpu.memory)
    for addr in [init] + [play] * (tune.LOOP - 2):
        writes.clear()
        cpu.pc, cpu.a, cpu.x, cpu.y, cpu.sp = addr, 0, 0, 0, 0xFD
        cpu.memory[0x1FE] = cpu.memory[0x1FF] = 0xFF
        while cpu.pc:
            cpu.step()
        yield bytes(writes)


def reference():
    song = player()
    initial = next(song)
    yield initial
    yield from song
    yield b''  # trestore restores the player image
    yield initial  # the tune resets its voices and keeps the mixer live
    again = player()
    next(again)
    for _ in range(REPLAY):
        yield next(again)


def capture(path):
    program = B.host()
    labels = {name: f'{at:04x}' for name, at in B.T.syms(B.OUT / 'host.lbl').items()}
    m = Mon(drives={n: '1581' for n in range(8, 12)}, autostart=str(program), inject=True)
    try:
        # Only arm the writes after the standalone loader has handed control to the part.
        m.c('break c:' + labels['irqinit'])
        m.c('x', 90)
        if m.pc() != int(labels['irqinit'], 16):
            raise RuntimeError('end part did not reach irqinit')
        m.c('delete')
        tick = labels['tplay']
        m.c('trace exec c:' + tick)
        m.c('trace store c:d400 d418')
        reply = m.c('break c:' + tick)
        ident = re.search(r'BREAK:\s+(\d+)', reply)[1]
        skip = tune.LOOP + REPLAY
        reply = m.c(f'ignore {ident} ${skip:x}')
        if f'ignore the next {skip} hits' not in reply:
            raise RuntimeError(reply)
        m.c(f'logname "{path}"')
        m.c('log on')
        stop = m.c('x', 1200)
        m.c('log off')
        if f'(C:${tick.lower()})' not in stop:
            raise RuntimeError('no stop after restart')
        return int(tick, 16)
    finally:
        m.close()


def observed(path, tick):
    """the log's writes to the SID, by timer interrupt: a call that the next one cut into would show
    its last writes there"""
    marker = f'(Trace  exec {tick:04x})'.encode()
    store = re.compile(rb'\(Trace store ([0-9a-f]{4})\)')
    writes = bytearray()
    with path.open('rb') as log:
        for line in log:
            if marker in line:
                yield bytes(writes)
                writes.clear()
            elif match := store.search(line):
                op = next(log)
                src = re.search(rb'\bST([AXY])\b', op)
                if not src:
                    raise RuntimeError(f'unrecognised SID write {op!r}')
                value = int(op.split(b' ' + src[1] + b':')[1][:2], 16)
                writes.extend((int(match[1], 16) - 0xD400, value))
    if writes:
        raise RuntimeError('trace ended in the middle of a call')


def check(path, tick):
    actual = observed(path, tick)
    count = 0
    for n, want in enumerate(reference()):
        got = next(actual, None)
        if got != want:
            detail = got.hex(' ', 2) if got is not None else 'end of trace'
            raise AssertionError(f'tick {n}\nexpected {want.hex(" ", 2)}\nreceived {detail}')
        count += len(want) // 2
    if next(actual, None) is not None:
        raise AssertionError('extra timer entry')
    print(f'PASS  {count:,} SID writes across {n:,} ticks including restart')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / 'end.log'
        check(log, capture(log))
