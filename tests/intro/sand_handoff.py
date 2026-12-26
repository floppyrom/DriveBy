"""The sand dissolver's boot disk in x64sc, to the DRIVE BY intro and on: LOAD and RUN from the D81
(parts/intro/sand/build.py), the dissolve on drive 8, the hand-off (the packed intro from RAM, no
disk access), the digi and the starting grid, then the intro's own flow: with four 1581s its NUFLIX
picture runs (disks 2 and 3 in drives 9 and 10); with drive 11 missing, or drive 8 alone, its setup
screen waits. The other drives that are present are on from the start.

    . .tools/env.sh && python3 tests/intro/sand_handoff.py
"""

import re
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
from grid_text import shown

RES = 0x03B0
DRIVEBY = ROOT / 'build' / 'driveby'


def label(name):
    return T.syms(DRIVEBY / 'driveby_intro.lbl')[name]


def screen(m):
    """The VIC displays RAM under the KERNAL while drive detection runs."""
    m.c('bank ram')
    try:
        return m.mem(0xE000, 1000)
    finally:
        m.c('bank cpu')


def voice_screen(m):
    # The monitor must stop in the actual player. Warp can skip the whole voice between polls and
    # the unpacker also uses these addresses.
    pc, marker, active = label('v_painted'), label('intro_stage'), label('digi_active')
    bp = re.search(r'BREAK:\s*(\d+)', m.c(f'break {pc:04x}')).group(1)
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        if f'(C:${pc:04x})' not in m.c('x', 240):
            raise AssertionError('no hand-off from sand to voice')
        if (
            m.mem(marker, 1)[0] == 0x11
            and m.mem(active, 1)[0] == 1
            and int.from_bytes(m.mem(2, 2), 'little') == 64
        ):
            break
    else:
        raise AssertionError('voice did not reach frame 64')
    m.c(f'delete {bp}')
    stats = m.mem(RES, 10)
    steps, total, eaten = [int.from_bytes(stats[i : i + 2], 'little') for i in (2, 4, 6)]
    if not steps or not total or eaten != total:
        raise AssertionError(f'bad dissolve counts {stats.hex()}')
    if not m.mem(0xD011, 1)[0] & 16 or m.mem(0xD015, 1)[0] != 255:
        raise AssertionError("the voice screen or its starter's lights are off")
    data = screen(m)
    top = data[:320]
    if not all(any(top[40 * r : 40 * r + 40]) for r in (1, 2, 3, 4, 5, 7)) or any(
        c and not 40 <= c < 128 for c in top
    ):
        raise AssertionError('invalid characters on the starting grid during the digi')
    if not all(any(data[r * 40 : (r + 1) * 40]) for r in range(20, 24)):
        raise AssertionError('the spoken words are missing during the speech')
    print(f'  {steps} steps, {eaten}/{total} grains, voice screen visible', flush=True)


def case(name, drives, want, d81, disks=None):
    print(name, flush=True)
    m = Mon(
        drives=drives,
        disks={8: str(d81), **(disks or {})},
        autostart=str(d81),
        extra=sidmodel.args(),
    )
    try:
        voice_screen(m)
        marker = label('intro_stage')
        t0 = time.time()
        seen = set()
        while time.time() - t0 < 300:
            m.run(0.1)
            seen.add(m.mem(marker, 1)[0])
            if want == 'nuflix':
                pc = m.pc()  # the displayer's loop, or the film's launcher it jumps to
                if (
                    pc is not None
                    and (0x40F0 <= pc <= 0x4100 or 0x8200 <= pc < 0x8400)
                    and m.mem(0x4104, 3) == bytes([0x4C, 0x03, 0x82])
                ):
                    picture = (DRIVEBY / 'driveby_nuflix.prg').read_bytes()
                    if m.mem(0x3000, 16) != picture[2 + 0x2000 : 2 + 0x2000 + 16]:
                        raise AssertionError('the NUFLIX displayer differs')
                    print(f'  PASS: NUFLIX runs (pc ${pc:04x})')
                    return True
            elif 0x24 in seen:
                text = (
                    'switch on drive 11.' if len(drives) == 3 else 'switch on drives 9, 10 and 11.'
                )
                if shown(m, text):
                    # A wall-time poll in warp can land exactly one revolution later.
                    # Compare at fixed gate interrupts, then check that it still waits.
                    pc = label('vs_painted')
                    bp = re.search(r'BREAK:\s*(\d+)', m.c(f'break {pc:04x}')).group(1)
                    colours = set()
                    for i in range(40):
                        if f'(C:${pc:04x})' not in m.c('x', 5):
                            raise AssertionError('drive display stopped updating')
                        colours.add(m.mem(0xD800 + 40 + 35, 1)[0] & 15)  # drive 11's outline
                        if not i:
                            first = screen(m)
                    last = screen(m)
                    if m.mem(label('vs_wave'), 1)[0] or m.mem(0xD015, 1)[0]:
                        raise AssertionError('the lights or the flag appeared with a missing drive')
                    if not any(last[800:]) or last[800:] != first[800:]:
                        raise AssertionError(
                            'the rows under the text changed during the drive checks'
                        )
                    if last[:320] != first[:320] or len(colours) < 3:
                        raise AssertionError(
                            f'the outline of drive 11 does not pulse on the grid: {colours}'
                        )
                    runs = m.mem(label('vs_dst'), 4)
                    if [d == 7 for d in runs] != [d in drives for d in range(8, 12)]:
                        raise AssertionError(
                            f'the grid shows the wrong drives running: {runs.hex()}'
                        )
                    m.c(f'delete {bp}')
                    m.run(1.0)
                    if m.mem(marker, 1)[0] != 0x24 or not shown(m, text):
                        raise AssertionError('left the gate with drives missing')
                    print(f'  PASS: the grid waits: {text}')
                    return True
        print(f'  FAIL: stages seen {sorted(seen)}', flush=True)
        return False
    finally:
        m.close()


def main():
    B.main([])
    d81 = B.OUT / 'sand_08.d81'
    phx = ROOT / 'build' / 'phoenix'
    ok = case(
        'four 1581s, disks 2 and 3',
        {d: '1581' for d in range(8, 12)},
        'nuflix',
        d81,
        {9: str(phx / 'disk2.d81'), 10: str(phx / 'disk3.d81')},
    )
    ok &= case('drive 11 missing', {d: '1581' for d in range(8, 11)}, 'setup', d81)
    ok &= case('drive 8 alone', {8: '1581'}, 'setup', d81)
    print('PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
