"""What the demo's build scripts share: assembling with 64tass, and loading another script.

sys.path.insert(0, str(ROOT / 'tools'))
import demotools as T
symbols = T.tass(source, program, {'NAME': value}, include_dirs)
"""

import importlib.util
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / 'wulf64'  # the framework, Wulf64 (a submodule)


def load(name, path):
    """a script as a module of that name: most of the parts' scripts are called build.py"""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wulf64_build():
    """the framework's own build script"""
    return load('wulf64_build', FW / 'tools' / 'build.py')


def syms(path):
    """a label file's numbers: {name: value}"""
    found = re.findall(r'(?m)^(\w+)\s*=\s*(?:\$([0-9a-fA-F]+)|(\d+))\s*$', Path(path).read_text())
    return {name: int(h, 16) if h else int(d) for name, h, d in found}


def tass(source, out, defines=None, include=(), flags=()):
    """source assembled to out, with a label file beside it; returns its symbols"""
    labels = Path(out).with_suffix('.lbl')
    folders = [include] if isinstance(include, (str, Path)) else include
    command = ['64tass', '-q', '-Wno-portable', *flags]
    command += [arg for folder in folders for arg in ('-I', str(folder))]
    command += [arg for k, v in (defines or {}).items() for arg in ('-D', f'{k}={v}')]
    subprocess.run([*command, '-o', str(out), '-l', str(labels), str(source)], check=True)
    return syms(labels)


def quoted(path):
    """a path as a 64tass string"""
    return f'"{path}"'


def address(value):
    """a number as 64tass's $ hexadecimal"""
    return f'${value:04x}'


def program(path):
    """a PRG: its load address and its bytes"""
    data = Path(path).read_bytes()
    return data[0] | data[1] << 8, data[2:]


def ranges(path):
    """a 64tass --nonlinear file's ranges of memory: (address, bytes)"""
    data, i, out = Path(path).read_bytes(), 0, []
    while data[i] | data[i + 1]:
        size, at = data[i] | data[i + 1] << 8, data[i + 2] | data[i + 3] << 8
        out.append((at, bytes(data[i + 4 : i + 4 + size])))
        i += 4 + size
    return out


def kernel_set(binary, include):
    """a drive kernel (64tass --nonlinear) as Wulf64's kernel set, for the C64's program: a record
    per range of memory, the low ones last, as nothing may write them afterwards. Returns its
    size"""
    records = sorted(ranges(binary), key=lambda r: (r[0] < 0x0C00, -r[0]))
    out = [f'kset    .byte {len(records)}']
    for k in range(len(records)):
        out += ['        .byte 1 << WF_1581', f'        .word kb{k}, kb{k}_end - kb{k}']
    for k, (at, data) in enumerate(records):
        out.append(f'kb{k}    .word {address(at)}')
        for i in range(0, len(data), 32):
            out.append('        .byte ' + ', '.join(map(str, data[i : i + 32])))
        out.append(f'kb{k}_end')
    Path(include).write_text('\n'.join(out) + '\n')
    return sum(len(data) for _, data in records)


def character_set():
    """the C64's upper case character set, from the VICE that tools/setup.sh built"""
    rom = Path(os.environ['VICE_ROMS']) / 'C64' / 'chargen-901225-01.bin'
    return rom.read_bytes()[:0x800]


def bam_entry(track):
    """a D81's BAM entry of a track, as a place in the image: its free sectors, then a bit each"""
    sector = 1 if track <= 40 else 2
    return ((40 - 1) * 40 + sector) * 256 + 16 + ((track - 1) % 40) * 6


def take_tracks(image, first, data):
    """data into a D81's bytes from a track's start on; the tracks must be free"""
    for track in range(first, first + (len(data) + 10239) // 10240):
        entry = bam_entry(track)
        assert image[entry] == 40, f'track {track} is not free'
        image[entry : entry + 6] = bytes(6)
    at = (first - 1) * 10240
    image[at : at + len(data)] = data
