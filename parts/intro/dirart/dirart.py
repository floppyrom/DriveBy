"""The directory art (art.py) onto the three disks with DART (Sparta's DirArt importer,
https://github.com/spartaomg/dart_cpp; $DART, or .tools/dart_cpp/bin/linux/dart: tools/setup.sh):

    python3 parts/intro/dirart/dirart.py [--preview DIR]

Disk 1 (build/sand/sand_08.d81): the boot file stays the first entry (LOAD"*",8,1), the art
after it (any other files after the art).
Disks 2 and 3 (build/phoenix/disk2.d81, disk3.d81): the art only. The DEL entries' places are
on track 40 (sectors 3 and 4 for the sound disks); every name, track and sector of the files
and disks 2 and 3's headers (the intro's gate compares them, parts/film/launch/build.py SIG)
stay as they were: checked here, with every byte off track 40.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import art
import preview

DISKS = {
    1: ROOT / 'build' / 'sand' / 'sand_08.d81',
    2: ROOT / 'build' / 'phoenix' / 'disk2.d81',
    3: ROOT / 'build' / 'phoenix' / 'disk3.d81',
}
DART = os.environ.get('DART', str(ROOT / '.tools' / 'dart_cpp' / 'bin' / 'linux' / 'dart'))
T40 = (39 * 40 * 256, 40 * 40 * 256)


def entries(d):
    """the directory's slots in order: (offset, 32 bytes)"""
    out = []
    t, s = d[T40[0] + 0], d[T40[0] + 1]
    while t:
        o = preview.off(t, s)
        out += [(o + 32 * i, bytes(d[o + 32 * i : o + 32 * i + 32])) for i in range(8)]
        t, s = d[o], d[o + 1]
    return out


def carray(rows, path):
    path.write_text(
        'unsigned char art[] = {\n'
        + '\n'.join(','.join(map(str, r)) + ',' for r in rows)
        + f'\n}};\n// META: 16 {len(rows)} C64 upper\n'
    )


def apply(n, path):
    d0 = path.read_bytes()
    files = [e[2:] for _, e in entries(d0) if e[2]]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f'disk{n}.c'
        carray(art.disk(n), src)
        r = subprocess.run(
            [DART, str(src), '-o', str(path), '-s', 'all'], capture_output=True, text=True
        )
        if r.returncode:
            sys.exit(f'dart: {r.stdout}{r.stderr}')
    d = bytearray(path.read_bytes())
    slots = entries(d)
    used = [e[2:] for _, e in slots if e[2]]
    new = used[len(files) :]
    assert used[: len(files)] == files and len(new) == len(art.disk(n)), 'dart changed the files'
    if n == 1 and len(files) > 1:  # the boot file, the art, the film's files
        order = files[:1] + new + files[1:]
        for (o, _), e in zip(slots, order):
            d[o + 2 : o + 32] = e
    assert d[: T40[0]] == d0[: T40[0]] and d[T40[1] :] == d0[T40[1] :], (
        'dart wrote outside track 40'
    )
    assert d[T40[0] + 4 : T40[0] + 28] == d0[T40[0] + 4 : T40[0] + 28], 'the header changed'
    if n in (2, 3):
        start = T40[0] + 5 * 256
        assert d[start : T40[1]] == d0[start : T40[1]], 'directory art overwrote audio'
        assert all(T40[0] + 3 * 256 <= o < start for o, _ in slots)
        bam = T40[0] + 256 + 16 + 39 * 6
        assert not any(d[bam : bam + 6]), 'track 40 still has free sectors'
    path.write_bytes(d)
    return len(new)


def main():
    pv = sys.argv[sys.argv.index('--preview') + 1] if '--preview' in sys.argv else None
    for n, p in DISKS.items():
        k = apply(n, p)
        print(f'{p.relative_to(ROOT)}: {k} art entries')
        if pv:
            preview.png(p, Path(pv) / f'disk{n}.png')


if __name__ == '__main__':
    main()
