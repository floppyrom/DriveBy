# Building DRIVE BY

## What you need

Linux, or macOS with Homebrew: Python 3.10 or later, 64tass, gcc, g++, make, go, git, curl and unzip.
On Debian or Ubuntu:

    sudo apt-get install 64tass build-essential golang git curl unzip
    sudo apt-get install flex bison xa65 pkg-config dos2unix texinfo zlib1g-dev      # for x64sc
    pip install -r requirements.txt

## The toolchain

    git submodule update --init       # Wulf64, the framework, into wulf64/
    sh tools/setup.sh                 # into .tools/ (a few minutes: VICE is built from source)
    . .tools/env.sh                   # in every shell

`tools/setup.sh` fetches and builds these, each pinned by a checksum or a commit:

| Tool | From | Used for |
| --- | --- | --- |
| cc1541 | Krill's Loader r194 (CSDb release 226124), its tools | the D81 images |
| TSCrunch | the same (Antonio Savona's), with `tools/dijkstra.go` | packing what the framework's loader unpacks |
| KabutoCrunch | github.com/tonysavon/kabutocrunch, commit 73357d7 | the boot file's self-extractors |
| DART | github.com/spartaomg/dart_cpp, commit 08d8b43 | the disks' directory art |
| x64sc | VICE 3.11 as released, vice-emu.sourceforge.io | the tests (headless, warp) |

`tools/setup.sh --no-emulator` leaves x64sc out: the build needs only its character ROM, and so do
the tests that run in py65.

The build uses [Wulf64 0.9.0 (0c81205)](https://github.com/floppyrom/Wulf64/commit/0c8120569cf9639d9dd72d876884637d4c81d56e),
the version that the submodule names. After pulling changes, run `git submodule update` again.

## The build

    python3 tools/make.py

runs every part's build script in the order in which they need each other and prints the demo's
three disks:

| Disk | For | In `disks/` |
| --- | --- | --- |
| `build/sand/sand_08.d81` | drive 8 | `driveby_disk1.d81` |
| `build/phoenix/disk2.d81` | drive 9 | `driveby_disk2.d81` |
| `build/phoenix/disk3.d81` | drive 10 | `driveby_disk3.d81` |

The same sources give the same bytes, and the disks in `disks/` are those of this source. (TSCrunch as
published picks one of several equally short packings at random. `tools/dijkstra.go`, which the
toolchain builds it with, always picks the same one.)

Each part also builds alone into `build/<part>` (`python3 parts/<part>/build.py`), as a program that
runs by itself, for testing. The chain (`parts/demo/build.py`) needs the parts, and the intro needs
the chain.

## Checks

    ruff check . && ruff format --check .      # the Python's style (pyproject.toml)

and the tests: [tests/README.md](../tests/README.md). GitHub runs the style, the build, a comparison
of its disks with those in `disks/`, and the tests that need no emulator
([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)).
