"""Moves a tune while it plays (movetune.inc). Dogfight's place is where a title card's bitmap goes. So
it starts elsewhere, under the part's own card, and goes there when the card is off (tunehome.s). At
the part's exit the next card's code (tease.s) takes it out of the way again.

What is copied is the player's program and its song (most of it, while it still plays), then in one
go the bytes that change as it plays. The new place is whole pages away. So the high bytes of the
tune's own addresses change, and nothing else: sidreloc.Trace follows where each address that the
player uses came from. Of the bytes that change, some hold such a high byte (operands that the player
writes); each of them always does or never.

    parts(path)              what a tune is made of
    source(parts, at, to)    the assembler lines for movetune.inc
    placed(parts, data, pages)   the tune, not yet started, for a place so many pages on
"""

import random
from typing import NamedTuple

import demotools as T
from py65.devices.mpu6502 import MPU

R = T.load('sidreloc', T.FW / 'tools' / 'sidreloc.py')
GAP = 6  # bytes between two that change, copied with them: shorter code
SID = range(0xD400, 0xD419)


def length(body, load, init, play):
    """the calls until everything the tune has is as it was after an earlier one"""
    q, seen = MPU(), set()
    q.memory[load : load + len(body)] = body
    call(q, init)
    while True:
        state = bytes(q.memory[load : load + len(body)] + q.memory[:256])
        if state in seen:
            return len(seen)
        seen.add(state)
        call(q, play)


def traced(body, load, init, play, calls):
    """the high bytes in the tune, the bytes that change and those of them that hold a high byte;
    places are counted from the load address"""
    trace, sources = R.Trace(body, load, 0, 0), {}
    trace.call(init)
    for _ in range(calls):
        trace.call(play)
        for a, s in trace.src.items():
            sources.setdefault(a, set()).add(s in trace.mark)
    inside = {a - load: kinds for a, kinds in sources.items() if load <= a < load + len(body)}
    assert all(len(kinds) == 1 for kinds in inside.values()), 'sometimes an address, sometimes not'
    high = {s - load for s in trace.mark}
    assert not high & set(inside)
    changing = {a for a, kinds in inside.items() if kinds == {True}}
    # an address in zero page would have to be moved, too
    assert not any(True in kinds for a, kinds in sources.items() if a < 0x100)
    return high, set(inside), changing


def runs(places, never):
    """places as (first, last), those with only a short gap between them together; no gap has a
    place of never"""
    out = []
    for a in sorted(places):
        if out and a - out[-1][1] <= GAP and not never & set(range(out[-1][1], a)):
            out[-1][1] = a
        else:
            out.append([a, a])
    return out


def call(q, at):
    q.memory[0x1FE:0x200] = [255, 255]
    q.sp, q.pc, q.a, q.x, q.y = 0xFD, at, 0, 0, 0
    while q.pc:
        q.step()
    return [q.memory[a] for a in SID]


def check(body, load, init, play, high, pointers, delta, calls, tries, on):
    """moved by delta pages after any call, it plays on as if it had not been"""
    q, rng, done = MPU(), random.Random(1), 0
    q.memory[load : load + len(body)] = body
    call(q, init)
    for at in sorted(rng.sample(range(1, calls), tries)):
        while done < at:
            call(q, play)
            done += 1
        a, b = MPU(), MPU()
        a.memory[:], b.memory[:] = q.memory, q.memory
        new = load + 256 * delta
        b.memory[load : load + len(body)] = [0xFF] * len(body)
        b.memory[new : new + len(body)] = q.memory[load : load + len(body)]
        for k in high | pointers:
            b.memory[new + k] = b.memory[new + k] + delta & 255
        for n in range(on):
            assert call(a, play) == call(b, play + 256 * delta), f'moved at call {at}: {n} later'


class Parts(NamedTuple):
    """what a tune is made of, places counted from its load address"""

    size: int
    play: int  # its play routine
    high: list  # the high bytes of its own addresses
    changes: list  # the bytes that change as it plays
    pointers: list  # those of them that hold a high byte


def parts(path, tries=24, on=900):
    tune = body, load, init, play = R.psid(str(path))
    calls = length(*tune)
    high, changes, pointers = traced(*tune, calls)
    check(*tune, high, pointers, 0x20, calls, tries, on)
    return Parts(len(body), play - load, sorted(high), sorted(changes), sorted(pointers))


def placed(tune, data, pages):
    """the tune's bytes, not yet started, for a place so many pages on"""
    out = bytearray(data)
    for k in tune.high:
        out[k] = out[k] + pages & 255
    return bytes(out)


def source(tune, at, to):
    """the lines: at, to: its place now and the new one (the same byte of a page)"""
    assert at & 255 == to & 255
    delta, high, changes = (to - at) // 256, set(tune.high), tune.changes
    table = []
    for page in range(to >> 8, (to + tune.size - 1 >> 8) + 1):
        low = [to + k & 255 for k in tune.high if to + k >> 8 == page]
        table += [len(low), *low]
    lines = [f'MT_AT   = {T.address(at)}', f'MT_TO   = {T.address(to)}', f'MT_LEN  = {tune.size}']
    lines += [f'MT_DELTA = {delta & 255}', f'MT_PLAY = {T.address(to + tune.play)}']
    lines += ['mt_high .segment                ; by page: how many high bytes, their low addresses']
    lines += [
        f'        .byte {", ".join(map(str, table[i : i + 16]))}' for i in range(0, len(table), 16)
    ]
    lines += [
        '        .endsegment',
        'mt_vars .segment                ; what changes',
    ]
    for a, b in runs(changes, high):
        if b - a < 3:
            for k in range(a, b + 1):
                lines += [f'        lda {T.address(at + k)}', f'        sta {T.address(to + k)}']
            continue
        for k in range(a, b + 1, 128):
            lines += [f'        ldx #{min(b - k, 127)}', f'-       lda {T.address(at + k)},x']
            lines += [f'        sta {T.address(to + k)},x', '        dex', '        bpl -']
    for k in tune.pointers:
        lines += [f'        lda {T.address(to + k)}', '        clc', '        adc #MT_DELTA']
        lines += [f'        sta {T.address(to + k)}']
    lines += ['        .endsegment']
    return '\n'.join(lines) + '\n'
