"""Dogfight's tune in the demo, in x64sc: every value it writes to the SID, call by call, against the
tune's own player in py65, from its first call under the part's title card until it has faded out
under the next one. In between it moves twice while it plays (parts/demo/movetune.inc): from where the
part's picture goes to its own place, and at the exit out of the next card's way, while the parts load
round it.

    . .tools/env.sh && python3 parts/demo/build.py && python3 tests/demo/dogfight_tune.py [seconds of
    the scene]

x64sc-validated only."""

import re
import sys
import tempfile
import time
from pathlib import Path

import landing_tune as T
from landing_tune import BUILD, ROOT, D, F, Mon, sidmodel

SID = ROOT / 'parts' / 'joystick' / 'music' / 'Cheers_and_Tributes.sid'
J = D.syms(BUILD / 'joystick.lbl')
B = D.syms(BUILD / 'boot.lbl')


def place(name):
    """where a move goes to: the tune's bytes there and its call"""
    text = (BUILD / f'movetune_{name}.inc').read_text()
    at, play = (int(re.search(rf'(?m)^{n}\s*= \$(\w+)', text)[1], 16) for n in ('MT_TO', 'MT_PLAY'))
    size = int(re.search(r'(?m)^MT_LEN\s*= (\d+)', text)[1])
    return range(at, at + size), play


def capture(path, seconds):
    disk = str(BUILD / 'demo.d81')
    m = Mon(
        drives={8 + i: '1581' for i in range(4)},
        disks={8: disk},
        autostart=disk,
        extra=sidmodel.args(),
    )

    def to(at, limit):
        m.c(f'break c:{at:04x}')
        m.c('x', limit)
        if m.pc() != at:
            sys.exit(f'${at:04x} not reached; pc ${m.pc():04x}')
        m.c('delete')

    def trace(*calls):
        for at in calls:
            m.c(f'trace exec c:{at:04x}')
        m.c('trace store c:d400 d418')

    try:
        to(B['TUNE_INIT'], 90)
        trace(B['TUNE_INIT'], B['TUNE_PLAY'], J['TUNE_PLAY'])
        m.c(f'logname "{path}"'), m.c('log on')
        m.c(f'g {B["TUNE_INIT"]:04x}', 0.2)
        t0, pictures = time.time(), 0
        while not 20 < pictures < 5000:
            m.run(0.5)
            state = m.mem(J['RES'], 4)
            pictures = 0 if state[0] else state[2] | state[3] << 8
            if time.time() - t0 > 60:
                sys.exit(f'the scene: not reached; pc ${m.pc():04x}')
        m.c('> 0313 5a')  # no auto-advance
        m.run(seconds)
        m.c('> 035e 04')
        to(J['exit'], 60)
        trace(J['TUNE_PLAY'], place('away')[1])
        T.leave(m, 0, D.syms(BUILD / 'jellygo.lbl')['fd_end'])
        m.c('log off')
    finally:
        m.close()


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 5
    (home, play), (away, last) = place('home'), place('away')
    first = range(B['TUNE_INIT'], B['TUNE_INIT'] + len(home))
    image, load, init, call = F.psid(SID)
    q = F.machine([(load, image)])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'dogfight.log'
        capture(path, seconds)
        n = writes = 0
        fade = T.Fade()
        starts = B['TUNE_INIT'], B['TUNE_PLAY'], play, last
        for n, got in enumerate(T.calls(path, starts, [first, home, away])):
            q.memory.sid = []
            F.call(q, call if n else init)
            if not fade.same(got, q.memory.sid):
                sys.exit(f"FAIL  call {n}: {got}\nthe tune's own player: {q.memory.sid}")
            writes += len(got)
    fade.check()
    good = n > 100 * seconds + 1500
    print(
        f"{'PASS' if good else 'FAIL'}  {writes:,} writes to the SID in {n:,} calls, all as the tune's own player makes them"
    )
    sys.exit(not good)


if __name__ == '__main__':
    main()
