"""flocktab.inc, flockini.inc: the flock model's constants and tables for the drive kernel
(kernel.s; the second: what only k_init reads)."""

import sys

import flock as F


def inc(path):
    assert (F.ALI, F.SEP, F.HAWKW, F.WALLW, F.ROOSTZS) == (4, 8, 12, 16, 3), (
        'kernel.s has these weights in its code'
    )
    out = ['; made by parts/flock/tables.py from flock.py: do not edit']
    assert F.TURN == 12, 'kernel.s banks a turn of at most 12'
    assert F.WAVEV == 6, 'kernel.s has the wave speed in its code'
    for k in (
        'FZ', 'WAVEB', 'GMAX', 'PTURN', 'CATCHG', 'CATCHR', 'CATCHRZ', 'FALLN', 'FALLV', 'FALLSPIN',
        'SCARE', 'FLEER', 'FLEETURN', 'FLEES', 'SPEED', 'BPN', 'BLOCK', 'ZALT', 'SPN', 'NEARK',
        'CY', 'R', 'RZ', 'RSEPZ', 'KMAX', 'SCANMAX', 'TURN', 'HAWKR', 'HAWKRZ', 'WALLM', 'WALLB',
        'W', 'H', 'GW', 'GH', 'ZDEAD', 'VZMAX',
    ):  # fmt: skip
        out.append(f'F_{"BLK" if k == "BLOCK" else k} = {getattr(F, k)}')

    def rows(name, vals):
        return [f'{name}' if i == 0 else '' for i in range(0)] + [
            (f'{name:8s}' if i == 0 else ' ' * 8)
            + ' .byte '
            + ', '.join(str(v & 255) for v in vals[i : i + 16])
            for i in range(0, len(vals), 16)
        ]

    assert all(F.V0Y[a] == F.V0X[(a - 64) & 255] for a in range(256)), 'kernel.s: sin from cos'
    out += rows('t_s4b', [(n if n < 8 else n - 16) + 8 for n in range(16)])
    out += rows('t_kr', [F.R * k for k in range(F.KMAX + 1)])
    out += rows('t_krz', [F.RZ * k for k in range(F.KMAX + 1)])
    out += rows('t_rsb', [(F.R - r - 1) & 255 for r in F.RSEPT])
    out += rows('t_rsc', [2 * r + 1 for r in F.RSEPT])
    out += rows('t_first', [F.BPN * s for s in range(F.NODES)])
    out += rows('t_k8', [8 * k for k in range(F.KMAX + 1)])
    out += rows('t_bank', [F.bank(d) for d in range(-F.TURN, F.TURN + 1)])
    out += rows('t_pkx', F.PKX[: F.NEARK + 1])
    out += rows('t_pky', F.PKY[: F.NEARK + 1])
    out += rows('t_zrow', [15 * r for r in F.ZROW])
    # by 3 the listed one's size + the new one's
    out += rows('t_lx', [F.LX[a][b] for b in range(3) for a in range(3)])
    out += rows('t_ly', [F.LY[a][b] for b in range(3) for a in range(3)])
    V = F.V0X  # last: kernel.s puts state over them after k_init
    assert all(
        V[(128 - a) & 255] == -V[a] and V[(256 - a) & 255] == V[a] and V[(128 + a) & 255] == -V[a]
        for a in range(65)
    )
    ini = [out[0]] + rows('t_atn', [F.ATN[m][M] for m in range(16) for M in range(8, 16)])
    ini += rows('t_q', V[:65])  # the move table's quarter
    open(path, 'w').write('\n'.join(out) + '\n')
    open(str(path).replace('flocktab', 'flockini'), 'w').write('\n'.join(ini) + '\n')


if __name__ == '__main__':
    inc(sys.argv[1] if len(sys.argv) > 1 else 'flocktab.inc')
