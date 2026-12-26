"""The sound under the title picture (parts/film/launch/hum.s) in py65, on both SIDs, with the
picture's lamp hook as the built demo has it: 400 frames of the picture, then its fade.

    . .tools/env.sh && python3 tests/intro/hum.py      (after tools/make.py)

  - The four notes start in the frames in which the four lamps light, each higher than the last.
  - The volume goes from 0 to 15 once, before the picture, a step at a time (a jump clicks on a
    6581); after that nothing changes it, or the voices' way to the filter.
  - The filter opens frame by frame, closes with the fade, and never runs over.
  - When the fade begins all three voices have been let go: the rest rings on by itself.
  - The hook with the sound takes at most MAXCYC cycles a frame: the film loads meanwhile.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tools')]
import demotools as T
from mpu6502x import MPU
from py65.memory import ObservableMemory

MAXCYC = 900
BUILD = ROOT / 'build'


def check(chip):
    lab = T.syms(BUILD / 'driveby' / 'driveby_intro.lbl')
    mem = ObservableMemory()
    for p in (BUILD / 'driveby' / 'driveby_intro.prg', BUILD / 'phoenix' / 'phx1.prg'):
        at, body = T.program(p)
        mem[at : at + len(body)] = list(body)
    m = MPU(memory=mem)
    log = []
    mem.subscribe_to_write(
        range(0xD400, 0xD419), lambda a, v: log.append((m.processorCycles, a - 0xD400, v))
    )
    # voice 3 read back as sidmodel.s has it: about one read in five not zero on an 8580
    mem.subscribe_to_read(
        [0xD41B], lambda a: 0x40 if chip == 8580 and m.processorCycles % 80 < 16 else 0
    )

    def call(at, end=0xFEFF):
        """a subroutine, or a piece of an interrupt that ends in jmp END"""
        m.pc, m.sp = at, 0xF0
        mem[0x1F1], mem[0x1F2] = 0xFE, 0xFE  # its rts: to $feff
        t = m.processorCycles
        while m.pc != end:
            m.step()
            assert m.processorCycles - t < 1_000_000, f'${at:04x} does not end (pc ${m.pc:04x})'
        return m.processorCycles - t

    call(lab['sid_fix'])  # the chip: the 8580's numbers for the filter into the hook
    call(lab['intro_copy_led_hook'])
    assert mem[0x80A1] == {6581: 0x30, 8580: 0x05}[chip], "the other chip's filter"
    log.clear()
    ramp = call(lab['intro_sid_on'])
    vol = [v & 15 for _, r, v in log if r == 0x18]
    assert vol[0] == 0 and vol[-1] == 15 and max(abs(a - b) for a, b in zip(vol, vol[1:])) == 1, (
        'the volume jumps'
    )
    assert log[0][1] == 0x17, 'the volume is up before voice 1 is on the filter'
    way = {r: v for _, r, v in log}

    sid = {}
    notes, lamps, cut, cyc = [], [], [], 0
    for f in range(1, 471):
        if f == 401:
            assert not any(sid[r] & 1 for r in (4, 11, 18)), 'a voice still held as the fade begins'
            mem[lab['NUFLIX_LEDOFF']] = 1  # fade.s
        log.clear()
        was = mem[lab['nuflix_led_mask']]
        cyc = max(cyc, call(0x8000, 0xEA81))
        if mem[lab['nuflix_led_mask']] != was and len(lamps) < 4:
            lamps.append(f)
        for _, r, v in log:
            if r == 18 and v & 1 and not sid.get(18, 0) & 1:
                notes.append((f, sid[14] | sid[15] << 8))
            if r in (0x17, 0x18):
                assert v == way[r], f'frame {f}: ${0xD400 + r:04x} changes to ${v:02x}'
            sid[r] = v
        cut.append(sid[0x16] << 3 | sid[0x15] & 7)
    assert lamps == [9, 17, 25, 33], f'the lamps light in frames {lamps}'
    assert [n[0] for n in notes[:4]] == lamps, f'notes {notes}, lamps {lamps}'
    assert all(a[1] < b[1] for a, b in zip(notes[:4], notes[1:4])), 'the notes do not rise'
    up, down = cut[:400], cut[400:]
    assert up == sorted(up) and up[-1] > 2 * up[0], 'the filter does not open'
    assert down == sorted(down, reverse=True) and down[-1] < 0.6 * up[-1], (
        'the filter does not close'
    )
    assert all(sid[r] == 0xFD for r in (6, 13, 20)), 'the voices do not fade'
    assert cyc <= MAXCYC, f'{cyc} cycles'
    print(
        f'{chip}: lamps and notes in frames {lamps}; the filter {up[0]} to {up[-1]}, then down to {down[-1]}; '
        f'the volume up in {ramp / 985.248:.0f} ms; {cyc} cycles a frame at most'
    )


for chip in (6581, 8580):
    check(chip)
print('PASS')
