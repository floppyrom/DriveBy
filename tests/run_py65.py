"""Runs every test that needs no emulator (tests/README.md), after tools/make.py.

    . .tools/env.sh && python3 tests/run_py65.py

The tests of one part build in the same folder, so they run one after the other; the parts run side by
side. Each test's output goes into build/test-logs.
"""

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / 'build' / 'test-logs'
TESTS = {
    'Dogfight': [
        'models/joystick/check_kernel.py',
        'parts/joystick/check_params.py 3',
        'tests/joystick/check_gyro.py',
        'tests/joystick/check_fire.py',
    ],
    'Soft landing, its models': [
        'models/jelly/check_phys.py',
        'models/jelly/check_render.py 200 0',
        'models/jelly/check_render.py 200 1',
    ],
    'Soft landing, the game': ['tests/jelly/check_volcano.py'],
    'First sunset': ['tests/flock/check_py65.py'],
    'The fifth alien': ['parts/end/check_kernel.py'],
    'the film': [
        'parts/film/check_fx.py',
        'parts/film/check_stream.py',
        'parts/film/launch/check_launch.py',
    ],
    'the sand': ['parts/intro/sand/check.py', 'parts/intro/sand/check_replay.py'],
    'the starting grid': ['parts/intro/voice/check.py'],
    'the title picture': ['tests/intro/fade.py', 'tests/intro/hum.py'],
}


def run(part):
    """a part's tests; how many failed"""
    failed = 0
    for test in TESTS[part]:
        script, *args = test.split()
        log = LOGS / (test.replace('/', '-').replace(' ', '-') + '.log')
        start = time.time()
        with open(log, 'w') as out:
            command = [sys.executable, str(ROOT / script), *args]
            code = subprocess.run(command, stdout=out, stderr=subprocess.STDOUT).returncode
        result = 'FAIL' if code else 'pass'
        print(f'{result}  {part}: {test} ({time.time() - start:.0f} s)', flush=True)
        failed += code != 0
    return failed


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        failed = sum(pool.map(run, TESTS))
    sys.exit(f'{failed} failed: see {LOGS}' if failed else 0)


if __name__ == '__main__':
    main()
