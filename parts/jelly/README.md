# Soft landing: the floor is lava, a game with four soft bodies

    . .tools/env.sh && python3 parts/jelly/build.py && python3 tests/jelly/run.py

Four jelly blobs with eyes in a volcano's crater, under the film's sunset: the aliens that it shot
down. They squash when they land, bulge into each other when they touch and roll down the slope when
the world tilts. Two drives compute the physics, two draw. The tune is Chaos by DJB.

<p align="center">
  <img src="../../docs/screens/landing_1.png" width="32%" alt="Four aliens pressed together in the crater, the two lowest smoke over the lava">
  <img src="../../docs/screens/landing_2.png" width="32%" alt="The lava rises, two of them smoke">
  <img src="../../docs/screens/landing_3.png" width="32%" alt="The eruption: the lava has come up, all four scream at the top of the screen">
  <br><em>Hot, hotter, the eruption.</em>
</p>

## The game

Keep them out of the lava. The stick in port 2:

| Stick | What it does |
| --- | --- |
| left, right | tilts the world: they roll and slide |
| fire | the next one jumps (it looks up) |
| up | all four jump; when they come down in the lava together, it splashes |

- **The lava** rises and falls to heights taken by chance, higher the longer a round lasts. It bubbles
  before it rises. The thermometer in the rock shows how high it stands.
- **An alien in the lava** gets hot: its eyes go wide, then yellow, then red, and it smokes. After 2
  seconds it cries OUCH! and jumps by itself. Out of the lava it cools down. Nobody dies.
- **A round** lasts about a minute. Then the volcano erupts and throws all four to the top of the
  screen; the lava drains away, they fall back into the crater, and the next round is harder, up to the
  fourth.
- **Nobody at the stick**: after 5 seconds a pilot plays. After 40, or with space, the volcano erupts
  and the demo goes on.

## What they get up to

<p align="center">
  <img src="../../docs/screens/landing_4.png" width="32%" alt="Four dizzy aliens at the start, stars over their heads">
  <img src="../../docs/screens/landing_5.png" width="32%" alt="The yellow one says OUCH!, the red one and the blue one laugh, HA HA, HO HO, the green one jumps: WHEE!">
  <img src="../../docs/screens/landing_6.png" width="32%" alt="The red one and the yellow one have hearts for eyes, the blue one wakes up: HUH?">
  <br><em>Dizzy, a good laugh, in love.</em>
</p>

They are not brave, and they have moods. A jelly's gag depends on what has just happened to it:

| When | What it does |
| --- | --- |
| at the start, after each eruption | it is dizzy: its eyes turn, stars circle over its head |
| the lava bubbles, it is about to surge | all four shiver and sweat, the next one to jump says UH-OH |
| it gets out of the lava red hot | PHEW! |
| it is squashed flat | OOF!, its eyes squeezed shut, then it sees stars |
| it burnt itself | OUCH!, and then it sulks: HMPH! |
| another one burnt itself | it laughs, each in its own way: HA HA, HI HI, HO HO, HE HE |
| all four jump; the green one at every jump | WHEE! |
| nothing happens | it blinks, in the end it falls asleep; made to jump, it wakes up: HUH? |
| the red one and the yellow one are alone together | their eyes turn into hearts, hearts rise, and then: MWAH! |
| the volcano erupts | AAAH!, HELP!, NOOO!, EEEK! |

## How it works

**Drives 8 and 9: the physics** (`physk.s`, `models/jelly/phys.s`), two blobs each. A blob is a ring of
8 points held by edge constraints and an area constraint (position based dynamics), 3 substeps a
picture in 16-bit integers. A drive knows the other blobs only by their outlines, 16 bytes each, which
the drives exchange among themselves once a picture, and pushes its own points out of them. A blob that
comes too close to another as a whole moves away as a whole, so two that jump at each other bounce and
never change places. The next picture's physics is computed while the C64 gathers and draws.

**Drives 10 and 11: the drawing** (`rendk.s`, `models/jelly/rend.s`), two blobs each. They listen to the
same exchange and walk along each outline, smoothed, in 64 even steps, without a multiplication. In
every character cell the step nearest to its middle picks the character (24 angles, 9 offsets). A drive
also keeps account of what each of the C64's three screens still has of its blobs, so its unit tells the
C64 row by row the edges, how many body cells lie between them, which old cells go back to the
background and which need a second look. About 145 bytes a picture.

**The C64** (`host.s`) carries that out. Where two blobs are pressed together, the later one's outline is
the border of both, and each cell on it goes to the blob with more of it: the border is a curve, not a
row of cells. Three screens take turns, so one is composed while another shows. Colour RAM is one, so
its changes go into a queue, written as code, which the raster interrupt runs when their screen comes
up. A picture every 3 PAL frames is the pace.

**The character set** is full: 142 shapes, 43 variants for two blobs that touch, 48 for a blob on the
rock, the rock, the thermometer. An edge over a piece of rock can look some 550 ways; `rock.py` plays
the game, counts them, and gives those 48 characters to the ones where they help most.

**The volcano** (`volcano.s`) is the C64's too. The lava is the background colour, $d021: up to seven
more changes below its surface, hotter the higher it stands. So it costs no memory and no drawing, its
surface moves by single lines, and the jellies and the rock stand before it. The drives' units say where
each jelly's rows are, and with the lava's line that gives the heat. The thermometer is characters with
windows in them, so the same register fills it. The smoke, the words, the stars and the hearts are four
hires sprites, the eyes the other four. In an eruption down is up: the physics takes any direction for
gravity.

**The changes of $d021**, sky and lava, at most 14, must fall between two lines, with up to eight sprites
holding the interrupt up. CIA 1's timer B runs in step with the raster lines and tells the interrupt how
late it is, and it has a way through its code for every four cycles of lateness. A change that would come
too close to another, after a bad line or where the tune's interrupts start goes to the next line that
is free (`vl_list`), so none is left out. The framework's pulses to the drives keep the interrupts off
for 30 or 50 cycles, too long for that: they wait until no change is near.

## Checked

| Test | What |
| --- | --- |
| `models/jelly/check_phys.py`, `check_render.py` | py65: the drives' code against `model.py` and `draw.py` |
| `tests/jelly/check_volcano.py` | py65: six games, picture by picture, against `volcano.py` |
| `tests/jelly/run.py` | x64sc: every composed screen, and whole pictures pixel by pixel |
| `tests/demo/landing_tune.py` | x64sc: every value that goes to the SID |

A picture at 16.7 a second has 119,700 cycles on a drive and 58,968 on the C64:

| | On average | At most |
| --- | ---: | ---: |
| Drives 8, 9: a blob's physics (two each) | 45,800 | 59,100 |
| Drives 10, 11: two blobs drawn | 59,900, 67,200 | 79,700 |
| The C64: the compose | 20,000 | |
| The C64: the game and its gags, the sprites, the lake's lines | 700, 1,240, 280 | |

With the 290 bytes to receive, the interrupts and the tune (14%) a picture takes the C64 57,100 cycles:
it runs at 16.7 pictures a second with little to spare. The tune's faster player made that possible:
[how](../../docs/sid-players.md#soft-landing-chaos).

## Files

| File | What |
| --- | --- |
| `host.s`, `volcano.s` | the C64: the compose, the screens, the interrupts; the game |
| `physk.s`, `rendk.s` | the two drive programs, round the code in `models/jelly` |
| `player.s` | the tune's faster player |
| `build.py` | builds the tables, the drives' programs and their data |
| `music/` | the tune |
| [`../../models/jelly/`](../../models/README.md) | the models and the drives' code |
