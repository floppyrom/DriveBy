"""The C64's picture parameters (host.s mkblock) against joystick.py's params in py65: every tilt
the stick can reach, pressed and not. Builds first.

    . .tools/env.sh && python3 parts/joystick/check_params.py [step]
"""

import sys

import build as B
from build import M
from py65.devices.mpu6502 import MPU

NAMES = 'A B D E n0 n1 n2 n3 n4 n5 n6 sx sz cx0 cx1 cy0'.split()


def program(path):
    """a CPU with the part's program in its memory"""
    at, code = B.T.program(path)
    cpu = MPU()
    cpu.memory[at : at + len(code)] = code
    return cpu


def call(cpu, address):
    """a subroutine to its end; the cycles it took"""
    cpu.memory[0x200:0x204] = [0x20, address & 255, address >> 8, 0]
    cpu.pc, cpu.sp = 0x200, 0xFF
    start = cpu.processorCycles
    while cpu.pc != 0x203:
        cpu.step()
    return cpu.processorCycles - start


def main():
    step = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    cpu = program(B.host())
    L = B.T.syms(B.OUT / 'host.lbl')
    Tb = M.load()
    call(cpu, L['qsinit'])
    bad, cycles = 0, []
    tilts = range(-M.TILT, M.TILT + 1, step)
    for tx, tz, press in ((x, z, p) for x in tilts for z in tilts for p in (0, 3)):
        for name, value in (('tx', tx), ('tz', tz), ('press', press)):
            cpu.memory[L[name]] = value & 255
        cycles.append(call(cpu, L['mkblock']))
        got = list(cpu.memory[L['blk'] + 2 : L['blk'] + 18])
        want = M.params(tx, tz, press, Tb)
        if got != want:
            bad += 1
            if bad < 8:
                wrong = [(n, g, w) for n, g, w in zip(NAMES, got, want) if g != w]
                print((tx, tz, press), wrong)
    print(f'params: {bad} wrong blocks; ', end='')
    print(f'mkblock {sum(cycles) / len(cycles):.0f} cycles on average, {max(cycles)} at most')
    print('FAIL' if bad else 'PASS')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
