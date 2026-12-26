"""The film's cue map, from the song itself: the 891,455 $D418 samples on the sound disks
(data/sound9.d81.xz, sound10.d81.xz), each mapped to its output level (d418_levels.json:
the converter's codebook position, averaged per value), analysed per PAL frame (156 samples).

    python3 parts/film/cues.py      -> build/phoenix/film/cues.json

Per frame: energy, the strongest tone's pitch (harmonic sum, smoothed along a path: the sirens) and
its strength. Events: kicks (40-160 Hz rises), snares (160-600 Hz), the shouts (1-3 kHz bursts
after 78 s), the quiet starts.
"""

import json
import lzma
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'build' / 'phoenix' / 'film'
SAMPLES, CHUNK, HOP, SR = 891455, 5120, 156, 7800.0


def sid_bytes():
    """The song in playback order, alternating 5 KB between drives and skipping track 40."""
    data = HERE / 'data'
    disks = [lzma.decompress((data / f'sound{d}.d81.xz').read_bytes()) for d in (9, 10)]
    raw = bytearray()
    for i in range((SAMPLES + CHUNK - 1) // CHUNK):
        half = i // 2
        phys = half + (2 if half >= 78 else 0)
        raw += disks[i % 2][phys * CHUNK : (phys + 1) * CHUNK]
    return bytes(raw[:SAMPLES])


def samples():
    """The SID codebook level of every sample, for cue analysis."""
    lvl = {int(k, 16): v for k, v in json.loads((HERE / 'd418_levels.json').read_text()).items()}
    table = np.array([lvl.get(v, 128.0) for v in range(256)])
    return table[np.frombuffer(sid_bytes(), np.uint8)]


def shown(cues, x, band):
    """each [frame, strength] moved to the picture nearest its attack in the samples x. A frame's
    picture is drawn about a quarter of a frame after its first sample; the spectrum's rises above
    are in steps of a frame, up to two early. The attack: the sharpest rise of the 13 ms after
    against the 38 ms before, in the whole sound if it stands out there (6 dB), else in the band"""
    X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    power = [
        np.concatenate(
            [[0], np.cumsum(np.fft.irfft(np.where((f >= lo) & (f < hi), X, 0), len(x)) ** 2)]
        )
        for lo, hi in ((40, 3900), band)
    ]
    out = {}
    for k, s in cues:
        t = np.arange(max(300, (k - 1) * HOP), min(len(x) - 100, (k + 3) * HOP), 6)
        for c, least in zip(power, (6, 0)):
            rise = 10 * np.log10(((c[t + 100] - c[t]) / 100 + 1) / ((c[t] - c[t - 300]) / 300 + 1))
            if rise.max() >= least:
                break
        at = int(round(float(t[rise.argmax()]) / HOP - 0.25))
        out[at] = max(s, out.get(at, 0))
    return [[k, out[k]] for k in sorted(out)]


def analyse():
    x = samples()
    x = song = x - x.mean()
    win = 1024
    # frame i's window centred on its middle (sample 156 i + 78): an onset shows in its own frame,
    # not 3 frames before it (a window starting at the frame's first sample peaks on what comes
    # half a window, 512 samples, later)
    x = np.concatenate([np.zeros(win // 2 - HOP // 2), x])
    n = (len(x) - win) // HOP + 1
    w = np.hanning(win)
    S = np.array(
        [np.abs(np.fft.rfft(x[i * HOP : i * HOP + win] * w))[: win // 2] for i in range(n)],
        np.float32,
    )
    f = np.arange(win // 2) * SR / win
    L = np.log1p(S)
    # the tone: harmonic sum over f0 candidates, then the best path (a jump costs)
    f0s = np.geomspace(150, 1200, 110)
    Ln = L - np.median(L, axis=1, keepdims=True)
    H = np.zeros((n, len(f0s)), np.float32)
    for h, wt in ((1, 1.0), (2, 0.8), (3, 0.6), (4, 0.4)):
        H += wt * Ln[:, np.clip(np.round(f0s * h * win / SR).astype(int), 0, win // 2 - 1)]
    D = (
        np.abs(np.arange(len(f0s))[:, None] - np.arange(len(f0s))[None, :]).astype(np.float32)
        * 0.35
    )
    cost, back = H[0].copy(), np.zeros((n, len(f0s)), np.int16)
    for i in range(1, n):
        t = cost[:, None] - D
        back[i] = t.argmax(0)
        cost = t.max(0) + H[i]
    path = np.zeros(n, int)
    path[-1] = cost.argmax()
    for i in range(n - 1, 0, -1):
        path[i - 1] = back[i, path[i]]
    strength = H[np.arange(n), path]
    energy = np.log1p((S**2).sum(1))

    def rises(lo, hi, k=1.5, gap=6, ref=50):
        e = np.log1p((S[:, (f >= lo) & (f < hi)] ** 2).sum(1))
        d = np.concatenate([[0], np.maximum(e[1:] - e[:-1], 0)])
        d = d - np.convolve(d, np.ones(ref) / ref, 'same')
        sd, out, last = np.std(d), [], -99
        for i in range(2, n - 2):
            if d[i] > k * sd and d[i] == max(d[i - 2 : i + 3]) and i - last >= gap:
                out.append([i, round(float(d[i] / sd), 2)])
                last = i
        return out

    def zaps():
        """the lasers' zaps: peaks of the 1.8-3.6 kHz band's level (dB, smoothed over 3 frames),
        each the highest within 8 frames and 2.5 dB over the song's median; [frame, dB over it]"""
        e = 10 * np.log10((S[:, (f >= 1800) & (f < 3600)] ** 2).sum(1) + 1e-9)
        sm = np.convolve(e, np.ones(3) / 3, 'same')
        med = float(np.median(sm))
        return [
            [i, round(float(sm[i] - med), 2)]
            for i in range(8, n - 8)
            if sm[i] == sm[i - 8 : i + 9].max() and sm[i] > med + 2.5
        ]

    hi = np.log1p((S[:, (f >= 1000) & (f < 3000)] ** 2).sum(1))
    hz = hi - np.convolve(hi, np.ones(50) / 50, 'same')
    sd = np.std(hz[78 * 50 :])
    shouts = [
        i for i in range(78 * 50, n - 41) if hz[i] > 1.6 * sd and hz[i] == max(hz[i - 40 : i + 41])
    ]
    quiet = energy < np.percentile(energy, 5)
    return dict(
        frames=n,
        pitch=[round(float(p), 1) for p in f0s[path]],
        strength=[round(float(s), 2) for s in strength],
        energy=[round(float(e), 2) for e in energy],
        kicks=shown(rises(40, 160), song, (40, 160)),
        snares=shown(rises(160, 600), song, (160, 600)),
        zaps=zaps(),
        shouts=shouts,
        quiet=[i for i in range(1, n) if quiet[i] and not quiet[i - 1]],
    )


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    c = analyse()
    (OUT / 'cues.json').write_text(json.dumps(c))
    print(
        f'{c["frames"]} frames, {len(c["kicks"])} kicks, {len(c["snares"])} snares, shouts at '
        f'{[round(i / 50, 2) for i in c["shouts"]]} s'
    )
