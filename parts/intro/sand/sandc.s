; parts/intro/sand/sandc.s - the sand dissolver, the C64's side. The text on the screen at RUN
; glows, turns to gold and crumbles into grains of 2 x 2 pixels that fall, slide down a funnel and
; pour into the slot of a 1581 drawn in the bottom border; drive 8 moves them (sandk.s, Wulf64
; stream mode) and this side replays its bytes on a hires bitmap (model.py's replay()). Then the
; packed DRIVE BY intro, staged at STAGE since the LOAD, goes back to $0801 and starts: no other
; disk access.
;
; Memory: the resident at $1000, the setup part at $4000 (dead after wf_install: the grains, the
; step's bytes and the tables go there), the kernel set at $5000 (dead after wf_kernel: the text
; cells' blank flags), the sprites at $5800, the bitmap's colours at $5c00, the bitmap at $6000 (VIC
; bank 1), the packed intro at STAGE-$fff7 (STAGE: $8000, or as low as $7f40 if the intro needs it,
; its byte at $7fff then put back at the hand-off). The KERNAL is out while the picture runs.
;
; SANDTEST: no intro; the first grains are kept at $8000 (x) and $8600 (y), the step stops after
; STOPAT steps (0: at the end); RES: +0 $aa done or $ee failed, +1 the error, +2 steps (word), +4
; the grains (word), +6 eaten (word), +8 PAL frames (word).

        .include "wulf64.inc"

        .weak
SANDTEST = 0
STOPAT  = 0
DBGSTOP = 0
INTROPRG = ""
INTROLEN = 0
STAGE   = $8000
HOLE    = 0                     ; STAGE below $8000: the packed intro's byte at $7fff, build.py
K_HDR   = $0c09
K_GX    = $0c0c
K_GY    = $11e9
K_MAXG  = 1450
LEDW    = 8
LEDX    = 3
DX      = 72
DY      = 252
RES_END = $4000
        .endweak

DIE     = 56                    ; the codes (model.py)
STAY    = 57
LONG    = 58
SEEK    = 59
END     = 60                    ; the replay's own: after a step's last byte
W       = 160
H       = 100
        .weak
PACE    = 2                     ; a step at most every PACE PAL frames
NODRAW  = 0                     ; tests: the moves counted, not drawn
        .endweak
NQUIET  = 150                   ; steps without a move: the end (grains that cannot reach the slot)
MAXSTEP = 1500
SAND    = 7                     ; the grains' colour; on a yellow screen SAND2
SAND2   = 8
; the drive LED: dark, light green while it eats (as the NUFLIX picture's drives: the green lamp the
; busy one, the red power)
LEDOFF  = $0b
LEDON   = $0d
CASE    = $0f                   ; the drive: light grey, grey details, the slot black, power red
DETAIL  = $0c
SLOT    = $00
POWER   = $02

SCR0    = $0400                 ; the text at RUN
GXC     = $4000                 ; the grains' columns
GYC     = $4600                 ; their rows ($ff: eaten)
        .cerror (<GXC) | (<GYC)
DEST    = $4c00                 ; two steps' blocks, BLOCK bytes a node (n, then n): $4c00, $5000
BLOCK   = 160                   ; model.py MAXB
; a grain column's offset in its row, its pixel pair's mask (after wf_kernel)
COLL    = $5400
COLH    = COLL + W
CMK      = COLL + 2 * W
ROWL    = COLL + 3 * W          ; a grain row's first bitmap byte
ROWH    = ROWL + H
; a grain's shape by its index (low byte): the top row's pixels, the bottom row's
SHT     = $5a00
SHB     = $5b00
LFL     = $4bac                 ; per text line its first grain
LFH     = LFL + 25
GLOWS   = $5180                 ; 25: per text line 0 or 1 + its glow's step
BLANK   = $5000                 ; per text cell: 0 no ink (after wf_kernel, before the steps)
PICT    = DEST + BLOCK
KIMG    = $5000
PICT2   = $56a8                 ; after the kernel set, then the tables ROWH ends
SPR     = $5800
VSCR    = $5c00
BITMAP  = $6000
; the drive's sprites while the intro unpacks (the text's screen; their pointers at $07f8)
SPR2    = $0400
CHAINAT = $0600                 ; the hand-off's copy loop (after them)
RES     = $03b0
TGX     = $8000                 ; (SANDTEST) the first grains
TGY     = $8600

; zero page
p       = $02                   ; 2: a bitmap byte
gp      = $04                   ; 2: the grain's column (GXC + i)
gq      = $06                   ; 2: its row (GYC + i)
cx      = $08
cy      = $09
code    = $0a
q       = $0b
ink     = $0c
bg      = $0d
bord    = $0e
ng      = $0f                   ; 2: the grains
eaten   = $11                   ; 2
frame   = $13                   ; 2: the frame block (the frame number, no parameters)
ticks   = $15                   ; 2: PAL frames
tlast   = $17
ate     = $18
steps   = $19                   ; 2
quiet   = $1b
tmp     = $1c
nend    = $1d
src     = $1e                   ; 2
dst     = $20                   ; 2
csel    = $22                   ; the character set's page offset ($08: lower case)
irqst   = $23
bp      = $24                   ; 2: BLANK's row
cp      = $26                   ; 2: a glyph
cnt     = $28                   ; 2
ox      = $2a                   ; the grain (replay)
oy      = $2b
m       = $2c
bufp    = $2e                   ; the step being replayed: DEST + $400 bufp
p2      = $31                   ; 2: the new cell's bitmap byte
nrel    = $33                   ; 2: the grains let go
line    = $35                   ; the next text line to glow ($ff: none)
kk      = $36                   ; mkgrains: the place in the line
nt      = $37                   ; its entry in NOISE
ntend   = $38
tl      = $39                   ; its text line
gold    = $3a

        * = $0801
        .word +, 2026
        .null $9e, format("%d", start)
+       .word 0

        * = $0810
start   sei
        cld
        ldx #$ff
        txs
        lda #$37
        sta $01
        lda #0
        ldx #9
-       sta RES,x
        dex
        bpl -
        sta ticks
        sta ticks + 1
        sta steps
        sta steps + 1
        sta eaten
        sta eaten + 1
        sta quiet
        lda $d021               ; the screen's colours
        and #15
        sta bg
        lda $d020
        and #15
        sta bord
        lda $0286
        and #15
        sta ink
        lda $d018               ; bit 1: the lower case set, at $d800
        and #2
        asl a
        asl a
        sta csel
        cli
        jsr wf_detect
        jsr wf_install
        bcc +
        jmp nodrive
+       lda #WF_T_EOR
        sta wf_timing
        ; drive 8, the one with the disk, is node 0 and computes; drives switched on beside it run
        ; an idle unit each: a stream job needs one per node
        lda #WF_D8_ALWAYS
        jsr wf_wake
        sta job
        cmp #1
        bcs +
        jmp fail1
+
        ldx #<kset
        ldy #>kset
        jsr wf_kernel
        bcc +
        jmp fail
+
        .if DBGSTOP
        lda #$cc
        sta RES
-       jmp -
        .endif
        sei
        jsr tabinit
        jsr mkbitmap
        jsr funnel
        jsr mkgrains
        jsr colours
        jsr shapes
        cli
        lda ng
        ora ng + 1
        bne +
        jmp quit
+       lda ng
        sta bc_gx + 4
        sta bc_gy + 4
        lda ng + 1
        sta bc_gx + 5
        sta bc_gy + 5
        .if SANDTEST
        jsr keep
        .endif
        ldx #<bc_hdr
        ldy #>bc_hdr
        jsr wf_bcast
        bcs fail
        ldx #<bc_gx
        ldy #>bc_gx
        jsr wf_bcast
        bcs fail
        ldx #<bc_gy
        ldy #>bc_gy
        jsr wf_bcast
        bcs fail
        ldx #<job
        ldy #>job
        jsr wf_job
        bcs fail
        jsr show
        lda #0
        sta frame
        sta frame + 1
        sta bufp
        ldx #<frame
        ldy #>frame
        jsr wf_frame
        bcs fail
        ldx #<DEST              ; step 0 into the first buffer
        ldy #>DEST
        jsr wf_dest
        bcs fail
        inc frame
        ldx #<frame
        ldy #>frame
        jsr wf_stream_next
        bcs fail
        jsr wf_wait
        lda ticks
        sta tlast
        jmp loop

fail1   lda #$ff
fail    sta RES + 1
        lda #$ee
        sta RES
        jsr hide
        jsr wf_uninstall
        jmp chain
nodrive sta RES + 1
        lda #$ee
        sta RES
        jmp chain

; ---- the steps: the next step's gather starts, then this one's replay (the drive works on the next
; one just as long), then the gather ----
loop    ldx #<DEST              ; the next step into the other buffer
        lda bufp
        eor #1
        asl a
        asl a
        adc #>DEST
        tay
        jsr wf_dest
        bcs fail
        inc frame
        bne +
        inc frame + 1
+       ldx #<frame
        ldy #>frame
        jsr wf_stream_next
        bcs fail
-       sec                     ; this step's slot
        lda ticks
        sbc tlast
        cmp #PACE
        bcc -
        lda ticks
        sta tlast
        jsr replay
        lda #LEDOFF             ; the drive LED: lit while it eats
        ldx ate
        beq +
        lda #LEDON
+       sta $d027
        jsr wf_wait
        inc steps
        bne +
        inc steps + 1
+       .if STOPAT
        lda steps
        cmp #<STOPAT
        bne +
        lda steps + 1
        cmp #>STOPAT
        beq done
+
        .endif
        lda eaten               ; all in the drive?
        cmp ng
        bne +
        lda eaten + 1
        cmp ng + 1
        beq done
+       jsr glow
        lda nend                ; no move for NQUIET steps, or MAXSTEP steps: the end
        beq +
        lda #0
        sta quiet
        beq ++
+       inc quiet
        lda quiet
        cmp #NQUIET
        beq done
+       lda steps + 1
        cmp #>MAXSTEP
        bne +
        lda steps
        cmp #<MAXSTEP
        beq done
+       lda bufp
        eor #1
        sta bufp
        jmp loop

done    ldx #<DEST              ; drain: the pending step is not shown
        ldy #>DEST
        jsr wf_dest
        ldx #0
        ldy #0
        jsr wf_stream_next
        jsr wf_wait
        lda #LEDOFF
        sta $d027
        lda steps
        sta RES + 2
        lda steps + 1
        sta RES + 3
        lda ng
        sta RES + 4
        lda ng + 1
        sta RES + 5
        lda eaten
        sta RES + 6
        lda eaten + 1
        sta RES + 7
        lda ticks
        sta RES + 8
        lda ticks + 1
        sta RES + 9
        .if SANDTEST
        lda #$aa
        sta RES
-       jmp -
        .endif
        ldx #25                 ; the empty funnel for half a second
-       lda ticks
-       cmp ticks
        beq -
        dex
        bne --
quit    jsr lift
        jsr wf_uninstall
        jmp chain

; ---- replay: a step's bytes (DEST + $400 bufp: node 0's block) on the bitmap (model.py's
; replay()); ate: a grain went into the drive. X: the grain's index in
; its page (the pages' high bytes patched in rx1 .. ry3: page). A grain cell's two bytes:
; (p),y and the next, p = its row's base (+ 256 for the right half), y = COLL; a grain has its own
; shape (SHT, SHB: most lack a pixel or two). An end mark after the bytes stops it ----
replay  lda #0
        sta ate
        lda bufp
        asl a
        asl a
        adc #>DEST
        sta rp_n + 2
        sta rp_e + 2
        sta rp_b + 2
        sta rp_c + 2
        sta rp_s1 + 2
        sta rp_s2 + 2
        lda #1
        sta rp_b + 1
rp_n    ldx DEST                ; the bytes
        stx nend
        lda #END
rp_e    sta DEST + 1,x
        bne rp_b                ; they start with a SEEK
rp_sk   cmp #$c0                ; skip (bits 7-6): 1 to 3 grains that rest first
        bcs rp_s3
        cmp #$80
        bcs rp_s2_
        inx
        bne rp_s0
        jsr pgup
rp_s0   and #63
        jmp rp_cd
rp_s3   inx
        bne rp_s2_
        jsr pgup
rp_s2_  inx
        bne +
        jsr pgup
+       inx
        bne rp_s0
        jsr pgup
        jmp rp_s0
rp_1    inx                     ; STAY: one grain rests
        bne rp_b
        jsr pgup
rp_b    lda DEST + 1            ; the next byte
        inc rp_b + 1
        cmp #$40
        bcs rp_sk
rp_cd   cmp #8
        bcs rp_gen
; a fall by A rows: the same column
ry1     adc GYC,x               ; C clear
ry2     ldy GYC,x
ry3     sta GYC,x
        sta oy
        lda ROWL,y
        sta p
        lda ROWH,y
        sta p + 1
        ldy oy
        lda ROWL,y
        sta p2
        lda ROWH,y
        sta p2 + 1
rx1     ldy GXC,x
        bpl +                   ; columns 128 on: the right part of the row
        inc p + 1
        inc p2 + 1
+       lda CMK,y
        sta m
        lda COLL,y
        tay
        lda (p),y               ; the old cell clear
        ora m
        eor m
        sta (p),y
        iny
        lda (p),y
        ora m
        eor m
        sta (p),y
rp_set  lda m                   ; the new one
        and SHB,x
        ora (p2),y
        sta (p2),y
        dey
        lda m
        and SHT,x
        ora (p2),y
        sta (p2),y
        inx
        bne rp_b
        jsr pgup
        jmp rp_b
; a move to the side: 8 + 8 dy + k; or into the drive, or no move
rp_gen  cmp #DIE
        bcc +
        jmp rp_oth
+
        sta code
ry4     ldy GYC,x
        lda ROWL,y
        sta p
        lda ROWH,y
        sta p + 1
rx2     ldy GXC,x
        bpl +
        inc p + 1
+       sty ox
        lda CMK,y
        sta m
        lda COLL,y
        tay
        lda (p),y               ; the old cell clear
        ora m
        eor m
        sta (p),y
        iny
        lda (p),y
        ora m
        eor m
        sta (p),y
        ldy code
        lda dxt - 8,y
        clc
        adc ox
rx3     sta GXC,x
        sta ox
        lda dyt - 8,y
        clc
ry5     adc GYC,x
ry6     sta GYC,x
        tay
        lda ROWL,y
        sta p2
        lda ROWH,y
        sta p2 + 1
        ldy ox
        bpl +
        inc p2 + 1
+       lda CMK,y
        sta m
        lda COLL,y
        tay
        iny
        jmp rp_set
rp_die                          ; into the drive (from the bottom row: a left column)
ry8     ldy GYC,x
        lda ROWL,y
        sta p
        lda ROWH,y
        sta p + 1
rx4     ldy GXC,x
        lda CMK,y
        sta m
        lda COLL,y
        tay
        lda (p),y
        ora m
        eor m
        sta (p),y
        iny
        lda (p),y
        ora m
        eor m
        sta (p),y
        lda #$ff
ry7     sta GYC,x
        sta ate
        inc eaten
        bne +
        inc eaten + 1
+       inx
        bne +
        jsr pgup
+       jmp rp_b
rp_oth  beq rp_die
        cmp #STAY
        bne +
        jmp rp_1
+
        ldy rp_b + 1            ; the next byte
        cmp #SEEK
        beq rp_seek
        bcs rp_end
        inc rp_b + 1            ; LONG: so many grains rest
        txa
        clc
rp_c    adc DEST,y
        tax
        bcc +
        jsr pgup
+       jmp rp_b
rp_seek                         ; SEEK: on from the grain of the next two bytes
rp_s1   ldx DEST,y
        iny
rp_s2   lda DEST,y
        iny
        sty rp_b + 1
        jsr page
        jmp rp_b
rp_end  stx nrel                ; the end: nrel = the grain after the last one that moved
        lda ry1 + 2
        sec
        sbc #>GYC
        sta nrel + 1
        rts
; page: the grains' page A (0-5); pgup: the next one. X, Y kept
pgup    pha
        lda ry1 + 2
        sec
        sbc #>GYC - 1
        jsr page
        pla
        rts
page    clc
        adc #>GXC
        sta rx1 + 2
        sta rx2 + 2
        sta rx3 + 2
        sta rx4 + 2
        adc #>GYC - GXC
        sta ry1 + 2
        sta ry2 + 2
        sta ry3 + 2
        sta ry4 + 2
        sta ry5 + 2
        sta ry6 + 2
        sta ry7 + 2
        sta ry8 + 2
        rts

dxt     .char [-4, -3, -2, -1, 1, 2, 3, 4] x 6
dyt     .byte range(48) / 8

        .if SANDTEST
keep    ldx #0                  ; the first grains, for the test
-       lda GXC,x
        sta TGX,x
        lda GXC + $100,x
        sta TGX + $100,x
        lda GXC + $200,x
        sta TGX + $200,x
        lda GXC + $300,x
        sta TGX + $300,x
        lda GXC + $400,x
        sta TGX + $400,x
        lda GXC + $500,x
        sta TGX + $500,x
        lda GYC,x
        sta TGY,x
        lda GYC + $100,x
        sta TGY + $100,x
        lda GYC + $200,x
        sta TGY + $200,x
        lda GYC + $300,x
        sta TGY + $300,x
        lda GYC + $400,x
        sta TGY + $400,x
        lda GYC + $500,x
        sta TGY + $500,x
        inx
        bne -
        rts
        .endif

; ---- show: the bitmap (VIC bank 1), the drive's sprites in the opened bottom border, the raster
; interrupt; the KERNAL out ----
show    sei
        lda #$7f
        sta $dc0d
        lda $dc0d
        lda #$35
        sta $01
        lda #<irq
        sta $fffe
        lda #>irq
        sta $ffff
        lda #<nmi
        sta $fffa
        lda #>nmi
        sta $fffb
        ldx #7
-       lda sptr,x
        sta VSCR + $3f8,x
        dex
        bpl -
        ldx #14
-       lda spx,x
        sta $d000,x
        lda #DY
        sta $d001,x
        dex
        dex
        bpl -
        lda #0
        sta $d010
        sta $d01d
        sta $d01b
        lda #$ff
        sta $d01c
        sta $d017
        lda #SLOT
        sta $d025
        lda #DETAIL
        sta $d026
        lda #LEDOFF
        sta $d027
        lda #CASE
        ldx #6
-       sta $d028,x
        dex
        bpl -
        lda #251                ; all of it below the picture: the next one is whole
-       cmp $d012
        bne -
        lda bord
        sta $d021
        ; VIC bank 1 (the bus lines' latch bits stay 0: Krill's convention, the resident switches
        ; them with $dd02)
        lda #2
        sta $dd00
        lda #$78                ; the screen at $5c00, the bitmap at $6000
        sta $d018
        lda #$3b
        sta $d011
        lda #249
        sta $d012
        lda #0
        sta irqst
        lda #$ff
        sta $d015
        sta $d019
        lda #1
        sta $d01a
        cli
        rts

; lift: the sky goes dark and the drive, its lamp lit, glides to the middle of the screen. It stays
; there while the intro unpacks (chain) and builds its screen (../voice/voice.s v_init), with four
; of them
LIFTN   = 44                    ; pictures
MIDY    = 132                   ; the drive's line then
lift    lda #LEDON
        sta $d027
        ldx #4
        jsr lf_wait
        ; the border's light blue to the sky's, the sand on the funnel with it
        lda #$66
        jsr lf_sky
        ldx #5
        jsr lf_wait
        lda #SLOT               ; the power lamp's red comes at a fixed line: out
        sta irq1 + 1
        jsr lf_sky              ; and all of it black
        .cerror SLOT
        ldy #0
-       ldx #1
        jsr lf_wait
        lda lf_y,y
        jsr lf_put
        iny
        cpy #LIFTN
        bne -
        lda #251                ; no more interrupts (none is needed: all is black but the sprites)
-       cmp $d012
        bne -
        sei
        lda #0
        sta $d01a
        lda #$ff
        sta $d019
        lda #$7b                ; an illegal mode: black, whatever the memory holds
        sta $d011
        ; the sprites to where neither the packed intro nor its unpacker comes: SPR2, VIC
        ldx #0
-       lda SPR,x               ; bank 0, the screen at $0400
        sta SPR2,x
        lda SPR + 256,x
        sta SPR2 + 256,x
        inx
        bne -
        ldx #7
-       lda sptr,x
        clc
        adc #<(SPR2 / 64 - (SPR - $4000) / 64)
        sta SCR0 + $3f8,x
        dex
        bpl -
        lda #$15
        sta $d018
        lda #3
        sta $dd00
        lda #$37
        sta $01
        rts
lf_put  ldx #14                 ; the sprites to line A
-       sta $d001,x
        dex
        dex
        bpl -
        rts
lf_wait lda ticks               ; X pictures
-       cmp ticks
        beq -
        dex
        bne lf_wait
        rts
lf_sky  pha                     ; all cells A, the border with them, once what shows of it is over
        lda #251
-       cmp $d012
        bne -
        lda #290 - 256
-       cmp $d012
        bne -
        pla
        sta $d020
        sta $d021
        ldx #0                  ; ahead of the beam
-
        .for k in range(4)
        sta VSCR + 250 * k,x
        .next
        inx
        cpx #250
        bne -
        rts
lf_y    .byte round(DY - (DY - MIDY) * (1 - cos(3.14159265 * (range(LIFTN) + 1) / LIFTN)) / 2)

; hide: the interrupt off, the screen dark, the VIC and the KERNAL as at RUN (interrupts stay off)
hide    sei
        lda #0
        sta $d01a
        sta $d015
        lda #$ff
        sta $d019
        lda #$0b
        sta $d011
        lda #0
        sta $d020
        sta $d021
        lda #3                  ; VIC bank 0
        sta $dd00
        lda #$15
        sta $d018
        lda #$37
        sta $01
        rts

; the raster interrupt: line 249 opens the bottom border (24 rows) and, at the end of the
; picture's last line (250, in the right border), text mode: the open border then shows $d021, the
; border's colour, down to the top of the next picture; 263 the power LED's red; 49 waits for
; the right border of line 50 for the bitmap and 25 rows again
irq     pha
        lda irqst
        beq irq0
        cmp #1
        beq irq1
        ; line 49: the bitmap from the right border of line 50 (line 51 is a badline: a write there
        ; lands after cycle 12 at times, held to cycle 55, and its first pixel row flickers)
        txa
        pha
-       lda $d012
        cmp #50
        bcc -
        lda #$3b
        ldx #10                 ; the write at cycle 59-67 of line 50
-       dex
        bne -
        sta $d011
        pla
        tax
        lda #249
        sta $d012
        inc ticks
        bne +
        inc ticks + 1
+       lda #0
        sta irqst
        beq irqx
irq0    lda #$b3                ; line 249: 24 rows (bit 7: line 263 next)
        sta $d011
        lda #<263
        sta $d012
        lda #SLOT
        sta $d025
        lda $d012               ; late: at once
        cmp #250
        bcs +
        lda #250
-       cmp $d012
        bne -
        txa                     ; line 250: its end (cycle 56 on: the right border)
        pha
        ldx #9
-       dex
        bne -
        pla
        tax
        nop
+       lda #$93                ; text mode in the border
        sta $d011
        inc irqst
        bne irqx
irq1    lda #POWER              ; line 263
        sta $d025
        lda #$13                ; line 49 next
        sta $d011
        lda #49
        sta $d012
        inc irqst
irqx    lda #$ff
        sta $d019
        pla
nmi     rti

sptr    .byte (SPR - $4000) / 64 + 7, (SPR - $4000) / 64 + range(7)
spx     .byte 24 + DX + 2 * LEDX, 0, 24 + DX, 0, 48 + DX, 0, 72 + DX, 0, 96 + DX, 0, 120 + DX, 0
        .byte 144 + DX, 0, 168 + DX
        .cerror 168 + DX > 255, "the drive's sprites need the x MSB"

; ---- the hand-off: the packed intro back to $0801, its SYS 2061 (as V10's) ----
chain   .if SANDTEST
-       jmp -
        .else
        ldx #chend - chcode
-       lda chcode - 1,x
        sta CHAINAT - 1,x
        dex
        bne -
        jmp CHAINAT
chcode
        .logical CHAINAT
        sei
        lda #$34                ; the RAM under the I/O area
        sta $01
        .if STAGE < $8000
        ; the packed intro's byte at $7fff: the open border's idle byte till now
        lda #HOLE
        sta BITMAP + $1fff
        .endif
        lda #<STAGE
        sta src
        lda #>STAGE
        sta src + 1
        lda #<$0801
        sta dst
        lda #>$0801
        sta dst + 1
        ldx #>INTROLEN
        ldy #0
-       lda (src),y
        sta (dst),y
        iny
        bne -
        inc src + 1
        inc dst + 1
        dex
        bne -
-       cpy #<INTROLEN
        beq +
        lda (src),y
        sta (dst),y
        iny
        bne -
+       lda #$37
        sta $01
        jmp $080d
        .endlogical
chend
        .cerror chend - chcode > 255 || CHAINAT < SPR2 + 512
        .endif

        .cerror * > WF_RESIDENT, format("the host runs into the resident: $%04x", *)

        * = WF_RESIDENT
        .binary RESPRG, 2
        .cerror * > RES_END, "the resident image exceeds its reported end"

; ---- Wulf64 (after the resident's variables) ----
        * = RES_END             ; build.py reads wf_resident_end, including uninitialised variables
bc_hdr  .word K_HDR, ng, 2      ; the kernel's header: the grains (word)
        .byte $ff
bc_gx   .word K_GX, GXC, 0
        .byte $ff
bc_gy   .word K_GY, GYC, 0
        .byte $ff
job     .byte 1, BLOCK, 0, WF_STREAM, WF_LINEAR
        .word DEST
        .byte 0, 0, WF_RANGES, 0, WF_JF_VARLEN
        .byte 0
        .word spackage
        .word 0
spackage
        .binary STREAMBIN
        .include "sandtab.inc"
        .cerror * > WF_SETUP, format("the host's data runs into the setup part: $%04x", *)
        * = WF_SETUP
        .binary SETUPPRG, 2
        .cerror * > PICT, "the setup part runs into the picture's code"
        * = PICT
; ---- the picture ---- (between the first block of the steps' bytes and the kernel set. What runs
; once comes first: idle drives' empty blocks go into it later, a byte each at DEST + BLOCK k)
; tabinit: ROWL/ROWH (BITMAP + (y / 4) 320 + 2 (y & 3)), COLL/COLH ((x / 4) 8)
tabinit lda #<BITMAP
        sta p
        lda #>BITMAP
        sta p + 1
        ldy #0
-       tya
        and #3
        asl a
        clc
        adc p
        sta ROWL,y
        lda p + 1
        adc #0
        sta ROWH,y
        tya
        and #3
        cmp #3
        bne +
        lda p
        clc
        adc #<320
        sta p
        lda p + 1
        adc #>320
        sta p + 1
+       iny
        cpy #H
        bne -
        ldx #0
-       txa
        lsr a
        lsr a
        sta tmp
        lda #0
        sta COLH,x
        lda tmp
        asl a
        rol COLH,x
        asl a
        rol COLH,x
        asl a
        rol COLH,x
        sta COLL,x
        txa
        and #3
        tay
        lda mk,y
        sta CMK,x
        inx
        cpx #W
        bne -
        rts

; mkbitmap: the text screen in the bitmap (the character ROM's glyphs), its colours, the blank flags
mkbitmap
        lda #$33                ; the character ROM at $d000
        sta $01
        lda #<SCR0
        sta src
        lda #>SCR0
        sta src + 1
        lda #<BITMAP
        sta dst
        lda #>BITMAP
        sta dst + 1
        lda #<BLANK
        sta bp
        lda #>BLANK
        sta bp + 1
        lda #<1000
        sta cnt
        lda #>1000
        sta cnt + 1
mb_lp   ldy #0
        lda (src),y
        sta cp
        tya
        asl cp
        rol a
        asl cp
        rol a
        asl cp
        rol a
        ora #$d0
        ora csel
        sta cp + 1
        lda #0
        sta tmp
        ldy #7
-       lda (cp),y
        sta (dst),y
        ora tmp
        sta tmp
        dey
        bpl -
        ldy #0
        lda tmp
        sta (bp),y
        inc src
        bne +
        inc src + 1
+       inc bp
        bne +
        inc bp + 1
+       lda dst
        clc
        adc #8
        sta dst
        bcc +
        inc dst + 1
+       lda cnt
        bne +
        dec cnt + 1
+       dec cnt
        lda cnt
        ora cnt + 1
        bne mb_lp
        lda #$37
        sta $01
        lda ink                 ; the colours: ink on the background everywhere
        asl a
        asl a
        asl a
        asl a
        ora bg
        ldx #0
-       sta VSCR,x
        sta VSCR + $100,x
        sta VSCR + $200,x
        sta VSCR + $2e8,x
        inx
        bne -
        lda #0                  ; the open border's idle byte
        sta BITMAP + $1fff
        rts

; funnel: the walls: their top cell solid, the cells under it dotted (any text there goes)
funnel  lda #0
        sta cx
fn_col  ldx cx
        lda wallt,x
        cmp #H
        bcs fn_nx
        sta cy
        jsr clr2
        jsr set2
-       inc cy
        lda cy
        cmp #H
        bcs fn_nx
        jsr clr2
        lda cx                  ; the dot: pixel (2 x + (y & 1), 2 y + 1)
        and #3
        asl a
        sta tmp
        lda cy
        and #1
        ora tmp
        tax
        lda dotm,x
        ldy #1
        ora (p),y
        sta (p),y
        jmp -
fn_nx   inc cx
        lda cx
        cmp #W
        bne fn_col
        rts

; mkgrains: the cells with ink above the walls, in the model's order: a text line at a time, the
; lowest first; in it place by place (kk) the cells that NOISE has due there (sandtab.inc). LFL,
; LFH: each line's first grain ($ffff: none). Past K_MAXG they go
mkgrains
        lda #0
        sta ng
        sta ng + 1
        sta gp
        sta gq
        lda #>GXC
        sta gp + 1
        lda #>GYC
        sta gq + 1
        lda #$ff
        sta line
        ldx #24
mg_ln   stx tl
        lda #$ff
        sta LFH,x
        lda b40l,x
        sta bp
        lda b40h,x
        sta bp + 1
        ldy #39                 ; a blank line
-       lda (bp),y
        bne +
        dey
        bpl -
        bmi mg_nl
+       lda #0
        sta kk
mg_k    lda kk
        and #7
        tax
        lda ntoff,x
        sta nt
        lda ntoff + 1,x
        sta ntend
mg_e    ldx nt
        cpx ntend
        beq mg_nk
        inc nt
        lda kk                  ; the distance from the middle
        sec
        sbc ntd,x
        bcc mg_e
        cmp #W / 2
        bcs mg_e
        ldy ntr,x               ; its side (bit 7: right), its row
        bmi +
        eor #$ff
        sec
+       adc #W / 2 - 1          ; C set: left 79 - d; clear: right 80 + d - 1
        cpy #$80
        adc #0
        sta cx
        tya
        and #3
        sta cy
        lda tl
        asl a
        asl a
        ora cy
        sta cy
        jsr mg_cell
        jmp mg_e
mg_nk   inc kk
        lda kk
        cmp #KMAX + 1
        bne mg_k
mg_nl   ldx tl
        dex
        bpl mg_ln
        rts
; mg_cell: one more grain from the text's 2 x 2 pixels at cx, cy, if there are any and it lies above
; the slope
mg_cell ldx cx
        lda cy
        cmp wallt,x
        bcs mg_no
        txa
        lsr a
        lsr a
        tay
        lda (bp),y
        beq mg_no
        jsr addr
        ldy #0
        lda (p),y
        iny
        ora (p),y
        and mk,x
        beq mg_no
        lda ng + 1
        cmp #>K_MAXG
        bcc mg_add
        bne +
        lda ng
        cmp #<K_MAXG
        bcc mg_add
+       jmp clr2                ; no room: it goes
mg_add  ldx tl                  ; the line's first?
        lda LFH,x
        bpl +
        lda ng
        sta LFL,x
        lda ng + 1
        sta LFH,x
        lda line                ; and the first line of all
        bpl +
        stx line
+       ldy #0
        lda cx
        sta (gp),y
        lda cy
        sta (gq),y
        inc gp                  ; GXC and GYC have the same low byte
        inc gq
        bne +
        inc gp + 1
        inc gq + 1
+       inc ng
        bne mg_no
        inc ng + 1
mg_no   rts

; ---- the colours: gold where grains fall, the text's lines as they were until they glow ----
colours lda #SAND               ; gold, but on a yellow screen orange
        cmp bg
        bne +
        lda #SAND2
+       sta gold
        ldx #24
-       lda #0
        sta GLOWS,x
        lda LFH,x
        bpl +
        lda gold
        jsr row
+       dex
        bpl -
        rts

; addr: p = the first byte of grain cell (cx, cy), X = cx & 3 (its pixel pair)
addr    ldy cy
        ldx cx
        lda ROWL,y
        clc
        adc COLL,x
        sta p
        lda ROWH,y
        adc COLH,x
        sta p + 1
        txa
        and #3
        tax
        rts

; clr2, set2: a grain's 2 x 2 pixels at cx, cy off, on
clr2    jsr addr
        ldy #0
        lda (p),y
        and nmk,x
        sta (p),y
        iny
        lda (p),y
        and nmk,x
        sta (p),y
        rts

set2    jsr addr
        ldy #0
        lda (p),y
        ora mk,x
        sta (p),y
        iny
        lda (p),y
        ora mk,x
        sta (p),y
        rts

mk      .byte $c0, $30, $0c, $03
nmk     .byte $3f, $cf, $f3, $fc
dotm    .byte $80, $40, $20, $10, $08, $04, $02, $01
; ---- what the steps need too ----
        .cerror * < DEST + 3 * BLOCK + 1
b40l    .byte <(BLANK + 40 * range(25))
b40h    .byte >(BLANK + 40 * range(25))

; row: text row X's cells from GOLDL to GOLDR (not the funnel's walls) in the colour A. Keeps X
row     asl a
        asl a
        asl a
        asl a
        ora bg
        sta tmp
        lda b40l,x
        sta p
        lda b40h,x
        clc
        adc #>VSCR - BLANK
        sta p + 1
        lda goldr,x
        sta rw_e + 1
        ldy goldl,x
        lda tmp
-       sta (p),y
        iny
rw_e    cpy #0
        bcc -
        rts

; glow: the lines whose first grain goes within LEAD grains start to glow, each step their next
; colour (heat); then they are gold
glow    ldx line
        bmi gl_on
        lda nrel
        clc
        adc #LEAD
        tay
        lda nrel + 1
        adc #0
        sta tmp
        tya
        cmp LFL,x
        lda tmp
        sbc LFH,x
        bcc gl_on
        lda #1
        sta GLOWS,x
-       dex                     ; the next line with grains
        bmi +
        lda LFH,x
        bmi -
+       stx line
        jmp glow
gl_on   ldx #24
-       ldy GLOWS,x
        beq ++
        inc GLOWS,x
        lda heat - 1,y
        bpl +
        lda #0
        sta GLOWS,x
        lda gold
+       jsr row
+       dex
        bpl -
        rts
heat    .byte 3, 3, 1, 1, 1, $80  ; cyan, white, then gold

        .cerror * > KIMG, format("the picture's code runs into the kernel set: $%04x", *)
        * = KIMG
        .include "ksetsand.inc"
        .cerror * > PICT2, "the kernel set runs into the picture's tables"
        .cerror ROWH + H > PICT2, "the tables run into the picture's"
        * = PICT2
        .include "sandtab2.inc"
; shapes: SHT, SHB (model.py shape): of h = (5 i + i / 8) & 15
shapes  ldx #0
-       txa
        lsr a
        lsr a
        lsr a
        sta tmp
        txa
        asl a
        asl a
        clc
        adc tmp
        sta tmp
        txa
        clc
        adc tmp
        and #15
        tay
        lda shapet,y
        sta SHT,x
        lda shapeb,y
        sta SHB,x
        inx
        bne -
        rts
shapet  .byte $55, $aa, $ff, $ff, $55, $aa, $ff, $ff, $ff, $ff, $ff, $ff, $aa, $55, $aa, $55
shapeb  .byte $ff, $ff, $55, $aa, $ff, $ff, $55, $aa, $ff, $ff, $ff, $ff, $55, $aa, $55, $aa
        .cerror * > SPR, format("the picture's tables run into the sprites: $%04x", *)
        * = SPR
        .binary "sprites.bin"
        .cerror * > VSCR, "the sprites run into the screen"

        .if !SANDTEST
        * = STAGE
        .binary INTROPRG, 2
        .cerror * > $fff8, "the packed intro runs into the vectors"
        .endif
