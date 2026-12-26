"""The end part's drive tables and constants (kernel.s includes them): written to build/end by
write(), from model.py and font.py.

    kconst.inc  the constants
    kdata.inc   the tables in the kernel's window: T, the levels' qx and pixel counts, the glyphs
    klow.inc    the small tables in the RAM WF_JF_Q1 leaves the kernel ($0382-$04ff)
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import font as F  # noqa: E402
import model as M  # noqa: E402

CH0, CH1 = 32, 128  # the characters the drives know: 32-127


def rows(name, vals):
    out = [name] if name else []
    for i in range(0, len(vals), 16):
        out.append('        .byte ' + ', '.join(f'${v & 255:02x}' for v in vals[i : i + 16]))
    return '\n'.join(out) + '\n'


def nrow(lv, j):
    """the lens' pixels of row j (from the middle) at level lv: i 0 .. n - 1"""
    qx, qy = M.QT[lv]
    if j >= M.NJ or qy[j] >= M.QN:
        return 0
    return sum(1 for i in range(M.NI) if qx[i] + qy[j] < M.QN)


def kmax(lv, half, up):
    """the farthest source row (oy) a quarter of half `half` reaches in direction `up`, -1: none"""
    a, b = M.SQ[lv]
    qx, qy = M.QT[lv]
    hyc = (M.BH - b) // 2
    best = -1
    for hr in range(21):
        hy = 21 * half + hr
        u = hy < hyc
        if u != up:
            continue
        j = hyc - 1 - hy if u else hy - hyc
        if j >= M.NJ:
            continue
        for i in range(M.NI):
            q = qx[i] + qy[j]
            if q < M.QN:
                best = max(best, M.T[j][q])
    return best


def glyphs():
    """per character 32-127: width, its columns (rows 0-7, rows 8-10); the space has 3 empty"""
    w, cols = [], []
    for c in range(CH0, CH1):
        ch = chr(c)
        if ch == ' ':
            w.append(F.SPACE)
            cols.append([(0, 0)] * F.SPACE)
        elif ch in F.GLYPHS:
            g = F.bits(ch)
            n = F.width(ch)
            w.append(n)
            cc = []
            for x in range(n):
                v = sum(1 << r for r in range(F.HEIGHT) if g[r] >> (7 - x) & 1)
                cc.append((v & 255, v >> 8))
            cols.append(cc)
        else:
            w.append(0)
            cols.append([])
    return w, cols


def write(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    const = {
        'TOP': M.TOP, 'QN': M.QN, 'NI': M.NI, 'NJ': M.NJ, 'NCOL': M.NCOL, 'KROWS': M.KROWS,
        'G': M.G, 'FLOOR': M.FLOOR, 'CEIL': M.CEIL, 'XMIN': M.XMIN, 'XMAX': M.XMAX, 'HOP': M.HOP,
        'VXMAX': M.VXMAX, 'ROUND': M.ROUND, 'IN_BEAT': M.IN_BEAT, 'IN_HOP': M.IN_HOP,
        'IN_LEFT': M.IN_LEFT, 'IN_RIGHT': M.IN_RIGHT, 'F_AHEAD': M.F_AHEAD, 'F_LEFT': M.F_LEFT,
        'F_RIGHT': M.F_RIGHT, 'F_UP': M.F_UP, 'F_BLINK': M.F_BLINK, 'F_HAPPY': M.F_HAPPY,
        'NS': M.NS, 'SLOT': M.SLOT, 'NTX': M.NTX, 'NPAR': M.NPAR, 'PAD': M.PAD, 'CH0': CH0,
        'ROW0': M.ROW0, 'GHEIGHT': F.HEIGHT, 'NLT': M.NLIVE[0], 'NLB': M.NLIVE[1],
    }  # fmt: skip
    (out / 'kconst.inc').write_text(
        "; the end part's constants (parts/end/ktab.py)\n"
        + ''.join(f'{k:8s}= {v}\n' for k, v in const.items())
    )
    src = ["; the end part's drive tables (parts/end/ktab.py)"]
    src.append('        .align 256')
    src.append(rows('T', [M.T[k][q] for k in range(M.NI) for q in range(M.QN)]))
    src.append(rows('QXT', [M.QT[lv][0][i] for lv in range(8) for i in range(M.NI)]))
    src.append(rows('NROWT', [nrow(lv, j) for lv in range(8) for j in range(M.NJ)]))
    w, cols = glyphs()
    src.append(rows('GW', w))
    flat = [c for cc in cols for c in cc]
    offs, k = [], 0
    for cc in cols:
        offs.append(k)
        k += len(cc)
    src.append('GOL     .byte ' + ', '.join(f'<(GCL + {o})' for o in offs[:48]))
    src.append('        .byte ' + ', '.join(f'<(GCL + {o})' for o in offs[48:]))
    src.append('GOH     .byte ' + ', '.join(f'>(GCL + {o})' for o in offs[:48]))
    src.append('        .byte ' + ', '.join(f'>(GCL + {o})' for o in offs[48:]))
    src.append(rows('GCL', [c[0] for c in flat]))
    src.append(f'GCN     = {len(flat)}')
    src.append(rows('GCH', [c[1] for c in flat]))
    for Q in range(4):  # the units' send orders (sprite bytes) and lengths by level
        src.append(rows(f'KPERM{Q}', M.live_offsets(Q)))
    src.append(rows('KNT', [n for Q in range(4) for n in M.NT[Q]]))
    (out / 'kdata.inc').write_text('\n'.join(src) + '\n')
    low = ["; the end part's small drive tables (parts/end/ktab.py)"]
    low.append(rows('QYT', [M.QT[lv][1][j] for lv in range(8) for j in range(M.NJ)]))
    low.append(rows('SQB', [M.SQ[lv][1] for lv in range(8)]))
    low.append(rows('HYCT', [(M.BH - M.SQ[lv][1]) // 2 for lv in range(8)]))
    for name, half, up in (('KUPT', 0, True), ('KUPB', 1, True), ('KDNB', 1, False)):
        low.append(rows(name, [kmax(lv, half, up) & 255 for lv in range(8)]))
    low.append(rows('LIVT', M.LIVE[0] + M.LIVE[1]))
    (out / 'klow.inc').write_text('\n'.join(low) + '\n')
    return const


if __name__ == '__main__':
    write(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[1] / 'build' / 'end')
    for lv in range(8):
        print(lv, [kmax(lv, h, u) for h in (0, 1) for u in (True, False)])
