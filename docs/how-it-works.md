# How DRIVE BY works

What the drives are, what each of them runs during each part, how the parts load and hand over to
each other, and how the work was checked. Each part's README goes into its own details.

## The machine

| | CPU | RAM | In DRIVE BY |
| --- | --- | --- | --- |
| C64 (PAL) | 6510, 0.985 MHz | 64 KB | shows the pictures, plays the music, reads the joystick, collects the drives' results |
| 1581 (devices 8-11) | 6502, 2 MHz | 8 KB | computes, and streams from disk |

Four 1581s together have about eight times the C64's processor time. What limits them is the serial
bus: the C64 receives a byte in about 59-72 cycles, so a part can bring in at most 240-300 bytes a
PAL frame, whatever the drives compute. Every part is designed around that: the drives send only what
has changed, packed, while the C64 shows the last picture.

## The framework: Wulf64

[Wulf64](https://github.com/floppyrom/Wulf64) (`wulf64/`) does what every part needs:

- **Install**: it finds the drives and puts a small node core into each, then a part's own drive
  program (a *kernel*); different drives can run different ones.
- **Jobs and frames**: a part describes its work as units (a column, a row of cells, a group of
  birds). Each frame the drives compute their units and send them, and the C64 *gathers* the bytes
  straight to their places, with Krill's 2bit+ATN transfer. The drives compute the next frame
  meanwhile.
- **Drive to drive**: the drives trade data among themselves on the bus, with code counted in
  cycles, or listen in on each other's bytes to the C64.
- **Parking and loading**: between parts the drives wait in a tiny receiver instead of going back to
  their DOS, and drive 8 runs the framework's own loader.

## What each drive does, part by part

| Part | Drive 8 | Drive 9 | Drive 10 | Drive 11 | C64 |
| --- | --- | --- | --- | --- | --- |
| Sand dissolve | moves the grains | waits | waits | waits | replays the grains; the packed intro waits in RAM |
| Digi, drive checks | checked, then the loader | checked, disk 2 read, parked | checked, disk 3 read, parked | checked, parked | plays the digi, then waits for the drives |
| NUFLIX picture | loads the picture, the film | parked | parked | parked | the picture, its lamps, its sound |
| Phoenix Rising | streams the next pictures | streams the sound (disk 2) | streams the sound (disk 3) | multiplies in the idle loop | plays the digi (NMI), receives, effects |
| Dogfight | a quarter of the joystick's cells | a quarter | a quarter | a quarter | the cells into the bitmap, the gunsight and the fight |
| Soft landing | physics, blobs 0-1 | physics, blobs 2-3 | draws blobs 0-1 | draws blobs 2-3 | composes the screens, runs the volcano |
| First sunset | 48 birds | 48 birds | 48 birds | 48 birds | dots, sprite birds, the hawk, the setting sun |
| The fifth alien | a quarter of the lens | a quarter | a quarter | a quarter | the scroller, the jelly's physics and sprites |

Between the parts, drive 8 runs the framework's loader and drives 9-11 wait parked.

## The drives' code on one C64

What do the drives contribute? A 1581's CPU runs the same instructions as the C64's at twice the
clock, so the cycles that the drives' programs use (counted in py65, against each part's model) are
the cycles that one C64 would need for the same code. A C64 has about 985,000 of them a second.

| Part | The drives' work | Shown (x64sc) | The same on one C64 |
| --- | --- | --- | --- |
| Sand dissolve | drive 8: 46,101 cycles a step on average, and 23,327 for the C64's replay | 23.2 steps a second | 14 steps a second |
| Dogfight | 155,000-190,000 cycles a picture on each drive while the stick moves, about 700,000 for the four | about 10 pictures a second moving, 25 still | 1.4 pictures a second |
| Soft landing | the physics: 45,800 cycles a blob, 183,000 for the four; the drawing: 127,000 | 16.7 pictures a second | 3 pictures a second |
| First sunset | 66,952 cycles a step on each drive for its 48 birds; about 290,000 for all 192 on one CPU | 10 steps a second, 50 frames | 3.4 steps a second |
| The fifth alien | 33,562 cycles for a quarter of the lens on average, 134,000 for the four | 25 pictures a second | 3.1 pictures a second, in the 8,375 cycles a frame that the scroller, the borders, the tune and the jelly leave |

This is a calculation about this code, not a limit of the C64. Only the last row leaves room for
showing the result and playing the tune. On the other hand, a program written for one C64 would not
work like this: it would precompute, simplify and draw something else. The table says how much work
the drives take over, no more.

The film is a different case: 891,455 samples, one every 126 cycles, are more than a C64 can hold.
Drives 9 and 10 stream them into two rings, drive 8 streams the pictures into a third, and the C64
each time serves the drive whose ring has the most room ([the budget](../parts/film/README.md#the-budget)).

## Loading: one LOAD, then the framework's loader

1. `LOAD"DRIVE BY",8,1` brings the boot file through the KERNAL: the sand dissolve, with the whole
   packed intro behind it. Nothing else is loaded until the digi has played.
2. When all four drives and both sound disks are there, drives 9-11 park in the framework's boot
   receiver. Drive 8 gets the framework's loader and brings the launcher, the NUFLIX picture and the
   packed film from track 41 on.
3. Drive 8 parks too. After the fade the film takes over all four drives with one disk job: drives 9
   and 10 send alternating pages of sound, drive 8 the pictures, from track 1 on.
4. After the last sample the launcher starts BOOT, which the film carried under the I/O area. Drive 8
   gets the loader for the rest of the demo, on tracks 61-80, and the others park.

From then on every part ends like this: `wf_park` parks drives 9-11 and hands drive 8 the loader;
after the load drive 8 parks too, and the next part takes all four back with `wf_adopt`. No drive
goes back to its DOS between the intro and the end.

## The music: multi-speed tunes and their raster time

Every part after the film plays a SID tune at two or four calls a frame. The players' cost, measured
in py65 over at least 3,000 calls:

| Part | Tune | Calls a frame | Cycles a call (average, worst) | The C64's time |
| --- | --- | --- | --- | --- |
| Dogfight | "Cheers & Tributes", Toggle | 2 | 1,114, 1,947 | 11% |
| Soft landing | "Chaos", DJB | 4 | 705, 2,414 (as published 1,101, 2,359) | 14% (22%) |
| First sunset | "Hyperclass", DJB | 2 | 750, 2,724 (as published 1,326, 2,742) | 8% (13%) |
| The fifth alien | "Saturday Night", Dane | 4 | 809, 1,781 (as published 1,253, 1,864) | 16% (25%) |

Three of the players run faster here than as published, with the same sound: the build plays the whole
song with both and compares every value written to the SID ([how](sid-players.md)). The intro and the
film play digis instead: the intro's at 7,800 Hz, the film's through an NMI every 126 cycles, about
29% of the C64.

A worst-case call is some 44 raster lines long, and every colour change, multiplexed sprite and open
border after it would come late. So each part places its calls where they cannot do that:

- **Dogfight** plays on lines 95 and 251, between its display's own interrupts.
- **Soft landing** has CIA 1 timer A call the player four times a frame; the changes of colour in the
  sky and the lava, at most 14, interrupt it.
- **First sunset** calls early enough for its sprite updates.
- **The fifth alien** lets the VIC interrupt the player, on calls due at lines 44, 122, 200 and 278,
  and keeps the next call out until the last one has returned.

Between the parts an interrupt plays the tune on while the drives park and the next part loads. It
counts the calls that are due by CIA 2's timers, so a stall loses none: the tune catches up at twice
its speed. It plays on under the teaser while the next part loads round it, fades out when the drives
get their next kernels, and about a second later the next tune starts with its part's first picture.
Dogfight's tune starts under its own teaser, soon after the film
([parts/demo](../parts/demo/README.md#the-tune-between-the-parts)).

## How it was checked

- Every piece of drive code has an **exact model in Python** (`models/`, or beside the part), which
  computes the same integers.
- The **drive code runs in py65**, a 6502 emulator in Python, against its model, byte for byte.
- The **built demo runs in x64sc** with four 1581s, and [the tests](../tests/README.md) compare what
  the C64 receives and shows with the models: every character, every dot, every frame block.

It has not been run on real drives yet.

### No VSP

VSP moves the picture by making a bad line begin in the middle of a raster line while the VIC is idle.
On some C64s that corrupts memory ([Safe VSP](https://www.linusakesson.net/scene/safevsp/index.php)).
No part of DRIVE BY does it:

- While the screen is on, YSCROLL stays at 3 in all parts but three, so no store into $d011 can begin
  a bad line.
- The NUFLIX picture begins its bad lines on cycle 14 (FLI), but the VIC is showing the line before
  then, never idle.
- The film sets YSCROLL on lines 53, 59 and 63, always to a value that begins no bad line there.
- The end part scrolls: its new YSCROLL comes on lines 8-10, in the border.

The tests that run the intro, the film and the chain have x64sc emulate the fault (`-VICIIvspbug`).
