"""The title picture's fade (parts/film/launch/fade.s) in py65 against fade_scan.py. The line pairs
take their shades in schedule()'s order, and at the end every pair is black: its screen row's 40
bytes are STEPS shades darker, its colour sources 0, its retired stores write to $d03f, its $d011
values have bit 6 set (the bitmap black; the sprites are black by their colours).

    . .tools/env.sh && python3 tests/intro/fade.py     (after tools/make.py)
"""

import re
import sys
from pathlib import Path

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'parts' / 'film' / 'launch'), str(ROOT / 'tools')]
import demotools as T
import fade_scan as F

BUILD = ROOT / 'build'
CODE = F.FADET_AT + 0xA40
RETURN = 0xFEFF


def local_labels(listing):
    """the labels in a 64tass listing (address, bytes, disassembly, source): fade.s's are local"""
    out = {}
    for line in listing.read_text().splitlines():
        columns = line.split('\t')
        if re.match(r'^[.>][0-9a-f]{4}$', columns[0]) and re.match(r'^\w', columns[-1]):
            out[columns[-1].split()[0]] = int(columns[0][1:], 16)
    return out


def run(cpu, labels):
    """fade.s, called until it says that it is done: the order of its steps, the number of calls"""
    memory, order = cpu.memory, []
    for calls in range(1, 1000):
        cpu.pc, cpu.sp = CODE, 0xFD
        memory[0x1FE], memory[0x1FF] = (RETURN - 1) & 255, (RETURN - 1) >> 8
        for _ in range(2_000_000):
            if cpu.pc == RETURN:
                break
            if cpu.pc == labels['pair']:
                last = memory[labels['kk']] == F.STEPS - 1
                order.append(cpu.a + 128 * last)
            cpu.step()
        else:
            sys.exit(f'go does not return (at ${cpu.pc:04x})')
        if cpu.p & 1:
            return order, calls
    sys.exit('fade.s does not end')


def left_lit(memory, body, dark):
    """what is not black, by line pair"""
    picture = F.Picture(body)
    darkened, other = picture.colour_sources()
    retired, modes = picture.last_steps(other)

    def shaded(at):
        value = body[at - 0x1000]
        for _ in range(F.STEPS):
            value = dark[value]
        return value

    def write_nothing(at):
        """a retired store's operand is $3f, for $d03f; with bit 15 it is a colour source at 0"""
        return memory[at & 0x7FFF] == 0 if at & 0x8000 else memory[at] == 0x3F

    for pair, row in enumerate(picture.rows):
        cells = [at for at in range(row, row + 40) if 0 <= at - 0x1000 < len(body)]
        checks = {
            'the screen row': all(memory[at] == shaded(at) for at in cells),
            'the colours': not any(memory[at] for at in darkened[pair]),
            'the retired stores': all(map(write_nothing, retired[pair])),
            '$d011': all(memory[at] & 0x40 for at in modes[pair]),
        }
        yield from (f'line pair {pair}: {what}' for what, ok in checks.items() if not ok)


def main():
    data = F.OUT.read_bytes()
    code = (BUILD / 'phoenix' / 'fade.bin').read_bytes()
    at, body = T.program(BUILD / 'driveby' / 'driveby_nuflix.prg')
    cpu = MPU()
    cpu.memory[at : at + len(body)] = body
    cpu.memory[F.FADET_AT : F.FADET_AT + len(data)] = data
    cpu.memory[CODE : CODE + len(code)] = code
    order, calls = run(cpu, local_labels(BUILD / 'phoenix' / 'fade.lst'))
    problems = ["the order is not schedule()'s"] if order != F.schedule() else []
    problems += left_lit(cpu.memory, body, data[:256])
    print(f'{len(order)} steps in {calls} calls ({F.STEPS} shades a line pair)')
    print('\n'.join([*problems[:12], 'FAIL']) if problems else 'PASS')
    sys.exit(bool(problems))


if __name__ == '__main__':
    main()
