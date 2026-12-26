; parts/joystick/host.s - Dogfight, the joystick part: a pistol-grip joystick drawn live by
; four 1581s on a multicolour bitmap; the stick follows the real one in port 2 and fire presses
; its red bar (models/joystick: joystick.py the reference, kernel.s the drives' code).
;
; The picture is 160 x 192 multicolour pixels (24 rows of 40 cells, black and three colours of a
; cell's own); row 25 is a line of text, hires (a raster split). Every cell starts as the static
; picture (the base, no stick: build.py's bitmap.bin and ctypes); each drive owns a quarter of the
; dynamic cells (models/joystick/owners.txt) and sends the ones that changed: per cell a head (its
; index, its rows), its type (the colours) if new, the bitmap rows from the first to the last
; changed one. A stream job (WF_STREAM, WF_JF_VARLEN), one unit of up to UBYTES bytes per drive;
; each drive runs its own data (a kernel set with roles). The C64 runs the stick's input step
; (joystick.py advance()) and sends the frame's parameters (joystick.py params()): the map from the
; screen to the stick's sprite (A, B, D, E), the shades of its 14 classes by tilt, the shadow's run,
; the cells the stick and its shadow may touch. While the drives compute the next picture it applies
; this one and draws the gyro beside the stick (gyro.s), which banks and pitches with it: a
; gunsight. On its glass UFOs come to be shot down (gunsight.s); F1 changes the weapon and the
; gyro's look with it.
;
; RES: +0 $aa done (JOYTEST) or $ee failed, +1 the error, +2 pictures (word), +4 PAL frames (word),
; +6 late pictures (word).

        .cpu "6502i"            ; the undocumented lax, alr
        .include "wulf64.inc"
        .include "const.inc"
        .include "gyroconst.inc"
        .include "gunconst.inc"
        .include "gyromem.inc"
        .include "../demo/idle.inc"

        .weak
PACE    = 2                     ; a picture at most every PACE PAL frames
; 1: the stick from jscript (the tests'), stop after TFRAMES pictures
JOYTEST = 0
TFRAMES = 0
SPACEX  = 0                     ; 1 (with NEXTLDR): space ends the part and loads the next
; with SPACEX: the stick in port 2 still this many PAL frames (40 s, as the jelly): the next part
IDLETIME = 40 * 50
; no input for this many pictures (3 s at rest): the stick flies by itself (gunsight.s gu_pilot)
AUTOWAIT = 3 * 25
NEXTGO  = $1000
TEASEGO = $9000
; 1: the framework's loader (LDR81BIN, LDRPRG; the requests: LDTEASE_* the teaser, packed, unpacked
; to TEASEGO, packed in place at its _AT; track, sector, bytes). Its code puts the script that loads
; the next part to NEXTSCRIPT (parts/demo/jellygo.s)
NEXTLDR = 0
LDR81BIN = ""
LDRPRG  = ""
LDR_AT  = $0400
LDRLEN  = 0
LDTEASE_T = 0
LDTEASE_S = 0
LDTEASE_N = 0
LDTEASE_AT = 0
NEXTSCRIPT = $0208
UBYTES  = 251
; the tune (build.py: TUNEBIN relocated to TUNE_LOAD, under the KERNAL)
MUSIC   = 1
TUNEBIN = ""
TUNE_LOAD = $e0b8
TUNE_INIT = $e0b8
TUNE_PLAY = $e0d3
TUNE_LEN = 0
        .endweak
        .cerror SPACEX && !NEXTLDR, "SPACEX needs NEXTLDR (the framework's loader)"
; the fight's sprites move every PAL frame (gunsight.s gl_way; not in the tests' pictures)
GLIDE   = !JOYTEST
; the part starts under its title card, its tune playing (parts/demo/boot.s)
CARD    = SPACEX && MUSIC
GM40X   = 1                     ; gyro.s: a table of its lies at the exit's end

RES     = $c000
QSL     = $c100                 ; the quarter squares (qsinit)
QSH     = $c201
QXL     = $fd00                 ; those of 256 to 510 (qxinit; under the KERNAL, after the tune)
QXH     = $fe00
GUPAT   = $ff00                 ; and the fight's pictures (gup)
DEST    = $c400                 ; the drives' packets, UBYTES each
SCREEN  = $0400
BITMAP  = $2000                 ; $d018 $18
KIMG    = $4000                 ; the kernel set (wf_kernel only)
aprow   = $1f00                 ; apply's: the rows' copy's entry by a record's head
; the bits of $dd00 that a byte's four pairs bring along: 7 >> 2 ^ 7 ^ 8 (wulf64 xeor.s xe_bank)
BKEY    = $0e
; the fight (gunsight.s): after the resident's variables (build.py checks)
GUNAT   = $9240
LUMT    = $b000                 ; the shades by tilt (19 x 19, 7 bytes each; under BASIC)
SPLIT   = 242                   ; the raster line before the text row (row 24 from line 243)
VBLANK  = 251                   ; below the text: multicolour again, the frame count

; zero page
ptr     = $10                   ; 2
pa      = $12                   ; 2
sc      = $16                   ; 2: a screen cell
cr      = $18                   ; 2: its colour RAM
row     = $1a
cnt     = $1b
tmp     = $1f
joy     = $20
ticks   = $21                   ; 2: PAL frames
tlast   = $23
vbl     = $24
gclk    = $08                   ; the PAL frame up to which the fight has gone
kf1     = $09                   ; F1 was pressed (the interrupt's), how it is now;
kf1o    = $0a
kfire   = $0b                   ; fire, at any time since the last picture's input; how it is now;
kfireo  = $2f
; it was pressed anew (also when it was let go for less than a picture); ftap: that, by
ktap    = $6f
ftap    = $14                   ; the last picture's input (gunsight.s)
drv     = $25
src     = $2b                   ; 2: the packet
bm      = $2d                   ; 2: a cell's bitmap rows

ang     = $60
tx      = $61
tz      = $62
vx      = $63
vz      = $64
press   = $65
seen    = $66
wx      = $67
fnum    = $68                   ; 2: the frame number
aidle   = $6a                   ; pictures without input (up to AUTOWAIT)
istart  = $6d                   ; 2: the PAL frame the stick in port 2 last moved

ua      = $70
ub      = $71
m1      = $72
m2      = $73
pr      = $74                   ; 2
irq1    = $8d                   ; $01 before the interrupt
ubrd    = $76                   ; the border's colour (the interrupt's: gyro.s)
num     = $77                   ; 2
den     = $79                   ; 2
quo     = $7b                   ; 2
rem     = $7d                   ; 2
sq      = $7f                   ; 2
root    = $81
srem    = $82                   ; 2
t0      = $84                   ; 2
t2      = $86                   ; 2
kk      = t2                    ; apply's: the cell's index
hd      = t2 + 1                ; and its head
lim     = $15                   ; the drive's first cell of the next band,
band    = $1c                   ; the band, x 4,
apt     = $1d                   ; the frame the copy began in,
aplast  = $1e                   ; the last line to begin on, halved
; params
pty     = $88
pwx     = $89
pwz     = $8a
pay     = $8b
pn      = $8c
pn2     = $8d                   ; 2
n24     = $8f                   ; 3: div24's numerator
pa_     = $92                   ; A, B, D, E (B, E signed)
pb_     = $93
pd_     = $94
pe_     = $95
pdet    = $96                   ; 2
xmin    = $98                   ; 2: the box's screen x (signed words), the least y
xmax    = $9a                   ; 2
ymin    = $9c                   ; 2
vv      = $9e                   ; 2: a candidate
psx     = $a0
psz     = $a1
ex_     = $a2                   ; a corner (ex, ey)
ey_     = $a3
s24     = $a4                   ; 3: a 24-bit sum

        * = $0801
        .word +, 2026
        .null $9e, format("%d", start)
+       .word 0

start
        .if SPACEX && MUSIC
        ; (BASIC out: st_tune, the gyro) the boot's tune plays on (parts/demo/boot.s, xmusic.inc):
        lda #$36
        sta $01                 ; the interrupts stay on, irqinit takes the playing over
        .else
        sei
        lda #$36                ; BASIC out: the gyro
        sta $01
        .if MUSIC
        jsr tuneinit
        .endif
        .endif
        lda #0
        ldx #$1f
-       sta ptr,x               ; the zero page variables
        sta ang,x
        dex
        bpl -
        ; with a title card on, it stays till the drives have their kernels and the first picture to
        ; draw (st_tune, st_on)
        .if !CARD
        jsr rescl
        jsr scrinit
        jsr irqinit             ; keep the text row in hires during drive setup
        .endif
        jsr wf_detect
        wf_adopt                ; the part before may have parked drives 9-11
        .if !CARD
        ; the screen on: bitmap mode, 25 rows (not before: the detection holds the interrupts over a
        ; whole frame, the text row's split with them)
        lda #$3b
        sta $d011
        .endif
        jsr wf_install
        bcs fail
        ldx #3                  ; each node's role: its data in the kernel set
-       lda kroles,x
        sta wf_nrole,x
        dex
        bpl -
        lda #WF_T_EOR           ; the eor gather on 1581s (fast elsewhere)
        sta wf_timing
        lda #WF_D8_ALONE
        jsr wf_wake
        ldx #<kset
        ldy #>kset
        jsr wf_kernel
        bcs fail
        ldx #<job
        ldy #>job
        jsr wf_job
        bcs fail
        ; the drives leave the bus's bits in, those of VIC bank 0 (the kernels' BKEY; not wf_bkey: a
        ; title card may still be on, in another bank): an eor less a byte
        lda #BKEY
        sta wf_bkeyv
        lda #<rxl               ; this part's receive loop
        sta wf_xloop
        lda #>rxl
        sta wf_xloop + 1
        lda $dd00               ; $dd00's bit 2 at 1: rxl, BKEY; bits 3-5 stay 0
        and #3
        ora #4
        sta $dd00
        jsr st_tune             ; and qsinit
        jsr st_two
        ldx #<blk
        ldy #>blk
        jsr wf_frame
        bcs fail
        jsr gy_init             ; the gyro (gyro.s), while the drives draw the first picture
        .if CARD
        jsr st_on
        .endif
        jsr qxinit
        lda #<irqr
        sta $fffe
        lda #>irqr
        sta $ffff
        sei
        lda #$35                ; the KERNAL out from here on (irqr takes the interrupts)
        sta $01
        cli
        lda ticks
        sta tstart
        sta tlast
        lda ticks + 1
        sta tstart + 1
        jmp gy_go

fail    sta RES + 1
        lda #$ee
        sta RES
-       jmp -

; ---- the frame loop: the pending picture's gather while the drives start the next ----
loop    ldx #<DEST
        ldy #>DEST
        jsr wf_dest
        bcs fail
        jsr gycap               ; the gyro shows the tilt of the picture now gathered
        jsr input
        jsr advance
        jsr mkblock
        ldx #<blk
        ldy #>blk
        jsr wf_stream_next
        bcs fail
        jsr gypoll              ; wf_wait, the gyro drawn between the polls
        .if !JOYTEST
        ; no two fights alike: when the drives are done is never the same to the cycle
        lda $dc06
        eor urnd + 1
        sta urnd + 1
        .endif
        sec                     ; late: more than PACE PAL frames since the last picture
        lda ticks
        sbc tlast
        cmp #PACE + 1
        bcc +
        inc RES + 6
        bne +
        inc RES + 7
+
-       sec                     ; the picture's slot
        lda ticks
        sbc tlast
        cmp #PACE
        bcc -
        lda ticks
        sta tlast
        jsr apply
        jsr gyfin
        jsr texts
        .if CARD
        ; after a title card: two pictures, the gyro and all, and only then the screen on
        lda RES + 2
        beq +
        lda #$3b
        sta $d011
+
        .endif
        inc RES + 2
        bne +
        inc RES + 3
+       sec
        lda ticks
        sbc tstart
        sta RES + 4
        lda ticks + 1
        sbc tstart + 1
        sta RES + 5
        .if JOYTEST
        lda RES + 2
        cmp #<TFRAMES
        bne +
        lda RES + 3
        cmp #>TFRAMES
        bne +
-       jsr gbtry               ; the ball may still wait for the beam
        lda gbp
        bne -
        lda #$aa
        sta RES
-       jmp -
+
        .endif
        .if SPACEX
        jsr idlet               ; nobody at the stick for IDLETIME PAL frames: the next part
        bcs +
        ; space: the end (or 4 at $035e: the tests' hook). It is low in its own column only: with
        lda #$7f
        sta $dc00               ; the stick up, which pulls F1's, F1 is low in all of them
        lda $dc01
        ldx #$ff
        stx $dc00
        eor $dc01
        and #$10
        bne +
        lda $035e
        cmp #4
        bne ++
        ; the big blast lies over the KERNAL's RS-232 flag: not 0, its serial code would wait for
        ; ever
+       lda #0
        sta $02a1
        jmp exit
+
        .endif
        jmp loop

tstart  .word 0

; idlet: C = 1 once the stick in port 2 (not gu_pilot) has been still for IDLETIME PAL frames
; (timed by the frame clock, as the picture rate falls while the stick moves; IDLEOFF as idle.inc)
idlet   lda IDLEOFF
        cmp #$5a
        beq it_mv
        lda $dc00
        and #$1f
        cmp #$1f
        bne it_mv
        lda ticks               ; still: the frames since it last moved
        sec
        sbc istart
        tax
        lda ticks + 1
        sbc istart + 1
        cmp #>IDLETIME
        bne +                   ; C: high byte above or below
        cpx #<IDLETIME
+       rts
it_mv   lda ticks               ; moved: from now
        sta istart
        lda ticks + 1
        sta istart + 1
        clc
        rts

; ---- input: the stick in port 2 (bits: up 1, down 2, left 4, right 8, fire 16) ----
input
        .if JOYTEST
        ldx fnum                ; the script by frame; 32: F1
        lda jscript,x
        and #$20
        sta kf1
        lda jscript,x
        and #$1f
        .else
        lda #$ff
        sta $dc00
        sei
        jsr firesmp
        lda $dc00
        eor #$ff
        and #$0f
        ora kfire
        ldx ktap
        stx ftap
        ldx #0
        stx kfire
        stx ktap
        cli
        cmp #0
        beq in_no
        stx aidle               ; the stick: it has the joystick
        .endif
in_set  sta joy
        rts
        .if !JOYTEST
in_no   ldx aidle               ; nobody at the stick: after AUTOWAIT pictures the pilot flies
        cpx #AUTOWAIT
        bcs +
        inc aidle
        bcc in_set              ; A = 0
+       ldy IDLEOFF             ; not with IDLEOFF: the tests' stick at rest
        cpy #$5a
        beq in_set
        jsr gu_pilot
        jmp in_set
; firesmp: fire as it is now (the interrupt, and input): kfire, kfireo, ktap
firesmp lda $dc00
        eor #$ff
        and #$10
        tay
        ora kfire
        sta kfire
        tya
        eor kfireo              ; pressed now, not the last time
        sty kfireo
        and kfireo
        ora ktap
        sta ktap
        rts
        .endif

; ---- advance: joystick.py advance(state, joy) ----
advance inc ang
        ldx #0                  ; x: right 8, left 4
        lda #8
        ldy #4
        jsr axis
        ; z: up 1, down 2 (up tilts the stick forward, to its trigger's side)
        ldx #1
        lda #1
        ldy #2
        jsr axis
        lda joy                 ; the press
        and #$10
        beq +
        lda press
        clc
        adc #3
        cmp #7
        bcc ++
        lda #6
        bcs ++
+       lda press
        sec
        sbc #2
        bcs +
        lda #0
+       sta press
        lda joy
        beq +
        lda #1
        sta seen
+       rts

; axis X (0 x, 1 z): w = (joy & A ? 30) - (joy & Y ? 30); v += ((w - t) >> 2) - (v >> 1);
; t = clamp(t + v, -36, 36)
axis    and joy
        beq +
        lda #30
+       sta wx
        tya
        and joy
        beq +
        lda wx
        sec
        sbc #30
        sta wx
+       lda wx
        sec
        sbc tx,x                ; -66..66
        cmp #$80
        ror a
        cmp #$80
        ror a
        sta tmp
        lda vx,x
        cmp #$80
        ror a
        eor #$ff                ; -(v >> 1) - 1
        sec
        adc vx,x                ; v - (v >> 1)
        clc
        adc tmp
        sta vx,x
        clc
        adc tx,x
        bmi +
        cmp #37
        bcc ++
        lda #36
        bne ++
+       cmp #<-36
        bcs +
        lda #<-36
+       sta tx,x
        rts

; ---- mkblock: the frame block: the frame number, then joystick.py params(tx, tz, press) ---- A
; product by a constant k is f(k + t) - f(k - t), f the quarter squares; the divisions are of a
; remainder below the divisor, a bit at a time
mkblock inc fnum
        bne +
        inc fnum + 1
+       lda fnum
        sta blk
        lda fnum + 1
        sta blk + 1
        lda tx                  ; X, Y = 36 +- tx
        clc
        adc #36
        tax
        eor #$ff
        clc
        adc #73
        tay
        lda QSL + CYAW - 36,x   ; t0 = CYAW tx, pr = - SYAW tx
        sec
        sbc QSL + CYAW - 36,y
        sta t0
        lda QSH + CYAW - 36,x
        sbc QSH + CYAW - 36,y
        sta t0 + 1
        lda QSL - SYAW - 36,x
        sec
        sbc QSL - SYAW - 36,y
        sta pr
        lda QSH - SYAW - 36,x
        sbc QSH - SYAW - 36,y
        sta pr + 1
        txa                     ; the tilt's cell, across
        lsr a
        lsr a
        sta tmp
        lda tz
        clc
        adc #36
        tax
        eor #$ff
        clc
        adc #73
        tay
        lda QSL - SYAW - 36,x   ; wx = (CYAW tx - SYAW tz) >> 8
        sec
        sbc QSL - SYAW - 36,y
        sta t2
        lda QSH - SYAW - 36,x
        sbc QSH - SYAW - 36,y
        sta t2 + 1
        lda t2
        clc
        adc t0
        lda t2 + 1
        adc t0 + 1
        sta pwx
        lda QSL + CYAW - 36,x   ; wz = (SYAW tx + CYAW tz) >> 8
        sec
        sbc QSL + CYAW - 36,y
        sta t2
        lda QSH + CYAW - 36,x
        sbc QSH + CYAW - 36,y
        sta t2 + 1
        lda t2
        sec
        sbc pr
        lda t2 + 1
        sbc pr + 1
        sta pwz
        txa                     ; the shades: 7 bytes at LUMT + 7 (19 qx + qz)
        lsr a
        lsr a
        tay
        ldx tmp
        lda lumrl,x
        clc
        adc lum7,y
        sta ptr
        lda lumrh,x
        adc #0
        sta ptr + 1
        ldy #6                  ; under BASIC
-       lda (ptr),y
        sta blk + 6,y
        dey
        bpl -
        lda press               ; the red ones darker while the bar is down
        cmp #3
        bcc +
        jsr shred
+       lda tz                  ; ty = isqrt(SL^2 - tx^2 - tz^2)
        bpl +
        eor #$ff
        clc
        adc #1
+       asl a
        tax
        lda tx
        bpl +
        eor #$ff
        clc
        adc #1
+       asl a                   ; C = 0
        tay
        lda #<(SL * SL + 1)
        sbc QSL,x
        sta sq
        lda #>(SL * SL + 1)
        sbc QSH,x
        sta sq + 1
        lda sq
        sec
        sbc QSL,y
        sta sq
        lda sq + 1
        sbc QSH,y
        sta sq + 1
        jsr root2
        tax
        ; the shadow's run: the tip down the light: wx + (10 (ty + 104) >> 4), at most 127,
        lda shxt - TY0,x
        clc
        adc pwx
        bpl +
        lda #127
+       sta blk + 13
        lda pwz                 ; wz - (7 (ty + 104) >> 4), at least -127
        sec
        sbc shzt - TY0,x
        cmp #<-127
        bcs +
        lda #<-127
+       sta blk + 14
        ; ay = (CEL ty - SEL wz) >> 8 = ((((CEL ty >> 5) + wz) >> 2) - wz) >> 1
        lda tyt - TY0,x
        clc
        adc pwz                 ; tyt: less 512: 64 of ay
        lsr a
        lsr a
        sec
        sbc pwz
        eor #$80
        lsr a
        sta pay
        asl a                   ; n2 = wx^2 + ay^2
        tay
        lda pwx
        bpl +
        eor #$ff
        clc
        adc #1
+       sta ua                  ; |wx|
        asl a
        tax
        lda QSL,x               ; C = 0
        adc QSL,y
        sta sq
        lda QSH,x
        adc QSH,y
        sta sq + 1
        jsr root2               ; n = isqrt(n2)
        sta pn
        lda pay                 ; A = (ay << 7) // n (ay <= n)
        cmp pn
        bne +
        lda #128
        bne ++
+       jsr div7
        lda quo
+       sta blk + 2
        lda ua                  ; B = (wx << 7) // n
        jsr div7
        jsr dvsign
        sta blk + 3
        ldx pay                 ; D = (ay AY0 << 7) // n2: ay AY0 / 2 over n2 / 256
        lda QSL + AY0 / 2,x
        sec
        sbc QSL - AY0 / 2,x     ; ay > AY0 / 2
        sta rem
        lda QSH + AY0 / 2,x
        sbc QSH - AY0 / 2,x
        jsr div8
        lda quo
        sta blk + 4
        lda ua                  ; E = (wx AY0 << 7) // n2
        tax
        sec
        sbc #AY0 / 2
        bcs +
        eor #$ff
        adc #1
+       tay
        lda QSL + AY0 / 2,x
        sec
        sbc QSL,y
        sta rem
        lda QSH + AY0 / 2,x
        sbc QSH,y
        jsr div8
        ora rem
        jsr dvsign
        sta blk + 5
        lda pwx                 ; the cells the stick may touch (its shadow lies in them)
        clc
        adc #BOXW
        tax
        lda boxl,x
        sta blk + 15
        lda boxr,x
        sta blk + 16
        lda pwz
        clc
        adc #BOXW
        tax
        lda boxt,x
        sta blk + 17
        rts
; dvsign: A = quo with wx's sign, floored (A in: 0 with nothing left over)
dvsign  cmp #1                  ; C = 0: nothing left
        lda quo
        bit pwx
        bpl +
        eor #$ff                ; - q - 1; exact: - q
        bcs +
        adc #1
+       rts
; root2: A = isqrt(sq) for sq $0c00 .. $24ff: from the high byte's up
root2   ldx sq + 1
        ldy rt2 - 12,x
-       lda sq
        cmp QSL + 2,y
        lda sq + 1
        sbc QSH + 2,y
        bcc +
        iny
        iny
        bne -
+       tya
        lsr a
        rts
; div7: quo = (A << 7) // pn, A what is left over (A < pn < 128)
div7    ldx #7
        ldy #0
        sty quo
-       asl a
        cmp pn
        bcc +
        sbc pn
+       rol quo
        dex
        bne -
        rts
; div8: quo = (A:rem << 8) // sq, A:rem what is left over (A:rem < sq)
div8    ldx #8
d8_l    asl rem
        rol a
        cmp sq + 1
        bcc d8_n
        bne d8_y
        ldy rem
        cpy sq
        bcc d8_n
d8_y    tay
        lda rem
        sbc sq
        sta rem
        tya
        sbc sq + 1
        sec
d8_n    rol quo
        dex
        bne d8_l
        rts
; shred: bytes 5, 6 of the shades (the classes 11-14) darker
shred   ldx #11
-       lda blk,x
        and #15
        tay
        lda presst,y
        sta tmp
        lda blk,x
        lsr a
        lsr a
        lsr a
        lsr a
        tay
        lda presst,y
        asl a
        asl a
        asl a
        asl a
        ora tmp
        sta blk,x
        inx
        cpx #13
        bcc -
        rts

blk     .fill 2 + 16

; ---- apply: each drive's packet: per changed cell a head (bits 2-4 its first changed bitmap row,
; 5-7 how many more; bits 0-1 its index k less the last one's, 1 to 3, or 0: k follows, with bit 7
; when its type changed, then the type), then those rows. The type's colours go into the screen and
; colour RAM. A cell's place n = 40 row + column: kbl its bitmap's low byte, kbh its page: $20 + (n
; >> 5). The rows' copy is unrolled, entered by their number. It all goes into the picture on the
; screen, so it keeps behind the beam: the four packets side by side in APBANDS bands of three rows,
; from the top (klim: each drive's first cell below a band), a band once the beam has left it. The
; copy may take a frame and the bands' height that way, and no picture shows a part of the next.
; Where the beam would catch up with it (the more bytes, the sooner), it waits for the next frame,
; and the gyro is worked out meanwhile. With over about 700 bytes it does catch up, in the lower
; half: one edge there for a frame ----
        .cerror SCREEN != $0400 || BITMAP != $2000
APTOP   = 51 + 24               ; the first band's end on the screen
APSTEP  = 28                    ; so many lines before it no step of the gyro's begins any more
apply   lda #0                  ; the bytes: a quarter of them
        ldx #3
-       ldy dlo,x
        sty src
        ldy dhi,x
        sty src + 1
        ldy #0
        pha
        lda (src),y
        sta sn,x                ; a packet's length: where it ends, less 1
        inc sn,x
        lsr a
        lsr a
        sta tmp
        pla
        clc
        adc tmp
        dex
        bpl -
        sta tmp                 ; the start's last line, halved: 162 - 3/4 of that (measured)
        lsr a
        lsr a
        adc #162
        sec
        sbc tmp
        bcc +
        cmp #(APTOP + 10) / 2   ; at least a few lines to begin on
        bcs ++
+       lda #(APTOP + 10) / 2
+       sta aplast
ap_w    lda $d011
        asl a
        lda $d012
        ror a                   ; the line, halved
        cmp #(APTOP + 1) / 2
        bcs ap_w1
        cmp #(APTOP - APSTEP) / 2  ; too soon: time for a step of the gyro's yet?
        bcc ap_g
        bcs ap_w                ; always
ap_w1   cmp aplast
        bcc ap_go
ap_g    jsr gy_stn
        jmp ap_w
ap_go   ldy ticks
        cmp #VBLANK / 2         ; below it: all bands are free; else once ticks goes on
        bcc +
        dey
+       sty apt
        lda #APTOP
        sta ap_ln + 1
        ldx #0
        stx band
        ldx #3
-       lda #1
        sta sy,x
        lda #$ff
        sta sk,x
        dex
        bpl -
        bmi ap_bd               ; always
ap_r2   rts
ap_sv   ldx drv                 ; below the band, or the packet's end: the next drive
        tya
        sta sy,x
        lda kk
        sta sk,x
ap_nx   dex
        bpl ap_dv
ap_be   lda band                ; the next band, once the beam has left it
        cmp #4 * (APBANDS - 1)
        bcs ap_r2
        adc #4
        sta band
        lda ap_ln + 1
        adc #24
        sta ap_ln + 1
-       ldx ticks
        cpx apt
        bne ap_bd
        ldx $d012
ap_ln   cpx #0                  ; the band's end
        bcc -
ap_bd   ldx #3
ap_dv   lda sy,x                ; the drive's next record
        cmp sn,x
        bcs ap_nx               ; no more
        tay
        stx drv
        lda sn,x
        sta ap_n + 1
        lda dlo,x
        sta src
        lda dhi,x
        sta src + 1
        lda kbll,x
        sta ap_l + 1
        lda kblh,x
        sta ap_l + 2
        lda kbhl,x
        sta ap_h + 1
        lda kbhh,x
        sta ap_h + 2
        lda sk,x
        sta kk
        txa
        ora band
        tax
        lda klim,x
        sta lim                 ; C = 0 still
ap_rec  lax (src),y             ; the head
        and #3
        beq ap_ex
        adc kk                  ; C clear: the cmp, the bcc
        cmp lim
        bcs ap_sv
ap_k    sta kk
        lda aprow,x             ; the copy's entry
        sta ap_br + 1
        txa
        alr #7 << 2             ; and, lsr; C = 0 after both
        lsr a
        sty row
        iny
        ldx kk
ap_l    ora $ffff,x             ; where its first row goes, less Y
        sbc row
        sta bm
ap_h    lda $ffff,x
        sbc #0
        sta bm + 1
ap_br   bcs *                   ; always
        .rept 8
        lda (src),y
        sta (bm),y
        iny
        .endrept
ap_n    cpy #0
        bcc ap_rec
        bcs ap_js
ap_jd   dey
ap_js   jmp ap_sv
ap_r    rts
ap_ex   iny                     ; its index
        lda (src),y
        and #$7f
        cmp lim
        bcs ap_jd
        cmp (src),y
        beq ap_k                ; always, but for a new type
        sta kk
        stx hd
        iny                     ; its type
        lda (src),y
        sta t0
        tya
        pha
        lda #ap_r - ap_br - 2   ; the cell's first byte, by the code above
        sta ap_br + 1
        ldx kk
        lda #0
        sta row
        sec
        jsr ap_l
        lda bm + 1              ; >> 3: its place on the screen
        lsr a
        ror bm
        lsr a
        ror bm
        lsr a
        ror bm
        sta bm + 1
        .cerror BITMAP >> 3 != SCREEN
        ldy t0
        ldx tcol,y
        lda tscr,y
        ldy #0
        sta (bm),y
        lda bm + 1
        eor #$dc                ; $04 .. $07: $d8 .. $db
        sta bm + 1
        txa
        sta (bm),y
        pla
        tay
        ldx hd
        lda kk
        jmp ap_k

dlo     .byte <(DEST + UBYTES * range(4))
dhi     .byte >(DEST + UBYTES * range(4))

; rxl: the gather's loop for a packet's bytes after its length (wf_xloop, wulf64/docs/gather.md):
; eight a round, 55 cycles each on average. The resident's (xeor.s) with another store: Y, the
; port's directions with ATN asserted, has three bits that do not matter in VIC bank 0 (the lines of
; $dd00's bits 0-2 read 1 as inputs too, what they are set to), so it counts to eight. In: A the
; first byte's first pair, its edge given
rxp     = bm
rxn     = row
rxl     sta tmp
        ldx #3                  ; whose packet
        lda wf_xdest
-       cmp rxd,x
        beq +
        dex
        bne -
        ; the first round is entered so that the last one ends with the last byte
+       lda #0
        sec
        sbc wf_xlen
        and #7
        sta rxn
        tay
        lda rxpl,x
        sec
        sbc rxn
        sta rxp
        lda rxph,x
        sbc #0
        sta rxp + 1
        lda wf_xlen             ; the rounds
        clc
        adc #7
        ror a
        lsr a
        lsr a
        sta rxn
        lda rxel,y
        sta rxj + 1
        lda rxeh,y
        sta rxj + 2
        tya
        ora #$30
        tay
        ldx #$3f
        lda tmp
rxj     jmp $ffff
rxb     lda $dd00
        sty $dd02
rxe     := []
        .for j := 0, j < 8, j += 1
rxe     ..= [*]
        lsr a
        lsr a
        eor $dd00
        stx $dd02
        lsr a
        lsr a
        eor $dd00
        sty $dd02
        lsr a
        lsr a
        eor $dd00
        stx $dd02
        sta (rxp),y
        .if j < 7
        iny
        lda $dd00
        sty $dd02
        .endif
        .endfor
        dec rxn
        beq rxo
        ldy #$30
        lda rxp
        clc
        adc #8
        sta rxp
        bcc +
        inc rxp + 1
+       jmp rxb
rxo     lda $dd00               ; the final edge
        sty $dd02
        rts
rxel    .byte <rxe
rxeh    .byte >rxe
RXAT    = DEST + UBYTES * range(4) + 1  ; the bytes' places
rxd     .byte <(RXAT - $37)
rxpl    .byte <(RXAT - $30)
rxph    .byte >(RXAT - $30)

; texts: the text row's four texts in turn, 128 PAL frames each; the fight's (umsg: gunsight.s
; gu_say) before them
texts   lda umsg
        beq +
        lda ticks
        sec
        sbc umst
        cmp #110
        lda umsg
        bcc ++
        lda #0
        sta umsg
+       lda ticks
        asl a
        lda ticks + 1
        rol a
        and #3
+       cmp tseen
        beq +
        sta tseen
        tay
        lda uten                ; how many are down
        ora #48
        sta msgn
        lda uone
        ora #48
        sta msgn + 1
        lda tmsgl,y
        ldx tmsgh,y
        jmp text
+       rts
tmsgl   .byte <msg0, <msg1, <msg2, <msg3, <msg4, <msg5, <msg6, <msg7, <msg8
tmsgh   .byte >msg0, >msg1, >msg2, >msg3, >msg4, >msg5, >msg6, >msg7, >msg8

; text: the 40 characters at A/X (screen codes) into the text row, hires, from the ROM font
text    sta ptr
        stx ptr + 1
        lda #<(BITMAP + 320 * 24)
        sta pa
        lda #>(BITMAP + 320 * 24)
        sta pa + 1
        ldy #0
tx_ch   sty cnt
        lda (ptr),y
        sta t0                  ; the glyph: $d000 + 8 code
        lda #0
        asl t0
        rol a
        asl t0
        rol a
        asl t0
        rol a
        adc #$d8                ; the lower and upper case font
        sta t0 + 1
        ; the character ROM, a byte at a time: the text row's interrupt must not wait a line
        ldx $01
        ldy #7
-       lda #$33
        sei
        sta $01
        lda (t0),y
        stx $01
        cli
        sta (pa),y
        dey
        bpl -
        lda pa
        clc
        adc #8
        sta pa
        bcc +
        inc pa + 1
+       ldy cnt
        iny
        cpy #40
        bcc tx_ch
        rts

; ---- the screen: the static picture (the bitmap is in place; the cells' types into the screen
; and colour RAM), the text row white on black, multicolour bitmap mode ----
        .section gyi            ; used once, before the gyro's tables come here
scrinit lda #$2b                ; the screen off till it is all there (start), in bitmap mode
        sta $d011
        lda #0
        sta $d020
        sta $d021
        ldx #240                ; 4 cells a byte
        stx cnt
        ldx #0
si_b    lda ctypes
        sta tmp
si_c    .bfor k := 0, k < 4, k += 1
        lda tmp
        and #3
        tay
        lda tscr,y
s       sta SCREEN + k,x
        lda tcol,y
c       sta $d800 + k,x
        .if k < 3
        lsr tmp
        lsr tmp
        .endif
        .endfor
        lda #$ff                ; X + 4
        axs #<-4
        bne +
        .for k := 0, k < 4, k += 1
        inc si_c[k].s + 2
        inc si_c[k].c + 2
        .endfor
+       inc si_b + 1
        bne +
        inc si_b + 2
+       dec cnt
        beq +
        jmp si_b
+
        ldx #39                 ; the text row: white on black (hires)
-       lda #$10
        sta SCREEN + 960,x
        dex
        bpl -
        inx                     ; its bitmap clear (X = 0)
        txa
-       sta BITMAP + 320 * 24,x
        sta BITMAP + 320 * 24 + 64,x
        inx
        bne -
        lda #<msg0
        ldx #>msg0
        jsr text
        lda #$18                ; screen $0400, the bitmap at $2000
        sta $d018               ; $18: multicolour, 40 columns; the screen on: after the detection
        sta $d016
        rts
        .send

; ---- the raster interrupts (the first at line SPLIT - 2: gl_on holds it up for over a line): hires
; for the text row from line SPLIT + 1, multicolour again and the frame count from VBLANK ----
        .section gyj            ; used once
irqinit
        .if SPACEX && MUSIC
-       bit $d011               ; take over between the mid-screen call and the split
        bmi -
        lda $d012
        cmp #150
        bcc -
        cmp #200
        bcs -
        .endif
        sei
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        .if !JOYTEST
        lda #255                ; CIA 1's timer B runs on its own: chance for the fight
        sta $dc06
        lda #$11
        sta $dc0f
        .endif
        lda #<irq
        sta $0314
        lda #>irq
        sta $0315
        lda #SPLIT - 2
        sta $d012
        lda $d011
        and #$7f
        sta $d011
        lda #1
        sta $d01a
        sta $d019
        cli
        rts
        .send

        .section gyj            ; used once
; st_tune: under the title card, once the drives have their kernels: tunehome.s and the packed
; picture from where the quarter squares go to where the kernels were (the gyro's pattern tables come
; there, but only with the first picture)
st_tune
        .if CARD
        ldx #XM_CARDN
        ldy #0
st_from lda XM_CARDT,y
st_to   sta KIMG,y
        iny
        bne st_from
        inc st_from + 2
        inc st_to + 2
        dex
        bne st_from
        jsr rescl
        .endif
        jmp qsinit
        .send
        .section gyi
qxinit  ldx #0                  ; what lies under the KERNAL: the pictures,
-       lda gupload,x
        cpx #<(GUPAT - 6)       ; not the vectors
        bcs +
        sta GUPAT,x
+       inx
        bne -
        jsr ap_init
        ; the squares: f(n + 1) = f(n) + ((n + 1) >> 1) from f(256) = $4000 on
        ldx #0
        lda #$40
        sta t0 + 1
        stx t0
-       lda t0
        sta QXL,x
        lda t0 + 1
        sta QXH,x
        txa                     ; (257 + X) >> 1
        clc
        adc #1
        ror a
        ora #$80
        clc
        adc t0
        sta t0
        bcc +
        inc t0 + 1
+       inx
        bne -
        rts
rescl   lda #0
        ldx #7
-       sta RES,x
        dex
        bpl -
        rts
        .send
        .section gyj
        .if CARD
; st_on: the title card off, below the picture; the tune to its place, over the card's bitmap, while
; it plays on, and the picture to where the tune was (parts/demo/tunehome.s); this part's screen, still
; dark: it goes on with the first picture (loop)
st_on
-       bit $d011
        bpl -
        lda #$0b                ; nothing but border: no sprites either
        sta $d011
cardoff                         ; the tests' mark
        lda #7                  ; VIC bank 0 (a plain store: bits 3-5 at 0; bit 2 at 1: rxl)
        sta $dd00
        lda #$35
        sta $01
        jsr KIMG
        lda #<nmirti            ; the boot's lies on this part's screen
        sta $fffa
        lda #>nmirti
        sta $fffb
        lda #$36
        sta $01
        jsr scrinit
        jsr gy_vic
        jmp irqinit
        .endif
        .send

irqr    pha                     ; through $fffe: what the KERNAL does before $0314
        txa
        pha
        tya
        pha
irq     lda $01                 ; the I/O area may be out: gyro.s
        sta irq1
        lda #$35
        sta $01
        lda #$ff
        sta $d019
        lda $d012
        cmp #VBLANK - 1
        bcs ir_vbl
        .if MUSIC
        cmp #SPLIT - 8
        bcs +
        jsr playt               ; the tune's second call, half a frame after the first
        lda #SPLIT - 2
        sta $d012
        jmp irqx
+
        .endif
        ; the text row starts at SPLIT + 1, a badline: the write goes in the right border of line
        ; SPLIT, before the VIC takes the bus; held to cycle 55 its top pixel row would flicker
-       lda $d012
        cmp #SPLIT
        bcc -
        lda #$08                ; hires
        ldx #10                 ; the write at cycle 61-69 of line SPLIT
-       dex
        bne -
        sta $d016
        lda #VBLANK
        sta $d012
irqx    lda irq1
        sta $01
        pla
        tay
        pla
        tax
        pla
        rti
ir_vbl  lda #$18
        sta $d016
        .if !JOYTEST
        lda #$fe                ; F1 and fire: a press may be shorter than a picture
        sta $dc00
        lda $dc01
        and #$10
        cmp kf1o
        beq +
        sta kf1o
        cmp #0
        bne +
        inc kf1
+       lda #$ff
        sta $dc00
        jsr firesmp
        .endif
        inc ticks
        bne +
        inc ticks + 1
+       lda #1
        sta vbl
        .if MUSIC
        lda #MIDL
        sta $d012
        jsr playt
        .else
        lda #SPLIT - 2
        sta $d012
        .endif
        .if GLIDE
        lda glon
        beq +
        jsr gl_add              ; still in the lower border
        jsr gl_put
+
        .endif
        lda ubrd
        sta $d020
        jmp irqx

        .if MUSIC
MIDL    = VBLANK - 156          ; 312 lines a PAL frame: the calls 156 lines apart
playt   = TUNE_PLAY             ; in RAM under the KERNAL

; tuneinit (interrupts off): its init, an NMI that returns (the tune's RAM holds no ROM vector)
tuneinit
        lda #$35
        sta $01
        lda #<nmirti
        sta $fffa
        lda #>nmirti
        sta $fffb
        lda #0
        jsr TUNE_INIT
        lda #$36
        sta $01
        rts
nmirti  rti
        .endif

        .enc "scr"              ; screen codes
        .cdef " ?", 32
        .cdef "az", 1
        .cdef "AZ", 65
msg0    .text "   FOUR DRIVES DRAW YOUR STICK. LIVE.   "
msg1    .text "      GRAB THE JOYSTICK IN PORT 2.      "
msg2    .text "   STEER YOUR GUNSIGHT ONTO THE UFO.    "
msg3    .text "  FIRE SHOOTS. F1 CHANGES THE WEAPON.   "
msg4    .text "     GUN: KEEP SHOOTING AT THE UFO.     "
msg5    .text "    LASER: KEEP THE BEAM ON THE UFO.    "
msg6    .text " MISSILE: LET THE BOX CLOSE, THEN FIRE. "
msg7    .text "           UFOS SHOT DOWN: "
msgn    .text "00           "
msg8    .text " HIT! BANK AWAY, OR SHOOT THEIR BOLTS.  "
        .enc "none"
        .cerror len(msg0) != 40 || len(msg1) != 40 || len(msg2) != 40 || len(msg3) != 40
        .cerror len(msg4) != 40 || len(msg5) != 40 || len(msg6) != 40 || len(msg8) != 40
        .cerror msgn + 13 - msg7 != 40

        .include "tables.inc"
; qsinit: the quarter squares f(n) = floor(n^2 / 4), n = 0..256, by differences: f(n + 1) - f(n) =
; (n + 1) >> 1
qsinit  lda #0
        sta t0
        sta t0 + 1
        tax
-       lda t0
        sta QSL,x
        lda t0 + 1
        sta QSH,x
        txa
        clc
        adc #1
        ror a
        clc
        adc t0
        sta t0
        bcc +
        inc t0 + 1
+       inx
        bne -
        lda t0                  ; f(256)
        sta QSL + 256
        lda t0 + 1
        sta QSH + 256
        rts


job     .byte 4, UBYTES, 16, WF_STREAM, WF_LINEAR
        .word DEST
        .byte 0, 0, WF_RANGES, 0, WF_JF_VARLEN
        .byte 0
        .word spackage
        .word 0
spackage
        .binary STREAMBIN
        .dsection gum
        .cerror * > aprow, format("the code runs into apply's table: $%04x", *)
        .cerror * > BITMAP, format("the code runs into the bitmap: $%04x", *)

        ; loaded here; qxinit puts it to its place, then ap_init makes the table
        * = aprow
gupload .logical GUPAT
        .dsection gup           ; some of the fight's pictures
        .cerror * > $fffa, format("the pictures run into the vectors: $%04x", *)
        .endlogical

        * = BITMAP
        .binary "bitmap.bin"    ; to $3fff: the text row clear, three of the gyro's sprites

        * = KIMG
        .include "kset.inc"
        ; the gyro's rim, its start's data (gy_init, before its tables go here)
gmload
        .include "gyromask.inc"
        .dsection gyj
        .cerror * > WF_SETUP, format("the kernel set and the gyro's start run into the setup part: $%04x", *)

        * = WF_SETUP
        .binary SETUPPRG, 2
        .dsection gyi
gtload  .logical GTB            ; gy_init puts it to its place
        .dsection gyr
gte     .cerror * > $c400 || GTB < gvars_end, format("the gyro's variables and tables run into the packets: $%04x", *)
        .endlogical
gy_go   jsr gy_put              ; the title card is gone
        jmp loop
st_two  jsr advance             ; joystick.py: the reset state, then one step
        jsr input
        jsr advance
        jmp mkblock
ap_init ldx #0                  ; aprow: 5 (7 - (head >> 5)), a row's copy being 5 bytes
-       txa
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        eor #7
        sta t0
        asl a
        asl a
        adc t0
        sta aprow,x
        inx
        bne -
        rts
        .cerror * > WF_RESIDENT, format("the gyro's start runs into the resident part: $%04x", *)
        * = WF_RESIDENT
        .binary RESPRG, 2
        * = GUNAT
        .dsection guc
        .cerror * > $9ac0, format("the fight runs into the exit (XEXIT): $%04x", *)

        .if SPACEX
; ---- exit (space): the interrupts stop, every drive parks (wf_park); the framework's loader
; loads the next part through a trampoline after its C64 side at LDR_AT ----
XEXIT   = $9ac0                 ; after the resident's variables: wf_resident_end, build.py checks
XTRAMP  = $0780                 ; after the loader's C64 side at LDR_AT, $0400
        * = XEXIT
; The framework's loader (wulf64/src/drive/ldr81.s on drive 8, wulf64/src/c64/ldr.s at LDR_AT): no
; reset, no other loader's install. The screen goes off (the loader goes to its screen), the teaser
; comes (parts/demo/tease.s: VIC bank 3, its bitmap at $e000, where the tune is: it moves the tune
; first), then the next part (parts/demo/jellygo.s). Drive 8 parks as the others, and the next part's
; start finds all four waiting and the teaser on.
exit    lda #$36                ; BASIC out: the loader's images lie under it
        sta $01
        lda #3                  ; $dd00's bit 2 back at 0: the loader counts on it
        sta $dd00
        .if GLIDE
        ; the interrupt lets the fight's sprites be: gl_add lies under BASIC, which comes back in
        lda #0
        sta glon
        .endif
        ldx #<ldr8d
        ldy #>ldr8d
        jsr wf_park             ; drives 9-11 to the boot receiver, drive 8 into the loader; this
        lda #$37                ; part's interrupt plays on meanwhile
        sta $01
        ; the gyro's sprites too: xm_switch writes over their images; the loader goes to the screen
        #xm_black
        sta $d020
        .if MUSIC
        #xm_switch              ; the tune goes on from the exit's interrupt (parts/demo/xmusic.inc)
        .endif
        lda #$35
        sta $01
        ldx #0                  ; the C64 side to LDR_AT, the last steps to XTRAMP
ldcp
        .for i := 0, i < LDRLEN, i += 256
        lda ldrc + i,x
        sta LDR_AT + i,x
        .endfor
        inx
        bne ldcp
        ldx #lt_end - lt_beg - 1
-       lda lt_beg,x
        sta XTRAMP,x
        dex
        bpl -
        jmp XTRAMP
ldr8d   .word ldr8, ldr8_end - ldr8
lt_beg
        .logical XTRAMP
        ldx #<lt_rq1            ; the interrupt through $fffe: $01 is $35 here
        ldy #>lt_rq1
        jsr LDR_AT + 9          ; the teaser, packed: loaded and unpacked at once (ld_lunp)
        jsr TEASEGO
        jsr NEXTSCRIPT          ; the next part, round the tune
        jsr LDR_AT + 3          ; drive 8 parks (the teaser stays: the next part takes it off)
        lda #WF_PARKMARK8
        sta WF_PARKFLAG
        lda #$37
        sta $01
        .if MUSIC
        lda #XM_ON              ; the tune plays on into the next part's start (CIA 2 is its)
        sta XM_FREE
        .endif
        jmp NEXTGO
lt_rq1  .byte LDTEASE_T, LDTEASE_S
        .word LDTEASE_N, LDTEASE_AT
        .cerror * > $0800, "the trampoline runs into the next part"
        .endlogical
lt_end
        .if MUSIC
XM_FIRST = MIDL
XM_LOW = 0
XM_PLAY = TUNE_PLAY
XM_CALLS = 2
XM_BANK = $35                   ; the tune under the KERNAL
        .include "../demo/xmusic.inc"
        #xm_image
        .endif
gmul40l .byte <(SCREEN + 40 * (GROW + 2 + range(13)) + GCOL + 1)
        .cerror * > GYD, format("the exit runs into the gyro's tables: $%04x", *)

        * = $a000
ldr8    .binary LDR81BIN        ; wf_park reads it with BASIC out
ldr8_end
ldrc    .binary LDRPRG, 2
        .cerror * > LUMT, "the loader's images run into the shades"
        .else
        * = $9c60
gmul40l .byte <(SCREEN + 40 * (GROW + 2 + range(13)) + GCOL + 1)
        * = $a000
        .endif
        .if JOYTEST
        .include "jscript.inc"
        .endif
        .dsection gus           ; the fight's sights
        .cerror * > GYB, "the loader's images and the fight's sights run into the gyro's code"

; ---- the gyro (gyro.s): its code, under BASIC; the tables and what binds it to the part after the
; exit ----
        * = GYB
        .dsection gyb
        .dsection gyc
; gypoll: wf_wait, with a step of the drawing after each poll that leaves something to wait for
gypoll  jsr gbtry
-       jsr wf_service
        bcs +
        jsr gy_step
        jmp -
; gyfin: the drawing's rest; one more of the look's tables, two with the stick at rest (nothing or
; only the sprites drawn), until all are made: gyrow need not look for them then
        ; the last picture's ball still waits for the beam: it is out of date: this one's instead
        ; (one at a time)
gyfin   ldx gbp
        dex
        bne gyf_s
        lda gst
        bne gyf_s
        lda gblim
        beq gyf_s
        stx gblim
        stx gbp
gyf_s   jsr gy_step
        bcc gyf_s
        lda grest
        cmp #GS_SPR
        bcc +
        jsr gy_idle
+       jsr gy_idle
        jmp gbtry
        .cerror * > LUMT, format("the gyro's code runs into the shades: $%04x", *)

        * = GYD
        .dsection gyd
; gycap: the pending picture's tilt and press for the gyro (it is gathered and shown next); the slip
; ball: to the side the stick leans to, 4 pixels a picture at most (gyro.py slip). Then the fight:
; F1: the next weapon; the steps of two PAL frames since the last picture, eight at most
gycap   jsr gbtry
        lda tx
        sta gtx
        lda tz
        sta gtz
        lda press
        sta gpress
        lda tx                  ; 5 / 8 of the tilt
        cmp #$80
        ror a
        cmp #$80
        ror a
        clc
        adc tx
        cmp #$80
        ror a
        bmi +
        cmp #GSLIPMAX
        bcc ++
        lda #GSLIPMAX
        bcs ++                  ; always
+       cmp #<-GSLIPMAX
        bcs +
        lda #<-GSLIPMAX
+       sec
        sbc gslip
        bmi +
        cmp #4
        bcc ++
        lda #4
        bcs ++                  ; always
+       cmp #<-4
        bcs +
        lda #<-4
+       clc
        adc gslip
        sta gslip
        lda kf1
        beq +
        lda #0
        sta kf1
        jsr gu_next
+
        .if JOYTEST
        lda #4
        .else
        lda ticks
        tax
        sec
        sbc gclk
        cmp #18
        bcc +
        stx gclk                ; a long pause
        lda #16
        bne ++
+       and #$fe
        tay
        clc
        adc gclk
        sta gclk
        tya
        .endif
+       lsr a
        sta un
        .if !JOYTEST
        lda $dc06               ; and the first one
        eor urnd
        sta urnd
        .endif
        jsr gu_step
        jsr gy_new
        lda gst
        sta grest
        jmp gbtry
        .cerror * > $a000, format("the gyro's tables run into BASIC: $%04x", *)
        .include "gyro.s"
        .include "gunsight.s"

        * = LUMT
        .binary "shades.bin"
        ; the tune at its place under the KERNAL (the chain's boot loads it before the part)
        .if MUSIC && !SPACEX
        * = TUNE_LOAD
        .binary TUNEBIN
        .cerror * > QXL, "the tune runs into the squares"
        .endif
