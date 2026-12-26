"""The three disks' directories in x64sc (one 1581 at 8): LOAD"$",8 and LIST must show what
parts/intro/dirart/preview.py draws (the screen's codes, reversed ones too), and on disk 1
LOAD"DRIVE BY",8,1 must find the boot file (typed as a person types it: unshifted).

    . .tools/env.sh && python3 tests/intro/dirart.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)
sys.path.insert(0, str(FW / 'tools'))
sys.path.insert(0, str(ROOT / 'parts' / 'intro' / 'dirart'))
import dirart
import preview
from mon import Mon


def screen(m):
    return m.mem(0x0400, 1000)


def lines(scr):
    return [bytes(scr[i * 40 : i * 40 + 40]) for i in range(25)]


def typed(m, text, wait):
    # no quotes around it: they would be typed
    m.c('keybuf ' + text.replace('"', '\\x22') + '\\n', 0.3)
    m.run(wait)


def main():
    bad = 0
    for n, path in dirart.DISKS.items():
        want = [
            bytes(c | (0x80 if r else 0) for c, r in row).ljust(40, b' ')
            for row in preview.listing(path)
        ]
        m = Mon(drives={8: '1581'}, disks={8: str(path)})
        try:
            m.run(3)
            typed(m, 'load"$",8', 4)
            typed(m, 'list', 2)
            got = lines(screen(m))
            tail = want[-(25 - 2) :] if len(want) > 23 else want
            # the listing's last rows sit just above the final READY.
            k = max(i for i, l in enumerate(got) if l.startswith(bytes([18, 5, 1, 4, 25, 46])))
            ok = got[k - len(tail) : k] == tail
            print(f'disk {n}: LIST {"as the preview" if ok else "DIFFERS"} ({len(want)} rows)')
            if not ok:
                bad += 1
                for g, w in zip(got[k - len(tail) : k], tail):
                    if g != w:
                        print('  got ', g.hex(' '))
                        print('  want', w.hex(' '))
                        break
            if n == 1:
                typed(m, 'load"drive by",8,1', 12)
                s = bytes(screen(m))
                # FILE NOT FOUND
                found = b'\x06\x09\x0c\x05 \x0e\x0f\x14 \x06\x0f\x15\x0e\x04' not in s
                d = path.read_bytes()
                e = dirart.entries(d)[0][1]  # the first entry: the boot file
                o = preview.off(e[3], e[4])
                at, head = d[o + 2] | d[o + 3] << 8, d[o + 4 : o + 256]
                ok = found and bytes(m.mem(at, len(head))) == head
                print(f'disk 1: LOAD"DRIVE BY",8,1 {"loads the boot file" if ok else "FAILS"}')
                bad += not ok
        finally:
            m.close()
    print('PASS' if not bad else 'FAIL')
    sys.exit(1 if bad else 0)


main()
