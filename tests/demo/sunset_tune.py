"""First sunset's tune in the demo, in x64sc: every value its faster player (parts/flock/player.s)
writes to the SID, call by call, against the tune's own player in py65: from its start with the
scene, while the birds fly, through the scene's exit and on under the next title card, until it has
faded out.

    . .tools/env.sh && python3 parts/demo/build.py && python3 tests/demo/sunset_tune.py [seconds of
    the scene]

parts/flock/build.py has played the whole song with both players (tools/fastsid.py); this shows that
nothing in the demo cuts into the new one: not its zero page, not its places in memory, not the
sprites' interrupts. The scene sets the volume at the first calls itself (parts/flock/build.py
INTROVOL). The log takes about 100 MB for a minute. x64sc-validated only."""

import sys
import tempfile
import time
from pathlib import Path

import landing_tune as T
from landing_tune import ROOT, D, F, K, L, Mon, code, sidmodel

E = D.syms(T.BUILD / 'endgo.lbl')
B = D.load('flock_build', ROOT / 'parts' / 'flock' / 'build.py')


def capture(path, seconds):
    disk = str(T.BUILD / 'demo.d81')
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

    def word(at):
        return int.from_bytes(m.mem(at, 2), 'little')

    try:
        until(lambda: m.mem(0xC000, 1)[0] == 0 and 20 < word(0xC002) < 5000, 60, 'the Dogfight')
        m.c('> 0313 5a')  # no auto-advance
        m.c('> 035e 04')
        until(
            lambda: (
                m.mem(L['start'], 16) == code(T.BUILD / 'jelly' / 'jelly.prg', L['start'])
                and 100 < word(0x0346) < 5000
            ),
            60,
            'Soft Landing',
        )
        m.c(f'break c:{K["SID_INIT"]:04x}')
        m.c('> 035e 01')
        for _ in range(12):
            m.c('x', 10)
            if m.pc() == K['SID_INIT']:
                break
        else:
            sys.exit('the tune did not start')
        m.c('delete')
        (
            m.c(f'trace exec c:{K["SID_INIT"]:04x}'),
            m.c(f'trace exec c:{K["SID_PLAY"]:04x}'),
            m.c('trace store c:d400 d418'),
        )
        m.c(f'logname "{path}"'), m.c('log on')
        m.c(f'g {K["SID_INIT"]:04x}', 0.2)
        until(lambda: word(0x0346) >= 50 * seconds, 100, 'its time')
        r = m.mem(0x0340, 12)
        print(
            f'the scene: {r[0] | r[1] << 8} frames in {r[6] | r[7] << 8} PAL frames, {r[4] | r[5] << 8} late'
        )
        T.leave(m, 3, E['fd_end'])
        m.c('log off')
    finally:
        m.close()


def main():
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 45
    image, load, init, play = F.psid(B.SID)
    q = F.machine([(load, image)])
    voices = len((B.OUT / 'voices.bin').read_bytes())
    player = [range(load, load + len(image)), range(K['SID_VOICES'], K['SID_VOICES'] + voices)]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'sunset.log'
        capture(path, seconds)
        n = writes = 0
        fade = T.Fade()
        for n, got in enumerate(T.calls(path, (K['SID_INIT'], K['SID_PLAY']), player)):
            q.memory.sid = []
            if 0 < n <= len(B.INTROVOL):
                list.__setitem__(q.memory, 0x1082, B.INTROVOL[n - 1])
            F.call(q, play if n else init)
            if not fade.same(got, q.memory.sid):
                sys.exit(f"FAIL  call {n}: {got}\nthe tune's own player: {q.memory.sid}")
            writes += len(got)
    fade.check()
    good = n > 100 * seconds
    print(
        f"{'PASS' if good else 'FAIL'}  {writes:,} writes to the SID in {n:,} calls, all as the tune's own player makes them"
    )
    sys.exit(not good)


if __name__ == '__main__':
    main()
