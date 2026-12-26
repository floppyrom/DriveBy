"""voice.s against the model (voice.py Engine) in py65, frame by frame: the charset, the screen, the
colour RAM (its low nibbles); the tables and the generated code after the
start; each job's cycles.

    . .tools/env.sh && python3 parts/intro/voice/check.py [frames]
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / 'wulf64' / 'tools'), str(ROOT / 'tools')]
import demotools as T
import voice
from mpu6502x import MPU

OUT = ROOT / 'build' / 'intro' / 'voice'
AT = 0x1000  # include the player for the exact build addresses
DATA_AT = 0x9700  # driveby_start.s VOICE_DATA


def assemble():
    OUT.mkdir(parents=True, exist_ok=True)
    voice.asm_data(OUT / 'voice_data.s')
    test = OUT / 'voice_test.s'
    test.write_text(
        f'digi_book = $2000\ndigi_stream = $2402\ndigi_end = $9100\nDIGI_DELAY = 0\n*=${AT:04x}\n.include "{HERE.parent / "digi_player.s"}"\n'
        f'.include "{HERE / "voice.s"}"\nvoice_code_end = *\n'
        f'.cerror * > $2000, "the voice code runs into the digi"\n'
        f'*=${DATA_AT:04x}\n.include "{OUT / "voice_data.s"}"\nvoice_data_end = *\n.cerror * > $c000, "the voice data runs into the drive checks"\n'
        f'*=$c24c\n.dsection vhigh\n*=$b400\n.dsection vglow\n*=$9200\n.dsection vlate\n'
    )
    prg = OUT / 'voice_test.prg'
    labels = T.tass(test, prg, include=[HERE, OUT], flags=['-a'])
    return prg.read_bytes(), labels


def call(m, addr, limit=400000, raster=False):
    m.memory[0xFFF0:0xFFF4] = bytes([0x20, addr & 255, addr >> 8, 0])
    m.pc, m.sp = 0xFFF0, 0xFF
    c0 = m.processorCycles
    n = 0
    while m.pc != 0xFFF3:
        if raster:
            # CPY/CMP absolute sample the raster on their fourth cycle.
            m.memory[0xD012] = ((m.processorCycles + 3) // 63 % 312) & 255
        m.step()
        n += 1
        if n > limit:
            raise SystemExit(f'runaway at ${m.pc:04x}')
    return m.processorCycles - c0


def reflection(m, labels):
    """Require the same instruction timing as ten iterations of the raster poll."""
    m.pc = labels['v_glass']
    start = m.processorCycles
    for cycles in (4, 2, 4, 2, 3) * 10:
        before = m.processorCycles
        m.step()
        assert m.processorCycles - before == cycles, f'reflection timing at ${m.pc:04x}'
    assert m.pc == labels['v_loop']
    return m.processorCycles - start


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else None
    prg, L = assemble()
    at = prg[0] | prg[1] << 8
    end = at + len(prg) - 2
    print(
        f'voice: code ${L["v_sync"]:04x}-${L["voice_code_end"] - 1:04x}, data ${DATA_AT:04x}-${L["voice_data_end"] - 1:04x}, high code $c24c-${end - 1:04x}'
    )
    H = voice.voice()
    e = voice.Engine(H)
    m = MPU()
    m.memory[at:end] = prg[2:]
    # Approach the first CPY from every cycle on both sides of line 56.
    # Some starts must wait for the following PAL frame.
    for start in range(55 * 63, 57 * 63):
        m.processorCycles = start
        call(m, L['v_lock'], raster=True)
        line, cycle = divmod(m.processorCycles % 19656, 63)
        assert 58 <= line <= 64 and cycle == 13, (start, line, cycle)
    print('PAL startup phase matched for 126 entry times')
    # The sand replay and unpacker can leave any bytes here. The first peak pass runs before the
    # first set of meter heights is computed.
    heights = L['v_vt']
    m.memory[heights : heights + 20] = [36] * 20
    print('init', call(m, L['voice_init'], 3000000, raster=True), 'cycles')
    m.memory[0xFE40:0xFEE0] = [0] * 160  # digi_start: the screen is built before it
    T = e.T
    bad = 0
    for name, base in (('TU', 0xF800), ('TD', 0xF940), ('SCL', 0xFA80), ('RF', 0xFC00)):
        got = bytes(m.memory[base : base + len(T[name])])
        if got != T[name]:
            i = next(k for k in range(len(got)) if got[k] != T[name][k])
            print(f'table {name} differs at {i}: {got[i]} != {T[name][i]}')
            bad += 1

    def compare(f):
        nonlocal bad
        cs = bytes(m.memory[0xE800:0xF000])
        scr = bytes(m.memory[0xE000:0xE3E8])
        col = bytes(v & 15 for v in m.memory[0xD800:0xDBE8])
        errs = []
        if bytes(m.memory[0xE640:0xE6C0]) != voice.race.signal(e.glass):
            errs.append('wrong reflection or lens')
        if cs != bytes(e.cs):
            i = next(k for k in range(2048) if cs[k] != e.cs[k])
            errs.append(f'charset ${i:03x} (code {i // 8}): {cs[i]:02x} != {e.cs[i]:02x}')
        if scr != bytes(e.scr):
            i = next(k for k in range(1000) if scr[k] != e.scr[k])
            errs.append(f'screen {i} (row {i // 40} col {i % 40}): {scr[i]} != {e.scr[i]}')
        if col != bytes(c & 15 for c in e.col):
            i = next(k for k in range(1000) if col[k] != e.col[k] & 15)
            errs.append(f'colour {i} (row {i // 40} col {i % 40}): {col[i]} != {e.col[i]}')
        if f >= 0 and bytes(m.memory[0xFE40:0xFEDF]) != bytes(e.bg[:159]):
            i = next(k for k in range(159) if m.memory[0xFE40 + k] != e.bg[k])
            errs.append(f'player colour {i}: {m.memory[0xFE40 + i]} != {e.bg[i]}')
        if m.memory[0xD016] != 0x18 or m.memory[0xD022:0xD024] != [
            voice.grid.LIGHT,
            voice.grid.DARK,
        ]:
            errs.append('wrong multicolour text mode or palette')
        if m.memory[0xD015] != (0 if f < 0 else 255):
            errs.append('wrong sprite mask')
        if errs:
            print(f'frame {f}:', '; '.join(errs))
            bad += 1
        return not errs

    compare(-1)
    cyc = {'glass': [], 'a': [], 'b': [], 'c': [], 'a2': [], 't': []}
    n = frames or e.nf + 1  # include the partial frame at the end of the sample
    for f in range(n):
        m.memory[0xD012] = 248
        # No reflection update before the first frame. Use the rotor from the previous frame, as on
        # the VIC.
        cyc['glass'].append(reflection(m, L) if f else 0)
        e.step()
        cyc['a'].append(call(m, L['voice_a']))
        cyc['b'].append(call(m, 0xF000))
        cyc['c'].append(call(m, L['voice_c']))
        cyc['a2'].append(call(m, L['voice_a2']))
        cyc['t'].append(call(m, L['voice_t']))
        if not compare(f) and bad > 8:
            break
    for k, v in cyc.items():
        print(f'voice_{k}: {min(v)}-{max(v)} cycles, mean {sum(v) / len(v):.0f}')
    tot = [sum(frame) for frame in zip(*cyc.values())]
    print(
        f'a frame: {min(tot)}-{max(tot)} cycles (max at frame {tot.index(max(tot))}), mean {sum(tot) / len(tot):.0f}'
    )
    top = sorted(range(len(tot)), key=lambda f: -tot[f])[:5]
    print(
        'the costliest:',
        ', '.join(f'{f}: {tot[f]} (a {cyc["a"][f]}, c {cyc["c"][f]})' for f in top),
    )
    print('PASS' if not bad else f'FAIL ({bad})')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
