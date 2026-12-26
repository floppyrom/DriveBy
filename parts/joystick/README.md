# Dogfight: a joystick drawn live by four drives, and a gunsight that follows it

    . .tools/env.sh
    python3 models/joystick/sprite.py && python3 parts/joystick/build.py
    python3 tests/joystick/run.py [pictures] [--pilot]

A pistol-grip joystick, seen at an angle on its base. It follows the real stick in port 2 as you move
it, its shadow moves on the base, and fire presses its red button. The four 1581s draw it, every
picture, from the stick's tilt. The tune is Cheers & Tributes by Toggle.

<p align="center">
  <img src="../../docs/screens/dogfight_gun.png" width="32%" alt="The gun: tracers run to a UFO in the ring">
  <img src="../../docs/screens/dogfight_laser.png" width="32%" alt="The laser: a beam holds a UFO over the neon grid">
  <img src="../../docs/screens/dogfight_missile.png" width="32%" alt="The missile: a big blast in the green head-up display">
  <br><em>The three weapons: gun, laser, missile.</em>
</p>

Beside it stands a gyro, an attitude indicator as in a jet's cockpit, and the stick flies it: to the
right the horizon banks left, pulled back it sinks. Its glass is the gunsight. The UFOs that got away in
the film are still about: steer the sight onto one, then fire. F1 takes the next weapon:

| Weapon | The gyro's look | The sight | Fire | A hit |
| --- | --- | --- | --- | --- |
| Gun | a jet's: blue sky, brown ground | a ring with a dot | hold it: tracers | a small burst |
| Laser | a sunset over a neon grid | a crosshair | a press: a beam, one more makes it last; keep it on the UFO | the UFO glows and burns away |
| Missile | a head-up display in green | a small marker; a box closes in on a UFO near the middle | a press once the box is closed: the missile homes in | a big blast with sparks |

A UFO flies one of eight moves after the other, picked and mirrored by chance. It may break away when
the sight is on it, runs from a missile, and is the faster the more of them are down. And it shoots
back: a jet that flies straight is hit. Bank away, or shoot the bolt down. With nobody at the stick for
3 seconds the C64's pilot steers by the same stick, and the drawn joystick moves with it.

## The joystick

- **The picture** is 160 x 192 multicolour pixels. Every cell starts as the static picture, the base
  without the stick.
- **The scene** (`models/joystick/sprite.py`, offline): the upright stick is rendered once into a
  "sprite" that has for each pixel its depth and its surface normal, one of 16 classes.
- **The drives** (`models/joystick/kernel.s`): for a tilt, the stick is that sprite, turned and
  foreshortened. Each class is lit for the tilt, a pixel between two shades is dithered, and the shadow
  falls on the base. Each drive has a quarter of the cells, shared out by what they cost, and sends only
  those that have changed: which cell, its colours if they are new, the rows that differ. It computes
  the next picture while the C64 shows this one.
- **The C64** (`host.s`) lets the drawn stick spring towards the real one's direction, sends the
  parameters (the map from the screen to the sprite, the shades, the shadow's run) and copies the cells
  into the bitmap. A receive loop of its own takes about 55 cycles a byte.
- **No tearing.** The cells go into the picture that is on the screen, 500 to 900 bytes of them in a
  fast move, and that takes the C64 a frame or more. So it copies behind the beam: the four drives'
  packets side by side, in six bands from the top, each band once the beam has left it. About one
  picture in five is too big even so while the stick moves fast: one edge in its lower half for a frame.

## The gyro

A circle of 145 cells that the C64 draws (`gyro.s`). A pixel's colour is its height over the horizon,
bent like a ball's when the nose is up or down. That height is a term a line plus a term a column, and
the horizon's slope across a byte picks a table, so a byte is one load and one store. The code for all
the bytes, 6 KB, is made once, at the start. The whole ball takes about 17,000 cycles, its geometry
3,000 before. The 44 tables of a look are made when they are first needed.

It does not tear either: it is drawn in one go, from its top row down, when the beam has just gone by
that row. It takes up to 350 raster lines, and the beam is back at its last row after 400. A ball that
is ready at another time waits, and the C64 goes on with the next picture meanwhile.

## The fight

It takes the C64 about 5% of its time (`gunsight.s`): a picture's step some 1,500 cycles, its sprites
2,000 to 5,000. It goes by steps of two PAL frames, as many a picture as have passed, so it is as fast
whatever the drives take.

- **Two sprites**: the UFO or its blast, and before it the shot, the lock's box, the UFO's bolt or the
  blast's heart. The big blast is one quarter, mirrored into four sprites and eaten away by random
  numbers.
- **Between two pictures** the sprites go on, 50 times a second: at each picture the C64 works out
  their way from the UFO's own way, the tilt and the roll, and the interrupt adds it.
- **No press is lost**: the interrupt notes every new press of the button, also one that is over before
  the next picture.
- **Chance** comes from a timer that runs on its own, read whenever the drives are done with a picture:
  that is never the same to the cycle.

## Checked

| Test | What |
| --- | --- |
| `models/joystick/check_kernel.py` | py65: the drives' packets against the model |
| `check_params.py` | py65: the C64's parameters against the model |
| `tests/joystick/check_gyro.py` | py65: the gyro and the fight against their models, picture by picture and between the pictures |
| `tests/joystick/check_fire.py` | py65: every press of fire reaches the fight |
| `tests/joystick/run.py` | x64sc: the last picture, the stick, the gyro and the sprites against the models |

*x64sc-measured*, with the tune: 25 pictures a second while the stick rests, about 10 with it moving,
10.6 in the pilot's fight, 7 to 8 in its fastest moves. There the C64 sets the pace: such a picture
brings it about 600 bytes and takes it some 130,000 cycles, the drives about 85,000 of theirs.

## Files

| File | What |
| --- | --- |
| `host.s` | the C64: the stick, the parameters, the cells into the bitmap, the text, the tune, the exit |
| `gyro.s`, `gyro.py` | the gyro, and its exact model with its art and tables |
| `gunsight.s`, `gunsight.py` | the fight, and its exact model |
| `build.py` | builds `build/joystick/joystick.prg` |
| `music/` | the tune; its published player, moved under the KERNAL ([why no faster one](../../docs/sid-players.md#dogfight-cheers--tributes)) |
| [`../../models/joystick/`](../../models/README.md) | the scene, the model and the drives' kernel |
