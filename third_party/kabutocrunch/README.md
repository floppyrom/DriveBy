# KabutoCrunch

KabutoCrunch by Antonio Savona, `https://github.com/tonysavon/kabutocrunch`, used at commit
73357d7 (2026-09-16): it packs DRIVE BY's boot file into self-extractors (the digi with its player
and the setup code; the NUFLIX picture).

- `tools/setup.sh` clones it into `.tools/kabutocrunch`, applies
  `tools/kabutocrunch-includes.patch` (missing `#include <stddef.h>` lines that gcc 13 stops on)
  and builds `kcrunch`; `.tools/env.sh` sets `KCRUNCH`. The setup checks the build by crunching a
  PRG with `--verify`, which decodes the result with the tool's C decoder.
- License: zlib (`LICENSE`, copied from that commit). The compressor's third-party parts
  (Salvador, libdivsufsort, Dali) keep their own licenses, in `licenses/` of the checkout. DRIVE
  BY does not ship the compressor, only what it made.
- Credit: "KabutoCrunch by Antonio Savona".
