# The fifth alien: the end part, a glass jelly over the Wulf64 scroller

    . .tools/env.sh && python3 parts/end/build.py && python3 tests/end/run.py 800

The fifth alien, a glass jelly, hops over the scrolling text to the beat of Saturday Night by Dane
(Booze Design), and to the joystick in port 2 (left, right; fire or up to hop). Without the stick for
5 seconds it goes by itself. Its lens shows the text behind it, magnified in the middle and squeezed
at the rim: the four drives render it, one sprite quarter each, live from the text and the jelly's
place and squash. The text says why the aliens came by, what the drives did in each part, what Wulf64
is, and who made what. The logo sits in the open top border, the four drives in the open bottom one; a
drive's lamp lights when its block comes in.

<p align="center">
  <img src="../../docs/screens/alien_1.png" width="32%" alt="The jelly stands before WHAT IS WULF64?">
  <img src="../../docs/screens/alien_2.png" width="32%" alt="It magnifies the 10 of drives 9 and 10">
  <img src="../../docs/screens/alien_3.png" width="32%" alt="Squashed by its landing, it reads coprocessors">
</p>

## Files

| File | What |
| --- | --- |
| `model.py` | the reference: the text's layout, the lens, the physics, the bytes a drive sends (`unit`), the parameters; previews |
| `kernel.s`, `ktab.py` | the drives' kernel, a quarter of the lens each, and its tables |
| `check_kernel.py` | the kernel against the model in py65, byte for byte |
| `host.s` | the C64: the scroller, the jelly's sprites and physics, the gather, the tune |
| `font.py`, `text.py`, `art.py` | the proportional font, the words, the sprites |
| `tune.py`, `player.s` | the tune, moved to $e000, with a faster player; the bytes it needs back to start again |
| `build.py` | builds `build/end/end.prg`; defines on the command line go to `host.s` |

`STANDALONE = 1`, the default, makes a program from $0801. The demo's chain builds the part with 0:
it starts under its title card, where all the long work is done (`st_card`), and its first picture is
there 0.3 s after the card has gone ([the chain](../demo/README.md#from-part-to-part)).

## How the work is split

**The drives.** For each of its 24 x 21 lens pixels a drive finds the source pixel (tables by squash
level) and reads that pixel from the text under it. It builds the text's pixel columns itself from the
characters that the C64 sends with the parameters, 5 a picture, into a ring of lines ahead of the
jelly. With the scroll, the jelly's place and its squash, 9 bytes a picture go to the drives. A drive
sends only the bytes that the lens can reach at that squash level: 9 to 51 of a quarter's 63.

**The C64** receives them through unrolled loops that put every byte straight into its sprite, one set
for each of two buffers, and clears the bytes that the last picture in that buffer had and this one has
not. Every PAL frame it runs the physics (the beat comes from the tune's voice 3), scrolls the text
(five character sets of three lines each, two screens), draws each line's letters before it comes up,
opens the borders, plays the tune and uses the lens sprites a second time at the jelly's middle.

**In step.** Frame f carries picture f's parameters and gathers picture f - 1, which the drives drew
meanwhile. A picture goes up every second PAL frame. Everything else fits around that: the parameters,
the gather, and only then the letters, which have time until their line comes up.

The raster interrupts are one chain: each knows the next one's line and code, so none looks for what
to do. The first and the last of the text's lines are opened and closed to the cycle by CIA 1's timer,
which runs in step with the beam (`tsync`), also where the VIC has the bus.

**The drives' faces.** On lines 262-282 each 1581 is two sprites on top of each other: a multicolour
case that all four share, whose own colour is the lamp, and a hires one with the grip, the button and
the badge with its number.

## The music

CIA 1 timer A calls the player on lines 44, 122, 200 and 278. The VIC may interrupt the player; the
timer may not, as a second call inside the first one would change voice 1's pitch and waveform. So the
host masks the timer until the player has returned.

The final note ends around call 40,924, and the demo starts the tune again after about four seconds.
The player changes 143 bytes of its own image as it plays, and its init leaves some of them changed:
`tune.py` finds them in py65, and they are put back first. The host leaves the volume and the filter's
routing alone across the restart: clearing them clicks on a 6581.

The player's voices have code of their own here, which takes 809 cycles a call instead of 1,253, with
the same sound ([how](../../docs/sid-players.md#the-fifth-alien-saturday-night)). `tests/end/sid.py`
compares every write to the SID in x64sc with the original file's, over the whole tune, the restart and
256 calls more: 1,000,146 writes, all the same.

## Measurements

- **py65** (`check_kernel.py 200 --joy`): 200 pictures x 4 quarters exact. The C64 waits for 1,957
  drive cycles a picture on average (2,896 at most). A quarter, drawn while the C64 does not wait:
  33,562 cycles on average, 47,857 at most; the slowest of the four 19 ms.
- **x64sc**, four 1581s (`tests/end/run.py 2000`): 2,000 pictures in 3,999 PAL frames, 25 a second, all
  frame blocks, the last lens, the text and all 4,032 pixels of the drives' faces as in the model; at
  least 29 frames to spare for each line of text. The main loop has 8,375 cycles a PAL frame left
  before any streaming.
- Over 26,251 PAL frames, more than twice the tune's length, only the very first picture came late.
- A line of text of up to 36 bytes has to reach the drives in the 16 pictures that its scroll takes;
  5 bytes a picture keep up. Text and font fill the memory up to $cfff.
