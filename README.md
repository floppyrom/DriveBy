# DRIVE BY

*Legacy floppies rise again.*

**A Commodore 64 demo whose effects are computed by its disk drives: four 1581s, working as one cluster.**

![Twelve screens of the demo: the sand dissolve, the starting grid, the NUFLIX picture, five scenes of the film, Dogfight, Soft landing, First sunset with the Commodore logo flown by its birds, the fifth alien](docs/screens.png)

*The screens here are x64sc's, in the Colodore palette.*

A 1581 is a computer of its own: a 6502 at 2 MHz with 8 KB of RAM, normally busy only reading disks.
DRIVE BY puts four of them to work as coprocessors. Through the whole demo they compute the effects
(sand grains, film streams, a joystick in 3D, soft bodies, a flock of 192 birds, a glass lens), while
the C64 shows the results, plays the music and reads the joystick. The framework that turns the
drives into a cluster is [Wulf64](https://github.com/floppyrom/Wulf64).

| | With the four drives | The drives' code on one C64 |
| --- | --- | --- |
| Dogfight's joystick, moving | about 10 pictures a second | 1.4 |
| Soft landing's four soft bodies | 16.7 pictures a second | 3 |
| First sunset's 192 birds | 10 steps a second, shown at 50 frames | 3.4 steps |
| The fifth alien's lens | 25 pictures a second | 3.1 |

The left column is measured in x64sc. The right one is arithmetic, not a measurement: it takes the
cycles that the drives' own programs use and gives them to a single C64
([how](docs/how-it-works.md#the-drives-code-on-one-c64)). A program written for one C64 could well do
better with other methods, and would show something else.

> **Status: emulator-validated.** Every part runs in VICE's x64sc with true drive emulation and is
> checked byte for byte against its model; nothing has been run on real drives yet.
>
> **It needs VICE 3.11 or later**, which runs the drives side by side. The demo tests that on the
> starting grid; in an older VICE it stays there and asks for the update.

## The parts

The parts tell one story. Aliens raid the dome in *Phoenix Rising*, the film, and are shot down;
some got away, and the stick and the gunsight of the jet are yours. The aliens come down softly, but
in a volcano: the floor is lava, and you keep them bouncing. They stay for their first sunset, and in
the end the fifth of them explains the title.

| Part | What you see | Who does what |
| --- | --- | --- |
| <img src="docs/screens/sand.png" width="260" alt="The boot screen crumbles into sand"><br>**[The sand dissolve](parts/intro/README.md#1-the-sand-dissolve)** | The boot screen turns to gold and crumbles into sand that streams down a funnel into the disk slot of a drawn 1581. | Drive 8 moves every grain; the C64 replays its bytes. |
| <img src="docs/screens/grid_checks.png" width="260" alt="Four drives on the starting grid, a disk rising into drive 9"><br>**[Starting grid](parts/intro/README.md#2-the-digi)** | Four 1581s as the cars of a race, and a voice that calls them to the start, in chrome words and glowing bars. Each drive lights up when you switch it on, its disk rises into it, and the lights go green. | The C64 plays the speech; the interrupt that plays a sample also changes the background colour. Then it checks the drives and the disks. |
| <img src="docs/screens/nuflix.png" width="260" alt="The title picture: four 1581s round the words DRIVE BY"><br>**[The NUFLIX picture](parts/intro/README.md#5-the-nuflix-picture)** | The drawn drives' lamps wake one by one, each with a note, and blink over a low hum. Then the picture fades like a tube television turned off. | Drive 8 loads the film underneath. |
| <img src="docs/screens/film_6_phoenix.png" width="260" alt="A phoenix of fire rises over the dome"><br>**[Phoenix Rising](parts/film/README.md)**, the film | "Pasărea Rock'n'Roll" by Phoenix as a 114-second digi, with eight [pictures](parts/film/README.md#the-artwork) cued to the song: searchlights follow a jet that bombs a patrol boat, the siren lights up ALERT, a phoenix burns in the glass of a pilot's visor. | Drives 9 and 10 stream the sound, drive 8 the next picture. |
| <img src="docs/screens/dogfight_missile.png" width="260" alt="The joystick, and a UFO blown up in the head-up display"><br>**[Dogfight](parts/joystick/README.md)**, the joystick | A 3D joystick that moves like the one in your hand. Beside it the gunsight of a jet that flies with the stick: shoot down UFOs that dodge and shoot back, with a gun, a laser or a missile (F1). | Each drive draws a quarter of the joystick. The C64 draws the gunsight and runs the fight. |
| <img src="docs/screens/landing_5.png" width="260" alt="Four jelly creatures in the crater: the yellow one has burnt itself, two of the others laugh"><br>**[Soft landing](parts/jelly/README.md)**, the jelly creatures | Four soft aliens that squash, bump and roll sit in a volcano's crater. Tilt the world and make them jump before the lava burns them. They laugh at whoever gets burnt, sulk, see stars, fall asleep and fall in love. | Drives 8 and 9 compute the physics, 10 and 11 draw. The C64 runs the volcano. |
| <img src="docs/screens/sunset_logo.png" width="260" alt="192 birds form the Commodore logo over the sunset"><br>**[First sunset](parts/flock/README.md)**, the flock | The aliens' eyes follow you, the hawk, among 192 birds that fly in depth at 50 frames a second and form the film's phoenix, the Commodore logo and a heart, while the sun sets and the stars come out. | Each drive flies 48 birds; they trade their moves over the bus, drive to drive. |
| <img src="docs/screens/alien_2.png" width="260" alt="The glass jelly magnifies the words of the scroller"><br>**[The fifth alien](parts/end/README.md)**, the end part | A glass jelly hops over the scrolling credits, magnifies the text through its lens, and says why they came. | Each drive renders a quarter of the lens. |

Between the parts a teaser says what comes next while the next part loads and the music plays on.
Space goes on at once. With nobody at the joystick each part plays by itself and the demo goes on:
after 40 seconds from the joystick and from the jelly creatures, after 85 from the flock. The end part loops.

## Watching it

You need a PAL C64 with either SID (or x64sc), four 1581s at devices 8 to 11, and the three disks in
[`disks/`](disks), all from the same build:

| Drive | Disk |
| --- | --- |
| 8 | [`disks/driveby_disk1.d81`](disks/driveby_disk1.d81) |
| 9 | [`disks/driveby_disk2.d81`](disks/driveby_disk2.d81) |
| 10 | [`disks/driveby_disk3.d81`](disks/driveby_disk3.d81) |
| 11 | none, but it must be a 1581, switched on |

Then `LOAD"DRIVE BY",8,1` and `RUN`. The drives can be switched on and the disks put in in any order:
the [starting grid](parts/intro/README.md#3-the-drive-checks) says what is missing.

In VICE 3.11 or later, with true drive emulation:

    x64sc -drive8type 1581 -drive8truedrive -drive9type 1581 -drive9truedrive \
          -drive10type 1581 -drive10truedrive -drive11type 1581 -drive11truedrive \
          -9 disks/driveby_disk2.d81 -10 disks/driveby_disk3.d81 -autostart disks/driveby_disk1.d81

Leave the four drives' *Idle method* on *None*, its default: with *Trap idle* a 1581 does not load in
VICE 3.11, and with *Frame idle* the demo stops in Soft landing.

On Linux and macOS `sh tools/run_demo.sh` does all that with your VICE (`X64SC=/path/to/x64sc` if it
does not find it). It takes other images too, and a dash for a drive that starts empty:

    sh tools/run_demo.sh disk1.d81 - -

## Building it

    git clone --recursive https://github.com/floppyrom/DriveBy.git
    cd DriveBy
    sh tools/setup.sh                             # the toolchain into .tools/
    . .tools/env.sh
    python3 tools/make.py                         # 10 to 15 minutes
    python3 tests/demo/chain.py                   # the parts one after the other in x64sc

The build writes the same disks, byte for byte, as those in `disks/`.
[docs/building.md](docs/building.md) has the details, [tests/README.md](tests/README.md) the tests.

## How it works

[docs/how-it-works.md](docs/how-it-works.md) explains the whole machine: what each drive runs when,
how the parts load and hand over without the drives ever going back to their DOS, how the music fits
in. [docs/sid-players.md](docs/sid-players.md) shows how three published tunes were made to play
faster without a change to their sound.

| Path | What |
| --- | --- |
| [`parts/intro/`](parts/intro/README.md) | the sand, the digi, the drive checks, the title picture |
| [`parts/film/`](parts/film/README.md) | Phoenix Rising, the film |
| [`parts/demo/`](parts/demo/README.md) | the chain: BOOT, the teasers, the loads, the music between the parts |
| [`parts/joystick/`](parts/joystick/README.md) | Dogfight, the joystick |
| [`parts/jelly/`](parts/jelly/README.md) | Soft landing, the jelly creatures |
| [`parts/flock/`](parts/flock/README.md) | First sunset, the flock |
| [`parts/end/`](parts/end/README.md) | The fifth alien, the end part |
| [`models/`](models/README.md) | the exact Python models of two parts' drive work, and the drive code that is checked against them |
| [`tests/`](tests/README.md) | the tests, in py65 and in x64sc |
| `tools/` | the toolchain (`setup.sh`), the whole build (`make.py`), and what the parts' scripts share |
| `disks/` | the demo |
| `wulf64/` | the framework, [Wulf64](https://github.com/floppyrom/Wulf64), a submodule |
| `third_party/` | the licenses of the tools whose code is on the disks |

## Credits

Concept and design by Mihai Barbat, developed with Claude. Music by Phoenix, Toggle, DJB and Dane;
pictures drawn with ChatGPT; Krill's Loader, KabutoCrunch, TSCrunch, Wil's digi player and DART by
their authors. The full list, with what each is used for and under which terms:
[CREDITS.md](CREDITS.md).

## License

The demo's own code is under the license in [LICENSE](LICENSE). The music, the pictures and the
third-party code keep their authors' rights and licenses: see [CREDITS.md](CREDITS.md).
