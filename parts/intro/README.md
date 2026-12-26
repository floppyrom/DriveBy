# The intro, from the boot screen to the film

Everything between `LOAD"DRIVE BY",8,1` and the film's first frame. Drive 8 holds disk 1; drives 9 and
10 hold disks 2 and 3, the film's sound; drive 11 needs no disk. All four are 1581s.

### 1. The sand dissolve

<p align="center">
  <img src="../../docs/screens/sand.png" width="49%" alt="A line of the boot screen crumbles into sand that pours into the disk slot of a 1581">
</p>

The boot screen's text turns to gold and crumbles, line by line from the bottom, each from its middle
outwards. Its grains of 2 x 2 pixels fall, stream down a funnel and pour into the disk slot of a 1581
drawn in the bottom border, whose lamp lights as they enter. Then the sky goes dark and the drive
glides to the middle of the screen. Meanwhile the packed intro waits in RAM, so all of it comes with
the one LOAD.

Drive 8 computes every step of every grain (`sand/sandk.s`); the C64 replays the bytes that it sends
(`sand/sandc.s`). A step moves every loose grain, then lets up to 6 more go while its bytes have room,
so the sand keeps flowing. The screen after `LOAD"*",8,1` and `RUN` is 1,292 grains, gone in 290 steps
and 12.5 seconds (*x64sc-measured*).

### 2. The digi

<p align="center">
  <img src="../../docs/screens/grid_speech.png" width="49%" alt="The speech: commodore 64, since 1982 and still running">
  <img src="../../docs/screens/grid_call.png" width="49%" alt="The call to the start: your, three red lights on">
</p>

A voice calls the drives to the start: 14.27 seconds of sampled sound at 7,800 Hz through the SID's
volume register, all in memory before it starts.

At this rate nothing above 3.9 kHz can be played, and the hiss of an s or a z lies above it: a plain
conversion of the recording says "start your disk drive". So the hiss moves down first, from 4.6-6 kHz
to 2.5-3.9 kHz, as long and as loud as it was spoken, only the last z a little louder. Then the vectors
are chosen so that their error stays under the voice.

**The player** (`digi_player.s`, after Wil's Digi Converter player; Pex Tufvesson's 8-bit SID method)
has 156 samples to play in a frame of 19,656 cycles. The digi is a stream of 27,902 vectors, a byte
each, that pick four samples from a codebook of 1 KB. Each of the four has a handler of its own in zero
page: 48 cycles with the interrupt's entry, the fourth, which fetches the next vector, 73.
[How they work](../../docs/sid-players.md#starting-grid-the-voice).

126 cycles are exactly two raster lines, so each sample plays at the same place of every second line.
The player uses that: each handler also stores a colour into $d021, while the raster is in the border.
The voice's bars and the spoken words are cut out of black characters, so they show those colours.

**Louder, on either SID.** The digi was converted for the 6581, and quietly. The build raises its
codebook by 4 dB, bending the few peaks that would not fit over softly. On an 8580, which the intro
finds out by reading voice 3 back, the codebook goes through a map to that chip's levels, 9 dB over the
conversion (`tools/digimap.py`). The player and its timing are the same on both.

**The starting grid** (`voice/`) has the four 1581s as the cars of a race, each with its number and a
starter's light of its own in the open upper border. Drive 8 has just loaded the intro: it runs, and
its lamp follows the voice. The others are dark outlines until the speech is over. The words come in
large letters after Commodore's own, chrome with a white glint. The lights stay dark until the call;
then each word lights a red one, "gentlemen", "start", "your", "disk", and on "drives" all four turn
green. The colours follow the lights: cool, hot, green, and a new one travels out through the bars with
the voice that brought it.

The bars show the voice's loudness, its RMS over a frame's 156 samples, rippling outwards from the
middle, with a two-pixel reflection and falling caps. The voice also moves a reflection across the
starter's four lenses.

How the screen keeps up with the player:

- The only interrupt is the samples'. The main loop polls the raster and has to be back on line 101
  every frame, where the four colour tables start over, between two samples. It is, 555 cycles ahead at
  the least.
- `v_lock` starts the player on a fixed cycle of a line; `v_glass` changes the reflections in a time
  that does not depend on them, as a branch more or less there would move the samples.
- What changes each frame is written by code that is generated at the start: the colours of the
  drives, and for each column of the bars only the rows that it can reach.
- Eight sprites serve both borders: two for each lens at line 24, all eight for the flag at line 255.

### 3. The drive checks

<p align="center">
  <img src="../../docs/screens/grid_checks.png" width="49%" alt="Disk 2 rises into drive 9, disk 3 waits under drive 10">
  <img src="../../docs/screens/grid_start.png" width="49%" alt="Four green lights and the flag: gentlemen, your drives are started">
</p>

The grid stays (`voice/gate.s`), and a line of text names what is missing:

```text
switch on drives 9, 10 and 11.
disk 2 in drive 9, disk 3 in drive 10.
gentlemen, your drives are started.
```

**The drives.** A drive that is off stays an outline, which pulses. One that answers flashes white and
runs, its lamp green whenever the C64 talks to it. It goes out again after two scans without an answer.

**The sound disks** wait under drives 9 and 10. As soon as a drive answers, the C64 reads its disk's
header. When it is right, the disk rises into the slot; when it is missing or wrong, an arrow points to
the drive where it belongs. The disks can come in any order.

**The start.** When everything is there the four lights come on, red, then green, the flag runs out from
the middle of the lower border, and the boot receivers go to drives 9-11.

A 1581 that is starting up takes no byte for 170 frames, and one that looks for a missing disk none for
46. The KERNAL would wait for them with the interrupts off, and the screen would stand still. So
`bus_wait` and `bus_there` in `driveby_start.s` speak the bus's protocol themselves and wait with the
interrupts on; the KERNAL sends only when every drive is ready. Nothing on the grid is a sprite then:
their DMA on top of the bad lines could make the C64 miss a bit. The disks are characters too, redrawn
as they rise.

### 4. The drives leave the grid

<p align="center">
  <img src="../../docs/screens/grid_leaves.png" width="49%" alt="The four drives race off the top of the screen: legacy floppies rise again">
</p>

**Do the drives run side by side?** (`sides.s`) Real ones do. VICE before version 3.11 runs them one
after the other for as long as an instruction of the C64 takes, and where the VIC stops the C64, on
every eighth line of the picture, that is over 40 microseconds. What the drives tell each other then
gets lost, and two of the parts live on it. So the three waiting drives get a small program: drive 9
changes DATA every 16 microseconds, 200 times, across six of those lines, and drives 10 and 11 look
between every two changes and say whether they have seen them all. It takes half a second. After three
failures the text says:

```text
this vice runs its drives one by one.
please update vice to version 3.11.
```

and the demo stays there, testing. In x64sc (`tests/intro/sides.py`) 200 of 200 tests passed in VICE
3.11 and none of 200 in 3.10.

Then drive 8 gets the framework's loader and brings the film's launcher and the title picture. When the
picture is in memory the text turns to "legacy floppies rise again." and the four drives race off the
top of the screen (`leave.s`). The same four come back as the picture.

### 5. The NUFLIX picture

<p align="center">
  <img src="../../docs/screens/nuflix.png" width="49%" alt="The title picture">
  <img src="../../docs/screens/fade.png" width="49%" alt="The picture closes to its middle line like a tube television turned off">
  <br><em>The picture, and its fade.</em>
</p>

Four 1581s in NUFLIX (cobbpg's NUFLI eXtended: a FLI mode with sprites under the bitmap for more
colours). Its displayer is NUFLIX Studio's own, with four patches (`build.py`): both raster interrupts
end in a hook at $8000, the main loop goes through the film's launcher, which loads while the picture
shows, and its $dd00 write leaves the serial lines alone. The hook lights the green lamps of the drawn
drives, one after the other, then all together. Nothing else in the picture changes.

**The sound** (`parts/film/launch/hum.s`). As each lamp lights, voice 3 plays a soft note with it: E, G,
B, and the E above. Under them a low hum swells on the E that the film's song starts on, through a
filter that opens as long as the picture stays. It closes with the fade, and the envelopes let the hum
ring out through the film's title card, without the CPU. A 6581 clicks when its volume jumps, so
`intro_sid_on` brings it up on the black screen before the picture in 90 ms, each step switched on for
a longer and longer part of the time. The hook takes 838 cycles a frame at most, the sound included.

**The fade** (`parts/film/launch/fade.s`). Darkness closes in from the top and the bottom edge to the
middle line, each pair of lines two shades darker, then black, in about 1.3 seconds. A NUFLIX line's
colours come from many registers that the displayer's raster code writes. `fade_scan.py` traces that
code to find, for every pair of lines, its screen row and the colour values in force there, and the
fade darkens each where it is used. What cannot dim goes black with its line, by way of an invalid
video mode.

Then the film's [title card](../film/README.md#the-stream) comes on, and the film unpacks behind it.

## Files

| File | What |
| --- | --- |
| `driveby_start.s` | the program after its unpacking: the digi, the drive checks, the drives' programs, the way to the picture |
| `digi_player.s` | the digi player |
| `voice/` | the starting grid: `voice.py` the exact model; `grid.py`, `race.py`, `letters.py`, `glow.py` the drives and disks, the words and the flag, the letters, the colours; `voice.s`, `gate.s` the code; `check.py` the code against the model in py65 |
| `sides.s`, `leave.s` | the test whether the drives run side by side; they leave the grid |
| `build.py` | the two self-extracting programs (KabutoCrunch): the digi with the checks, the picture |
| `sand/` | the sand: `model.py` the reference, `sandk.s` drive 8's kernel, `sandc.s` the C64, `check.py`, `check_replay.py` both against the model in py65; `build.py` makes disk 1 |
| `dirart/` | the three disks' directory art, put on with DART |
| `assets/` | the digi; the picture as NUFLIX Studio saved it; the fade's data (from `fade_scan.py`) |

## The disks

Disk 1's one file is `DRIVE BY`, the boot file. Everything else on it is raw sectors for the framework's
loader: the film's pictures from track 1 on; from track 41 on the title picture, the launcher, the
packed film and what `sides.s` needs; the rest of the demo on tracks 61-80. Disks 2 and 3 are the film's
sound. Only sectors 0-4 of their track 40 hold a header, a BAM and a directory; the drive checks read the
name and the ID, not the contents, so all three disks must come from one build.

## Memory

| C64, during the digi and the checks | |
| --- | --- |
| $02-$71 | the voice screen's variables |
| $72-$ee | the player's four handlers; the KERNAL's bytes come back afterwards |
| $0b00-$0fff | the framework's loader for drive 8, its C64 side |
| $1000-$1fff | the player's start and end, the voice screen's code |
| $2000-$90ff | the digi: the codebook, the vectors to the end of a page. Then in its place `sides.s` ($5000), Wulf64's detector ($6000), the picture's hook ($8000) |
| $9100-$bfff | the detector's copy, the small letters, the voice screen's tables, generated code |
| $c000-$cfff | the drive checks |
| $e000-$ffff | VIC bank 3: the screen, the lenses ($e640), the characters ($e800), the flag ($fc40), the player's colour tables |

The packed intro (31,810 bytes) has to fit between the sand's bitmap and $fff8, with 48 bytes to spare,
as the sand's own unpacking runs over it. `sand/build.py` checks that; 1,094 bytes are left. Two things
keep that room: the way off the grid comes from the disk, and the build sorts the digi's codebook, so
that equal samples stand together and pack better.

## Checked

    python3 parts/intro/voice/check.py            # py65: every frame's bytes, the cycles
    python3 parts/intro/sand/check.py             # py65: drive 8's grains (check_replay.py: the C64's)
    python3 tests/intro/hum.py                    # py65: the picture's sound on both SIDs
    python3 tests/intro/fade.py                   # py65: the fade's order and its end
    python3 tests/intro/sand.py                   # x64sc from here on: the sand against its model
    python3 tests/intro/sand_handoff.py           # the sand to the voice with one, three and four drives
    python3 tests/intro/voice.py --exact          # every frame of the speech and of the checks
    python3 tests/intro/voice.py --samples        # every value and its time (--sid 8580: on that chip)
    python3 tests/intro/disks.py                  # drives and disks missing, wrong and late
    python3 tests/intro/sides.py                  # do the drives run side by side
    python3 tests/intro/run.py                    # boot to the picture, its lamps, its sound
    python3 tests/intro/phoenix.py [--end]        # on through the film, and to the end part
    python3 tests/intro/dirart.py                 # the listings against the preview

*x64sc-validated*, PAL, with four 1581s: all 716 frames of the speech and the 150 of the drive checks
match the model, the screen stays within a frame of the samples, all border switches land on line 248.
All 111,608 values match the conversion, and their times spread over 6 cycles. The colours change in
cycles 57-62 of a line or the next one's first: in the border.
