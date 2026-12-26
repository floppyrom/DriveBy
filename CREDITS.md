# Credits

## DRIVE BY

Concept and design by Mihai Barbat, developed with Claude, on
[Wulf64](https://github.com/floppyrom/Wulf64) (same author).

## Music

| Where | Tune | By | Notes |
| --- | --- | --- | --- |
| Phoenix Rising (the film) | "Pasărea Rock'n'Roll" | Phoenix (the Romanian rock band) | the recording's opening 114 s as a digi (Digi Converter V3.0, 7,800 Hz, the 6581's volume table; the drives make it louder and fit it to the SID), on disks 2 and 3; its rights stay with its owners |
| The intro | the 14-second voice before the setup screen | words by Mihai Barbat, spoken by an AI voice | `parts/intro/assets/C64-6581-c4.digidata2` |
| Dogfight (the joystick) | "Cheers & Tributes" | Tobias Göhlke (Toggle), 2013, LüneArt | `parts/joystick/music/Cheers_and_Tributes.sid`, 2 calls a frame |
| Soft landing (the jelly creatures) | "Chaos" | Dwayne Bakewell (DJB), 1999, Blues Muz'; player by Syndrom/TIA/Crest | `parts/jelly/music/Chaos.sid`, 4 calls a frame |
| First sunset (the flock) | "Hyperclass" | Dwayne Bakewell (DJB), 1999, Onslaught | `parts/flock/music/Hyperclass.sid`, 2 calls a frame |
| The fifth alien (the end part) | "Saturday Night" | Stellan Andersson (Dane), Booze Design | `parts/end/music/Saturday_Night.sid`, 4 calls a frame |

The SID tunes are as published (relocated by Wulf64's `tools/sidreloc.py` where a part needs
them elsewhere). Chaos, Hyperclass and Saturday Night run on a faster version of their own player
(`parts/jelly/player.s`, `parts/flock/player.s`, `parts/end/player.s`); not a note is touched: at every build the whole song is played with
both players, and every value that goes to the SID must be the same, in the same order.

## Pictures

| What | By |
| --- | --- |
| The NUFLIX title picture (four 1581s) | drawn with ChatGPT, converted with cobbpg's NUFLIX Studio |
| The film's eight pictures | Illustrations made with ChatGPT. The build fits all eight to the VIC-II palette and draws the lettering, readouts, tracer paths and sunset on the bitmap grid. See [the film notes](parts/film/README.md#the-artwork). |
| The starting grid's letters | drawn for the demo (`parts/intro/voice/letters.py`) after the lower case of Commodore's name |
| The Wulf64 logo (the wolf's head in the last teaser, `parts/demo/assets/wulf64_logo.png`) | drawn with AI |
| The teasers, the setup screen, the sand dissolve, the joystick, the jelly creatures, the flock's sunset and birds, the end part's art | drawn by the build scripts themselves (`teaseart.py`, `backdrop.py`, `art.py`, the models) |

## Code by others

| What | By | Used for | Terms |
| --- | --- | --- | --- |
| Krill's Loader r194 | Gunnar Ruthenberg (Krill) | Wulf64's transfer protocol including the film streams (2bit+ATN, `sendbyte`/`getbyte`) | its license, `third_party/krill_loader/LICENSE.txt`: "Loader by Krill" |
| The NUFLIX displayer | cobbpg (NUFLIX Studio) | shows the title picture (patched: its main loop jumps to the film's launcher, its two interrupts to the lamp hook, and its `$DD00` write keeps the serial lines alone) | as published with the tool |
| Digi Converter V3.0 and its player | Wil | the song's conversion, the format of the voice's data; `parts/intro/digi_player.s` is written after its classic player | rewritten: four handlers in the zero page, which change a colour too |
| The SID 8-bit digi method | Pex "Mahoney" Tufvesson | the digis' playback through the volume register; his 6581 and 8580 volume tables (as Digi Converter V3.0 carries them) make the digis' maps, `tools/digimap.py` | |
| KabutoCrunch | Antonio Savona | the boot file's self-extractors | zlib, `third_party/kabutocrunch/LICENSE` |
| TSCrunch | Antonio Savona | packing every piece the framework's loader unpacks, the film and its pictures (the packer from Krill's Loader's tools, built with `tools/dijkstra.go`; its decruncher ported in Wulf64's loader and in `parts/film/src/tsunpack.inc`) | Apache License 2.0, `wulf64/third_party/tscrunch/LICENSE` |
| DART | Sparta | the disks' directory art | as published |
| cc1541 | (from Krill's Loader's tools) | writing the D81 images | its license |
| VICE | the VICE team | the tests (x64sc 3.11) | GPL 2 |
| Colodore | Philip "Pepto" Timmermann | the colours of the screenshots in `docs/` | |
| 64tass, py65 | their authors | assembling; 6502 emulation in the checks | their licenses |

## Thanks

To the C64 scene's loader authors, whose work on the serial bus made this possible: Krill above
all, and Spindle, Sparkle, BitFire and BoozeLoader, which Wulf64 studied (its [prior art page](https://github.com/floppyrom/Wulf64/blob/main/docs/prior-art.md)).
