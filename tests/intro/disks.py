"""The drive checks' disks on the starting grid (parts/intro/voice/gate.s) in x64sc, drives 8-11 on:
both sound disks in from the start, only disk 3, none (then disk 2 and disk 3 one at a time, in
either order), and disk 2 in drive 10 (rejected). A disk waits under its drive until its header is
right, then rises into it, alone or disk 3 after disk 2; the line of text names the ones missing;
the lights, the flag and GENTLEMEN come only when both are in. Then drives 10, 9 and 11 switched on
one after the other: each lights up and stays on. The screen never stands still, not even while a
drive starts up. Every frame's grid, disks and text against the model (voice.py checks). Last, who
is on the bus: the answers the C64 gets (driveby_start.s bus_there) have to be right however long
its interrupt takes.

    . .tools/env.sh && python3 tests/intro/disks.py [--shots DIR]
"""

import argparse
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'wulf64' / 'tools'))
sys.path.insert(0, str(ROOT / 'parts' / 'intro' / 'voice'))
from mon import Mon

sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
import demotools as T
import sidmodel
import voice

PHX = ROOT / 'build' / 'phoenix'
D81 = ROOT / 'build' / 'sand' / 'sand_08.d81'
LABELS = ROOT / 'build' / 'driveby' / 'driveby_intro.lbl'
VSCR = 0xE000
IN = voice.grid.STEPS


def frame(m, labels):
    """at vs_painted: the C64's state, its screen compared with the model's"""
    at = labels['vs_ph']
    b = m.mem(at, 64)

    def get(name, n=1):
        return (
            b[labels[name] - at] if n == 1 else list(b[labels[name] - at : labels[name] - at + n])
        )

    s = {
        k: get('vs_' + k)
        for k in ('cur', 'want', 'rvf', 'rv0', 'rv1', 'sky', 'wave', 'known', 'lit')
    }
    s |= {
        'dst': get('vs_dst', 4),
        'oink': get('vs_oink', 4),
        'led': get('vs_led', 4),
        'step': get('vs_step', 2),
    }
    scr, col, chars = voice.checks(
        *(s[k] for k in ('dst', 'oink', 'led', 'step', 'cur', 'rvf', 'rv1'))
    )
    got, ink = bytearray(m.mem(VSCR, 800)), bytes(c & 15 for c in m.mem(0xD800, 800))
    arrows = []
    for k in (0, 1):
        a = 40 * voice.grid.ARROW_ROW + voice.grid.DISK_COL[k] + 1
        arrows.append(got[a : a + 2] == bytes(voice.grid.art()[4]))
        if s['step'][k] == 0 and s['dst'][k + 1] == voice.RUNS and arrows[k]:
            got[a : a + 2] = bytes(2)
    wrong = [i for i in range(800) if got[i] != scr[i] or scr[i] and ink[i] != col[i]]
    if wrong:
        i = wrong[0]
        raise AssertionError(
            f'{s}: row {i // 40}, column {i % 40}: {got[i]} in {ink[i]}, not {scr[i]} in {col[i]}'
        )
    for code, g in chars.items():
        if m.mem(0xE800 + 8 * code, 8) != g:
            raise AssertionError(f'{s}: character {code} of the text or a disk differs')
    return s, arrows


def emulator(drives, mounted):
    disks = {8: str(D81)}
    for drive, disk in mounted.items():
        disks[drive] = str(PHX / f'disk{disk}.d81')
    return Mon(
        drives={d: '1581' for d in drives}, disks=disks, autostart=str(D81), extra=sidmodel.args()
    )


def stepper(name, m, labels):
    """run on to the checks; a function that runs one frame of them"""
    addr = labels['vs_painted']
    m.c(f'break {addr:04x}')
    deadline = time.monotonic() + 300
    while True:  # the unpacker uses these addresses before
        m.c('x', 180)
        if (
            m.mem(labels['intro_stage'], 1)[0] in (0x22, 0x23, 0x25, 0x24, 0x30)
            and m.mem(addr, 1) == b'\x4c'
        ):
            break

    def clock():
        return int(re.search(r'\.;[0-9a-f]{4} .* (\d+)\s', m.c('r', 2)).group(1))

    last = [clock()]

    def step():
        for _ in range(60):  # a command given in the middle of a frame leaves a prompt of its own
            if time.monotonic() > deadline:
                raise TimeoutError(name)
            if f'(C:${addr:04x})' in m.c('x', 3) and m.pc() == addr:
                now = clock()
                gap, last[0] = (now - last[0]) / 19656, now
                if gap > 2.5:  # PAL frames; a drive starts up for 170
                    raise AssertionError(f'{name}: the screen stood still for {gap:.0f} frames')
                return frame(m, labels)
        raise AssertionError(f'{name}: the drive checks stopped')

    return step


def late(name, order, labels, shots):
    """only drive 8 on; the others switched on in this order, 9 and 10 with their disks in"""
    m = emulator([8], {})
    log = []
    try:
        step = stepper(name, m, labels)
        on, n, shot, ran = [8], 0, 0, set()
        while True:
            s, _ = step()
            now = {d for d in range(8, 12) if s['dst'][d - 8] == voice.RUNS}
            if not ran <= now:
                raise AssertionError(f'{name}: drives {ran - now} went out')
            ran = now
            if not ran <= set(on):
                raise AssertionError(f'{name}: drives {ran} run, {on} are on')
            if shots:
                m.c(f'screenshot "{shots / f"{name}-{shot:03d}.bmp"}" 0', 2)
                shot += 1
            off = [d for d in range(9, 12) if d not in on]
            if s['wave']:
                if off or s['step'] != [IN, IN] or s['cur'] != voice.GO:
                    raise AssertionError(f'{name}: the start too early: {s}')
                break
            still = (
                off
                and s['cur'] == sum(1 << (d - 9) for d in off)
                and not s['rv1']
                and ran == set(on)
            )
            n = n + 1 if still else 0
            if n == 60:
                log.append(voice.LINES[s['cur']][1])
                d = order[len(on) - 1]
                m.c(f'resourceset "Drive{d}Type" "1581"', 1)
                if d < 11:
                    m.c(f'attach "{PHX / f"disk{d - 7}.d81"}" {d:x}', 2)
                on.append(d)
                n = 0
        return f'PASS {name}: ' + ', then '.join(log + ['the start'])
    finally:
        m.close()


def answers(name, on, first, labels):
    """these drives on for good: who answers on the bus, 8 times for each of 30 lengths of the
    interrupt"""
    m = emulator(on, {d: d - 7 for d in on if d in (9, 10)})
    try:
        step = stepper(name, m, labels)
        for _ in range(150):
            step()
        # vs_painted: jmp vs_ix. Before it, over spent bytes, a loop of so many times 5 cycles.
        end, spare = m.mem(labels['vs_painted'] + 1, 2), 0x9600
        m.c(f'> {spare:04x} a2 01 ca d0 fd 4c {end[0]:02x} {end[1]:02x}')
        m.c(f'> {labels["vs_painted"] + 1:04x} {spare & 255:02x} {spare >> 8:02x}')
        m.c('delete')
        m.c(f'break {labels["intro_answers"]:04x}')
        want, n = sum(1 << d - 8 for d in on if d > 8), 0
        for loops in range(first, first + 60, 2):
            m.c(f'> {spare + 1:04x} {loops:02x}')
            for _ in range(8):
                m.c('x', 20)
                got = m.mem(labels['intro_there'], 1)[0]
                if got != want:
                    raise AssertionError(
                        f'{name}: drives {on} on, the C64 sees {got:04b}, the interrupt {5 * loops} cycles longer'
                    )
                n += 1
        return f'PASS {name}: {n} answers, drives {on} on'
    finally:
        m.close()


def run(name, mounted, order, labels, shots):
    m = emulator(range(8, 12), mounted)
    log = []
    try:
        step = stepper(name, m, labels)
        there = [mounted.get(d) == d - 7 for d in (9, 10)]
        todo, n, shot = list(order), 0, 0
        path = [[], []]
        while True:
            s, arrows = step()
            for k in (0, 1):
                if s['step'][k] != 255 and (not path[k] or path[k][-1] != s['step'][k]):
                    path[k].append(s['step'][k])
                if s['step'][k] not in (0, 255) and not there[k]:
                    raise AssertionError(f'{name}: disk {k + 2} rises before it is in')
                if arrows[k] and s['step'][k]:
                    raise AssertionError(f'{name}: an arrow over disk {k + 2}, which is on its way')
            if shots and (shot or max(s['step']) not in (0, 255)):
                m.c(f'screenshot "{shots / f"{name}-{shot:03d}.bmp"}" 0', 2)
                shot += 1
            missing = [k for k in (0, 1) if not there[k]]
            if missing:
                if s['sky'] or s['wave'] or s['cur'] == voice.GO or m.mem(0xD015, 1)[0]:
                    raise AssertionError(f'{name}: the start with disks {missing} missing')
                want = {(0,): 8, (1,): 9, (0, 1): 10}[tuple(missing)]
                still = (
                    s['cur'] == want
                    and not s['rv1']
                    and all(s['step'][k] == (IN if there[k] else 0) for k in (0, 1))
                )
                n = n + 1 if still else 0
                if n == 60:  # all of the line shown, a while; then the next disk goes in
                    log.append(voice.LINES[want][1])
                    disk = todo.pop(0)
                    m.c(f'attach "{PHX / f"disk{disk}.d81"}" {disk + 7:x}', 2)
                    there[disk - 2] = True
                    n = 0
            elif s['wave']:
                if s['step'] != [IN, IN] or s['dst'] != [voice.RUNS] * 4 or s['cur'] != voice.GO:
                    raise AssertionError(f'{name}: the start too early: {s}')
                break
        for k in (0, 1):
            if path[k] != list(range(IN + 1)):
                raise AssertionError(f'{name}: disk {k + 2} moved {path[k]}')
        return f'PASS {name}: ' + ', then '.join(log + ['both disks rise, the start'])
    finally:
        m.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    if args.shots:
        args.shots.mkdir(exist_ok=True, parents=True)
    labels = T.syms(LABELS)
    cases = [
        ('preloaded', {9: 2, 10: 3}, []),
        ('reverse', {10: 2}, [3, 2]),
        ('forward', {}, [2, 3]),
        ('one', {10: 3}, [2]),
    ]
    with ThreadPoolExecutor(2) as pool:  # two emulators at a time
        jobs = [pool.submit(run, *c, labels, args.shots) for c in cases]
        jobs.insert(0, pool.submit(late, 'late', [10, 9, 11], labels, args.shots))
        jobs += [
            pool.submit(answers, 'answers', on, first, labels)
            for on, first in (([8, 9, 10], 1), ([8, 10], 2))
        ]
        for job in jobs:
            print(job.result(), flush=True)
    print('PASS')


if __name__ == '__main__':
    main()
