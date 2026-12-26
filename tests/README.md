# Tests

    . .tools/env.sh && python3 tools/make.py

first. Every test prints PASS or stops with what is wrong, and says at its top what it takes.

## In py65

These need no emulator, only the build (`tools/setup.sh --no-emulator`). They run the 6502 code
against its exact model. GitHub runs them all ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)).

| Test | What |
| --- | --- |
| `models/joystick/check_kernel.py`, `parts/joystick/check_params.py` | Dogfight: the drives' packets, the C64's parameters |
| `tests/joystick/check_gyro.py`, `check_fire.py` | the gyro, the fight, the fire button |
| `models/jelly/check_phys.py`, `check_render.py` | Soft landing: the physics, the drawing |
| `tests/jelly/check_volcano.py` | the game |
| `tests/flock/check_py65.py` | First sunset: the four drives' kernels with their exchange |
| `parts/end/check_kernel.py` | The fifth alien: the lens |
| `parts/film/check_fx.py`, `check_stream.py`, `launch/check_launch.py` | the film: the effects, the picture loader, the unpacking |
| `parts/intro/sand/check.py`, `check_replay.py` | the sand: drive 8's side, the C64's |
| `parts/intro/voice/check.py` | the starting grid |
| `tests/intro/fade.py`, `hum.py` | the title picture's fade and its sound |

## In x64sc

These run the built demo in VICE 3.11 with four 1581s and true drive emulation, through Wulf64's harness
(`wulf64/tools/mon.py`), and compare what the C64 shows or receives with the models. They measure in
warp mode: do not run more at once than the computer has cores to spare.

| Test | What |
| --- | --- |
| `demo/chain.py` | the parts after the film one after the other: each one's pace, the birds' places, the end part's text to its end. `--unattended`: nobody at the stick, each part goes on by itself |
| `demo/starts.py` | the parts' starts: the teaser whole to its end, at most 0.75 s of black, then a first picture with everything in it. |
| `demo/dogfight_tune.py`, `demo/landing_tune.py`, `demo/sunset_tune.py` | the tunes in the running demo: every value they write to the SID, from the first call until they have faded out under the next title card |
| `intro/sand.py`, `intro/sand_handoff.py` | the sand; the way from it to the voice with one, three and four drives |
| `intro/voice.py` | the starting grid. `--exact`: every frame of the speech and of the drive checks; `--samples`: every value that goes to the SID, and when |
| `intro/disks.py` | the drive checks with disks and drives missing, wrong and late |
| `intro/sides.py` | the test whether the drives run side by side: it must pass every time, and in an older VICE (`--old X64SC`) fail every time |
| `intro/run.py` | boot to the title picture, its lamps, its sound |
| `intro/film_playback.py` | the film: every frame pixel by pixel, every sample |
| `intro/film_timing.py` | the film's streams: the rings' reserve, the cuts; `--stall`, `--error`, `--late-error` |
| `intro/digi_sound.py` | how loud and how clean the digis are, on both SIDs |
| `intro/phoenix.py` | the intro into the film; `--end`: on to the end part |
| `intro/dirart.py` | the disks' listings against the preview |
| `joystick/run.py` | Dogfight with a scripted stick or the pilot (`--pilot`) |
| `jelly/run.py` | Soft landing with a recorded stick |
| `flock/run.py` | First sunset's frame rate |
| `flock/dots.py`, `flock/flight.py` | every bird on the screen; every drive's flight |
| `flock/gaze.py`, `flock/dusk_sky.py`, `flock/captions.py`, `flock/irq.py` | the aliens' eyes, the setting sun, the caption, the interrupts' lines |
| `end/run.py`, `end/speed.py`, `end/sid.py` | The fifth alien: every frame block and the text; its speed; its tune |

The tests that run the intro or the film have the sound on (`sidmodel.py`): only then does x64sc emulate
voice 3, by which the demo tells a 6581 from an 8580. `--sid 8580` chooses the other SID, `VIC=8565` in
the environment the C64C's VIC.
