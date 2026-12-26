#!/bin/sh
# tools/run_demo.sh - the demo in your VICE 3.11 or later (Linux, macOS): four 1581s (true drive emulation),
# disk 1 in drive 8, disks 2 and 3 (the film's sound) in drives 9 and 10, disk 1 started
# (LOAD"*",8,1 and RUN). PAL.
#
#   sh tools/run_demo.sh [disk1.d81 disk2.d81 disk3.d81]
# Use - for either sound disk to leave that 1581 empty at startup.
#   sh tools/run_demo.sh disk1.d81 - -
#
# The x64sc: X64SC=/path/to/x64sc, or the one in the PATH, or on macOS the one in a VICE folder in
# /Applications (its bin/x64sc). Not the one tools/setup.sh builds: that has no window.
#
# The default disks: the built ones (build/sand/sand_08.d81, build/phoenix/disk2.d81,
# build/phoenix/disk3.d81) if there, else the released ones (disks/driveby_disk1-3.d81).
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
if [ -f "$ROOT/build/sand/sand_08.d81" ]; then
    D1=${1:-$ROOT/build/sand/sand_08.d81}
    D2=${2:-$ROOT/build/phoenix/disk2.d81}
    D3=${3:-$ROOT/build/phoenix/disk3.d81}
else
    D1=${1:-$ROOT/disks/driveby_disk1.d81}
    D2=${2:-$ROOT/disks/driveby_disk2.d81}
    D3=${3:-$ROOT/disks/driveby_disk3.d81}
fi
if [ -z "${X64SC:-}" ]; then
    X64SC=$(command -v x64sc || true)
    for x in /Applications/vice-*/bin/x64sc; do
        [ -n "$X64SC" ] || [ ! -x "$x" ] || X64SC=$x
    done
fi
[ -n "$X64SC" ] || { echo "no x64sc found: get VICE 3.11 from https://vice-emu.sourceforge.io, or set X64SC" >&2; exit 1; }
set --
if [ "$D2" != - ]; then set -- "$@" -9 "$D2"; fi
if [ "$D3" != - ]; then set -- "$@" -10 "$D3"; fi
exec "$X64SC" -default -pal \
    -drive8type 1581 -drive9type 1581 -drive10type 1581 -drive11type 1581 \
    -drive8truedrive -drive9truedrive -drive10truedrive -drive11truedrive \
    "$@" -autostart "$D1"
