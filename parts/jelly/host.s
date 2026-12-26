; parts/jelly/host.s - the jelly showcase's C64 side (parts/jelly/README.md): four 1581s, devices 8
; and 9 the physics (physk.s, roles 2 and 3), 10 and 11 the drawing (rendk.s, role 0, one unit each
; a frame: L, then what models/jelly/draw.py says).
;
; The picture: multicolour characters (the drives' 142 glyph codes, their variants for two blobs
; that touch and for a blob on the rock, to 232, then the ground's and the thermometer's 23:
; chars.bin), three screens in VIC bank 3 ($c000, $c400, $e000), the charset at $c800; the
; background (sky and the ground, bg.bin) under the blobs. The ground's characters draw its body in
; $d023, so colour RAM serves the blobs only. Compose c (the units of frame c) goes to screen c mod
; 3. The drives know what that screen has: their units say which cells go back to the background,
; and by row of a blob which of its cells need a look at their colours, at the ground under them or
; at a lower blob's code there. Colour RAM is one: the cells whose colour must change go into the
; compose's queue, which is code (CSH: what colour RAM will hold once the composes made so far are
; shown); the raster interrupt runs it when it shows that screen, from line 250 (ahead of the beam).
; The flips go in order on a beat of PACE PAL frames (at most 16.7 a second), the first when two
; composes are ready; a late compose shows at the next PAL frame, and the beat goes on from there.
;
; The loop: wf_wait (frame f's units, a page each), the first part of compose f (the restores: they
; fill the wait for the marker that ends the gather), wf_frame(f + 1), so that the drives go on as
; soon as they can, the rest of compose f. With TEST (tests/jelly/run.py) the stick comes from
; sticks.bin and each composed screen is checked against build.py's screens.bin (VERIFY).
;
; RES: +0 $aa done ($ee: an error, +5 its code), +1/2 wrong screens, +3 a colour queue was full,
; +4/5 PAL frames, +6/7 composes, +8/9 late flips, +10/11 the longest compose (C64 cycles / 16;
; TEST), +13 phase, +16-36 the phases' cycles (PHASES), +30 the tests' space (SPACEX), +38/39 tune
; calls (TEST); TRAP: +48/49 the BRK's address + 2 (+50 = 1) or the length (+48, +50 = 2), then $ee
; with +5 = $50.

        .cpu "6502i"            ; lax, sbx in the compose
        .include "wulf64.inc"
        .include "tune.inc"
        .include "../demo/idle.inc"

        .weak
FRAMES  = 100
TEST    = 1
ERUPT   = 0                     ; with TEST: the picture where the volcano erupts
PACE    = 3                     ; PAL frames a picture
VERIFY  = 1                     ; with TEST: each composed screen checked (about 20,000 cycles)
BANKV   = 0                     ; tests: $dd00 (0: VIC bank 3)
PHASES  = TEST                  ; tests: the phases' cycles (pmark, gate: about 800 a frame)
NOCOMP  = 0                     ; tests: no compose (each frame posts an unchanged screen)
KEEP    = 0                     ; tests: the nodes stay installed at the end (their memory read)
WAITX   = 0                     ; tests: idle before each gather (WAITX * 1280 cycles)
NOIRQ   = 0                     ; 1: no raster interrupt, each compose flips at once (debugging)
MUSIC   = 1                     ; 1: the tune (build.py tune: Chaos by DJB), 0: silent
SPACEX  = 0                     ; 1 (with NEXTLDR): space ends the part and loads the next (the
                                ; chain, parts/demo/build.py)
; with SPACEX: the stick still this many composes (40 s with the eruption's 45): the next part
IDLEN   = 40 * 50 / PACE - 45
TRAP    = 0                     ; tests: a BRK, or a unit length out of 1-XLN, stops the C64 (RES)
; with SPACEX, 1: the demo's chain (parts/demo/build.py): the part before parked the drives and
; plays its tune on (xmusic.inc) until this part's drives are ready; space parks the drives, the framework's loader
; (LDR81BIN, LDRPRG at LDR_AT) loads the next part's script (LDSCRIPT_T, _S, _N to NEXTSCRIPT), then
; NEXTGO
NEXTLDR = 0
LDR81BIN = ""
LDRPRG  = ""
LDR_AT  = $0400
LDRLEN  = 0
LDSCRIPT_T = 0
LDSCRIPT_S = 0
LDSCRIPT_N = 0
NEXTSCRIPT = $c8d0
NEXTGO  = 0
        .endweak
CHAIN   = SPACEX && NEXTLDR
        .cerror SPACEX && !NEXTLDR, "SPACEX needs NEXTLDR (the framework's loader)"

RES     = $0340
TICK    = 63 * 312 / SID_CALLS - 1  ; the tune: CIA 1 timer A between its calls
KDATA   = $e400                 ; kernel data under the KERNAL (read with $01 = $35): to $fff9
; after the resident part (at most to $8200)
; the units: each ends with its page (wfxloop.inc XL_MAP, XL_RIGHT); the
U0      = $8200
U1      = $8300                 ; first 33 bytes of a page are free:
UBANK   = U0 + 32               ; the job's destination: unit u's length byte at + UBYTES u, there
UBYTES  = 224
XLN     = UBYTES - 1            ; 223: the most bytes after a length
XLTAB   = $8400                 ; wfxloop.inc's places by byte (XL_TAB, 2 x 2 x 224)
HTAB    = $8800                 ; the row handlers' entries by a record's shape (3 pages each of 4)
; by a restore's second byte: its bits 0-1, rrow's entry for its cells
RSH     = $9400
RSE     = $9500
RSB     = $9e00                 ; and its bits 0-1 in BG's pages
TOUCH   = $9600                 ; build.py touch.bin
COV     = $9700                 ; build.py cov.bin: by code its body's pixels (a shared cell goes to
                                ; the blob that covers more of it)
T4      = $9800                 ; by a byte: its bits 4-5, bits 6-7, bits 2-3 + 1
T6      = $9900
T2      = $9a00
; by a record's b0 (0-179, draw.py): the first column's step, the cells to
TD      = $9b00
; put back after the span, the handler (rowv; the lists': 180-219): a page each, and in what is
TRR     = TD + $100
; left of it one of gselect's tables, by the ground's code (no read of theirs crosses a page)
TV      = TRR + $100
        ; build.py's: GSELN codes the drives send, the ground's GROUNDS characters from code GCODE0
        ; on
        .include "gsel.inc"
; build.py comp.bin: by an edge's code its line's other side (GSELN codes)
COMP    = $a000
GROWS   = COMP + GSELN          ; gsel.bin: by the ground's code a row in one page, by a blob's code
                                ; over it the code for both (draw.py gsel); of each row only the
                                ; codes that come up, GSLO to GSHI - 1
; draw.py: the pixels of two blobs' bodies in a cell from which they meet
MEET    = 20
HALF    = 12                    ; there
; the colour queues (qadd): code, three pages each (compose c uses queue c & 1)
Q0      = $b400
Q1      = Q0 + QPAGES * $100
QPAGES  = 3
QMARKS  = 5                     ; the slots with another opcode than sta: the blobs' lda and the rts
UHEAD   = 6                     ; a unit's head (draw.py): the eyes
END     = 255                   ; and its records' kinds
LISTC   = 180
LISTMSK = 220
CSH     = $a400                 ; by cell: colour RAM after the next flip
BG      = $b000                 ; the background's codes (1000)
SCR0    = $c000                 ; compose c goes to screen c mod 3
SCR1    = $c400
SCR2    = $e000
; the sprites, in the RAM under the I/O (build.py vsprites.bin): volcano.py's, then the eyes' nine
; looks
VSPRAT  = $d000
EYEPTR  = VPTR + VEYES
CHARSET = $c800
CRAM    = $d800
ROLE_P0 = 2
ROLE_P1 = 3
FULLC   = 1
GROUNDC = 9                     ; the crater ($d023)
COLS    = [2, 7, 3, 5]          ; model.BLOBS' colour RAM
; the sky and the lake of lava, $d021 by line: volcano.s vl_list (a change costs 70 cycles)
        .include "vconst.inc"   ; models/jelly/volcano.py's
PSTART  = $4ea8                 ; the physics drives' start data (to the setup part)
LOWRAM  = $0400                 ; the loader's before and after the scene
; the sprites are loaded where the colour queues go, vo_init takes them to VSPRAT
VLOAD   = Q0

; zero page ($02-$7f: KERNAL and BASIC are out)
sp      = $02                   ; the row being composed: the screen, BG, CSH
bp      = $06
cp      = $08
qp      = $04                   ; the colour queue: its page less 1 and $ff
qn      = $0a                   ; the next slot's place in the page + 1
qmk     = $0b                   ; the next mark (its place at qr0)
qlast   = $16                   ; the queue's last page
cnt     = $0c
left    = $0d                   ; the span's first column
rr      = $0e                   ; the cells to put back after it
cf      = $0f                   ; a masked record's third byte
bcol    = $10                   ; the blob's colour
ux      = $11                   ; where the next block is in the unit
t0      = $12
t1      = $13
shape   = $14
scrh    = $15                   ; the composed screen's high byte
tux     = $17                   ; irqst: X and Y saved
tuy     = $27
ticks   = $18                   ; PAL frames (the interrupt)
tlast   = $19                   ; the beat
postc   = $1a                   ; the last compose made (low byte)
shown   = $1b                   ; the screen shown (0-2) and its compose (low byte, shownc)
fnum    = $1c                   ; the frame (2)
cnum    = $1e                   ; the compose (2)
ep      = $20                   ; TEST: the expected checksums (2)
pp      = $22                   ; TEST: the parameters (2)
f1      = $29
f2      = $2a
tcs     = $2b                   ; a compose's start (CIA 2 timer B, 2)
ck      = $2d                   ; check's pointer (2)
xs      = $2f                   ; X saved: gsel and mcell, a masked record, qadd and qmark
xb      = $30
xq      = $35
mk      = $36                   ; a mask's bits
mkx     = $37                   ; its next byte
cnt8    = $38
cov1    = $39
ustart  = $3a                   ; by unit its first byte's place in its page (2)
shownc  = $31
cbuf    = $32                   ; the compose's screen (cnum mod 3)
skx     = $33                   ; irqs: X and Y saved
sky     = $34
xmd     = $40                   ; xl_make: where it writes (2)

        * = $0801
        .word +, 2026
        .null $9e, format("%d", start)
+       .word 0

; the program: this stub, the small kernel tables to SID_LOAD, the tune, the code and the renderer's
; kernel from SID_END, the physics kernel at KDATA, or in pieces with CHAIN (each block's place: the
; end)
        * = SID_END

; irqs: one of those, asked for on the line before (SKL, volcano.s): $d021 between the two lines'
; pictures, so from cycle 57 of that line to 16 of the next; then the next one, or line 250. Other
; interrupts, Wulf64's pulses (up to 40 cycles; the longer one: volcano.s xsig) and up to eight
; sprites hold it up: CIA 1's timer B tells how late it is (63 less the line's cycle: volcano.s
; vo_sync). With all eight sprites the VIC has the bus from cycle 55 to 10, so only a write that
; would come in cycles 57 to 60 is in time: four cycles of lateness a way through the code, each as
; much faster than the one before. In time (up to cycle 20 at the read: nearly always) its own work
; fills the wait, and nothing but the registers is left after the write: 70 cycles in all. Bit 7 of
; its colour: the end comes next, or a change two lines on with a badline between the two: it stays
; for that one, as with eight sprites there is no time but for it (irqsp). It cuts into the tune
; (irqst) and the flip
        ; what comes next writes, in 4 cycles: at the end of the line, if the timer (A, just read)
        ; allows
linend  .segment
        eor #63                 ; the cycle, 44 at most
        sta * + 4
        bpl *                   ; to n bytes before the end: n + 1 cycles
        .cerror (>*) != >(* + 44), "the wait is in two pages"
        .fill 42, $c9
        .byte $c5, $ea
        .endsegment
        .if (>*) != >(* + 220)  ; the two entries in one page: $fffe changes alone; and the waits
        .align 256
        .endif
irqs_0
irq     jmp irql
irqst   lda $dc0d               ; the tune (acknowledged; a tick due meanwhile comes after)
        cli                     ; the sky's lines may cut in; it never does itself
        stx tux
        sty tuy
        .if TRAP
        tsx                     ; a BRK (B in the status pushed) is not a tune call
        lda $0102,x
        and #$10
        beq +
        lda $0103,x
        sta RES + 48
        lda $0104,x
        sta RES + 49
        lda #1
        jmp trapx
+
        .endif
        .if TEST
        inc RES + 38            ; tune calls, 16 bits
        bne +
        inc RES + 39
+
        .endif
        .if MUSIC
        jsr SID_PLAY
        .endif
        ldx tux
        ldy tuy
        pla
        rti
irqs    pha
        lda $dc06               ; the cycles from here to the write: 43; 36, 32, 28, 24
        cmp #63 - 20
        bcc irqsl
        asl $d019               ; C = 1: the VIC's
        bcc irqst
        stx skx
        ldx irqc + 1
        inc irqc + 1
        lda SKL + 1 - (<SKC),x  ; the next one's line
        sta $d012
        lda SKC - (<SKC),x
        bmi irqsq
        sta $d021
        ldx skx
        pla
        rti
irqsq   sta $d021
        bmi irqsp               ; always
irqsl   bit $d019               ; late
        bpl irqst
        cmp #63 - 32
        bcc irqsw               ; from cycle 33 on
        cmp #63 - 28
        bcc irqsw               ; from 29 on
        cmp #63 - 24
        bcc irqsw               ; from 25 on
        nop
        jmp irqsw
irqso   ldx skx
irqsw
irqc    lda SKC                 ; its low byte: the next change
        sta $d021
        stx skx
        ldx irqc + 1
        inc irqc + 1
        asl a
        bcs irqsp
irqsn   asl $d019
        lda SKL + 1 - (<SKC),x
        sta $d012
        cmp $d012               ; its line over already? The interrupt will never come: now
        bcc irqso
        ldx skx
        pla
        rti
irqsp   lda SKC + 1 - (<SKC),x
        beq irqsf
        sty sky                 ; two lines on
        tay
        lda SKL + 1 - (<SKC),x  ; its line; over already? Now
-       cmp $d012
        bcc irqsz
        bne -
        lda $dc06
        #linend
irqsz   sty $d021
        inx
        inc irqc + 1
        tya
        ldy sky
        asl a
        bcc irqsn
        bcs irqsp               ; always
irqsf   lda #250                ; the end
        sta $d012
        lda #<irq
        sta $fffe
        asl $d019
        ldx skx
        pla
        rti
        .cerror (>irqs_0) != >*, "irqs is in two pages"
        .cerror (>SKC) != >(SKL + SKYN + VDEEP) || SKC > SKL, "irqs' list is in two pages"

start   sei
        lda #0
        ldx #CHAIN ? 31 : 39    ; CHAIN: not into XM_AT, the tune's interrupt
-       sta RES,x
        dex
        bpl -
        cli
        jsr wf_detect
        .if CHAIN
        wf_adopt                ; the part before parked the drives
        .endif
        jsr wf_install
        bcc +
        lda #1
        jmp fail
+       lda #1
        sta RES + 13
        lda #WF_T_EOR
        sta wf_timing
        lda #WF_D8_ALONE
        jsr wf_wake
        lda #ROLE_P0            ; units in device order: 8, 9 physics, 10, 11 the renderers
        sta wf_nrole
        lda #ROLE_P1
        sta wf_nrole + 1
        lda #WF_ROLE_RENDER
        sta wf_nrole + 2
        sta wf_nrole + 3
        .if CHAIN && MUSIC
        ; the exit's interrupt runs on (xmusic.inc; the tune before fades out):
        lda XM_FREE
        cmp #XM_ON              ; the interrupts stay on, $fffe leads to it, until setup
        bne +
        lda XM_AT               ; pha: its image is there
        cmp #$48
        beq ++
+
        .endif
        sei
+       lda #$35                ; KERNAL and BASIC out: the interrupt through $fffe
        sta $01
        ldx #<kset
        ldy #>kset
        jsr wf_kernel
        bcc +
        lda #2
        jmp fail
+       lda #2
        sta RES + 13
        lda #1                  ; the render kernels xor their units with the bus key
        sta wf_bkey
        ldx #<job
        ldy #>job
        jsr wf_job
        bcc +
        lda #3
        jmp fail
+       lda #3
        sta RES + 13
        .if CHAIN
-       lda XM_MUTE             ; the tune of the part before has faded (parts/demo/fade.inc): the
        beq -                   ; tables that go where it was
        sei
        lda #$34                ; packed, under the I/O (parts/demo/jellygo.s)
        sta $01
        ldx #<HELDAT
        ldy #>HELDAT
        jsr LDR_AT + 6
        lda #$35
        sta $01
        cli
        lda #0                  ; the drives have ptab1b
        ldx #BGFREE
-       sta BG - 1,x
        dex
        bne -
        .endif
        jsr setup
        lda #<(PHASES ? gate : xgate)
        sta wf_gate
        lda #>(PHASES ? gate : xgate)
        sta wf_gate + 1
        lda #1
        sta fnum
        lda #0
        sta fnum + 1
        sta cnum
        sta cnum + 1
        .if TEST
        lda #<(expect + 2)      ; from compose 1: compose 0 is the background
        sta ep
        lda #>(expect + 2)
        sta ep + 1
        lda #<partab
        sta pp
        lda #>partab
        sta pp + 1
        .endif

; ---- the frame loop: frame f's units go to bank f & 3 and make compose f (screen f mod 3); its
; first part (the restores) fills the wait for the marker before the next frame starts ----
        jsr nextfr              ; frame 1
floop
        .if WAITX
        ldy #WAITX              ; an experiment: idle WAITX * 1280 cycles before the gather
wx_o    ldx #0
wx_i    dex
        bne wx_i
        dey
        bne wx_o
        .endif
        #pmark 4
        .if PHASES
        lda #0
        sta gidx
        .endif
        jsr xgate
        jsr wf_wait             ; frame f's units
        #pmark 0
        .if !TEST
        ; no two games alike: when the drives are done is never the same to the cycle
        lda $dd06
        eor vr + 1
        sta vr + 1
        .endif
        .if CHAIN
        ; C = 1: space, or nobody at the stick (a frame is complete, the nodes wait)
        jsr xcheck
        bcc +
        jmp exit
+
        .endif
        .if TEST
        lda fnum
        cmp #<ERUPT
        bne +
        lda fnum + 1
        cmp #>ERUPT
        bne +
        lda #1
        sta vert
+
        .endif
        lda #4
        sta RES + 13
        lda fnum
        sta cnum
        lda fnum + 1
        sta cnum + 1
        .if TEST                ; the part itself runs until space
        lda fnum                ; the last frame: no next one
        cmp #<FRAMES
        bne +
        lda fnum + 1
        cmp #>FRAMES
        bne +
        jsr cwait
        jsr crests
        jsr cfirst
        jmp fl_last
+
        .endif
        ; compose f's screen free now (shown is f - 2 or later): the restores
        lda cnum
        ; fill the wait for the marker, then frame f + 1; else frame f + 1 at
        sec
        sbc shownc              ; once, the screen after
        cmp #3
        bcs fl_busy
        #pmark 1
        jsr crests
        #pmark 2
        jsr nfnext
        #pmark 3
        jmp fl_rest
fl_busy jsr nfnext
        #pmark 3
        jsr cwait
        #pmark 1
        jsr crests
fl_rest jsr cfirst
        #pmark 2
        jsr crest
        jmp floop
; nfnext: the next frame's number, then nextfr
nfnext  inc fnum
        bne +
        inc fnum + 1
+       jmp nextfr
fl_last jsr crest
-       lda shownc              ; the last one shown
        cmp postc
        bne -
        .if !KEEP
        jsr wf_uninstall
        .endif
        lda #$aa
        sta RES
-       jmp -

; pmark N: the cycles since the last mark into phase N's 24-bit sum at RES + 16 + 3 N (CIA 2
; timer B, free running: the waits included)
pmark   .macro
        .if PHASES              ; RES + 30 is the disk's space hook: SPACEX
        ldx #3 * \1
        jsr pmarkx
        .endif
        .endm
; pmarkx: the macro's code: X = 3 N
pmarkx  sec
        lda ptl
        sbc $dd06
        sta t0
        lda pth
        sbc $dd07
        sta t1
        lda $dd06
        sta ptl
        lda $dd07
        sta pth
        clc
        lda RES + 16,x
        adc t0
        sta RES + 16,x
        lda RES + 17,x
        adc t1
        sta RES + 17,x
        bcc +
        inc RES + 18,x
+       rts
; TEST: wf_gate, before each block: the time until the first block (phase 5), the first block
; (phase 6); phase 0 then has the last block and wf_wait's end
gate    stx gx
        sty gy
        ldx gidx
        inc gidx
        lda gph,x
        tax
        jsr pmarkx
        ldx gx
        ldy gy
        jmp xgate
gph     .byte 15, 18, 18, 18
gidx    .byte 0
gx      .byte 0
gy      .byte 0
ptl     .byte 0
pth     .byte 0

; nextfr: frame fnum: its parameters, wf_frame
nextfr  jsr params
        inc fblock              ; the frame number (16 bits)
        bne +
        inc fblock + 1
+       ldx #<fblock
        ldy #>fblock
        jsr wf_frame
        bcc +
        lda #5
        jmp fail
+       rts

fail    sta RES + 5
        lda #$ee
        sta RES
-       jmp -

; the frame's parameters (volcano.py params): frame fnum + 1's tilt and jumps from the stick in port
; 2 (bits 0-4 up, down, left, right, fire; TEST: sticks.bin). Left and right tilt the world, centred
; it levels (at most TILT_STEP a frame, 1 less on odd ones); fire (pressed, not held) makes the next
; blob jump, up all four; one that was burnt jumps by itself. Without input for VIDLE frames (and at
; the start) the pilot plays. When the volcano erupts down is up
params
        .if TEST
        ldy #0
        lda (pp),y
        inc pp
        bne +
        inc pp + 1
+
        .else
        lda $dc00
        eor #$ff
        .endif
        and #$1f
        sta pst
        beq +
        lda #0                  ; input: the pilot waits
        sta pidle
        beq ++
+       lda pidle
        cmp #255
        beq +
        inc pidle
+       lda vert
        beq +
        ldx #0                  ; it erupts
        cmp #VRISE
        bcc pa_e
        cmp #VDOWN
        bcs pa_e
        ldx #128
pa_e    stx fblock + 2
        lda #0
        sta fblock + 3
        sta vjump
        sta ptilt
        rts
+       lda pidle
        cmp #VIDLE
        bcc +
        jsr vo_pilot
        sta pst
+       lda pst                 ; left, right: the aim at the end
        ldx #0
        lsr a
        lsr a
        lsr a
        bcc +
        ldx #(-TILT_MAX) & 255
        bne pa_t
+       lsr a
        bcc pa_t
        ldx #TILT_MAX
pa_t    lda fnum                ; the tilt towards the aim, at most TILT_STEP, or 1 less when frame
        lsr a                   ; fnum + 1 is odd
        lda #TILT_STEP
        bcs +
        lda #TILT_STEP - 1
+       sta t0
        txa
        sec
        sbc ptilt
        bmi pa_n
        cmp t0
        bcc pa_add
        lda t0
        bcs pa_add
pa_n    clc
        adc t0
        bcs +                   ; nearer than the step
        lda #0
        sec
+       sbc t0
pa_add  clc
        adc ptilt
        sta ptilt
        sta fblock + 2
        lda pprev               ; pressed now, not before
        eor #$ff
        and pst
        tay
        lda pst
        sta pprev
        lda vjump               ; the burnt ones
        ldx #0
        stx vjump
        sta fblock + 3
        tya
        and #16
        beq +
        ldx pnext               ; fire: the next blob
        lda fblock + 3
        ora pbit,x
        sta fblock + 3
        inx
        txa
        and #3
        sta pnext
+       tya
        lsr a
        bcc +
        lda #15                 ; up: all four
        sta fblock + 3
        lda #1
        sta vupt
+       rts
pbit    .byte 1, 2, 4, 8
pst     .byte 0                 ; the stick
pidle   .byte 255               ; frames without input (at most 255)
pprev   .byte 0
pnext   .byte 0                 ; the blob fire makes jump next
ptilt   .byte 0

; ---- the sprites: a multicolour one a blob (0-3) for its eyes, its image by the look (EYEPTR +
; look), from the units' heads (draw.py: the sprite's x low, its y, its image and in bit 7 the x's
; bit 8), or its gag's; a hires one a blob (4-7) for its smoke, its words, stars or a bubble
; (volcano.s vo_show). The pointers go into the compose's screen; the rest into slot cnum & 1, which
; the flip writes to the VIC ----
eye     .segment                ; \1: the blob
        ldx ustart + (\1 >> 1)
        lda U0 + $100 * (\1 >> 1) + 3 * (\1 & 1),x
        sta SPX + \1,y
        lda U0 + $100 * (\1 >> 1) + 3 * (\1 & 1) + 1,x
        sta SPY + \1,y
        lda U0 + $100 * (\1 >> 1) + 3 * (\1 & 1) + 2,x
        asl a                   ; C: bit 8 of x
        rol t1
        lsr a
        sta vlook + \1
        .endsegment
eyes    lda cnum
        and #1
        asl a
        asl a
        asl a
        tay                     ; the slot's place, 8 (cnum & 1)
        lda #0
        sta t1
        #eye 3
        #eye 2
        #eye 1
        #eye 0
        jmp vo_show
        ; by slot (cnum & 1) 8 sprites: x low, y, the colour; then their bits: x's bit 8, on, behind
SPX     .fill 16
SPY     .fill 16
SPC     .fill 16
SPMSB   .fill 2
SPON    .fill 2
SPBACK  .fill 2

; ---- setup: the gather's loops, over the kernels' images, uploaded; that takes most of a second.
; Before the last of the images, which lies under the teaser's bitmap, xl_make's hook (xhook) sets
; up the picture: the crater, its sky and the tune are on while it makes the rest ----
setup
        lda #<jl_ent
        sta wf_xloop
        lda #>jl_ent
        sta wf_xloop + 1
        ; VIC bank 3 (bits 2-7 of $dd00 at 0: wulf64/docs/c64-api.md); the loops have its bits, and
        lda #BANKV
        sta $dd00               ; the teaser is in it too
        jsr xlb.xl_make
        bcc +
        lda #6                  ; out of room
        jmp fail
+       .if TEST
        lda #0                  ; the PAL frames counted from here
        sta RES + 4
        sta RES + 5
        .endif
        jmp vl_make             ; over it
; picture: the screens, colour RAM, the VIC, the interrupt
picture
        .if CHAIN
        #xm_black               ; the teaser off
        .endif
        jsr vo_init
        ; the colour queues: slots of a sta, a nop at a page's end; no marks (all at the first slot)
        ldx #0
-       lda #$8d
        .for i := 0, i < 2 * QPAGES, i += 1
        sta Q0 + $100 * i,x
        .endfor
        inx
        inx
        inx
        cpx #255
        bne -
        lda #$ea
        .for i := 0, i < 2 * QPAGES, i += 1
        sta Q0 + $100 * i + 255
        .endfor
        lda #$60                ; NOCOMP: empty
        sta Q0
        sta Q1
        lda #$ff
        sta qp
        jsr crater
        lda #0
        sta shown               ; compose 0 (the background) shown, compose 1 to screen 1
        sta shownc
        sta postc
        sta ticks
        sta tlast
        lda #1
        sta cbuf
        jsr vl_sky              ; the sky's lines (no lake yet)
        lda #VSKYLC | $80       ; the end comes after the last one
        sta SKC + SKYN - 1
        jsr cr_vic
        lda #0
        sta $d001               ; the eyes: sprites 0-3, multicolour, white, outlined black
        sta $d003               ; hidden until the first flip: y 0
        sta $d005
        sta $d007
        sta $d025
        sta $d017
        sta $d01d
        sta $d01b
        lda #$0f
        sta $d015
        sta $d01c
        sei                     ; CHAIN: the tune's interrupt may still be on
        jsr vo_sync
        lda #$ff                ; CIA 2 timer B: a free running cycle count (the compose's time)
        sta $dd06
        sta $dd07
        lda #$11
        sta $dd0f
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #<irq
        sta $fffe
        lda #>irq
        sta $ffff
        .if MUSIC
        lda #0
        jsr SID_INIT
        lda #0
        sta $dc0e
        lda $dc0d               ; discard pending flags from setup
        lda #<TICK
        sta $dc04
        lda #>TICK
        sta $dc05
        lda #$81                ; timer A interrupts, continuous
        sta $dc0d
        jsr music_start
        .endif
        lda #250                ; the flip first: it sets the sky's first line
        sta $d012
        .if !CHAIN
        lda #$1b                ; the KERNAL left the line's bit 8 on; xm_black has it off
        sta $d011
        .endif
        lda #1
        .if !NOIRQ
        sta $d01a
        .endif
        sta $d019
        cli
        .if !NOIRQ              ; it has: the picture from the next frame on
-       lda $fffe
        cmp #<irqs
        bne -
        .endif
        lda #$1b
        sta $d011
        rts

        .if MUSIC
music_start
        ; Start on the exit player's grid. The line-250 flip can then be
        ; interrupted by music at 254, never the other way round. No tune
        ; calls are due yet. Use the first slot we see within a quarter frame.
-       bit $d011
        bmi -
        lda $d012
        cmp #20
        beq +
        cmp #98
        beq +
        cmp #176
        beq +
        cmp #254
        bne -
+       lda #$11
        sta $dc0e
        rts
        .endif

; ---- the raster interrupts: line 250 (PAL frames, the flip and its colours), the lines where $d021
; changes (irqs, first of all) ----
        .dsection vce           ; volcano.s
irqtun  jmp irqst
irql    pha
        bit $d019               ; bit 7: the VIC's, an enabled source
        bpl irqtun
        txa
        pha
        tya
        pha
        lda #1
        sta $d019
        lda #SKY0               ; the next picture's sky (none on this one's last line)
        sta $d021
        lda #<SKC
        sta irqc + 1
        lda SKL
        sta $d012
        lda #<irqs
        sta $fffe
        inc ticks
        inc RES + 4             ; PAL frames, 16 bits
        bne +
        inc RES + 5
        ; the tune may cut in, never the other way round: its calls are over in less than the 74
        ; lines from the one before line 250
+       cli
        jsr vo_lake
        jsr flip
irqend  pla
        tay
        pla
        tax
        pla
        rti

; flip: on the beat, the next compose shown (in order) and its colours applied
        ; far behind (the start): the beat from now; the first picture when the second is ready too,
        ; so
fl_far  lda cnum + 1
        ; that a few that take longer (the start's: all four pressed together, their stars) are
        ; still in time
        bne +
        lda postc
        cmp #2
        bcs +
        rts
+       jmp fl_set
flip    lda postc
        cmp shownc
        bne +
        rts
+       lda ticks               ; the beat: PACE PAL frames from the last flip's
        sec
        sbc tlast
        cmp #PACE
        bcs +
        rts
+       beq fl_set
        cmp #2 * PACE
        bcs fl_far
        ; late: the beat from this one on. Kept up with, the next one would be up a frame less: two
        ; jolts for one
        inc RES + 8
        bne fl_set
        inc RES + 9
fl_set  lda ticks
        sta tlast
        lda shownc              ; the eyes of the compose shown: its slot
        clc
        adc #1
        and #1
        tax
        lda SPMSB,x
        sta $d010
        lda SPON,x
        sta $d015
        lda SPBACK,x
        sta $d01b
        txa
        asl a
        asl a
        asl a
        tax
        .for i := 0, i < 8, i += 1
        lda SPX + i,x
        sta $d000 + 2 * i
        lda SPY + i,x
        sta $d001 + 2 * i
        lda SPC + i,x
        sta $d027 + i
        .endfor
        .if TEST
        ldx shownc              ; each flip's PAL frames since the last at $0600 + compose
        inx
        lda ticks
        sec
        sbc lastfl
        sta $0600,x
        lda ticks
        sta lastfl
        .endif
        inc shownc
        ldx shown               ; the next screen
        inx
        cpx #3
        bcc +
        ldx #0
+       stx shown
        lda d018v,x
        sta $d018
        lda shownc              ; its queue: shownc & 1
        and #1
        tax
        lda qpgv,x
        sta fqj + 2
fqj     jmp Q0
        .if TEST
lastfl  .byte 0
        .endif
d018v   .byte $02, $12, $82
CBANDS  = (range(40) >= 12) + (range(40) >= 21) + (range(40) >= 29)
CBAND   .byte [COLS[0], COLS[1], COLS[2], COLS[3]][CBANDS] | 8

; ---- compose: the units of compose cnum into the screen not shown (draw.py Screen, exact) ----
; cwait: its screen (cnum mod 3) free: the compose three back left it, shown is cnum - 2 or later
cwait   lda cnum
        sec
        sbc shownc
        cmp #3
        bcs cwait
        rts
; crests: compose cnum's first part, both units' restores; cfirst: blob 0; crest: the rest
crests
        .if NOCOMP
        rts
        .endif
        .if TEST
        lda $dd06               ; the time
        sta tcs
        lda $dd07
        sta tcs + 1
        .endif
        ldx cbuf
        lda scrhv,x
        sta scrh
        lda #0
        sta vk
        jsr qstart              ; its colour queue
        ldx #>U0
        jsr rest
        ldx #>U1
        jmp rest
cfirst
        .if NOCOMP
        rts
        .endif
        lda #>U0                ; unit 0: blobs 0 and 1
        jsr upage
        lda #0                  ; it ends with its page: from 256 less its length; past the head
        sec
        sbc UBANK
        sta ustart
        clc
        adc #UHEAD
        tax
        lda #COLS[0] | 8
        jmp blob
crest
        .if NOCOMP
        inc RES + 6
        lda cnum
        sta postc
        .if NOIRQ
        sta shownc
        .endif
        ldx cbuf
        inx
        cpx #3
        bcc +
        ldx #0
+       stx cbuf
        rts
        .endif
        ldx ux
        lda #COLS[1] | 8
        jsr blob
        lda #>U1                ; unit 1: blobs 2 and 3
        jsr upage
        lda #0
        sec
        sbc UBANK + UBYTES
        sta ustart + 1
        clc
        adc #UHEAD
        tax
        lda #COLS[2] | 8
        jsr blob
        ldx ux
        lda #COLS[3] | 8
        jsr blob
        lda #$60                ; the queue's end
        jsr qmark
        .if TEST
        sec                     ; the time (CIA 2 timer B counts down), / 16
        lda tcs
        sbc $dd06
        sta t0
        lda tcs + 1
        sbc $dd07
        ldx #4
-       lsr a
        ror t0
        dex
        bne -
        cmp RES + 11
        bcc ++
        bne +
        ldx t0
        cpx RES + 10
        bcc ++
+       sta RES + 11
        lda t0
        sta RES + 10
+
        .endif
        .if TEST && VERIFY
        jsr check
        .endif
        inc RES + 6
        bne +
        inc RES + 7
+
        .if TEST
        lda RES + 6             ; at compose 10: the PAL frames so far, RES + 14
        cmp #10
        bne +
        lda RES + 7
        bne +
        lda RES + 4
        sta RES + 14
        lda RES + 5
        sta RES + 15
+
        .endif
        jsr vo_step             ; the game goes on
        jsr eyes                ; the sprites
        lda cnum                ; posted: the flip in order
        sta postc
        ldx cbuf                ; the next compose's screen
        inx
        cpx #3
        bcc +
        ldx #0
+       stx cbuf
        .if NOIRQ
        php
        sei
        lda ticks
        clc
        adc #PACE
        sta ticks
        jsr flip
        plp
        .endif
        rts
scrhv   .byte >SCR0, >SCR1, >SCR2

; upage: the reading sites (USITES) to the unit in page A
upage
        .for s in USITES
        sta s + 2
        .endfor
        rts

; rest: the restores of the unit in page X: its last byte their count, before it 2 bytes each (a
; position's low byte; its high 2 bits, and 4 times the cells): the background's cells to the screen
rest    stx rsn + 2
        stx rs0 + 2
        stx rs1 + 2
rsn     lda U0 + 255
        beq rs_x
        asl a
        eor #$ff
        tax                     ; 255 less 2 a restore
rs0     lda U0,x
        sta sp
        sta bp
        inx
rs1     ldy U0,x
        lda RSH,y               ; its bits 0-1
        ora scrh
        sta sp + 1
        lda RSB,y
        sta bp + 1
        lda RSE,y               ; rrow's entry for the cells
        sta rsj + 1
        ldy #0
rsj     jmp rrow
rs_n    inx                     ; rrow comes back here
        cpx #255
        bne rs0
rs_x    rts

; ---- the colour queue: code, run by the flip: lda #colour a blob, sta colour RAM a cell, rts. Its
; slots are 3 bytes, 85 a page and a nop, QPAGES pages; every opcode is a sta but the five marks'
; (qmark), made sta again before the next use ----
qstart  lda cnum
        and #1
        tax
        lda qpgv,x
        sta qa0 + 2             ; qadd's sites; X runs from 1 there
        sta qa1 + 2
        sec
        sbc #1
        sta qp + 1              ; qp: the page less 1; qp's low byte is $ff
        clc
        adc #QPAGES
        sta qlast
        lda #1
        sta qn
        ldy #qr1 - qr0
        lda #$8d                ; its last marks
        dex                     ; X = $ff: a mark's address is qp's page and Y, + X
        beq +
        ldy #0
        sty qmk
qr0     .rept QMARKS
        sta Q0 - $ff,x
        .endrept
        rts
+       sty qmk
        dex
qr1     .rept QMARKS
        sta Q1 - $ff,x
        .endrept
        rts
; opcode A into the next slot (Y: it, + 1 on); X kept
qmark   ldy qn
        sta (qp),y
        stx xq
        ldx qmk                 ; qstart's
        tya
        sta qr0 + 1,x
        lda qp + 1
        sta qr0 + 2,x
        txa
        sbx #$fd
        stx qmk
        ldx xq
        rts
; the cell cp Y to colour bcol at the flip (CSH now); X, Y kept
qadd    stx xq
        ldx qn
        tya
        clc
        adc cp
qa0     sta Q0,x
        lda cp + 1
        adc #>(CRAM - CSH)
qa1     sta Q0 + 1,x
        lda bcol
        sta (cp),y
qnext   txa                     ; the next slot, 3 on
        sbx #$fd
        beq +
        stx qn
        ldx xq
        rts
+       lda qa0 + 2             ; its page is full: the next, if there is one
        cmp qlast
        beq +
        inc qa0 + 2
        inc qa1 + 2
        inc qp + 1
        ldx #1
        stx qn
        ldx xq
        rts
+       lda #1                  ; full: the colour stays wrong
        sta RES + 3
        ldx xq
        rts
qpgv    .byte >Q0, >Q1

; ---- a blob: its block at X in the unit's page, its colour A; ux: past it ----
blob    sta bcol
        lda #$a9                ; its colour into the queue: lda #bcol, nop
        jsr qmark
        iny
        lda bcol
        sta (qp),y
        iny
        lda #$ea
        sta (qp),y
        stx xq
        ldx qn
        jsr qnext
bu0     ldy U0,x                ; its first row
        cpy #END
        beq bl_x
        sty vrow
        tya
        ldy vk
        sta vfr,y
        tay
        ; the pointers: sp + 16 + 40 k + c is column c of the k-th row from there (k 0-5), so that
        ; 'left' goes on by 40 a row and the pointers only every 6 (wrap); from the row above the
        ; first
        lda ROWL,y
        sta sp
        sta bp
        sta cp
        lda ROWH,y
        clc
        adc scrh
        sta sp + 1
        lda ROWH,y
        clc
        adc #>BG
        sta bp + 1
        lda ROWH,y
        clc
        adc #>CSH
        sta cp + 1
        lda #16 + 20            ; the first record's column is from column 20
        sta left
        inx
; a row's record at X: b0 the span's first column and what to look at, b1 its shape; its codes at +
; 2
row     inc vrow
bu1     ldy U0,x
        cpy #LISTMSK
        bcs rmask
        lda TD,y                ; C = 0; 40 + the columns
        adc left
        bcs rwrap
        sta left
rw      lda TRR,y
        sta rr
        lda TV,y
        sta rowj + 1
rowj    jmp (rowv)              ; a list, or by what to look at and the cells before it to put back
rwrap   jsr wrap
        jmp rw
rmask   jmp complex
; the pointers 6 rows on; A: 'left' + 40 and more, less 256 (C = 1); Y kept
wrap    adc #15                 ; 256 - 240
        sta left
        lda sp
        clc
        adc #240
        sta sp
        sta bp
        sta cp
        bcc +
        inc sp + 1
        inc bp + 1
        inc cp + 1
+       rts
bl_x    inx                     ; past END
        stx ux
        ldx vk                  ; its last row (the END was counted too)
        lda vrow
        sec
        sbc #2
        sta vlr,x
        inc vk
        rts

; the row's handlers: \1 their labels, \2 what they look at: 0 nothing, 1 the edges' colours, 2 the
; ground too, 3 the body's colours too. The edges and the body are unrolled, entered for their
; cells: by b1 the entries' low bytes at \1el, \1ef, \1er
rowhnd  .segment
\1h2    ldy left                ; two cells before the span to put back
        dey
        dey
        lda (bp),y
        sta (sp),y
        iny
        jmp \1h0
\1h1    ldy left                ; one
        dey
\1h0    lda (bp),y
        sta (sp),y
\1h                             ; none
\1u0    ldy U0 + 1,x
        lda \1el,y
        sta \1jl + 1
        lda \1ef,y
        sta \1jf + 1
        lda \1er,y
        sta \1jr + 1
        ldy left
\1jl    jmp \1l3
        #inpage 2 * CELLSZ[\2] + 1
\1l3    #cell_\2 \1u3
\1l2    #cell_\2 \1u2
\1l1    #cell_\2 \1u1
\1l0    lda #FULLC
\1jf    jmp \1f0
        #inpage 14 * BODYSZ[\2] + 1
\1f0    #body_\2 \1
\1jr    jmp \1r3
        #inpage 2 * CELLSZ[\2] + 1
\1r3    #cell_\2 \1u6
\1r2    #cell_\2 \1u5
\1r1    #cell_\2 \1u4
        inx
        inx
        lda rr
        bne \1a
        jmp row
\1a     jsr after
        jmp row
        .cerror \1l1 != \1l3 + 2 * CELLSZ[\2] || \1fb != \1f0 + 14 * BODYSZ[\2], "CELLSZ, BODYSZ"
        .cerror (>\1l3) != (>\1l1), "the left edges' entries cross a page"
        .cerror (>\1f0) != (>\1fb), "the body's entries cross a page"
        .cerror (>\1r3) != (>\1r1), "the right edges' entries cross a page"
        .endsegment
        ; \1 bytes on in this page, or the next (every entry has one high byte; the gap is after a
        ; jmp)
inpage  .segment
        .if (>*) != (>(* + \1 - 1))
        .align 256
        .endif
        .endsegment
CELLSZ  = [7, 16, 26, 26]       ; the bytes of a cell_, of a cell of a body_
BODYSZ  = [3, 3, 3, 14]
cell_0  .segment                ; \1: its reading site
\1      lda U0 + 2,x
        sta (sp),y
        inx
        iny
        .endsegment
cell_1  .segment
\1      lda U0 + 2,x
        sta (sp),y
        lda (cp),y
        cmp bcol
        beq +
        jsr qadd
+       inx
        iny
        .endsegment
cell_2  .segment
        lda (bp),y
        beq \1
        jsr gselect
        jmp \1s
\1      lda U0 + 2,x
\1s     sta (sp),y
        lda (cp),y
        cmp bcol
        beq +
        jsr qadd
+       inx
        iny
        .endsegment
cell_3  .segment
        #cell_2 \1
        .endsegment
body_0  .segment
        .rept 14
        sta (sp),y
        iny
        .endrept
\1fb    sta (sp),y
        iny
        .endsegment
body_1  .segment
        #body_0 \1
        .endsegment
body_2  .segment
        #body_0 \1
        .endsegment
body_3  .segment
        .rept 14
        lda #FULLC
        sta (sp),y
        lda (cp),y
        cmp bcol
        beq +
        jsr qadd
+       iny
        .endrept
\1fb    lda #FULLC
        sta (sp),y
        lda (cp),y
        cmp bcol
        beq +
        jsr qadd
+       iny
        .endsegment

; A (1, 2) cells before the span back to the background
before  cmp #2
        ldy left
        dey
        bcc +
        dey
        lda (bp),y
        sta (sp),y
        iny
+       lda (bp),y
        sta (sp),y
        rts
; A (1, 2) cells from Y on back to the background
after   lsr a
        beq +
        lda (bp),y
        sta (sp),y
        iny
+       lda (bp),y
        sta (sp),y
        rts
; an edge's code (at U0 + 2 + X) over the ground's code A: A = the code for both (draw.py gsel); X,
; Y kept
gselect sty xs
        tay
        lda gs_pg - GCODE0,y    ; its row
        sta gs1 + 2
gsu     lda U0 + 2,x
        cmp gs_lo - GCODE0,y
        bcc gs_own
        cmp gs_hi - GCODE0,y
        bcs gs_own
        adc gs_at - GCODE0,y    ; C = 0
        tay
gs1     lda COMP,y              ; its page
        ldy xs
        rts
gs_own  ldy xs                  ; beyond the row: the blob's own, for its empty one the ground's
        cmp #0
        bne +
        lda (bp),y
+       rts

; a list
cu0
li      ldy U0 + 1,x            ; its cells less 1, the cells to put back before and after it
        lda T6,y
        sta rr
        tya
        and #$0f
        sec
        adc left                ; the column past them
        sta li_e + 1
        lda T4,y
        beq +
        jsr before
+       ldy left
-       #cell_2 cu1
li_e    cpy #0
        bne -
cx_e    inx
        inx
        lda rr
        beq +
        jsr after
+       jmp row

; the other records (Y: b0): the block's end, those with a mask
complex cpy #END
        bne masked
        jmp bl_x
masked  sty xb                  ; the record's kind
cu2     lda U0 + 1,x            ; the first column's step less 3
        clc
        adc #40 + 3
        clc
        adc left
        bcc +
        jsr wrap
        lda left
+       sta left
cu3     lda U0 + 3,x            ; the cells to put back, the body's colours
        sta cf
        lsr a
        lsr a
        lsr a
        lsr a
        and #3
        sta rr
        lda cf
        and #3
        beq +
        jsr before
+
cu4     ldy U0 + 2,x            ; the cells, or the row's shape
        lda xb
        cmp #LISTMSK
        bne maskrow
        sty cnt
        inx                     ; the mask's first byte at U0 + 2,x
        inx
        stx mkx
        tya                     ; its codes after its bytes
        clc
        adc #7
        lsr a
        lsr a
        lsr a
        clc
        adc mkx
        tax
        ldy left
ml_b    lda #8                  ; 8 cells a mask byte
        sta cnt8
        stx xb
        ldx mkx
cu5     lda U0 + 2,x
        sta mk
        inc mkx
        ldx xb
-       jsr mcell
        dec cnt
        beq cx_e
        dec cnt8
        bne -
        beq ml_b

maskrow sty shape
cu6     lda U0 + 4,x
        sta mk
        inx                     ; its codes at + 5
        inx
        inx
        lda T2,y                ; the edges before the body
        sta cnt
        ldy left
-       jsr mcell
        dec cnt
        bne -
        stx xb                  ; the body
        lda shape
        lsr a
        lsr a
        lsr a
        lsr a
        sta cnt
        tax
        sty t0
        lda #FULLC
-       sta (sp),y
        iny
        dex
        bne -
        bit cf
        bpl ++
        ldx cnt                 ; and its colours
        ldy t0
-       lda (cp),y
        cmp bcol
        beq +
        jsr qadd
+       iny
        dex
        bne -
+       ldx xb
        lda shape               ; the edges after it
        and #3
        sta cnt
-       jsr mcell
        dec cnt
        bpl -
        jmp cx_e

; a cell of a masked record at Y, its code at U0 + 2 + X, its bit the next of mk: 1, a lower blob
; drew it in this compose; X, Y one on
mcell   lsr mk
        bcc mc_p
        stx xs
        lax (sp),y              ; its code: nothing there after all (sky, the ground's)?
        beq mc_g
        cpx #GCODE0
        bcs mc_g
        lda COV,x               ; the one that covers more of the cell keeps it, touched
        sta cov1
        ldx xs
cu7     lda U0 + 2,x
        beq mc_x                ; this one's is empty: nothing changes
        tax
        lda COV,x
        clc
        adc cov1
        cmp #MEET
        bcs mc_m
        lda COV,x
        cmp cov1
        bcc +
mc_t    lda TOUCH,x             ; this one
        sta (sp),y
        ldx xs
        jmp mc_c
+       lda (sp),y              ; the lower one
        tax
        lda TOUCH,x
mc_k    sta (sp),y
        ldx xs
mc_x    inx
        iny
        rts
        ; they meet in the cell, or overlap: this one's line (code X) is the border
mc_m    lda COV,x
        cmp #HALF               ; of both, the cell to the side that has more of it
        bcs mc_t
        lda COMP,x
        bne mc_k                ; always
mc_g    ldx xs
mc_p    lda (bp),y
        beq cu8
        jsr gselect
        jmp +
cu8     lda U0 + 2,x
+       sta (sp),y
mc_c    lda (cp),y
        cmp bcol
        beq +
        jsr qadd
+       inx
        iny
        rts

USITES  = [bu0, bu1, gsu, cu0, cu1, cu2, cu3, cu4, cu5, cu6, cu7, cu8] .. UHIST
UHIST   = [h0u0, h0u1, h0u2, h0u3, h0u4, h0u5, h0u6, h1u0, h1u1, h1u2, h1u3, h1u4, h1u5, h1u6] .. UHIST2
UHIST2  = [h2u0, h2u1, h2u2, h2u3, h2u4, h2u5, h2u6, h3u0, h3u1, h3u2, h3u3, h3u4, h3u5, h3u6]

        .if TEST
; the composed screen against screens.bin (Fletcher-16 mod 256), ep on
check   lda #0
        sta f1
        sta f2
        sta ck
        lda scrh
        sta ck + 1
        ldx #3                  ; three pages, then 232 bytes
        ldy #0
ck_p    lda (ck),y
        clc
        adc f1
        sta f1
        clc
        adc f2
        sta f2
        iny
        bne ck_p
        inc ck + 1
        dex
        bne ck_p
-       lda (ck),y
        clc
        adc f1
        sta f1
        clc
        adc f2
        sta f2
        iny
        cpy #232
        bne -
        ldy #0
        lda f1
        cmp (ep),y
        bne +
        iny
        lda f2
        cmp (ep),y
        beq ++
+       inc RES + 1
        bne +
        inc RES + 2
+       lda ep
        clc
        adc #2
        sta ep
        bcc +
        inc ep + 1
+       rts
        .endif

; ---- the cluster ----
R81     = 1 << WF_1581 | WF_KV_X2  ; the kernels' 2-bit exchange: wf_kernel sets wf_xdeb
ksrec   .macro                  ; an image: from, bytes, for the roles
        .byte R81
        .word \1, \2
        .byte \3
        .endmacro
        .if CHAIN               ; in pieces: below
kset    .byte WF_KSET_ROLES | 12
        #ksrec physka, PIECEA, 1 << ROLE_P0 | 1 << ROLE_P1
        #ksrec physkb, PIECEB, 1 << ROLE_P0 | 1 << ROLE_P1
        #ksrec physkc, physkc_end - physkc, 1 << ROLE_P0 | 1 << ROLE_P1
        #ksrec ptab1a, PIECED, 1 << ROLE_P1
        #ksrec ptab1b, ptab1b_end - ptab1b, 1 << ROLE_P1
        .else
kset    .byte WF_KSET_ROLES | 9
        #ksrec physk, physk_end - physk, 1 << ROLE_P0 | 1 << ROLE_P1
        #ksrec ptab1, ptab1_end - ptab1, 1 << ROLE_P1
        .endif
        .byte R81
        .word ptab0, ptab0_end - ptab0
        .byte 1 << ROLE_P0
        .byte R81
        .word pslot0, pslot0_end - pslot0
        .byte 1 << ROLE_P0
        .byte R81
        .word pslot1, pslot1_end - pslot1
        .byte 1 << ROLE_P1
        .byte R81
        .word pq1r0, pq1r0_end - pq1r0
        .byte 1 << ROLE_P0
        .byte R81
        .word pq1r1, pq1r1_end - pq1r1
        .byte 1 << ROLE_P1
        .byte R81
        .word rendk, rendk_end - rendk
        .byte 1 << WF_ROLE_RENDER
        .byte R81
        .word rtab, rtab_end - rtab
        .byte 1 << WF_ROLE_RENDER
job     .byte 2, UBYTES, 2, WF_LOCKSTEP, WF_LINEAR
        .word UBANK
        .byte 40, 0, WF_RANGES, 0, WF_JF_IDLE | WF_JF_Q1 | WF_JF_Q1L | WF_JF_ROLES | WF_JF_VARLEN
        .byte 1 << WF_ROLE_RENDER  ; +12: the units go to the renderers
        .word 0
fblock  .word 0
        .byte 0, 0

; ---- the gather's own loops (wf_xloop, wulf64/docs/c64-api.md): unit u's n bytes (after its
; length, which the resident receives) to its page's end, unrolled with absolute stores (52 cycles a
; byte against the eor loop's 61; 50 with the bus key): wulf64/include/wfxloop.inc with XL_RIGHT
; (each unit's routine entered at byte XLN - n) and XL_MAP (its bytes' places: XLMAP). xl_make (its
; section, below) writes them at setup into memory the kernels' images left (the drawing kernel's,
; the small tables, the setup part's, KDATA), regions chained by jmp ----
xlb     .block                  ; its wf_bgcall is xhook, not the framework's feature
wf_bgcall = xhook
XL_HOOK = 1
XL_N    = 2
XL_DEST = [UBANK, UBANK + UBYTES]
XL_MAX  = [XLN, XLN]
XL_VARLEN = 1
XL_RIGHT = 1
XL_MAP  = 1
XL_MAPB = [U0, U1]
XL_MAPT = [XLMAP, XLMAP]
; the kernels' images, free once uploaded; the setup part's, once installed: wulf64/docs/c64-api.md
XL_REG  = [rendk, ptab0, WF_SETUP, KDATA]
XL_REGE = [rtab_end, ptab0_end, WF_RESIDENT, $fffa]
XL_TAB  = XLTAB
XL_TW   = XLN + 1
XL_ZP   = xmd
; nops before each byte's first read (margin; x64sc runs exact with 0)
XL_NOP  = 1
XL_FAST = 0
XL_MAKESEC = 1
        .include "wfxloop.inc"
        .endblock
xl_ent  = xlb.xl_ent
        .section xl_makesec
; xhook: before each byte of the loops: the picture comes up once the third region is in its last
; page: the next one is KDATA
xhook   lda xmd + 1
        cmp #>(WF_RESIDENT - 1)
        bne +
        lda #$60                ; once
        sta xhook
        jmp picture
+       rts
        .send xl_makesec
        .if TRAP
jl_ent  ldx wf_xlen             ; the length checked first: 1 to XLN
        beq xl_bad
        cpx #XLN + 1
        bcs xl_bad
        jmp xl_ent
        .else
jl_ent  = xl_ent
        .endif
        .if TRAP
xl_bad  stx RES + 48
        lda #2
trapx   sei
        sta RES + 50
        lda #$50
        sta RES + 5
        lda #$ee
        sta RES
-       inc $d020
        jmp -
        .endif

; crater: the picture without the jellies: colour RAM, the three screens
craterc .segment
crater
        ; the colours: a band of columns for each blob, about where it starts (then the first
        ; pictures' queues are short)
        lda #24
        sta t1
-       ldx t1
        lda ROWL,x
        sta cp
        sta sp
        lda ROWH,x
        clc
        adc #>CSH
        sta cp + 1
        lda ROWH,x
        clc
        adc #>CRAM
        sta sp + 1
        ldy #ROWY + 39
-       lda CBAND - ROWY,y
        sta (cp),y
        sta (sp),y
        dey
        cpy #ROWY - 1
        bne -
        dec t1
        bpl --
        jsr vo_cells
        ldx #0
-
        lda BG,x
        sta SCR0,x
        sta SCR1,x
        lda BG + $100,x
        sta SCR0 + $100,x
        sta SCR1 + $100,x
        lda BG + $200,x
        sta SCR0 + $200,x
        sta SCR1 + $200,x
        lda BG + $300,x
        sta SCR0 + $300,x
        sta SCR1 + $300,x
        inx
        bne -
        ldx #0
-       lda BG,x
        sta SCR2,x
        lda BG + $100,x
        sta SCR2 + $100,x
        lda BG + $200,x
        sta SCR2 + $200,x
        lda BG + $300,x
        sta SCR2 + $300,x
        inx
        bne -
        rts
; its colours and mode
cr_vic  lda #$02                ; SCR0, the charset at $c800
        sta $d018
        lda #$d8                ; multicolour
        sta $d016
        lda #0                  ; the outline
        sta $d022
        sta $d020
        lda #GROUNDC            ; the ground (its characters' body: bit pair 2)
        sta $d023
        rts
        .endsegment
        .if !CHAIN
        #craterc
        .endif

        .dsection vcs
rendk   .binary "rendk.bin"
rendk_end
rtab    .binary "rtab.bin"
rtab_end
        .cerror CHAIN && rtab_end > $4500, "the renderer's record runs into the exit"
        .if TEST
partab  .binary "sticks.bin"
expect  .binary "screens.bin"
        .endif
        .cerror * > PSTART, "the program runs into the physics' start data"

        * = $0810               ; after the stub
ptab0   .binary "ptab0.bin"
ptab0_end
        .cerror * > $0d3a, format("the tables run into the tune's player: $%04x", *)
        ; the tune, its player's code (player.s) in it, before it ($0d3a on) and after RSB
        * = SID_LOAD
        .binary TUNE
        #tunemore
        * = PSTART              ; the physics' start data, before the setup part
pslot0  .binary "pslot0.bin"
pslot0_end
pslot1  .binary "pslot1.bin"
pslot1_end
pq1r0   .binary "pq1r0.bin"
pq1r0_end
pq1r1   .binary "pq1r1.bin"
pq1r1_end
        .cerror * > WF_SETUP, "the physics' start data run into the setup part"
        ; the teaser stays until the drives have their kernels: nothing goes to $d000 on. The
        ; physics
        .if CHAIN
; kernel and its second table load where there is nothing until setup, each piece with its
PIECEA  = $0800
PIECEB  = $0702                 ; address before it
PIECED  = $0420
BGFREE  = 240
HELDAT  = $d200
        * = SCR0
physka  .binary "physk.bin", 0, PIECEA
        * = WF_RESIDENT - PIECEB  ; after the setup part
physkb  .word binary("physk.bin", 0, 1)[0] + 256 * binary("physk.bin", 1, 1)[0] + PIECEA - 2
        .binary "physk.bin", PIECEA, PIECEB - 2
        * = U0
physkc  .word binary("physk.bin", 0, 1)[0] + 256 * binary("physk.bin", 1, 1)[0] + PIECEA + PIECEB - 4
        .binary "physk.bin", PIECEA + PIECEB - 2
physkc_end
        .cerror * > HTAB, "the physics kernel runs into the tables"
        * = CSH + $0400 - PIECED
ptab1a  .binary "ptab1.bin", 0, PIECED
        * = BG                  ; the background's first rows are empty: 0 again before setup
ptab1b  .word binary("ptab1.bin", 0, 1)[0] + 256 * binary("ptab1.bin", 1, 1)[0] + PIECED - 2
        .binary "ptab1.bin", PIECED
ptab1b_end
        .cerror * > BG + BGFREE, "the physics' second table runs into the background"
        .else
        * = KDATA
physk   .binary "physk.bin"
physk_end
ptab1   .binary "ptab1.bin"
ptab1_end
        .cerror * > $fffa, "the kernel data run into the vectors"
        .endif

; the two Wulf64 parts, at the addresses they were built for
        * = WF_SETUP
        .binary SETUPPRG, 2
        .cerror CHAIN && * > WF_RESIDENT - PIECEB, "the setup part runs into the physics kernel"
        * = WF_RESIDENT
        .binary RESPRG, 2
        .cerror * > $8138, format("the resident part runs into the volcano's tables: $%04x", *)
sigjsr  = binary(RESPRG, 2 + WF_SIGNAL - WF_RESIDENT, 3)
        .cerror sigjsr[0] != $20 || sigjsr[1] + 256 * sigjsr[2] != WF_XSIGNAL, "no jsr x_signal at WF_SIGNAL"
        ; wf_frame's signal to the drives: when no change of the sky's colour is near
        * = WF_SIGNAL + 1
        .word xsig
        * = $8138
        .dsection vcc           ; volcano.s
        .cerror * > U0, format("the volcano's tables run into the units: $%04x", *)
        * = XLTAB + 4 * (XLN + 1)  ; after the loops' places
        .dsection vcf           ; volcano.s
        .cerror * > HTAB, format("the gags run into the handlers' entries: $%04x", *)
        * = HTAB                ; by a record's shape (body << 4 | before - 1 << 2 | after - 1)
hent    .segment                ; the entries of handler \1's edges and body (\2: its number)
\1el    .byte [<\1l1, <\1l2, <\1l3, <\1l1][(range(256) >> 2) & 3]
\1ef    .byte <(\1fb - ((range(256) >> 4) - 1) * BODYSZ[\2])
\1er    .byte [<\1r1, <\1r2, <\1r3, <\1r1][range(256) & 3]
        .endsegment
        #hent h0, 0
        #hent h1, 1
        #hent h2, 2
        #hent h3, 3
        ; RSH, RSB: volcano.s vl_make
        * = RSB                 ; volcano.s: until then its code for LOWRAM
        .logical LOWRAM
        .dsection vcl
        .cerror * > LOWRAM + 256, format("the volcano's code for low RAM is too long: $%04x", *)
        .endlogical
        * = RSE
        .byte <(rrow + 5 * (40 - ((range(256) >> 2) <? 40)))
        * = TOUCH
        .binary "touch.bin"
        * = COV
        .binary "cov.bin"
        * = T4
        .byte (range(256) >> 4) & 3
        .byte range(256) >> 6
        .byte ((range(256) >> 2) & 3) + 1
        * = TD
        .byte range(LISTC) % 5 - 2 + 40, range(LISTMSK - LISTC) - 20 + 40
        * = TD + GCODE0         ; by the ground's code its row: its page, its codes
gs_pg   .byte >(COMP + GSAT)
        .cerror * > TRR, "the grounds' rows run into TRR"
        * = TRR
        .byte range(LISTC) / 15 % 3
        .fill LISTMSK - LISTC, 0
        * = TRR + GCODE0
gs_lo   .byte GSLO
        .cerror * > TV, "the grounds' rows run into TV"
        * = TV
        .byte <rowv + (range(LISTC) / 45 * 3 + range(LISTC) / 5 % 3) * 2
        .fill LISTMSK - LISTC, <(rowv + 24)
        * = TV + GCODE0
gs_hi   .byte GSHI
        .cerror * > RSB, "the grounds' rows run into RSB"
        * = COMP
        .binary "comp.bin"
        .cerror * != GROWS, "COMP: not GSELN bytes"
        .binary "gsel.bin"
        .cerror * != COMP + GSEND || (<COMP) != 0, "GROWS: not gsel.inc's bytes"
        .cerror * > (CHAIN ? ptab1a : CSH), format("GROWS runs into CSH: $%04x", *)
        .if CHAIN               ; ptab1b lies there until the drives have it
        .cerror binary("bg.bin", 0, BGFREE) != x"00" x BGFREE, "the background's first rows are not empty"
        * = BG + BGFREE
        .binary "bg.bin", BGFREE
        .else
        * = BG
        .binary "bg.bin"
        .endif
        * = CHARSET
        .binary "chars.bin"
        * = VLOAD
        .binary "vsprites.bin"
        .cerror * > Q1 + QPAGES * $100, "the volcano's sprites run out of the colour queues"
        .include "volcano.s"

        .if CHAIN
; ---- the demo's chain (NEXTLDR): the exit (space) and their data, where nothing else
; goes (after the renderer's tables, before the setup part) ----
        * = $4500
        #craterc
ldr8    .binary LDR81BIN        ; the framework's loader: drive 8's program, the C64 side
ldr8_end
ldrc    .binary LDRPRG, 2
XTRAMP  = $0780                 ; after the loader's C64 side at LDR_AT
; xcheck: C = 1 when the part is over: the stick in port 2 still for IDLEN composes (idle.inc; the
; count in xc_cnt), space, or 1 at RES + 30 (the tests' space); but first the volcano erupts
xc_cnt  .word 0
xc_out  .byte 0
xcheck  lda xc_out
        beq +
        lda vert
        cmp #VOVER
        rts
+       #idle IDLEN, xc_cnt
        bcs xc_yes
        lda #$7f
        sta $dc00
        lda $dc01
        and #$10
        beq xc_yes
        lda RES + 30
        cmp #1
        beq xc_yes
        clc
        rts
xc_yes  lda #1
        sta xc_out
        ldx vert                ; it erupts already: when it is done
        bne +
        sta vert
+       clc
        rts
; exit (space, $01 at $35): drives 9-11 to the boot receiver, drive 8 into the loader, the tune on
; from the exit's interrupt, the screen off; the trampoline loads the next part's script, which
; loads its pieces; drive 8 parks as the others
exit    ldx #<ldr8d
        ldy #>ldr8d
        jsr wf_park             ; this part's interrupts play on meanwhile
        ; the eyes too: the loader goes to the screen; the script shows a teaser
        #xm_black
        .if MUSIC
        #xm_switch
        .endif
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
        ldx #<lt_rq
        ldy #>lt_rq
        jsr LDR_AT              ; the script
        jsr NEXTSCRIPT          ; $01 at $35: the unpacker reads back what it wrote
        jsr LDR_AT + 3          ; drive 8 parks
        lda #WF_PARKMARK8
        sta WF_PARKFLAG
        lda #$37
        sta $01
        .if MUSIC
        ; the exit's interrupt runs on into the next part's start, which uses CIA 2
        lda #XM_ON
        sta XM_FREE
        .endif
        jmp NEXTGO
lt_rq   .byte LDSCRIPT_T, LDSCRIPT_S
        .word LDSCRIPT_N, NEXTSCRIPT
        .cerror * > $0800, "the trampoline runs into the next part"
        .endlogical
lt_end
XM_PLAY = SID_PLAY
XM_CALLS = SID_CALLS
XM_BANK = $37
        .include "../demo/xmusic.inc"
        #xm_image
        .cerror * > PSTART, "the chain's exit runs into the physics' start data"
        .endif

; ---- the row handlers, after CSH ----
        * = $a800
        #rowhnd h0, 0
        #rowhnd h1, 1
        #rowhnd h2, 2
        #rowhnd h3, 3
        .align 32
rowv    .word h0h, h0h1, h0h2, h1h, h1h1, h1h2, h2h, h2h1, h2h2, h3h, h3h1, h3h2, li
ROWY    = 16 + 40               ; the pointers of a blob from row r: column 0 of row r at + ROWY
ROWL    .byte <(40 * range(25) - ROWY)
ROWH    .char (40 * range(25) - ROWY) >> 8
        .dsection vca           ; volcano.s
        .dsection vcd           ; volcano.s
        .if (<*) < GCODE0
        * = (* & $ff00) + GCODE0
        .endif
gs_at   .byte (GSAT - GSLO) & 255  ; by the ground's code: its row's place, less its first code
        .cerror * > BG, format("the row handlers and the volcano run into BG: $%04x", *)

; ---- at the end of memory left free: rrow (page aligned), xl_make and its map (setup only) ----
        * = Q1 + QPAGES * $100  ; after the colour queues: $ba00
rrow    .rept 40                ; rest: a run's cells from Y on, background to screen
        lda (bp),y
        sta (sp),y
        iny
        .endrept
        jmp rs_n
        .cerror (>rrow) != (>(* - 1)), "rrow crosses a page"
XLMAP   .byte range(256 - XLN, 256)  ; a unit's most bytes: to its page's end
        .dsection vcb
        .cerror * > $be00, format("the volcano runs into xl_make: $%04x", *)
        * = $be00
VLINE                           ; volcano.s vl_make: 234 bytes, over xl_make when it is done
        .dsection xl_makesec    ; wfxloop.inc's xl_make: run once at setup
        .cerror * > $c000, "xl_make runs into the screens"
