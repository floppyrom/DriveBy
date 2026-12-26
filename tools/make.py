"""Builds all of DRIVE BY from a clean checkout.

    . .tools/env.sh && python3 tools/make.py            (docs/building.md)

Every step is a part's own build script and writes into build/<part>. The disks: build/sand/sand_08.d81
for drive 8, build/phoenix/disk2.d81 for drive 9, build/phoenix/disk3.d81 for drive 10. The same
sources give the same bytes.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = {
    'models/joystick/sprite.py': 'the joystick, rendered offline',
    'parts/joystick/build.py': 'Dogfight',
    'parts/jelly/build.py': 'Soft landing: the drive programs and their data',
    'parts/flock/build.py': 'First sunset',
    'parts/end/build.py': 'The fifth alien',
    'parts/demo/build.py': 'the chain: BOOT, the teasers, every part packed',
    'parts/film/build.py': 'Phoenix Rising: pictures, effects, streams',
    'parts/intro/build.py': 'the intro, the launcher, disks 2 and 3',
    'parts/intro/sand/build.py': 'the sand dissolve and disk 1',
}
DISKS = ('build/sand/sand_08.d81', 'build/phoenix/disk2.d81', 'build/phoenix/disk3.d81')


def main():
    for step, what in STEPS.items():
        print(f'== {step}: {what}', flush=True)
        if subprocess.run([sys.executable, str(ROOT / step)], cwd=ROOT).returncode:
            sys.exit(f'failed: {step}')
    print('\n'.join(DISKS))


if __name__ == '__main__':
    main()
