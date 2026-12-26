"""The joystick's drive kernel (kernel.s) against its model (joystick.py) in py65, packet for
packet: four nodes on a scripted stick, then on tilts taken at random, any after any.

    python3 models/joystick/check_kernel.py [pictures] [tilts]
"""

import random
import sys

import joystick as M
import kernel
from py65.devices.mpu6502 import MPU

BKEY = 0x0E  # kernel.s: every byte is sent xored with it
K_INIT, K_FRAME, K_BEGIN = 0x0C00, 0x0C03, 0x0C06  # the kernel's entries (Wulf64's ABI)
QUEUE = 0x0500


class Node:
    """a drive's RAM and CPU with the kernel in it; the rest of the RAM holds anything"""

    def __init__(self, drive):
        self.drive, self.cpu = drive, MPU()
        rnd = random.Random(drive + 1)
        for a, b in ((0x40, 0x100), (0x0384, 0x0500), (0x0600, 0x0900), (0x0C00, 0x2000)):
            for at in range(a, b):
                self.cpu.memory[at] = rnd.randrange(256)
        data, i = (M.OUT / f'kernel_{drive}.bin').read_bytes(), 0
        while data[i] | data[i + 1]:
            n, a = data[i] | data[i + 1] << 8, data[i + 2] | data[i + 3] << 8
            self.cpu.memory[a : a + n] = data[i + 4 : i + 4 + n]
            i += 4 + n
        self.cpu.memory[0x04:0x08] = [0, 5, 0, 0]
        self.call(K_INIT)

    def call(self, address):
        """a subroutine to its end; the cycles it took"""
        q = self.cpu
        q.memory[0x0200:0x0204] = [0x20, address & 255, address >> 8, 0]
        q.pc, q.sp, q.p = 0x0200, 0xFF, 0x24
        start = q.processorCycles
        while q.pc != 0x0203:
            q.step()
        return q.processorCycles - start

    def frame(self, params):
        """a picture: the packet, and its cycles"""
        m = self.cpu.memory
        m[0x20:0x30], m[0x32] = params, self.drive
        m[0x04:0x08] = [0, 5, 0, 0]
        cycles = self.call(K_BEGIN) + self.call(K_FRAME)
        return [v ^ BKEY for v in m[QUEUE : QUEUE + m[0x06]]], cycles


def joy_script(f):
    """the tests' stick: still, then each direction, fire now and then"""
    if f < 30:
        return 0
    return [1, 9, 8, 10, 2, 6, 4, 5, 0][(f - 30) // 14 % 9] | (16 if (f // 9) % 5 == 4 else 0)


def report(f, drive, state, want, got):
    """the first place where a packet differs"""
    shorter = min(len(got), len(want))
    k = next((i for i in range(shorter) if got[i] != want[i]), shorter)
    print(f'picture {f} drive {drive} state {state}: byte {k} of {len(want)} ({len(got)})')
    print('  model ', want[max(0, k - 12) : k + 16])
    print('  kernel', got[max(0, k - 12) : k + 16])


def main():
    scripted = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    pictures = scripted + (int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    rnd = random.Random(1)
    Tb = M.load()
    dyn = M.dynamic_cells(Tb)
    kernel.build(Tb, dyn)
    nodes = [Node(d) for d in range(4)]
    M.reset_packets()
    stick = M.advance(None, 0, True)
    bad, cycles = 0, []
    for f in range(pictures):
        stick = M.advance(stick, joy_script(f + 20))
        tx, tz, _, _, press = stick
        if f >= scripted:
            tx, tz = rnd.randint(-M.TILT, M.TILT), rnd.randint(-M.TILT, M.TILT)
            press = rnd.choice((0, 0, 3, 6))
        params = M.params(tx, tz, press, Tb)
        for node in nodes:
            got, took = node.frame(params)
            cycles.append(took)
            want = M.packet(tx, tz, press, node.drive, Tb, dyn)
            if got != want:
                bad += 1
                if bad <= 3:
                    report(f, node.drive, (tx, tz, press), want, got)
    print(f'{pictures} pictures x 4 drives, {bad} wrong packets; ', end='')
    print(f'k_begin + k_frame {min(cycles)}-{max(cycles)} drive cycles')
    print('FAIL' if bad else 'PASS')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
