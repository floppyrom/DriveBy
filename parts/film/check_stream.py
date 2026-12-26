"""The film's picture loader (film_host fs_pump, ts_unpack, tsinc) in py65 against the built stream:
pages arrive in the ring at random calls of dc_service (none, one or several, as room allows); after
each picture every part must be at its destination and the ring released up to the next picture.

    python3 parts/film/check_stream.py [seed]
"""

import random
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import demotools as T

OUT = Path(__file__).resolve().parents[2] / 'build' / 'phoenix' / 'film'
BUS = 0x0A  # diskxor: the stream on disk, xored for dd00 = 2


def illegal(q):
    """the two undocumented opcodes the decoder uses (64tass -cpu 6502i), py65 having none"""

    def lax(self):  # $b3 lax (zp),y
        self.opLDA(self.IndirectYAddr)
        self.x = self.a
        self.pc += 1

    def alr(self):  # $4b alr #: and, then lsr
        self.a &= self.ByteAt(self.pc)
        self.p = (self.p & ~self.CARRY) | (self.a & 1)
        self.a >>= 1
        self.FlagsNZ(self.a)
        self.pc += 1

    q.instruct[0xB3], q.instruct[0x4B] = lax, alr
    q.cycletime[0xB3], q.cycletime[0x4B] = 5, 2


def main():
    rnd = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    h = T.syms(OUT / 'film_host.lbl')
    rp, pring = h['RP'], h['PRING']
    prg = (OUT / 'film_host.prg').read_bytes()
    q = MPU()
    illegal(q)
    load = prg[0] | prg[1] << 8
    q.memory[load : load + len(prg) - 2] = list(prg[2:])
    pages = (OUT / 'blob_pages.inc').read_text().split('.byte')[1].split(',')
    pages = [int(p) for p in pages]
    parts = [int(p) for p in (OUT / 'blob_parts.inc').read_text().split('.byte')[1].split(',')]
    stream = bytes(v ^ BUS for v in (OUT / 'film8.d81').read_bytes()[: 256 * sum(pages)])
    rec = h['picture']
    WRITE, READ = 8, 9  # WF_DK_WRITE, WF_DK_READ: wfdefs.inc
    sent = 0
    calls = 0
    q.memory[h['dc_service']] = 0x60  # rts: the ring is fed here, in Python
    for k in range(1, 1 + len(pages)):
        q.memory[h['film_scene']] = k - 1
        q.memory[h['fs_ready']] = 0
        q.memory[0x01FF] = 0
        q.memory[0x0200:0x0203] = [0x20, h['fs_pump'] & 255, h['fs_pump'] >> 8]
        q.pc, q.sp = 0x0200, 0xFF
        n = 0
        while q.pc != 0x0203 or not q.memory[h['fs_ready']]:
            if q.pc == h['dc_service'] or q.pc == 0x0203:
                calls += 1
                w, r = q.memory[rec + WRITE], q.memory[rec + READ]
                room = pring - 1 - (w - r) % pring
                for _ in range(
                    min(room, rnd.choice((0, 0, 1, 1, 2, 4)), len(stream) // 256 - sent)
                ):
                    a = (rp + w) * 256
                    q.memory[a : a + 256] = list(stream[sent * 256 : (sent + 1) * 256])
                    w = (w + 1) % pring
                    sent += 1
                q.memory[rec + WRITE] = w
                if q.pc == 0x0203:  # fs_pump returned early: too few pages to start
                    q.pc, q.sp = 0x0200, 0xFF
            q.step()
            n += 1
            assert n < 20_000_000, f'stuck at ${q.pc:04x}'
        files = (
            [
                f'blob{k}_{part}'
                for part in ['block', 'fx', 'col'] + [f'spare{i}' for i in range(parts[k - 1] - 3)]
            ]
            if k < len(pages)
            else [f'blob_end_{part}' for part in ('sprites', 'patches', 'none')]
        )
        for part in files:
            raw = (OUT / f'{part}.raw.prg').read_bytes()
            at = raw[0] | raw[1] << 8
            got = bytes(q.memory[at : at + len(raw) - 2])
            assert got == raw[2:], (
                k,
                part,
                hex(at),
                next(i for i in range(len(got)) if got[i] != raw[2 + i]),
            )
        used = sum(pages[:k])
        assert sent >= used and q.memory[rec + READ] == used % pring, (
            k,
            sent,
            used,
            q.memory[rec + READ],
        )
        print(
            f'{f"scene {k}" if k < len(pages) else "the end"}: {pages[k - 1]} pages unpacked from the ring, every part in place'
        )
    print(f'PASS {sum(pages)} pages, {calls} service calls')


if __name__ == '__main__':
    main()
