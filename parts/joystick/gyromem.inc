; parts/joystick/gyromem.inc - where the gyro's (gyro.s) memory is once the part runs: all of it lay
; under what only loads the part or starts it (the kernel set, the framework's setup)
; 104: the lines' heights over the horizon, less GUB (after host.s's RES)
gurow   = $c020
sy      = $c088                 ; host.s's apply, by drive: its packet's next record,
sk      = sy + 4                ; the last one's index,
sn      = sy + 8                ; where the packet ends
gprod   = $c0c0                 ; 32: gy_init's
gvars   = $c310                 ; the variables (after the quarter squares)
gparr   = $ba00                 ; 15 x 52: the bend by lines (under BASIC)
gparc   = $bd0c                 ; 32 x 7: by columns
gslc    = gparc + 224           ; 32 x 7: its slope
gpgt    = $bf00                 ; 256: the slope's tables by quarter lines a cell
GYB     = $a700                 ; loaded in place, under BASIC: the code
GYD     = $9c80                 ; and after the exit: the tables
; the ball's code (gygen's), on under the I/O area and up to the tune
GBC     = $c800
; where that waits which lies under a title card: over the framework's setup part
GTMP    = $5c00
GTB     = $c370                 ; three short tables (gtab) and a little code (section gyr)
