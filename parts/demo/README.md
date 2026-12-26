# The chain: from the film to the end part

    . .tools/env.sh && python3 parts/demo/build.py && python3 tests/demo/chain.py

BOOT, then four parts, each with a teaser before it: [Dogfight](../joystick/README.md),
[Soft landing](../jelly/README.md), [First sunset](../flock/README.md) and
[The fifth alien](../end/README.md), which scrolls on. This folder has what lies between them: the
loads, the teasers and the music. It builds a disk of its own, `build/demo/demo.d81`, on which a small
BOOT stands in for the intro and the film; disk 1 of the demo has the same tracks behind the film.

**Nobody at the stick, the demo goes on by itself** (`idle.inc`): Dogfight after 40 seconds, Soft
landing after 40, First sunset after about 85, when its three formations have been shown. Any move or
fire starts the count again; space goes on at once. The time is counted in PAL frames.

| File | What |
| --- | --- |
| `build.py` | builds the parts for the chain, packs their pieces, puts them on the raw tracks |
| `boot.s` | BOOT: the first teaser, Dogfight's load and its tune |
| `jellygo.s`, `flockgo.s`, `endgo.s` | the scripts that load Soft landing, First sunset and the end part |
| `chain.inc`, `xmusic.inc`, `idle.inc` | the exit, the tune between the parts, the time limit: included by the parts |
| `fade.inc`, `fade.s` | the fade at the tune's end: in the scripts, or at a place of its own |
| `movetune.py`, `movetune.inc`, `tunehome.s` | move Dogfight's tune while it plays |
| `sidmodel.s` | which SID: BOOT asks for the digis' sake |
| `tease.s`, `tease.py`, `teaseart.py` | the teasers: their code, their pieces, their art |

## Loading without DOS

The framework's own loader carries the chain (`wulf64/src/drive/ldr81.s`, `wulf64/src/c64/ldr.s`):

- A part's exit parks drives 9-11 in the framework's boot receiver, and drive 8 does not go back to
  its DOS either: `wf_park` puts the loader's program in its scratch page. So there is no drive reset
  (3.3 s) and no install of another loader (1.15 s).
- The loader reads the disk with the WD1772 itself, whole sides at a time. It asks which sector passes
  and starts with the next one instead of waiting for sector 1.
- The C64 side, 881 bytes, goes to $0400, the screen of the part before. The interrupts stay on
  throughout. Whole blocks come at 64 cycles a byte.
- It unpacks while it loads: the unpacker takes the blocks that the drive has ready and waits only
  when the next page has not come.
- At the end drive 8 parks too. The next part's `wf_adopt` takes all four drives as they are, and its
  `wf_install` sends the node core to all four at once.

The pieces lie raw on tracks 61-80, packed with TSCrunch in place: a piece loads where it belongs and
unpacks there. (ZX0 packs about a sixth smaller, but each part would start about 2.4 seconds later:
the unpacking, not the drive, sets the pace.)

A request's handover (`ldr.s`, `ld_req`) has one trap. The drive asserts DATA while it reads. When the
request starts on the side that it holds already, it releases DATA again some 40 microseconds later,
and a C64 that starts looking after that would wait for ever. So the C64 looks for at most 360 cycles
and goes on either way.

## From part to part

Each part takes over from the one before while the teaser is still up. The long work of its start
(the drives' kernels, unrolled loops, tables) is done under the teaser, over nothing that the teaser
uses, so the black between the two is short. *x64sc-measured*:

| Part | Black before it | What waits under its teaser |
| --- | --- | --- |
| Dogfight | 0.7 s | its first picture, the gunsight's tables |
| Soft landing | 0.2 s | the drives' kernels, most of the receive loops |
| First sunset | 0.6 s | the drives' kernels, the formations, most of the sprites, the first 69 birds' code |
| The fifth alien | 0.3 s | the drives' kernels, the tune unpacked, the receive loops |

Where the pieces go:

- **Dogfight**: BOOT loads its tune, unpacked to $20b8, then $3c29-$b9de, `tunehome.s` with the picture
  packed to $ba00, and at last $0801-$20a7, over BOOT itself, from page 2.
- **Soft landing**: `jellygo.s` in page 2 loads $0801-$8703, $a3e0-$bfff and $c000-$cfff. The tables
  between wait packed under the I/O, at $d200, as Dogfight's tune plays there. Nothing loads from $d000
  on otherwise: the physics kernel comes in pieces to memory that the part does not use before its
  setup.
- **First sunset**: `flockgo.s` at $0800 loads the formations (unpacked at $4000, copied under the
  I/O), $2400-$533f, $7280-$bfff, $c000-$cfff, and at last $0801-$0d39, over the script itself, from a
  trampoline in page 2. Its tune and its picture wait packed where the picture will be.
- **The fifth alien**: `endgo.s` at $0800 loads $2400-$3ef0, $4000-$7fff, $8000-$9fa9 and $b500-$cffe.
  Its tune waits packed, as its place is under the teaser's bitmap, and with it $b000-$b4ff.

A part built for the chain (`CHAIN`, or `SPACEX` and `NEXTLDR`) keeps the loader's two programs with
it for its exit.

## The tune between the parts

The film stops with its last picture. 2.4 seconds later Dogfight's tune starts, under the part's teaser,
and goes on into the part. From there on a part's tune plays on after space, under the next teaser,
until the next part has loaded. Then it fades out, and about a second later the next tune starts with
its part's first picture:

1. The exit parks the drives while the part's own interrupt still plays, then switches to the exit's
   interrupt between two calls (`xm_switch`). It plays the calls that are due by CIA 2's timers, two
   at most at once, so a stall loses none.
2. The loads and the unpacking run with the interrupts on. The next part loads round the tune: what
   belongs where the player and its song are waits packed somewhere else (the table below).
3. When all is loaded, `fade.inc` takes the place of the tune's call. It lowers the volume in the
   player's own variable, a step every 10 to 22 calls, while the drives get their kernels (1.5 to 2.4
   seconds). The song's own changes of the volume are off by then, or they would undo a step. At the
   end it clears the SID and stops the calls (`XM_MUTE`).
4. The next part waits for that, unpacks what had to wait, and starts its tune. It has found the
   interrupt on (`XM_FREE` at `XM_ON`) and has kept the interrupts on through its start.

| The tune of | plays on in | so this waits |
| --- | --- | --- |
| Dogfight, at first | $20b8-$3c28 | its own part's picture |
| Dogfight | $87b8-$a328 | Soft landing's tables for $8704-$a3df |
| Soft landing | $0d3a-$23ff and a page at $5400 | First sunset's tune, its picture |
| First sunset | $0fc0-$23ff, $b200-$b4ff | the end part's first shift tables, its tune |

**Dogfight's tune moves twice while it plays.** Its place, $e0b8-$fc28, is where both teasers' bitmaps
go. So it starts at $20b8, where the part's picture belongs, and goes to its place when the part's own
teaser is off (`tunehome.s`). At the exit the next teaser's code takes it to $87b8 before the bitmap
comes. `movetune.inc` copies it whole pages away, with the interrupts on, and adds the distance to the
high byte of each of its own addresses, 430 of them. Then, right after a call, it copies the bytes that
change as the tune plays once more and turns the interrupt to the new place. Which bytes are addresses
and which change, `movetune.py` finds by following every byte that the player reads through the whole
song. It then moves the tune at 24 random calls in py65, and what it writes to the SID must stay the
same.

## The teasers

<p align="center">
  <img src="../../docs/screens/card_dogfight.png" width="49%" alt="DOGFIGHT: a jet fires at a UFO over a purple grid, beside it the joystick">
  <img src="../../docs/screens/card_landing.png" width="49%" alt="SOFT LANDING: four smiling jellies over the lava">
  <img src="../../docs/screens/card_sunset.png" width="49%" alt="FIRST SUNSET: the Commodore logo flown by the birds, the aliens on the hill">
  <img src="../../docs/screens/card_wulf64.png" width="49%" alt="WULF64: the wolf over a C64C and four 1581 drives">
</p>

Each says what comes next: a title in big leaning letters, a multicolour scene, hires sprites over it
for what the bitmap's wide pixels cannot do (the eyes' catchlights, the drives' badges), and a joke or
two. The scenes borrow from the parts: Dogfight's joystick is a crop of the part's picture
(`assets/joystick.png`), First sunset has the flock's own logo, hawk and aliens. The film has a card of
the same kind, which its launcher shows.

`teaseart.py` draws a card in the C64's colours at 160 x 200 and converts it: a cell takes its three
most used colours besides black, the rest go to the nearest. The scenes are planned for that: a
backdrop changes colour a row of cells at a time, and the objects share the stage's colours.
`tease.py` lays the pieces out: the bitmap at $e000, the screen at $dc00, the sprites at $d000, all
where nothing else loads. A card and its code are one packed file of 2.9-4.6 KB.

    python3 parts/demo/tease.py <character ROM> <dir>        # previews: PNG

## Checked

`tests/demo/chain.py` runs the chain in x64sc, by space and, with `--unattended`, by itself: each
part's pace, the birds' places, the times. `tests/demo/starts.py` looks at the starts: the teaser
whole to its end, then a first picture with everything in it. `dogfight_tune.py`, `landing_tune.py`
and `sunset_tune.py` compare every value that the tunes write to the SID, from the first call to the
end of the fade, with the same tunes in py65. `tests/intro/phoenix.py --end` goes from the film to the
end part on disk 1. The tests press space through $035e: 4 for Dogfight, 1 for Soft landing, 3 for
First sunset.
