# Phoenix Rising: the film

114 seconds of "Pasărea Rock'n'Roll" by Phoenix, the Romanian rock band, as a digi, with eight
pictures and live effects cued to the song. Drives 9 and 10 stream the 891,455 samples, drive 8 the
next pictures; drive 11 stays empty. The C64 plays a sample every 126 cycles, draws the effects and
cuts the pictures on the music.

<p align="center">
  <img src="../../docs/screens/film_1_dome.png" width="32%" alt="The dome at night, a shooting star over it">
  <img src="../../docs/screens/film_2_watch.png" width="32%" alt="Two searchlights, and the patrol boat blown up on the sea">
  <img src="../../docs/screens/film_3_attack.png" width="32%" alt="The alien jet fires at the burning dome">
  <img src="../../docs/screens/film_4_control.png" width="32%" alt="The control room, energy pulses in the beam">
  <img src="../../docs/screens/film_5_alert.png" width="32%" alt="The siren and the letters of ALERT">
  <img src="../../docs/screens/film_6_phoenix.png" width="32%" alt="The phoenix ablaze">
  <img src="../../docs/screens/film_7_hey.png" width="32%" alt="The pilot, the phoenix in the dark visor, HEY!">
  <img src="../../docs/screens/film_8_climax.png" width="32%" alt="The jet, its wingmen and the burning ship before the sun">
  <img src="../../docs/screens/card_film.png" width="32%" alt="The title card: PHOENIX RISING">
  <br><em>The eight scenes, and the title card.</em>
</p>

**Use a matching set of disks.** The setup screen checks the names and IDs of
disks 2 and 3, not the layout of the song on them.

    . .tools/env.sh
    python3 parts/film/build.py               # the film
    python3 parts/film/newpics.py             # its eight stills, to look at

## The artwork

The eight panels in [art/film.png](art/film.png) were made with ChatGPT, their top eighth painted on
afterwards. What had to be drawn on the C64's own pixels is in [art/retouch.png](art/retouch.png), in
the VIC's colours, and goes over the converted pictures: the pilot's helmet, the horn's rim, the dusk's
stars, and the pixels that the conversion got wrong. The lettering, the instruments, the laser paths
and the bands of the sunset are drawn by the scripts.

A picture is 160 x 160 double-wide pixels. A cell of 4 x 8 has black and at most three other colours:
`newpics.py` scores the combinations against the whole cell, by lightness and colour. A fixed ramp
keeps the night sky, the dome and the helmet in the same blues. What moves gets a colour of its own in
the cell (colour RAM), so the siren's sweep changes the fronts of the letters while their bevels and
shadows stay.

## Files

| File | What |
| --- | --- |
| `cues.py` | the cue map, from the samples themselves: energy, the siren's pitch, kicks, snares, the shouts, by PAL frame |
| `pictures.py`, `newpics.py`, `lettering.py` | the pictures: loaded, converted, retouched; the letters of ALERT and HEY! |
| `scenes.py` | the eight scenes' effects, timed from the cue map |
| `fx.py` | the effect engine: `Scene` (how a scene is written), `Compiler` (its 6502 code), `Engine` (the exact model) |
| `moves.py`, `searchlights.py`, `visor.py` | what some scenes need of their own, each with its model |
| `sprites.py` | the sprites |
| `render.py`, `preview.py` | a frame as the VIC shows it, from the model |
| `tsunpack.py` | TSCrunch's decoder as a model |
| `check_fx.py`, `check_stream.py` | the engine with the scenes' code, and the picture loader, in py65 against the models |
| `src/film_host.s` | the player: the sound, the streams, the cuts, the raster interrupts |
| `src/fx.s`, `src/fxspr.s`, `src/tsunpack.inc` | the effect engine, its sprites, the decoder |
| `src/compute.inc` | what the drives do when they wait: they multiply, a bit at a time |
| `launch/` | the way in from the title picture: its fade, its sound, the title card, the launcher |
| `data/` | the song: the two sound disks |

## The scenes

| Scene | From | Effects |
| --- | --- | --- |
| dome | 0 s | the city's windows switch on with the kicks, a sheen sweeps the glass, the moonlight spreads over the clouds and ripples on the water; shooting stars on the three strongest kicks; the watchman walks his round with a lantern and stops once to look up at the moon |
| watch | 11.6 s, the drums enter | two searchlights search the clouds, each with a streak of light on the moving sea. A patrol boat crosses the moon's path and fires at the jet that comes; the jet drops its bomb, and the lamps turn after it. The bomb hits on the song's biggest shot, the boat blows up on the next kick, burns and sinks |
| attack | 25.6 s, the lasers' first burst | pulses run along the drawn laser beams on each zap; the explosion flickers, flares and lights up the glass and the smoke; splinters fall, embers rise, the biggest hits send a shock wave up through the picture |
| control | 41.0 s, the second burst | pulses of light climb the beam, particles wind up round it; two big hits and the boom (58.7 s) flash, shake and throw sparks; the desk's scope and bars show the song itself |
| alert | 64.0 s, the siren | the letters light up one after the other, faster as the wail rises (the siren's pitch); the horn flares with them, sound waves leave it; fire behind the skyline on the strong kicks |
| phoenix | 75.4 s, the guitars | a pulse rises up the tail and divides along the wings; the fire's light spreads over the clouds and the dome; the air shimmers, embers rise |
| hey | 91.0 s, the first shout | each of the four shouts slams the letters white, and they settle to a glow on the guitar's beat. On the third the visor comes down, and on the kicks the phoenix lights up in its glass |
| climax | 102.5 s | the hero's jet at dusk with two wingmen, the enemy ship burning before the sun; on the strongest kick (112.9 s) it blows apart, torn pieces fall and the wingmen climb away |

Each cut is on an event of the song. The cue map comes from the song's own samples, each turned into
its output level; a kick or a snare goes to the frame whose picture is nearest to its attack. Measured
in x64sc against the recording: the four HEY flashes within 8 ms of their hits, the clear kicks and
snares within 10 ms (the middle 80%).

## The effects

Each frame, from the interrupt at the picture's end, the engine runs the commands that are due, the
scene's own code and the sprites. A cell of the picture belongs to a group and has a table: its colours
for each of the group's 16 or 32 index values. The index comes from one of 16 levels, or from two of
them (a flicker and an intensity). A level is set, slopes for some frames, or runs through the whole
scene. The other commands: sprites, bursts of sparks, shake, flash, ripples, cells of the bitmap drawn
anew.

A light that changed some cells of a drawn shape and not others would show a straight cell edge. So
`scenes.shaped` puts the cells of a cloud, a pane or a stripe together, and each lights up as a whole
or not at all.

### The generated code

The script is fixed, so the compiler runs it first and knows every index that a group will ever have
and every change from one to the next. The code writes only what a change really changes, about a fifth
of the group's cells on average:

- Each index has its own piece of code, entered through a vector. It loads a colour once and stores it
  in every cell that takes it. The cells for the commonest change come last; a `cpy` skips the others.
- Cells that always change together share their stores as a subroutine where that saves more than it
  costs. A byte counts as 65 cycles, the time to load and unpack it. If a scene's code is too long for
  its buffer, the build raises that price until it fits.
- A colour takes any loaded byte with the right low nibble, and where three values are a, x and
  a & x the third is stored with `sax` (undocumented), without a load.
- A level has its own code too, and touches its groups only in the frames in which it moves.

The sprites' code is there once for each of the eight, with their state in zero page.

### Ripples

A ripple moves pairs of raster lines sideways, 0 to 7 pixels: the sea's swell, the heat over the
burning city, a shock wave. The sound's interrupt comes every second line, on the same cycles, so it
does this too. Its last instruction is a jump to $dd0c. On the ripples' first line a raster interrupt
changes that jump's high byte, one write, and from then on every sample ends in `rip_tail` instead: it
writes the next value to $d016, in the border right after the picture's last column, 26 cycles more a
sample. A second interrupt changes the byte back. Both are on lines where no sample comes, on no bad
line, and not next to a line where the song's page changes.

A line moved to the right leaves a gap at its left end, so the pictures show 38 columns. Only ALERT and
HEY! show all 40, for their letters, and have no ripples.

### Code of its own

- **The control room's scope** draws the song itself. From the place where the song is, the code looks
  for one where the wave rises through its middle and takes 17 samples from there. The bars take the
  loudest of two samples each and fall by one.
- **The patrol boat** needs four sprites in a scene that has eight on already. The far ends of the
  beams (sprites 4 and 5) are over by line 131; an interrupt on line 133 gives them to the boat.
- **The visor** wipes the pilot's face out of the bitmap in eight steps, its lower edge masked to the
  pixel, with three sprites for the light on that edge. While the glass is dark, 110 patches draw the
  phoenix into it with all its colours black. Then only colours change.
- **The ship's end** has the other picture buffer to itself, as no picture follows. The stream puts 112
  sprite pictures there and the 94 cells without the ship.

### The picture's place

The picture takes lines 67 to 226, the middle of the screen, two rows lower than the VIC would put it. A
row begins where a line's low three bits match YSCROLL. Three interrupts, on lines 53, 59 and 63, see
to it that none does before line 67. Above and below the picture an illegal video mode shows black. No
colour register is written where it could be seen: on the C64C's VIC each write shows a grey dot.

The bitmap, the sprites and the screen of a picture share 8 KB. The watch keeps 17 of the searchlights'
sprites in the bitmap itself, under its night sky; the stars that shine there are single pixels of
those sprites.

## The budget

`check_fx.py` measures the effects' cycles in py65, without the VIC's share:

| Scene | Average a frame | At most |
| --- | ---: | ---: |
| dome | 457 | 2,226 |
| watch | 782 | 5,948 |
| attack | 828 | 4,077 |
| control | 1,693 | 5,117 |
| alert | 591 | 1,620 |
| phoenix | 774 | 3,341 |
| hey | 546 | 9,110 |
| climax | 1,169 | 4,744 |

The ripples come on top: about 240 cycles a frame for a sea, 650 for the shimmer. The rest of the frame
belongs to the streams. A scene may spend more than it has for a while: the sound rings make up the
difference.

**The sound** takes 36 of every 126 cycles, about 29% of the CPU. The timer starts on a fixed cycle of a
fixed raster line, so each of a frame's 156 samples has its own line and cycles, on every run. The NMI
runs in zero page and ends with a jump to $dd0c, the CIA's serial register, where the player has put an
`rti`: its second cycle reads $dd0d, which acknowledges the interrupt. At a page's end it takes 87 or 88
cycles; should the VIC stretch that past 126, the NMI that comes inside it still plays the right byte.

**Louder, on either SID.** The sound disks hold $d418 values for the 6581, from a quiet conversion.
Drives 9 and 10 put each byte through a map as they read it (Wulf64's `diskmap`): it raises the level,
bends the few peaks that would not fit over softly, and gives the value that plays the new level on the
chip in this C64 (`tools/digimap.py`). The player finds out which one by reading voice 3 back
(`parts/demo/sidmodel.s`). Mapping on the C64 instead took 8 cycles a sample, and the rings ran low.
Recorded from x64sc (`tests/intro/digi_sound.py`), the song is within 1 dB of the tune that follows it
on the 6581, and 2 to 6 dB below it on the 8580.

## The stream

Under the title picture the launcher loads the film; after the fade it shows the title card and unpacks
the film round it, in five pieces, none over one that is still packed. The player takes over the parked
drives and starts one `WF_DISK` job with three streams:

| Drive | From track/sector | Pages | Ring | |
| --- | --- | ---: | --- | --- |
| 8 | 1/0 | 247 | $0400-$08ff | seven pictures, and the ship's end |
| 9 | 12/0 | 1,747 | $8000-$97ff | the song's even pages |
| 10 | 12/10 | 1,746 | $9800-$afff | the odd ones |

Both sound rings hold 23 pages before the first sample plays. The ten sectors between their starts keep
one drive sending while the other reads its next side. Track 12 is chosen so that they cross the
directory track in a light scene. The scheduler serves the drive whose ring has the most room, at most
five pages a call; a byte takes 55 cycles before interrupts. All three streams are stored xored with the
bus constant of the C64's $dd00, which saves an instruction on every byte.

Each picture is three parts, packed in place with TSCrunch: the bitmap with its sprites and screen, the
effects, the colours. Once a cut has freed the hidden buffer, the player unpacks the next picture
straight from the ring as its pages come, and serves the sound while it waits. Four frames before a cut
it blanks the picture for five frames and copies the new colours; then the two buffers swap roles.

**Slow and failed reads.** The framework retries a failed read in two rounds of eight. That can outlast
the rings: below six pages the player holds the timer and the effects together, and goes on when both
rings have twelve, on the same cycle of a frame, so the samples keep their place. If a drive gives up,
the player shows which one and stops.

## Checked

| Test | What |
| --- | --- |
| `parts/film/check_fx.py [scene ...]`, `check_stream.py` | py65: the scenes' code and the picture loader against the models |
| `tests/intro/film_playback.py` | x64sc: 5,679 visible frames, pixel by pixel, and every sample; the only blank frames are the five at each of the seven cuts. `--film`, `--pictures` (the watch only) or `--audio`: a part of that |
| `tests/intro/film_timing.py` | x64sc: the rings' reserve. At least 25 pages in both, 18 of them in playing order; the smallest lead of a picture before its cut 126 frames |
| the same with `--stall`, `--error`, `--late-error` | calls held up, and drive 9 failing at once or after the first cut |
| `tests/intro/digi_sound.py` | x64sc: the digis' loudness, on both SIDs |

`--sid 8580` and `VIC=8565` choose the other chips. x64sc runs with sound on: only then does it emulate
voice 3, which the SID check reads.
