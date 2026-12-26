# First sunset: the flock

    . .tools/env.sh && python3 parts/flock/build.py && python3 tests/flock/run.py [--seconds 20]

192 birds that flock in depth, 48 on each of four 1581s, and a hawk that you fly with the stick in
port 2 (fire: twice as fast). The nearest birds sweep past as big flapping sprites, the rest are a
cloud of small dark strokes that beat their wings against a sunset. The four aliens sit on the hill and
follow the hawk with their eyes: their first sunset on Earth. Within a minute the sun
[goes down](#the-setting-sun), the sky darkens and the stars come out. It runs at 50 frames a second
with the tune. Without the stick for 5 seconds the hawk flies by itself.

<p align="center">
  <img src="../../docs/screens/sunset_logo.png" width="49%" alt="192 birds form the Commodore logo">
  <img src="../../docs/screens/sunset_phoenix.png" width="49%" alt="The birds form the phoenix of the film">
  <img src="../../docs/screens/sunset_strike.png" width="49%" alt="The hawk dives through the flock, the birds scatter">
  <img src="../../docs/screens/sunset_heart.png" width="49%" alt="The heart: WELCOME TO EARTH">
  <br><em>The Commodore logo, the phoenix, the hawk strikes, the heart.</em>
</p>

- **Formations.** About every 26 seconds the flock forms the film's phoenix, the Commodore logo or a
  heart, in depth: the phoenix's wing tips are nearer, the logo sways, the heart beats.
- **The hawk.** When it strikes (fire while diving, or by itself) a wave of panic runs out from there;
  a formation is blown apart and forms again. Birds that it comes very close to are caught and tumble
  down. The last page of the caption counts them.

| File | What |
| --- | --- |
| `flock.py` | the exact integer model |
| `kernel.s`, `tables.py` | the drives' kernel and its tables |
| `host.s` | the C64: the dots, the sprite birds, the hawk, the borders |
| `backdrop.py`, `shapes.py`, `sprites.py` | the painted sunset, the formations, the birds' and the hawk's pictures |
| `dusk.py`, `dusk.s` | the setting sun: its model, its code |
| `player.s` | the tune's faster player ([more](../../docs/sid-players.md#first-sunset-hyperclass)) |
| `build.py` | builds `build/flock/flock.prg`; for the chain, `host(chain=...)` |

## The drives

They step the flock 10 times a second. A bird looks at up to 7 neighbours in the cells around it, the
roost that the flock follows, and the hawk, and turns towards the sum by at most 17 degrees. Closer to
the hawk than 30 it flees at once, away by up to 67 degrees a step, then on for 4 steps: a hole tears
open wherever the hawk goes. The C64 sends the hawk's place as it will be three steps on, when the
birds' answer is seen. In a formation a bird flies to its point instead; the C64 streams the shape with
the parameters, two points a step.

**Every drive knows every bird.** At the start of a frame the four trade the moves that they have just
worked out, all with all, over the bus among themselves (the framework's in-frame exchange): a byte a
bird, and every other step the depth, half a byte a bird. So each step starts from where every bird
really is. It costs each drive about 35,000 cycles a step.

Each drive also projects its 4 nearest birds for the C64's sprites. They trade these too; each puts
the 16 in line order, leaves out those off the screen or well inside another, and sends a quarter of
the list.

## The C64

It shows each step over 5 PAL frames. Every bird has its own unrolled code that erases its stroke and
draws it again by XOR. The 16 sprite birds, in three sizes with five banks and four flaps, share 7
hardware sprites in line order and move every frame; the hawk is the eighth.

- **Two steps at once.** The drives fly one step while the C64 gathers the one before and shows the
  one before that. The gathers go to two pages in turn, so a step that takes the drives longer is made
  up by the shorter ones.
- **The interrupts** come in line order, the fixed ones (the sky, the tune, the caption, the borders)
  and one for each sprite used again. The sprites go off at the caption, so that none starts in the
  open bottom border, where a high bird would show again.
- **The aliens' eyes.** The C64 moves the pupils of one alien a frame. An alien with the hawk right
  over its head squints at it. They are drawn by XOR like the birds, so birds can cross them.

### Two hops

The sprite birds move every frame, but a dot costs about 100 cycles to move, and 180 of them every
frame would take the whole C64. With one move a step the fast ones jumped up to 11 pixels. So:

- **Only long moves are cut in two.** 57% of the dots go 4.5 pixels or more in a step. They make half
  of it, then the rest two or three frames later. Tables by the byte that the drives send say what a
  bird does at each visit, so one with nothing to do costs 12 cycles.
- **No waiting.** When the C64 would wait for the drives, it makes the next frame's dots ahead.
- **The frame that is due goes first.** Everything else asks first whether a frame is due, so a frame
  that a big block of data makes late does not make the next one late too.
- **Extras go first.** The time that a step has left over decides how many eighths of the flock hop
  twice in the next: 6.5 of 8 on average. When everybody flees, it falls back to one move for a moment,
  and the 50 frames a second hold.

### The setting sun

![The sunset at the start, after 20 and 40 seconds, and at dusk with the stars out](../../docs/screens/sunset_dusk.png)

The sky is not redrawn: it moves, a line at a time, and only in time that the C64 would spend waiting.

- **64 lines that sink.** The sky is four dithers between five colours, each a pattern of 16 levels. A
  level is one pixel in four of every fourth line; above some line it has the upper colour, below it
  the lower one. Those 64 lines are all there is to a sky. Each moves down at its own pace, the high
  ones the furthest, so the blue grows and the gold sinks. When one moves, a pixel turns over in the
  whole line: 40 bytes, about 1,300 cycles. From sunset to dusk that is 584 times.
- **New colours nobody sees change.** A cell has two colours of its own, so a row of cells belongs to
  one dither. Neighbouring dithers share a colour, with the same pixel value in both. Once a row has
  turned to the shared colour altogether, the other one is free and becomes the next dither's.
- **The sun** goes down a line a second, and only the pixels at its edge turn over.
- **The stars** come out once the sky behind them is all blue: then those cells have a colour free.
- **All of it by XOR**, like the birds, so a bird can sit on any pixel that turns.

All of it takes about 1.25 million cycles and is over after 63 to 66 seconds, before the birds have
formed their heart.

## Measurements

| | |
| --- | --- |
| The kernel against the model, 800 steps on four nodes (`tests/flock/check_py65.py`) | exact |
| Every drive's flight in x64sc against the model, through the first formation (`flight.py`) | exact |
| Every bird on the screen against the drives' places (`dots.py`); without the birds the sunset is as painted | exact |
| The setting sun against its model, stopped 16 times (`dusk_sky.py`) | exact |
| x64sc, the tune on, 263 s | 13,187 frames shown in 13,188 PAL frames, 2,644 steps, none late |
| A drive's step for its 48 birds | 66,952 cycles on average, 99,035 at most |
| The rest of its frame: the exchange, every bird moved, the list | 67,615 on average, 81,838 at most |
| What it has in 5 PAL frames | 199,500 |

Four frames a step would be too few, for the drives' longest steps and for the C64, whose 98,300
cycles go like this (x64sc's profiler): the dots 29,000, the gather 20,000, the VIC 9,900, making the
next step ready 9,900, the interrupts 7,900, the tune 7,600, the sprite birds 3,500, the hawk, the
caption and the parameters 2,400, the eyes 500; 7,300 are left, of which the setting sun takes 2,000.

## Memory

| C64 | |
| --- | --- |
| $24-$cf | the program's variables; the tune's from $80 on |
| $0400-$07ff | the gather's two pages, the shown step's moves, the birds' flags |
| $0fc0-$23e1 | the tune |
| $2400-$3fff | the program and its tables |
| $4000-$7fff | the birds' code (192 x 71 bytes), more of the program, the caption |
| $8000-$a1ff | Wulf64's resident part; the setting sun's tables |
| $a200-$bfff | the drives' kernel as loaded, then the shapes, more of the program, the player's voices, the dots' tables |
| $c000-$cfff | the framework's setup part, then the sprite birds' entries and the setting sun's code; the hawk; the screen |
| $d000-$ff3f | the birds' pictures (under the I/O), the bitmap |
