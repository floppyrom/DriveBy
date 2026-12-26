"""What the two digis sound like in x64sc: the demo from RUN to the joystick part's tune, recorded
as a WAV on a 6581 and on an 8580, each with reSID and reSIDfp. For the intro's voice and the film's
song it prints the level (A-weighted) beside the tune's that follows, and the signal over the error:
the best linear filter from the levels the data asks for (tools/digimap.py) to the SID's output,
fitted on three quarters of the samples, tested on the rest.

    . .tools/env.sh && python3 tests/intro/digi_sound.py [--sid 6581|8580] [--engine resid|residfp]
    [--keep DIR]

Fails if the song is more than 6 dB off the tune, or 14 dB or less over its error. The four record
side by side, at the C64's own speed: about 5 minutes; 80 MB of temporary space.
"""

import argparse
import os
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'parts' / 'film')]
import cues
import digimap

PAL, CLOCK = 985248, 985248 / 126  # one sample per 126 cycles
ENGINES = {'resid': '1', 'residfp': '8'}
SECONDS = 310  # the demo's time: to about 20 s of the joystick part's tune
DISKS = [
    ROOT / 'build' / 'sand' / 'sand_08.d81',
    ROOT / 'build' / 'phoenix' / 'disk2.d81',
    ROOT / 'build' / 'phoenix' / 'disk3.d81',
]


def record(sid, engine, out):
    r = os.environ['VICE_ROMS']
    args = [
        os.environ['X64SC'],
        '-default',
        '-VICIImodel',
        '6569',
        '-kernal',
        f'{r}/C64/kernal-901227-03.bin',
        '-basic',
        f'{r}/C64/basic-901226-01.bin',
        '-chargen',
        f'{r}/C64/chargen-901225-01.bin',
        '-dos1581',
        f'{r}/DRIVES/dos1581-318045-02.bin',
        '-sidengine',
        ENGINES[engine],
        '-sidmodel',
        str(int(sid == '8580')),
        '-residsamp',
        '2',
        '-sound',
        '-sounddev',
        'wav',
        '-soundarg',
        str(out),
        '-limitcycles',
        str(PAL * SECONDS),
    ]
    for dev in range(8, 12):
        args += [f'-drive{dev}type', '1581', f'-drive{dev}truedrive']
    subprocess.run(
        [*args, '-9', str(DISKS[1]), '-10', str(DISKS[2]), '-autostart', str(DISKS[0])],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=1200,
    )
    with wave.open(str(out)) as w:
        x = (
            np.frombuffer(w.readframes(w.getnframes()), np.int16)
            .astype(float)
            .reshape(-1, w.getnchannels())
            .mean(1)
            / 32768
        )
        return x, w.getframerate()


def asked(sid):
    """the two digis as the levels their data asks for on this SID"""
    lv = np.full(256, 127.5)
    for v, level in digimap.levels().items():
        lv[v] = digimap.louder(level, sid)
    d = (ROOT / 'parts/intro/assets/C64-6581-c4.digidata2').read_bytes()
    book = np.frombuffer(d[3 : 3 + 1024], np.uint8).reshape(
        4, 256
    )  # sample i of vector b: 256 i + b
    voice = book[:, np.frombuffer(d[3 + 1024 :], np.uint8)].T.reshape(-1)
    return lv[voice], lv[np.frombuffer(cues.sid_bytes(), np.uint8)]


def rms(x):
    return float(np.sqrt(np.mean(x**2)))


def loudness(x, sr):
    """A-weighted, dB of full scale"""
    f = np.fft.rfftfreq(len(x), 1 / sr) ** 2
    a = (
        1.259
        * 12194**2
        * f**2
        / ((f + 20.6**2) * np.sqrt((f + 107.7**2) * (f + 737.9**2)) * (f + 12194**2))
    )
    return 20 * np.log10(rms(np.fft.irfft(np.fft.rfft(x - x.mean()) * a, len(x))) + 1e-9)


def find(dy, ds):
    """where the differences ds are in the recording's: (place, correlation)"""
    n = 1 << (len(dy) + len(ds)).bit_length()
    c = np.fft.irfft(np.fft.rfft(dy, n) * np.conj(np.fft.rfft(ds, n)), n)[: len(dy) - len(ds)]
    k = int(np.argmax(np.abs(c)))
    return k, float(np.corrcoef(dy[k : k + len(ds)], ds)[0, 1])


def measure(x, sr, want):
    """(first second in the recording, loudness, signal over error in dB)"""
    k = np.arange(-200, 201)
    h = np.sinc(2 * 3900 / sr * k) * np.hamming(401)
    y = np.convolve(x, h / h.sum(), 'same')
    step = sr / CLOCK
    first = None
    for _ in range(3):  # reSIDfp's recordings run a little off the C64's clock
        z = np.interp(np.arange(int(len(y) / step) - 1) * step, np.arange(len(y)), y)
        dz, dw = np.diff(z), np.diff(want)
        if first is None:
            # near the middle, anywhere in the recording; then each piece near its place
            tries = [
                (s, *find(dz, dw[s : s + 3000]))
                for s in range(len(dw) // 3, len(dw) * 2 // 3, len(dw) // 20)
            ]
            s, k, _c = max(tries, key=lambda t: abs(t[2]))
            first = k - s
        at = []
        for s in range(4000, len(want) - 4000, max(8000, len(want) // 40)):
            lo = max(0, first + s - 1000)
            if lo + 5000 > len(dz):
                break
            k, c = find(dz[lo : lo + 5000], dw[s : s + 3000])
            if abs(c) > 0.5:
                at.append((s, lo + k - s))
        at = np.array(at)
        slope, start = np.polyfit(at[:, 0], at[:, 1], 1)
        step *= 1 + slope
        first = int(start)
    rows, rng, w, tap = [], np.random.default_rng(1), 15600, 40
    for s in range(tap, len(want) - w - tap, max(w, len(want) // 16)):
        if rms(want[s : s + w] - want[s : s + w].mean()) < 3:
            continue
        lo = first + s - 1000
        if lo + w + 2000 > len(dz):
            break
        k = lo + find(dz[lo : lo + w + 2000], dw[s : s + w])[0]
        o = z[k : k + w]
        m = np.c_[
            np.lib.stride_tricks.sliding_window_view(want[s - tap : s + w + tap], 2 * tap + 1)[:w],
            np.ones(w),
        ]
        i = rng.permutation(w)
        fit, *_ = np.linalg.lstsq(m[i[: w * 3 // 4]], o[i[: w * 3 // 4]], rcond=None)
        t = i[w * 3 // 4 :]
        rows.append(rms(o - o.mean()) / rms(o[t] - m[t] @ fit))
    a = int(start * step)
    return a / sr, loudness(x[a : a + int(len(want) * step)], sr), 20 * np.log10(np.median(rows))


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument('--sid', choices=('6581', '8580'), action='append')
    ap.add_argument('--engine', choices=tuple(ENGINES), action='append')
    ap.add_argument('--keep', type=Path, help='leave the WAVs here')
    a = ap.parse_args()
    cases = [(s, e) for s in a.sid or ('6581', '8580') for e in a.engine or tuple(ENGINES)]
    ok = True
    with TemporaryDirectory() as tmp:
        out = a.keep or Path(tmp)
        out.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(4) as pool:
            sounds = list(pool.map(lambda c: record(*c, out / f'{c[0]}_{c[1]}.wav'), cases))
        for (sid, engine), (x, sr) in zip(cases, sounds):
            voice, song = asked(sid)
            _, lv, ev = measure(x, sr, voice)
            at, ls, es = measure(x, sr, song)
            end = int((at + len(song) / CLOCK + 24) * sr)
            tune = loudness(x[end : end + 12 * sr], sr)
            good = abs(ls - tune) <= 6 and es > 14
            ok &= good
            print(
                f'{"PASS" if good else "FAIL"} {sid} {engine:8s} voice {lv:6.1f} dB, {ev:4.1f} over its error | '
                f'song {ls:6.1f} dB, {es:4.1f} over its error | the next tune {tune:6.1f} dB',
                flush=True,
            )
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
