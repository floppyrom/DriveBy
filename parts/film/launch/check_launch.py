"""launch.s's start in py65: the title card and the film unpack from where the launcher loaded them
to their places, no piece over another that is still packed. Build first.

    . .tools/env.sh && python3 parts/film/launch/check_launch.py
"""

import re
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'build' / 'phoenix'
sys.path.insert(0, str(ROOT / 'parts' / 'film'))
from check_stream import illegal  # lax, alr


def prg(name):
    b = (OUT / name).read_bytes()
    return b[0] | b[1] << 8, b[2:]


class Mem(ObservableMemory):
    """the RAM under $d000-$dfff behind the I/O unless $01 is $34; the raster runs"""

    def __init__(self):
        super().__init__()
        self.io, self.raster = [0] * 0x1000, 0
        self.subscribe_to_write(range(0xD000, 0xE000), self.wr)
        self.subscribe_to_read(range(0xD000, 0xE000), self.rd)

    def wr(self, at, v):
        if self[1] & 3:
            self.io[at - 0xD000] = v
            return self._subject[at]  # the RAM keeps its own

    def rd(self, at):
        if self[1] & 3:
            self.raster += 1
            return self.raster & 0x80 if at == 0xD011 else self.io[at - 0xD000]


def main():
    h = {
        k: int(v[1:], 16)
        for k, v in re.findall(
            r'(?m)^(\w+)\s*=\s*(\$[0-9a-f]+)\s*$', (OUT / 'launch.lbl').read_text()
        )
    }
    mem = Mem()
    mem.write(0, [0x5A] * 0x10000)
    mem[1] = 0x37
    for name in ('launch.prg', 'phxa.prg', 'phxb.prg', 'phxc.prg'):
        at, b = prg(name)
        if name == 'launch.prg':
            b = b[:0x200]  # its second half: in PHXA
        mem.write(at, list(b))
    q = MPU(memory=mem)
    illegal(q)
    q.pc, card, t0 = h['start'], None, 0
    while q.pc != 0x1000:
        q.step()
        if card is None and mem.io[0x11] == 0x3B:  # the card on: what the VIC shows
            card, t0 = bytes(mem[0x5C00:0x8000]), q.processorCycles
            colours = bytes(v & 15 for v in mem.io[0x800 : 0x800 + 1000])
        assert q.processorCycles < 8_000_000, f'lost at ${q.pc:04x}'
    sys.path.insert(0, str(ROOT / 'parts' / 'film' / 'launch'))
    import build

    want = build.card()
    assert card == want[0x400:] and colours == want[:1000], 'the card is not what the build drew'
    at, film = prg('film_host_end.prg')
    here = bytes(mem._subject[at : at + len(film)])
    for lo, hi in ((0x0A00, 0x5C00), (0xB000, at + len(film))):
        bad = [a for a in range(lo, hi) if here[a - at] != film[a - at]]
        assert not bad, f'{len(bad)} bytes of the film are wrong from ${bad[0]:04x} on'
    print(
        f"the card on after {t0 / 985248:.2f} s, the film unpacked after {q.processorCycles / 985248:.2f} s (without the VIC's share)\nPASS"
    )


if __name__ == '__main__':
    main()
