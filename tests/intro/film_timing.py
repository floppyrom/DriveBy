"""Verify Wulf64 streaming from the finished disks in PAL x64sc.

    . .tools/env.sh && python3 tests/intro/film_timing.py [--min-slack FRAMES] [--error |
    --late-error | --stall]
        [--sid 8580]

Trace each producer and consumer, including directory skips. Check every
stream and the four idle jobs. --error asks drive 9 to read past track 80 before the first sample,
--late-error after the first cut, while the film plays. --sid 8580: on the 8580. Drives 9 and
10 put the song through the SID's map (WF_DK_MAP in the two sound records, not in the pictures').
"""

import argparse
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'wulf64' / 'tools'))
sys.path.insert(0, str(ROOT / 'parts' / 'film'))
sys.path.insert(0, str(ROOT / 'tools'))
from mon import Mon

sys.path.insert(0, str(ROOT / 'tests'))
import cues
import demotools as T
import digimap
import pictures
import scenes
import sidmodel  # the SID, with sound on: tests/sidmodel.py

PHX = ROOT / 'build' / 'phoenix'
BUILD = PHX / 'film'
NAMES = ('even', 'odd', 'picture')
SID = '6581'  # --sid: the SID x64sc emulates


def sid_args():
    return sidmodel.args(SID)


def check_images(disks, h):
    """Read the three raw streams back in playback order, independent of the packer."""
    img = {d: Path(p).read_bytes() for d, p in disks.items()}
    assert all(len(data) == 819200 for data in img.values())
    start = (h['START_A'], h['START_B'])
    ref = cues.sid_bytes()
    for i, off in enumerate(range(0, len(ref), 256)):
        sector = start[i % 2] + i // 2
        if sector >= 39 * 40:
            sector += 5
        raw = img[9 + i % 2][sector * 256 : (sector + 1) * 256]
        assert bytes(v ^ 10 for v in raw) == ref[off : off + 256].ljust(256, b'\0'), i
    n = 256 * h['PIC_PAGES']
    assert img[8][:n] == (BUILD / 'film8.d81').read_bytes()[:n]
    print(f'PASS disk layout, {len(ref)} samples and {n} packed picture bytes', flush=True)


def resume(m, address, timeout=240):
    reply = m.c('x', timeout)
    assert f'(C:${address:04x})' in reply, reply[-240:]


def boot(m, host):
    """Stop just after the timer starts and before the first sample."""
    # The intro also executes code at main. Wait for the film's stream table and its call to
    # wf_frame before setting that breakpoint.
    before_frame(m, host)
    m.c(f'break {host["main"]:04x}')
    resume(m, host['main'])
    m.c('delete')
    assert m.mem(host['sid_write'], 3) == b'\x8d\x18\xd4'
    mapped = [m.mem(host[name] + host['WF_DK_TRACK'], 1)[0] >> 7 for name in NAMES]
    assert mapped == [1, 1, 0], f'WF_DK_MAP in the records: {mapped}'
    assert m.mem(host['playing'], 1) == b'\x01'


def check_status(m, host):
    """No holds, late cuts or errors, including the final drain."""
    lo, hi = m.mem(host['qmin'], 2)
    print(
        f'Audio queue at service boundaries: {lo}..{hi} pages (conservative during the directory skip)'
    )
    assert 14 <= lo <= hi <= 2 * (host['RING'] - 1)
    for name in ('playing', 'holds', 'error', 'late_frames'):
        assert m.mem(host[name], 1) == b'\0', name
    for name in ('even', 'odd', 'picture'):
        assert m.mem(host[name] + host['WF_DK_STAT'], 1)[0] == host['WF_DK_DONE'], name


def before_frame(m, h):
    addr = h['wf_frame']
    m.c(f'break {addr:04x}')
    track, sector = divmod(h['START_A'], 40)
    for _ in range(100):
        resume(m, addr)
        if (
            m.mem(h['even'], 3) == bytes([9, 1 + track | h['WF_DK_MAP'], sector])
            and m.mem(h['odd'], 1) == b'\x0a'
        ):
            break
    else:
        raise AssertionError('film never called wf_frame')
    m.c('delete')


def check_error(m, h):
    """Start ten pages before disk end, as in Wulf64 tests/disk."""
    before_frame(m, h)
    m.c(f'> {h["even"] + h["WF_DK_TRACK"]:04x} 50 1e')
    m.c(f'break {h["halt"]:04x}')
    resume(m, h['halt'], 300)
    record = m.mem(h['even'], h['WF_DK_LEN'])
    assert record[h['WF_DK_STAT']] == h['WF_DK_ERROR'] == m.mem(h['error'], 1)[0], record.hex()
    assert record[h['WF_DK_WRITE']] == 10 and record[h['WF_DK_READ']] == 0, record.hex()
    assert m.mem(h['playing'], 1) == b'\0'
    msg = 'drive  9  read error - reset'
    assert m.mem(0x05E5, len(msg)) == bytes(ord(c) - 96 if c.islower() else ord(c) for c in msg)
    print('PASS drive 9 read 10 pages, returned WF_DK_ERROR and stopped before the first sample')


def check_late_error(m, h):
    """Drive 9 from track 75: 240 readable pages, then past the disk's end while the film plays
    (after the first cut, with the next picture coming in): the same stop as before the first
    sample."""
    before_frame(m, h)
    m.c(f'> {h["even"] + h["WF_DK_TRACK"]:04x} 4b 00')
    m.c(f'break {h["halt"]:04x}')
    resume(m, h['halt'], 900)
    record = m.mem(h['even'], h['WF_DK_LEN'])
    assert record[h['WF_DK_STAT']] == h['WF_DK_ERROR'] == m.mem(h['error'], 1)[0], record.hex()
    frames = int.from_bytes(m.mem(h['graphics_frames'], 2), 'little')
    assert frames > scenes.CUTS[1], f'the error came at frame {frames}, before the first cut'
    assert not m.mem(0xDD0E, 1)[0] & 1, 'the sample timer still runs'
    msg = 'drive  9  read error - reset'
    assert m.mem(0x05E5, len(msg)) == bytes(ord(c) - 96 if c.islower() else ord(c) for c in msg)
    print(
        f'PASS drive 9 failed at frame {frames} (scene {m.mem(h["film_scene"], 1)[0]}): '
        'WF_DK_ERROR, the timer stopped, the message shown'
    )


def check_stall(m, h, path):
    """Suspend wf_service in C64 RAM, then restore it after the timer holds."""
    boot(m, h)
    addr = h['dc_service']
    jsr = m.mem(addr, 3)
    assert jsr == b'\x20' + h['wf_service'].to_bytes(2, 'little')
    m.c(f'> {addr:04x} 18 ea ea')  # CLC, NOP, NOP in place of JSR
    m.c(f'break {h["hold"]:04x}')
    m.c(f'trace exec c:{h["sid_write"]:04x}')
    m.c(f'logname "{path}"')
    m.c('log on')
    resume(m, h['hold'])
    m.c('delete 1')
    m.run(0.15)
    assert m.mem(h['cooldown'], 1) == b'\x01'
    assert not m.mem(0xDD0E, 1)[0] & 1
    sample = m.mem(h['sample'] + 1, 2)
    frame = m.mem(h['graphics_frames'], 2)
    m.run(0.15)
    assert m.mem(h['sample'] + 1, 2) == sample and m.mem(h['graphics_frames'], 2) == frame
    m.c(f'> {addr:04x} {jsr.hex(" ")}')
    m.c(f'break {h["advance_page"]:04x}')
    for _ in range(3):
        resume(m, h['advance_page'])
    m.c('log off')
    assert m.mem(h['holds'], 1) == b'\x01' and m.mem(h['cooldown'], 1) == b'\0'
    audio = bytes(
        int(x, 16) for x in re.findall(rb'STA \$D418\s+- A:([0-9a-fA-F]{2})', path.read_bytes())
    )
    assert len(audio) > 2 * 256 and audio == cues.sid_bytes()[: len(audio)].translate(
        digimap.song_map(SID)
    )
    # The timer starts again on the same cycle of a frame, as at the start: a frame is 156 samples,
    # so they keep their place on it (the clock modulo 126) but for the cycles an instruction holds
    # them up.
    clocks = [
        int(c)
        for c in re.findall(rb'STA \$D418\s+- A:[0-9a-fA-F]{2} .*?\s(\d+)\s*\n', path.read_bytes())
    ]
    gap = max(range(1, len(clocks)), key=lambda i: clocks[i] - clocks[i - 1])
    before = [c % 126 for c in clocks[:gap]]
    after = [c % 126 for c in clocks[gap:]]
    assert min(before) - 7 <= min(after) and max(after) <= max(before) + 7, (
        min(before),
        max(before),
        min(after),
        max(after),
    )
    print(
        f'PASS temporary producer stall, one hold and {len(audio)} consecutive source samples; '
        f'sample phase {min(before)}-{max(before)} before, {min(after)}-{max(after)} after'
    )


def check_idle(m):
    """All four nodes run compute.inc, even drive 11 with no disk."""
    for d in range(8, 12):
        data = m.mem(0x60, 13, dev=d)
        count = int.from_bytes(data[9:13], 'little')
        assert 0 < count < 10_000_000, (d, count)
        a = total = 0
        for _ in range(count):
            a = (5 * a + 1) & 255
            total = (total + a * (a ^ 0xA7)) & 65535
        assert data[7:9] == total.to_bytes(2, 'little'), (d, data.hex(), total)
        print(f'PASS drive {d} idle checksum over {count} products')


def analyse(path, h, filled):
    """Model the ring positions from every write to the three records.

    Exclude directory pages, even before the NMI jumps over them. Also
    measure how many consecutive pages are playable in alternating order.
    """
    sizes = [h['RING'], h['RING'], h['PRING']]
    counts = [
        h['SOUND_PAGES'] + h['RESERVED'],
        h['SOUND_PAGES'] + h['RESERVED'] - 1,
        h['PIC_PAGES'],
    ]
    gaps = [h['DIRECTORY'] - h[k] for k in ('START_A', 'START_B')]
    pos = {h[name] + h['WF_DK_WRITE']: i for i, name in enumerate(NAMES)}
    w, r = list(filled), [0, 0, 0]
    low, run = sum(w[:2]), sum(w[:2])
    turn = polls = overlap = 0

    def playable(k, n):
        return n - min(h['RESERVED'], max(0, n - gaps[k]))

    with path.open('rb') as lines:
        for line in lines:
            if b'(Trace' not in line:
                continue
            kind, at = line.split(b')')[0].split()[-2:]
            row = next(lines)
            a = int(row.split(b' A:')[1][:2], 16)
            if kind == b'exec':
                if all(w[i] < counts[i] for i in (0, 1)):
                    polls += 1
                    overlap += int(a & 6 == 0)
                continue
            addr = int(at, 16)
            if addr in pos:
                i = pos[addr]
                w[i] += 1
                assert w[i] <= counts[i] and a == w[i] % sizes[i], (i, w, r, row)
            else:
                i = pos[addr - 1]
                if i < 2:
                    assert i == turn, (turn, row)
                    turn ^= 1
                else:
                    a = int(row.split(b' X:')[1][:2], 16)  # STX in fs_pump
                r[i] += 1
                if i < 2 and r[i] == gaps[i]:
                    r[i] += h['RESERVED']
                assert a == r[i] % sizes[i], (i, w, r, row)
            assert 0 <= w[i] - r[i] < sizes[i], (i, w, r)
            if all(w[j] < counts[j] for j in (0, 1)):
                q = [playable(j, w[j]) - playable(j, r[j]) for j in (0, 1)]
                low = min(low, sum(q))
                run = min(run, 2 * q[turn], 2 * q[1 - turn] + 1)
    # The last short page is stopped in place, without a final release.
    assert w == counts and r == [counts[0] - 1, *counts[1:]], (w, r)
    assert polls and low >= 14 and run >= 14, (polls, low, run)
    print(
        f'PASS ring positions, {w} pages received. Minimum {low} audio pages, '
        f'{run} in play order including the current page'
    )
    print(f'Both sound drives busy on {overlap} of {polls} polls while both streams active')


def check_timing(m, h, path, need):
    boot(m, h)
    filled = []
    for name in NAMES:
        pos = h[name] + h['WF_DK_WRITE']
        filled.append(m.mem(pos, 1)[0])
        assert m.mem(pos + 1, 1) == b'\0'
        m.c(f'trace store c:{pos:04x} {pos + 1:04x}')
    assert filled[:2] == [h['RING'] - 1] * 2
    # Trace the final mask after Wulf64 aligns the four CENSUS bits.
    lst = (BUILD / 'wf' / 'resident.lst').read_text()
    census = re.findall(r'^\.([0-9a-f]{4})\s+.*?\bsta dkready', lst, re.M)[-1]
    m.c(f'trace exec c:{census}')
    for name in ('fs_all', 'ff_late', 'film_exit'):
        m.c(f'break {h[name]:04x}')
    m.c(f'logname "{path}"')
    m.c('log on')
    slack = []
    last = scenes.make(len(scenes.NAMES) - 1, pictures.load(), scenes.cues())[0]
    # each picture by its cut's four frames of copying, the ship's end by the frame that first
    # shows it
    due = [(name, cut - 4) for name, cut in zip(scenes.NAMES[1:], scenes.CUTS[1:])]
    due.append(("the ship's end", scenes.CUTS[len(scenes.NAMES) - 1] + last.extra_by))
    for k, (name, by) in enumerate(due):
        resume(m, h['fs_all'])
        f = int.from_bytes(m.mem(h['graphics_frames'], 2), 'little')
        assert m.mem(h['film_scene'], 1)[0] == k
        slack.append(by - f)
        print(f'{name} ready at frame {f}, {slack[-1]} frames early', flush=True)
    resume(m, h['film_exit'])
    m.c('log off')
    assert min(slack) >= need, slack
    check_status(m, h)
    check_idle(m)
    analyse(path, h, filled)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--min-slack', type=int, default=10)
    fault = parser.add_mutually_exclusive_group()
    fault.add_argument('--error', action='store_true')
    fault.add_argument('--stall', action='store_true')
    fault.add_argument('--late-error', action='store_true')
    parser.add_argument('--sid', choices=('6581', '8580'), default='6581')
    args = parser.parse_args()
    global SID
    SID = args.sid
    h = T.syms(BUILD / 'film_host.lbl')
    disks = {
        8: str(ROOT / 'build' / 'sand' / 'sand_08.d81'),
        9: str(PHX / 'disk2.d81'),
        10: str(PHX / 'disk3.d81'),
    }
    check_images(disks, h)
    m = Mon(
        drives={d: '1581' for d in range(8, 12)}, disks=disks, autostart=disks[8], extra=sid_args()
    )
    try:
        if args.error:
            check_error(m, h)
        elif args.late_error:
            check_late_error(m, h)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                if args.stall:
                    check_stall(m, h, Path(tmp) / 'stall.trace')
                else:
                    check_timing(m, h, Path(tmp) / 'rings.trace', args.min_slack)
    finally:
        m.close()


if __name__ == '__main__':
    main()
