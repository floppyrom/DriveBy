# The SID players, section by section

Every cycle the music takes is a cycle the C64 does not have for the picture. The tunes in DRIVE BY
call their players two or four times a frame, and the two digis want a sample every 126 cycles. This
page says what plays in each section, what it costs and what was done to make it cheaper. One rule
stood above all: **the compositions must sound exactly as their authors made them.**

| Section | What plays | As published | Here | The C64's time |
| --- | --- | --- | --- | --- |
| [Starting grid](#starting-grid-the-voice) | the voice, 7,800 samples a second | | a player of our own | 43% |
| [The NUFLIX picture](../parts/intro/README.md#5-the-nuflix-picture) | four notes over a low hum | | written for it | 0.5% |
| [Phoenix Rising](#phoenix-rising-the-song) | "Pasărea Rock'n'Roll", 7,800 samples a second | | a player of our own | 29% |
| [Dogfight](#dogfight-cheers--tributes) | "Cheers & Tributes", 2 calls a frame | 1,114 cycles a call | the published player | 11% |
| [Soft landing](#soft-landing-chaos) | "Chaos", 4 calls a frame | 1,101 | **705** | 14%, was 22% |
| [First sunset](#first-sunset-hyperclass) | "Hyperclass", 2 calls a frame | 1,326 | **750** | 8%, was 13% |
| [The fifth alien](#the-fifth-alien-saturday-night) | "Saturday Night", 4 calls a frame | 1,253 | **809** | 16%, was 25% |

The cycles are averages over a tune's first 3,000 calls in py65, without the VIC's share. A PAL frame
has 19,656.

## The same sound, proven

A faster player writes the same values to the same SID registers, in the same order, at every call.
That is checked three times:

1. **At every build** the whole song is played twice in py65, by the published player and by ours, and
   the build stops at the first difference. The song is over when the published player is in a state
   it has been in before, byte for byte: from there on it can only repeat itself. For Chaos that takes
   18,533 calls. Hyperclass is played to its end twice, as the scene starts it again, 40,627 calls;
   Saturday Night to where the demo starts it again, 41,728.
2. **In the running demo**, in x64sc, a log of every write to the SID is compared with the published
   player: [landing_tune.py](../tests/demo/landing_tune.py), [sunset_tune.py](../tests/demo/sunset_tune.py),
   [sid.py](../tests/end/sid.py). So nothing in the demo cuts into the players' memory.
3. **By recording** both players in x64sc, 96 seconds of each tune on the 6581 and on the 8580: they
   differ by no more than the published player differs from itself when its calls come up to 0.3
   milliseconds late, as they do in any demo with raster interrupts.

What can still differ is when in a call a value arrives: a shorter call writes its last register a
fraction of a millisecond earlier.

## How a player gets faster

A tune's player is written for every tune its editor can make. In one song most of its questions
always have the same answer, and at most calls nothing starts: every voice goes on with its wave
table, its pulse and its slides, and writes its registers. So:

- **What runs at every call has code of its own for each voice.** The published players run one piece
  of code three times, with the voice in X. With the voice in the address a store costs 4 cycles
  instead of 5, and the calls, returns and jumps between the pieces go.
- **Its variables lie in zero page**: 3 cycles to load or store, not 4 and 5; 5 to count down, not 7.
- **One test instead of many.** A slide, a vibrato and a new note are rare. Four loads and one branch
  say that a voice has none of them.
- **What the song never does is left out**, and its bytes are where the new code goes.
- **Everything else is still the author's code**: a note's start, the commands, the slides, the
  vibrato, the end of a note. It runs on the same variables; the build points its instructions to
  their new places. So nothing rare had to be written anew.
- **Undocumented opcodes** where they help: `lax` loads a wave table's byte into A and X at once.

## Starting grid: the voice

14 seconds of speech from memory, one sample every 126 cycles through the volume register
([digi_player.s](../parts/intro/digi_player.s), after Wil's classic player). A byte of the digi picks
four samples from a codebook, and each of the four has a handler of its own in zero page, 48 cycles
long, the fourth 73, the interrupt included.

- The handlers change themselves: the byte is the operand of each one's `lda`, the saved A the operand
  of another.
- Each puts the next one's address into $fffe, so none looks for what to do.
- The first three end with a jump to $dc0c, where an `rti` waits in the CIA's serial register. Its
  second cycle reads $dc0d, which acknowledges the interrupt.
- 13 of the cycles are not for the sound: each handler also stores a colour, which paints the screen
  while the voice speaks ([more](../parts/intro/README.md#2-the-digi)).

## Phoenix Rising: the song

114 seconds stream in from two drives and play through an NMI every 126 cycles, 36 cycles a sample
([film_host.s](../parts/film/src/film_host.s)). The NMI lies in zero page, keeps A in its own code and
ends in the same trick, an `rti` at $dd0c. The song lies in rings of whole pages, so only every 256th
sample has more to do. The drives fit the song to the SID in the machine as they read it from the
disk; on the C64 that would cost 8 cycles a sample.

## Dogfight: Cheers & Tributes

The published player, moved under the KERNAL by Wulf64's `sidreloc.py`, which checks it call by call
against the original. A faster one was considered and measured: in the pilot's fight the scene makes
10.6 pictures a second with the tune and 11.6 without any, and its zero page is full. There is room
for only a part of such a player, worth about 0.2 pictures a second.

## Soft landing: Chaos

The scene shows a picture every 3 PAL frames when it can. With the published player one picture in six
came a frame late; with [player.s](../parts/jelly/player.s) none does. Where a call's cycles go, on
average:

| | As published | Here |
| --- | ---: | ---: |
| The frequency: the note, slides, vibrato, detune | 198 | 108 |
| Subroutine calls, returns, jumps | 147 | 52 |
| The wave tables | 131 | 99 |
| Envelope and control registers | 125 | 82 |
| The row counters | 115 | 40 |
| The pulse | 109 | 85 |
| The call itself, volume and filter registers | 83 | 54 |
| Slides and vibrato | 69 | 36 |
| The filter's steps | 65 | 34 |
| Notes and commands | 58 | 61 |
| The one test for a slide, a vibrato, a new note | | 51 |
| Leaving for the author's code | | 3 |
| **A call** | **1,101** | **705** |

Two examples. **The frequency** of a voice adds the note's, the slide, the vibrato and the detune in
16 bits, by way of two bytes of scratch memory: 101 cycles with its call and return. When the one test
has said that there is no slide and no vibrato, this is left, 32 cycles:

```asm
        ldy z_nt + v
        lda $10a0 + v           ; a frequency of its own?
        bne fown
        lda $1902,y
        clc
        adc z_det + v
        sta $d400 + v
        lda $1962,y
        adc #0
        sta $d401 + v
```

**The gate**: the published code looks whether the waveform has the gate bit, takes it off and puts
the voice's in, 35 cycles. A mask does the same in 13:

```asm
        lda #$fe
        ora z_gt + v            ; 0 or 1
        and $105f + v
        sta $d404 + v
```

Two things to look out for in this tune:

- One note of the song is above the end of the frequency table, and the published player takes its
  high byte from **its own program code**. The build finds such places by itself. That instruction
  keeps its old address, and a jump behind it writes the variable's new place too.
- The tune plays on while the next part loads, its title card first, over $4000-$6fff: no piece of the
  player may lie there. The page at $9f00 is in the way of a later piece; `flockgo.s` moves it
  between two calls.

## First sunset: Hyperclass

The player is a relative of Chaos's, and what was done is the same ([player.s](../parts/flock/player.s)).
The 1,150 cycles a frame that it saves went into
[a second hop for the fast birds](../parts/flock/README.md#two-hops). Its own points:

- The song has an end, and the scene starts it again. The first three calls after a start have no
  speed yet and take another way through the player; they are left to the published code.
- The scene sets the volume at the first eight calls after a start, so that the first note does not
  click, and the proof does the same.
- The volume's way up never ended: at every fourth call the published player adds 1 to 15 and takes it
  off again. Ours stops when it is there.
- The published player sets a CIA timer at every call, for players that run from it. Here the raster
  does that, so it is left out.

## The fifth alien: Saturday Night

The scene drew 20.6 lenses a second and now draws 25. The player gave a good part of that: 1,776
cycles a frame, 9% of the C64's time ([player.s](../parts/end/player.s)). Its own points:

- The wave table's commands ($7b to $7f) are one comparison; the common entry, a note over the voice's
  own, comes first and falls through to the end.
- The published player has a frame call every fourth time, which also reads the song. The voices' code
  is the same for both kinds of call; three places in the published code lead back into it.
- The most expensive eight calls in a row went from 14,039 cycles to 11,038. That matters more than
  the average: the slowest moment decides whether a picture is late.
- The player changes 143 bytes of its own image as it plays. They are put back before the tune starts
  again, so that its second time sounds as its first.

## Another tune

[`tools/fastsid.py`](../tools/fastsid.py) does all but the writing: it runs the song, moves the
variables that a `player.s` lists, puts its code into the image, checks that nothing the song reads
has changed, compares both players to where the song repeats, and says what was gained. `tune` in
[parts/jelly/build.py](../parts/jelly/build.py) shows how it is called, and in
[parts/flock/build.py](../parts/flock/build.py) for a tune that ends and is started again.
