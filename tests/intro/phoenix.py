"""The intro's boot disk in x64sc to the Phoenix film: four 1581s, disk 1 (build/sand/sand_08.d81)
in drive 8, disks 2 and 3 (build/phoenix/disk2.d81, disk3.d81) in drives 9 and 10. The dissolve,
the digi, the setup screen, NUFLIX, the film's load under the picture (the picture stays), the
start: checks that the Wulf64 player is running and that the film's
scenes change (film_scene). --end: on through the film's end and the demo chain (BOOT, the
joystick part, the jelly creatures, the flock, the end part).

    . .tools/env.sh && python3 tests/intro/phoenix.py [--build] [--end] [--diag] [--shots dir]
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)
sys.path.insert(0, str(FW / 'tools'))
sys.path.insert(0, str(ROOT / 'parts' / 'intro' / 'sand'))
from mon import Mon

sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
import build as B
import demotools as T
import sidmodel

PHX = ROOT / 'build' / 'phoenix'
IDLEOFF = 0x0313  # parts/demo/idle.inc: at $5a no part goes on by itself, as in tests/demo/chain.py


def chain(m):
    """after the film: BOOT, the joystick part, space, the jelly creatures, space, the flock, space,
    the end part (tests/demo/chain.py's checks; its space hook at $035e)"""

    def w(r, i):
        return r[i] | r[i + 1] << 8

    du = T.syms(ROOT / 'build' / 'demo' / 'flock' / 'flock.lbl')
    dp = (ROOT / 'build' / 'demo' / 'flock' / 'flock.prg').read_bytes()
    sig = dp[du['start'] - (dp[0] | dp[1] << 8) + 2 :][:16]
    end = T.syms(ROOT / 'build' / 'demo' / 'end.lbl')
    ep = (ROOT / 'build' / 'demo' / 'end.prg').read_bytes()
    esig = ep[end['start'] - (ep[0] | ep[1] << 8) + 2 :][:16]

    def until(what, test, limit=400):
        t0, last = time.time(), [None]
        while time.time() - t0 < limit:
            m.run(1.0)
            if test(last):
                print(f'  {what}: runs ({time.time() - t0:.0f} s)', flush=True)
                return True
        print(
            f'  FAIL: {what} did not start; pc ${m.pc() or 0:04x}, border {m.mem(0xD020, 1)[0] & 15}, drives '
            f'{", ".join(f"${m.pc(dev=d) or 0:04x}" for d in (8, 9, 10, 11))}',
            flush=True,
        )
        if '--diag' in sys.argv:
            print(m.c('r'), flush=True)
            for a0 in (0x0090, 0x00B0, 0x01E0, 0x0280, 0x0314, 0x0334, 0x0801, 0x1000, 0xDD00):
                print(f'${a0:04x}', m.mem(a0, 32).hex(), flush=True)
            for d in (8, 9, 10, 11):
                print(
                    d,
                    f'${m.pc(dev=d) or 0:04x}',
                    '$4000',
                    m.mem(0x4000, 4, dev=d).hex(),
                    '$0c40',
                    m.mem(0x0C40, 48, dev=d).hex(),
                    '$0300',
                    m.mem(0x0300, 16, dev=d).hex(),
                    flush=True,
                )
        return False

    def counting(addr, off):
        def test(last):
            v = w(m.mem(addr, off + 2), off)
            good = last[0] is not None and 4 <= v < 0x8000 and 0 < v - last[0] < 1000
            last[0] = v
            return good

        return test

    m.c(f'> {IDLEOFF:04x} 5a')  # no auto-advance: see main
    if not until('the joystick part', counting(0xC000, 2)):
        return False
    m.c(f'> {IDLEOFF:04x} 5a')
    m.c('> 02a1 ff')  # as in the fight's big blast: the KERNAL's RS-232 flag lies under it
    m.c('> 035e 04')
    if not until('the jelly creatures', counting(0x0340, 6)):  # its composes, RES + 6
        return False
    m.c(f'> {IDLEOFF:04x} 5a')
    m.c('> 035e 01')
    st = counting(0x0340, 2)  # its steps, RES + 2
    if not until('the flock', lambda last: st(last) and m.mem(du['start'], 16) == sig):
        return False
    m.c('> 035e 03')
    ec = counting(0x0340, 2)  # its pictures, RES + 2
    return until('the end part', lambda last: m.mem(end['start'], 16) == esig and ec(last))


def main():
    argv = sys.argv[1:]
    if '--build' in argv:
        B.main([])
    shots = Path(argv[argv.index('--shots') + 1]) if '--shots' in argv else None
    intro = T.syms(ROOT / 'build' / 'driveby' / 'driveby_intro.lbl')
    launch = T.syms(PHX / 'launch.lbl')
    res = PHX / 'film'
    host = T.syms(res / 'film_host.lbl')
    prg = (res / 'film_host.prg').read_bytes()
    offset = host['main'] - int.from_bytes(prg[:2], 'little') + 2
    sig = prg[offset : offset + 10]
    d81 = B.OUT / 'sand_08.d81'
    m = Mon(
        drives={d: '1581' for d in range(8, 12)},
        disks={8: str(d81), 9: str(PHX / 'disk2.d81'), 10: str(PHX / 'disk3.d81')},
        autostart=str(d81),
        extra=sidmodel.args(),
    )
    ok = False
    try:
        t0 = time.time()
        last, scenes, n, started = None, set(), 0, False
        while time.time() - t0 < 2400:
            # In warp, a second can skip the last scene and land in the joystick part,
            # whose addresses overlap the film's. Sample more often during the film.
            m.run(0.05 if last and last[1] == 2 else 0.15 if started else 0.5)
            st = m.mem(intro['intro_stage'], 1)[0]
            ls = m.mem(launch['state'], 2)
            pc = m.pc()
            key = (st, ls[0])
            if not started and key != last:
                print(
                    f'  {time.time() - t0:5.0f} s: stage ${st:02x}, launcher state {ls[0]} ({ls[1]}), pc ${pc or 0:04x}',
                    flush=True,
                )
                last = key
                if shots:
                    shots.mkdir(parents=True, exist_ok=True)
                    m.c(f'screenshot "{shots / f"phx{n:02d}.bmp"}" 0', 1.0)
                    n += 1
            io = m.mem(1, 1)[0] & 7 in (5, 6, 7)  # an unpacker has the RAM there instead
            if not started and ls[0] == 0 and io and m.mem(0xD020, 1)[0] & 15 == 2:
                print('  FAIL: a film load failed (the red border)', flush=True)
                break
            if shots and key[1] == 2 and not started:
                m.c(f'screenshot "{shots / f"fade{n:02d}.bmp"}" 0', 1.0)
                n += 1
            playing = m.mem(host['main'], len(sig)) == sig and m.mem(host['playing'], 1) == b'\x01'
            if playing:
                if not started:
                    m.c(f'> {IDLEOFF:04x} 5a')
                    started = True
                sc = m.mem(host['film_scene'], 1)[0]
                frame = int.from_bytes(m.mem(host['graphics_frames'], 2), 'little')
                if sc not in scenes:
                    print(f'  Scene {sc}, frame {frame}', flush=True)
                scenes.add(sc)
                if shots:
                    shots.mkdir(parents=True, exist_ok=True)
                    m.c(f'screenshot "{shots / f"film{len(scenes):02d}_{n:02d}.bmp"}" 0', 1.0)
                    n += 1
                if len(scenes) >= 3 and not ok:
                    ok = True
                    print(f'  PASS: the film runs, scenes {sorted(scenes)}', flush=True)
                    if '--end' not in argv:
                        break
                if '--end' in argv and ok and sc == 7:
                    ok = chain(m)
                    break
                m.run(0.35 if '--end' in argv else 2.0)
            elif started:
                ok = False
                break
        else:
            ok = False
            print('  FAIL: timeout', flush=True)
    finally:
        m.close()
    print('PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
