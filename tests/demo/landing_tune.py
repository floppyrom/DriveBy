"""Soft Landing's tune in the demo, in x64sc: every value its faster player (parts/jelly/player.s)
writes to the SID, call by call, against the tune's own player in py65: from its first call through
the scene, its exit and on under the next title card, while the next scene loads round it, until it
has faded out (parts/demo/fade.inc): then only the volume may differ, a step lower each time.

    . .tools/env.sh && python3 parts/demo/build.py && python3 tests/demo/landing_tune.py [seconds of
    the scene]

parts/jelly/build.py has played the whole song with both players (tools/fastsid.py); this shows that
nothing in the demo cuts into the new one: not its zero page, not its places in memory, not the
sky's interrupts. The log takes about 100 MB for a minute. x64sc-validated only."""

import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tests')]
import demotools as D
import fastsid as F
import sidmodel
from mon import Mon

BUILD = ROOT / 'build' / 'demo'


L = D.syms(BUILD / 'jelly' / 'jelly.lbl')
K = D.syms(BUILD / 'flock' / 'flock.lbl')
PLAYER = [range(L['SID_LOAD'], L['SID_END'])]  # the tune's player: in its image, beside it
for f in (ROOT / 'build' / 'jelly-part').glob('player_????.bin'):
    PLAYER.append(range(int(f.stem[-4:], 16), int(f.stem[-4:], 16) + f.stat().st_size))
PLAYER.append(range(K['V1AT'], K['V1AT'] + 256))
MUTE = 0x0207  # parts/demo/xmusic.inc XM_MUTE: 1 from a fade's end to the next part's exit
FADE = D.syms(BUILD / f'fade_{K["V1AT"] + 256:04x}.lbl')  # its code lies behind that page


def code(prg, at):
    """a program's first 16 bytes from an address on"""
    start, body = D.program(prg)
    return body[at - start :][:16]


def leave(m, hook, end):
    """the tests' space ($035e), then on until the tune has faded (end: fade.inc's fd_end)"""
    m.c(f'break c:{end:04x} if (@cpu:${MUTE:04x} == $00)')
    m.c(f'> 035e {hook:02x}')
    m.c('x', 100)
    if m.pc() != end:
        sys.exit(f"the fade's end: not reached; pc ${m.pc():04x}")


def capture(path, seconds):
    disk = str(BUILD / 'demo.d81')
    m = Mon(
        drives={8 + i: '1581' for i in range(4)},
        disks={8: disk},
        autostart=disk,
        extra=sidmodel.args(),
    )

    def until(cond, limit, what):
        t0 = time.time()
        while time.time() - t0 < limit:
            m.run(0.5)
            if cond():
                return
        sys.exit(f'{what}: not reached; pc ${m.pc():04x}')

    try:

        def count():
            return int.from_bytes(m.mem(0xC002, 2), 'little')

        until(lambda: m.mem(0xC000, 1)[0] == 0 and 20 < count() < 5000, 60, 'the Dogfight')
        m.c('> 0313 5a')  # no auto-advance
        m.c(f'break c:{L["SID_INIT"]:04x}')
        m.c('> 035e 04')
        m.c('x', 60)
        if m.pc() != L['SID_INIT']:
            sys.exit('the tune did not start')
        m.c('delete')
        (
            m.c(f'trace exec c:{L["SID_INIT"]:04x}'),
            m.c(f'trace exec c:{L["SID_PLAY"]:04x}'),
            m.c('trace store c:d400 d418'),
        )
        m.c(f'logname "{path}"'), m.c('log on')
        m.c(f'g {L["SID_INIT"]:04x}', 0.2)
        until(
            lambda: (
                m.mem(L['start'], 16) == code(BUILD / 'jelly' / 'jelly.prg', L['start'])
                and 100 < int.from_bytes(m.mem(0x0346, 2), 'little') < 5000
            ),
            60,
            'the scene',
        )

        def frames():
            return int.from_bytes(m.mem(0x0344, 2), 'little')

        until(lambda: frames() >= 50 * seconds, 100, 'its time')
        r = m.mem(0x0340, 10)
        print(
            f'the scene: {r[6] | r[7] << 8} pictures in {frames()} PAL frames, {r[8] | r[9] << 8} late'
        )
        leave(m, 1, FADE['fd_end'])  # the volcano erupts first
        m.c('log off')
    finally:
        m.close()


class Fade:
    """compares calls; once the volume is not the tune's own, it must go down by single steps, to 0"""

    def __init__(self):
        self.levels = []

    def same(self, got, want):
        if got == want and not self.levels:
            return True
        if [r for r, _ in got] != [r for r, _ in want]:
            return False
        for (r, v), (_, w) in zip(got, want):
            if r == 0xD418 and v & 0xF0 == w & 0xF0:
                if not self.levels or self.levels[-1] != v & 15:
                    self.levels.append(v & 15)
            elif v != w:
                return False
        return True

    def check(self):
        if len(self.levels) < 2 or self.levels != list(range(self.levels[0], -1, -1)):
            sys.exit(f'FAIL  the volume at the end: {self.levels}')
        print('it fades out in single steps')


def calls(path, starts=(L['SID_INIT'], L['SID_PLAY']), player=PLAYER):
    """the log by call: the player's writes (register, value). (Others go to the RAM under the I/O:
    the volcano's sprites, the title card's.)"""
    starts = tuple(f'(Trace  exec {a:04x})'.encode() for a in starts)
    store, now = re.compile(rb'\(Trace store ([0-9a-f]{4})\)'), None
    with open(path, 'rb') as log:
        for line in log:
            if any(s in line for s in starts):
                if now is not None:
                    yield now
                now = []
            elif now is not None and (hit := store.search(line)):
                op = next(log)
                pc, src = (
                    int(re.search(rb'C:([0-9a-f]{4})', op)[1], 16),
                    re.search(rb'\bST([AXY])\b', op)[1],
                )
                v = int(op.split(b' ' + src + b':')[1][:2], 16)
                if any(pc in r for r in player):
                    now.append((int(hit[1], 16), v))
    yield now


def main():
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 45
    image, load, init, play = F.psid(ROOT / 'parts' / 'jelly' / 'music' / 'Chaos.sid')
    q = F.machine([(load, image)])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'landing.log'
        capture(path, seconds)
        n = writes = 0
        fade = Fade()
        for n, got in enumerate(calls(path)):
            q.memory.sid = []
            F.call(q, play if n else init)
            if not fade.same(got, q.memory.sid):
                sys.exit(f"FAIL  call {n}: {got}\nthe tune's own player: {q.memory.sid}")
            writes += len(got)
    fade.check()
    good = n > 200 * seconds
    print(
        f"{'PASS' if good else 'FAIL'}  {writes:,} writes to the SID in {n:,} calls, all as the tune's own player makes them"
    )
    sys.exit(not good)


if __name__ == '__main__':
    main()
