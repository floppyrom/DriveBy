#!/bin/sh
# Fetch and build the toolchain for DRIVE BY into ./.tools (not committed).
#
#   git submodule update --init  # Wulf64, the framework, in wulf64/
#   sh tools/setup.sh            # from the repository root; --no-emulator: without x64sc, which
#                                # only the tests need (its ROMs are fetched all the same)
#   . .tools/env.sh              # sets CC1541, TSCRUNCH, KCRUNCH, X64SC, VICE_ROMS, DART
#
# Also needed from the system: python3 (3.10 or later, with what requirements.txt names), 64tass,
# gcc, g++, make, go, git, curl, unzip; for x64sc flex, bison, xa65, pkg-config, dos2unix, texinfo
# and zlib. On Debian/Ubuntu:
#   apt-get install 64tass build-essential golang git curl unzip \
#       flex bison xa65 pkg-config dos2unix texinfo zlib1g-dev
#
# Sources (checked by SHA-256):
#   Krill's Loader r194, CSDb release 226124: https://csdb.dk/release/download.php?id=278246
#     cc1541 and TSCrunch (Antonio Savona's, in its tools/) are built from it, TSCrunch with
#     tools/dijkstra.go, so that it packs a file the same way every time. (The loader itself is
#     not built: nothing in DRIVE BY runs it.)
#   KabutoCrunch by Antonio Savona, https://github.com/tonysavon/kabutocrunch at commit 73357d7
#     (pinned by its git hash): kcrunch is built from it, with tools/kabutocrunch-includes.patch
#     (missing #include <stddef.h> lines that gcc 13 stops on). Notes: third_party/kabutocrunch.
#   DART by Sparta, https://github.com/spartaomg/dart_cpp at commit 08d8b43 (pinned by its git
#     hash): the directory art importer for the DRIVE BY disks (parts/intro/dirart).
#   VICE 3.11, the release as it is: https://vice-emu.sourceforge.io
#     x64sc headless, its C64 and drive ROMs. Older releases run the drives one after the other,
#     not side by side: the demo stops at its check. VICE_TAR=/path/to/vice-3.11.tar.gz uses a
#     copy you have instead of the download.
set -eu
EMULATOR=1
[ "${1:-}" != --no-emulator ] || EMULATOR=
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ -f "$ROOT/wulf64/tools/build.py" ] || { echo "no wulf64/: git submodule update --init" >&2; exit 1; }
T="$ROOT/.tools"
mkdir -p "$T"
cd "$T"

fetch() { # url file sha256
    for try in 1 2 3 4 5; do
        [ -s "$2" ] || curl -fsSL -o "$2" "$1" || true
        case $(head -c 2 "$2" | od -An -c | tr -d ' ') in
            PK|037213) break ;;                       # zip, gzip
        esac
        rm -f "$2"; sleep 6
    done
    [ -s "$2" ] || { echo "download failed: $1" >&2; exit 1; }
    echo "$3  $2" | sha256sum -c - >/dev/null || { echo "checksum mismatch: $2" >&2; exit 1; }
}

echo "Krill's Loader r194"
fetch 'https://csdb.dk/release/download.php?id=278246' loader194.zip \
      c273980bb81eb5b16e6163869cec147fc76e27bdba6d03e8a3438b8251aa00f1
[ -d krill/loader ] || { mkdir -p krill && unzip -oq loader194.zip -d krill; }
KRILL_LOADER=$(dirname "$(find "$T/krill" -name install.s -path '*src*' | head -1)")/..
KRILL_LOADER=$(cd "$KRILL_LOADER" && pwd)
make -s -C "$KRILL_LOADER/tools/cc1541" cc1541
CC1541="$KRILL_LOADER/tools/cc1541/cc1541"

echo "TSCrunch"
rm -rf tscrunch && mkdir -p tscrunch/dijkstra
sed 's|"dijkstra" //go get github.com/RyanCarrier/dijkstra|"tscrunch/dijkstra"|' \
    "$KRILL_LOADER/tools/tscrunch/tscrunch.go" > tscrunch/tscrunch.go
cp "$ROOT/tools/dijkstra.go" tscrunch/dijkstra/
(cd tscrunch && go mod init tscrunch >/dev/null 2>&1 && go build -o tscrunch .)
TSCRUNCH="$T/tscrunch/tscrunch"

echo "KabutoCrunch"
[ -d kabutocrunch ] || git clone -q https://github.com/tonysavon/kabutocrunch.git
git -C kabutocrunch checkout -q 73357d7cc6034fc9c4b87bb132edd3963fbfc811
git -C kabutocrunch apply --check "$ROOT/tools/kabutocrunch-includes.patch" 2>/dev/null &&
    git -C kabutocrunch apply "$ROOT/tools/kabutocrunch-includes.patch"
make -s -C kabutocrunch kcrunch
KCRUNCH="$T/kabutocrunch/kcrunch"
"$KCRUNCH" --verify "$ROOT/wulf64/third_party/krill_loader/install-c64.prg" >/dev/null ||
    { echo "kcrunch fails its own check: $KCRUNCH" >&2; exit 1; }

echo "DART (Sparta's DirArt importer)"
[ -d dart_cpp ] || git clone -q https://github.com/spartaomg/dart_cpp.git
git -C dart_cpp checkout -q 08d8b43304ce3949d462ac9ee2b6090d64e8d9f1
make -s -C dart_cpp >/dev/null
DART="$T/dart_cpp/bin/linux/dart"
[ -x "$DART" ] || { echo "no dart: $DART" >&2; exit 1; }

VICE=3.11
V="$T/vice-$VICE"
if [ ! -d "$V/share/vice/C64" ] || { [ "$EMULATOR" ] && [ ! -x "$V/bin/x64sc" ]; }; then
    echo "VICE $VICE${EMULATOR:+ (x64sc, headless)}"
    [ -z "${VICE_TAR:-}" ] || cp "$VICE_TAR" "vice-$VICE.tar.gz"
    fetch "https://sourceforge.net/projects/vice-emu/files/releases/vice-$VICE.tar.gz/download" \
          "vice-$VICE.tar.gz" e1a01e74b277e651b18a15a51d9a9c635bc976ce76ce678ca0009a1739250c96
    rm -rf vice-src && mkdir vice-src
    tar -xzf "vice-$VICE.tar.gz" -C vice-src --strip-components=1
    mkdir -p "$V/bin" "$V/share/vice"
    cp -a vice-src/data/C64 vice-src/data/DRIVES "$V/share/vice/"
    if [ "$EMULATOR" ]; then
        (cd vice-src &&
         ./configure -q --enable-headlessui --disable-html-docs --disable-pdf-docs \
                     --without-pulse --without-alsa --without-png --without-libcurl \
                     --disable-realdevice --disable-hardsid >/dev/null &&
         make -s -j"$(nproc)" -C src/lib >/dev/null &&
         make -s -j"$(nproc)" -C src x64sc >/dev/null)
        cp vice-src/src/x64sc "$V/bin/"
    fi
    rm -rf vice-src
fi
if [ "$EMULATOR" ]; then
    "$V/bin/x64sc" --version 2>/dev/null | grep -q "VICE $VICE" ||
        { echo "not VICE $VICE: $V/bin/x64sc" >&2; exit 1; }
    mkdir -p "$HOME/.local/state/vice"  # for x64sc's log file
fi

cat > env.sh <<ENV
export CC1541="$CC1541"
export TSCRUNCH="$TSCRUNCH"
export KCRUNCH="$KCRUNCH"
export X64SC="$V/bin/x64sc"
export VICE_ROMS="$V/share/vice"
export DART="$DART"
ENV
echo "done: . .tools/env.sh"
