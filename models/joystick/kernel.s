; models/joystick/kernel.s - the multicolour joystick's 1581 kernel (Wulf64 ABI v2, stream
; mode, WF_JF_VARLEN, the bus key). The reference is models/joystick/joystick.py; check_kernel.py
; compares them in py65, packet for packet. kernel.py makes the tables and builds the four kernels.
;
; Drive d owns about every fourth dynamic cell of each cell row (owners.txt; ktab.inc: the shared
; tables, the sprite; kdrive_<d>.inc: this drive's cells and its static runs). Per frame it renders
; the cells in the box the C64 sends (joined with the last frame's) and those whose last sent
; content held the stick or its shadow, and sends the cells that changed: the bitmap rows from the
; first to the last changed one, the type (the colours) when it changed.
;
; Memory: code and tables from $0c00, this drive's data at DDATA, the cells as sent (PREV) and
; the renderer's buffers in the RAM stream mode leaves free ($0382-$04ff, $0600-$08ff). Parts of
; the core this job never runs hold code too: page 1's lockstep handlers ($0139-$0191,
; $0194-$01df: the upload writes them) and the broadcast receiver ($0b76-$0bdf: k_init copies
; shtop there once wf_kernel no longer needs it). k_init itself is in the queue's page.

        .cpu "6502"
WF_TYPE = WF_1581
        .include "wfkernel.inc"
        .include "kconst.inc"   ; FX, FY, P0X, P0Z, EYMIN, NR, NGREY, SHRAD, MAXB, CYMAX

QUEUE   = $0500
BKEY    = $0e                   ; every byte is sent xored with it: host.s BKEY
; the cell's pixels: 0 a gap, else its shade << 4 | the row's Bayer offset (32)
CB      = $0384
SB      = CB + 32               ; the cell's static pixels: shade << 4 | base top << 3 (32)
TZT     = CB + 64               ; per pixel row of a cell row: qz sz, qz sx (8 words each)
TZT_END = TZT + 32
LOWTAB  = TZT_END               ; the small tables (klow.inc)
PREV    = $0600                 ; per cell: the colour and 8 bitmap bytes as last sent (9 each)

; zero page
        .virtual WFK_ZP
a2      .word ?                 ; the map's steps: 2A, 2B, 2D, 2E (signed words)
b2      .word ?
d2      .word ?
e2      .word ?
c16x    .word ?                 ; a cell to the right: 16A, 16E; t, e: 8 sx, 8 sz (one block: vadd)
c16y    .word ?
s8x     .word ?
s8z     .word ?
c64x    .word ?                 ; four cells to the right (this drive's next in a row)
c64y    .word ?
s32x    .word ?
s32z    .word ?
r8x     .word ?                 ; a cell row down: 8 2B, -8 2D
r8y     .word ?
exr     .word ?                 ; at cell (0, 0): EX, EY
eyr     .word ?
        ; at the cell (curcx, curcy): EX, EY of its first pixel, the shadow's
exc     .word ?
eyc     .word ?                 ; t, e at its row's first pixel (the x part) (one block: vadd)
tcr     .word ?
ecr     .word ?
curcx   .byte ?
curcy   .byte ?
ex      .word ?                 ; the pixel's
ey      .word ?
lumt    .fill 16                ; the classes' shades this frame
sx      .byte ?                 ; the shadow's run (signed)
sz      .byte ?
n2      .word ?
lim     .word ?
t0x     .word ?                 ; (px - FX - P0X) sx at px = 0; the same with sz
e0x     .word ?
tt      .word ?
ee      .word ?
qx      .word ?
qz      .byte ?
bx0     .byte ?                 ; the box: this frame's, the last one's, both
bx1     .byte ?
by0     .byte ?
px0     .byte ?
px1     .byte ?
py0     .byte ?
rx0     .byte ?
rx1     .byte ?
ry0     .byte ?
; the cells
dp      .word ?                 ; this drive's row records
cy      .byte ?
cx      .byte ?
cxe     .byte ?
kc      .byte ?                 ; the cell's index
rp      .word ?                 ; its static runs (0: none)
pp      .word ?                 ; its PREV entry
tzrow   .byte ?                 ; the cell row's TZT is made
full    .byte ?                 ; the packet is full: no more cells this frame
noshad  .byte ?                 ; k_init: no shadow
sx2w    .word ?
sxm     .fill 8                 ; i 2 sx, i 2 sz (i = 0..3): the shadow at pixel i of a row
szm     .fill 8
trow    .word ?                 ; the shadow's t, e, qx at the row's first pixel
erow    .word ?
qxr     .word ?
exl     .word ?                 ; the cell's least and greatest ex, ey from its first pixel's
exh     .word ?                 ; the corners' by the signs
eyl     .word ?
eyh     .word ?
a2m     .fill 6                 ; 1, 2, 3 times 2A; the same of 2E
e2m     .fill 6
skipc   .byte ?                 ; cellr: the cell needs no emit
m08     .byte ?                 ; 8 (bit: the base top flag of a static pixel)
sz2w    .word ?
lrow    .byte ?                 ; the sprite row whose data spr points to ($ff: none)
eylo    .byte ?                 ; reject: the cell's ey range
eyhi    .byte ?
sv      .word ?
hastop  .byte ?                 ; the cell has base top pixels (bit 7 of its runs' address)
idle    .byte ?                 ; the same parameters and nothing left over: nothing to send
wasfull .byte ?
; a cell's render
pj      .byte ?
cbi     .byte ?
smax    .byte ?                 ; a shade >= 14 << 4 (0: none)
ngap    .byte ?                 ; the cell's gaps (32 less its shaded pixels)
sred    .byte ?
sdyn    .byte ?                 ; a stick or shadow pixel
spr     .word ?                 ; the sprite row's data
cbyte   .fill 9                 ; the colour, the 8 bitmap bytes
first   .byte ?
last    .byte ?
; math
m1      .byte ?
t0      .word ?
t1      .word ?
pr      .word ?
sq      .word ?
root    .byte ?
srem    .word ?
t2      .word ?
zpend
        .endv
        .cerror zpend > $100, format("the zero page runs to $%04x", zpend)

        * = WFK_START
        jmp k_init
        jmp k_frame
        jmp k_begin

; ---- k_begin: the C64's 16 parameters ----
k_begin lda #BKEY               ; wf_job has left 0 there
        sta wfn_bkey
        ldx #15                 ; the same parameters as the last frame, all of it sent: idle
        lda #1
        sta idle
-       lda wfn_param,x
        cmp lastp,x
        beq +
        lda #0
        sta idle
        lda wfn_param,x
        sta lastp,x
+       dex
        bpl -
        lda wasfull
        beq +
        lda #0
        sta idle
+       lda wfn_param           ; A
        sta a2
        lda #0
        asl a2
        rol a
        sta a2 + 1
        lda wfn_param + 1       ; B (signed: a pixel row down, EX += B)
        ldy #0
        cmp #$80
        bcc +
        dey
+       sta b2
        sty b2 + 1
        lda wfn_param + 2       ; D
        sta d2
        lda #0
        asl d2
        rol a
        sta d2 + 1
        lda wfn_param + 3       ; E (signed): a multicolour pixel right, EY += 4E
        jsr sx2
        sta e2
        sty e2 + 1
        asl e2
        rol e2 + 1
        jsr steps
        ldx #0                  ; the shades: class 1 + 2i low, 2 + 2i high
        ldy #1
-       lda wfn_param + 4,x     ; as shade << 4
        asl a
        asl a
        asl a
        asl a
        sta lumt,y
        lda wfn_param + 4,x
        and #$f0
        sta lumt + 1,y
        iny
        iny
        inx
        cpx #7
        bcc -
        lda wfn_param + 11
        sta sx
        lda wfn_param + 12
        sta sz
        jsr shsetup
        jsr mkcv
        lda wfn_param + 13      ; the box, joined with the last frame's
        sta bx0
        lda wfn_param + 14
        sta bx1
        lda wfn_param + 15
        sta by0
        lda bx0
        cmp px0
        bcc +
        lda px0
+       sta rx0
        lda bx1
        cmp px1
        bcs +
        lda px1
+       sta rx1
        lda by0
        cmp py0
        bcc +
        lda py0
+       sta ry0
        lda bx0
        sta px0
        lda bx1
        sta px1
        lda by0
        sta py0
        rts

; sx2: A/Y = 2 A (A a signed byte)
sx2     ldy #0
        cmp #$80
        bcc +
        dey
+       sty t0
        asl a
        rol t0
        ldy t0
        rts

; steps: from a2, b2, d2, e2: the cell and row steps, EX and EY at (0, 0) of the screen
steps   lda a2                  ; a cell right (4 pixels): c16x = 4 2A, c16y = 4 4E
        sta c16x
        lda a2 + 1
        sta c16x + 1
        lda e2
        sta c16y
        lda e2 + 1
        sta c16y + 1
        ldx #2
-       asl c16x
        rol c16x + 1
        asl c16y
        rol c16y + 1
        dex
        bne -
        ldx #7                  ; the cell's ex, ey bounds: 3 pixels right (3 2A, 3 4E), 7 rows down
        lda #0                  ; (7 2B, -7 2D), each onto the least or the greatest by its sign
-       sta exl,x
        dex
        bpl -
        ldx #a2
        ldy #t2
        jsr x3
        ldy #exl
        jsr offt2
        ldx #b2
        ldy #t2
        jsr x7
        ldy #exl
        jsr offt2
        ldx #e2
        ldy #t2
        jsr x3
        ldy #eyl
        jsr offt2
        ldx #d2
        ldy #t2
        jsr x7
        lda #0
        sec
        sbc t2
        sta t2
        lda #0
        sbc t2 + 1
        sta t2 + 1
        ldy #eyl
        jsr offt2
        ldx #1                  ; four cells right: 4 c16x, 4 c16y
-       lda c16x,x
        sta c64x,x
        lda c16y,x
        sta c64y,x
        dex
        bpl -
        ldx #2
-       asl c64x
        rol c64x + 1
        asl c64y
        rol c64y + 1
        dex
        bne -
        lda b2                  ; a cell row down: 8 2B, -8 2D
        sta r8x
        lda b2 + 1
        sta r8x + 1
        lda #0
        sec
        sbc d2
        sta r8y
        lda #0
        sbc d2 + 1
        sta r8y + 1
        ldx #3
-       asl r8x
        rol r8x + 1
        asl r8y
        rol r8y + 1
        dex
        bne -
        lda a2                  ; a2m, e2m: 1, 2, 3 times 2A, 2E
        sta a2m
        lda a2 + 1
        sta a2m + 1
        lda e2
        sta e2m
        lda e2 + 1
        sta e2m + 1
        ldx #0
-       lda a2m,x
        clc
        adc a2
        sta a2m + 2,x
        lda a2m + 1,x
        adc a2 + 1
        sta a2m + 3,x
        lda e2m,x
        clc
        adc e2
        sta e2m + 2,x
        lda e2m + 1,x
        adc e2 + 1
        sta e2m + 3,x
        inx
        inx
        cpx #4
        bcc -
        ldx #0                  ; into px's operands
        ldy #0
-       lda e2m,x
        jsr pxneg
        sta pxs1 + 3,y
        lda e2m + 1,x
        jsr pxhi
        sta pxs1 + 7,y
        lda a2m,x
        jsr pxneg
        sta pxs1 + 16,y
        lda a2m + 1,x
        jsr pxhi
        sta pxs1 + 20,y
        tya
        clc
        adc #pxs2 - pxs1
        tay
        inx
        inx
        cpx #6
        bcc -
        .cerror pxs3 - pxs2 != pxs2 - pxs1
        lda b2
        sta crb + 1
        lda b2 + 1
        sta crb1 + 1
        lda d2
        sta crd + 1
        lda d2 + 1
        sta crd1 + 1
        ; EX(0, 0) = A (0 - FX) - B (FY - 0) = -(FX / 2 2A + FY B); EY = -(FX / 2) 4E + FY 2D
        lda #<(FX / 2)
        ldx #a2
        jsr mulk
        lda pr
        sta exr
        lda pr + 1
        sta exr + 1
        lda #<FY
        ldx #b2
        jsr mulk
        lda #0
        sec
        sbc exr
        sta exr
        lda #0
        sbc exr + 1
        sta exr + 1
        lda exr
        sec
        sbc pr
        sta exr
        lda exr + 1
        sbc pr + 1
        sta exr + 1
        lda #<FY
        ldx #d2
        jsr mulk
        lda pr
        sta eyr
        lda pr + 1
        sta eyr + 1
        lda #<(FX / 2)
        ldx #e2
        jsr mulk
        lda eyr
        sec
        sbc pr
        sta eyr
        lda eyr + 1
        sbc pr + 1
        sta eyr + 1
        rts

; pxneg: A = 256 - A, C: A was 0 (cmp's carry then is always set); pxhi: A less that
pxneg   eor #$ff
        clc
        adc #1
        rts
pxhi    eor #$ff
        adc #0
        eor #$ff
        rts

; x3: the zero page word at Y = 3 times the one at X
x3      lda 0,x
        asl a
        sta t1
        lda 1,x
        rol a
        sta t1 + 1
        lda t1
        clc
        adc 0,x
        sta 0,y
        lda t1 + 1
        adc 1,x
        sta 1,y
        rts

; x7: the zero page word at Y = 7 times the one at X
x7      lda 0,x
        sta t1
        lda 1,x
        sta t1 + 1
        asl t1
        rol t1 + 1
        asl t1
        rol t1 + 1
        asl t1
        rol t1 + 1
        lda t1
        sec
        sbc 0,x
        sta 0,y
        lda t1 + 1
        sbc 1,x
        sta 1,y
        rts

; mulk: pr = A (unsigned byte) * the zero page word at X (the low 16 bits)
mulk    sta m1
        lda 0,x
        sta t1
        lda 1,x
        sta t1 + 1
        lda #0
        sta pr
        sta pr + 1
        ldx #8
-       lsr m1
        bcc +
        lda pr
        clc
        adc t1
        sta pr
        lda pr + 1
        adc t1 + 1
        sta pr + 1
+       asl t1
        rol t1 + 1
        dex
        bne -
        rts

; muls: pr = t0 * A (an unsigned byte), the low 16 bits
muls    ldx #t0
        jmp mulk

; mulsb: pr = t0 * A, A a signed byte (muls, then less 256 t0 when A < 0)
mulsb   pha
        jsr muls
        pla
        bpl +
        lda pr + 1
        sec
        sbc t0
        sta pr + 1
+       rts

; shsetup: n2 = sx^2 + sz^2, lim = SHRAD isqrt(n2); t0x = (-FX - P0X) sx, e0x = (-FX - P0X) sz; 8
; sx, 8 sz
shsetup lda sx
        jsr sq8
        sta n2
        sty n2 + 1
        lda sz
        jsr sq8
        clc
        adc n2
        sta n2
        sta sq
        tya
        adc n2 + 1
        sta n2 + 1
        sta sq + 1
        jsr isqrt
        lda root                ; lim = 15 root = 16 root - root
        sta lim
        lda #0
        sta lim + 1
        ldx #4
-       asl lim
        rol lim + 1
        dex
        bne -
        lda lim
        sec
        sbc root
        sta lim
        bcs +
        dec lim + 1
+       lda lim                 ; shclass: |e| beyond lim + SHRAD: outside the caps too
        clc
        adc #SHRAD + 1
        sta l2p
        lda lim + 1
        adc #0
        sta l2p + 1
        lda #<(-FX - P0X)
        sta t0
        lda #>(-FX - P0X)
        sta t0 + 1
        lda sx
        jsr mulsb
        lda pr
        sta t0x
        lda pr + 1
        sta t0x + 1
        lda sz
        jsr mulsb
        lda pr
        sta e0x
        lda pr + 1
        sta e0x + 1
        lda sx                  ; 2 sx, 2 sz (a multicolour pixel)
        jsr sx2
        sta sx2w
        sty sx2w + 1
        lda sz
        jsr sx2
        sta sz2w
        sty sz2w + 1
        ldx sz
        stx t1
        ldx #0
        jsr sx3
        lda sx
        sta t1
        lda sx2w
        ldy sx2w + 1
        ldx #2
        jsr sx3
        ldx #0                  ; sxm, szm: 0, 1, 2, 3 times 2 sx, 2 sz
        stx sxm
        stx sxm + 1
        stx szm
        stx szm + 1
-       lda sxm,x
        clc
        adc sx2w
        sta sxm + 2,x
        lda sxm + 1,x
        adc sx2w + 1
        sta sxm + 3,x
        lda szm,x
        clc
        adc sz2w
        sta szm + 2,x
        lda szm + 1,x
        adc sz2w + 1
        sta szm + 3,x
        inx
        inx
        cpx #6
        bcc -
        lda sx
        jsr sx8
        sta s8x
        sty s8x + 1
        lda sz
        jsr sx8
        sta s8z
        sty s8z + 1
        ldx #1                  ; four cells right: 32 sx, 32 sz
-       lda s8x,x
        sta s32x,x
        lda s8z,x
        sta s32z,x
        dex
        bpl -
        ldx #2
-       asl s32x
        rol s32x + 1
        asl s32z
        rol s32z + 1
        dex
        bne -
        lda n2                  ; the shadow's box (shcell); no run: the whole plane
        ora n2 + 1
        bne +
        sta shcx0
        sta shz0
        lda #$ff
        sta shcx1
        sta shz1
        rts
+       lda sx                  ; qx from min(0, sx) - SHRAD to max(0, sx) + SHRAD: the cells whose
        bmi sb_xn               ; qx (8 cx - FX - P0X .. + 6) meet it
        clc
        adc #<(FX + P0X + SHRAD)
        sta t0
        lda #>(FX + P0X + SHRAD)
        adc #0
        jsr shr3
        sta shcx1
        lda #(FX + P0X - SHRAD - 6) >> 3
        sta shcx0
        jmp sb_z
sb_xn   clc
        adc #<(FX + P0X - SHRAD - 6)
        sta t0
        lda #>(FX + P0X - SHRAD - 6)
        adc #$ff
        jsr shr3
        sta shcx0
        lda #(FX + P0X + SHRAD) >> 3
        sta shcx1
sb_z    lda sz                  ; qz (+ $80) from min(0, sz) - SHRAD to max(0, sz) + SHRAD
        bmi sb_zn
        clc
        adc #SHRAD
        bvc +
        lda #127
+       eor #$80
        sta shz1
        lda #128 - SHRAD
        sta shz0
        rts
sb_zn   sec
        sbc #SHRAD
        bvc +
        lda #$80
+       eor #$80
        sta shz0
        lda #128 + SHRAD
        sta shz1
        rts

; sx3: tzs + X (tzmake's, sz's at 0, sx's at 2) from A/Y, twice sz or sx, and t1, it: that, and 4 on
; three times
sx3     sta tzs,x
        clc
        adc t1
        sta tzs + 4,x
        tya
        sta tzs + 1,x
        adc #0
        ldy t1
        bpl +
        clc                     ; a negative one: less 1
        adc #$ff
+       sta tzs + 5,x
        rts

; sq8: A/Y = A^2 (A a signed byte)
sq8     bpl +
        eor #$ff
        clc
        adc #1
+       sta t0
        lda #0
        sta t0 + 1
        lda t0
        jsr muls                ; |A| < 128: the unsigned product
        lda pr
        ldy pr + 1
        rts

; ---- k_frame: this drive's cells; the packet ----
k_frame lda #$ff
        sta lastk
        lda #0
        sta full
        jsr put                 ; the count's place
        lda idle
        bne +
        jsr allcells
+       lda full
        sta wasfull
        ldx wfn_qoff            ; the count, through the bus key
        dex
        txa
        eor wfn_bkey
        sta QUEUE
        rts

; put: A as the packet's next byte (xored with the bus key)
put     eor wfn_bkey
        #wfk_put
        rts

; allcells: the rows of this drive (DCELLS: cy, cx0, cx1, then per cell its runs' address; a
; row cy of $ff ends)
allcells
        lda #<DCELLS
        sta dp
        lda #>DCELLS
        sta dp + 1
        lda #0
        sta kc
        sta pp                  ; PREV: page-aligned; pp follows kc, 9 bytes a cell
        lda #>PREV
        sta pp + 1
        lda #0
        sta curcx               ; the position: cell (0, 0) (curcx, curcy: the last row's start)
        sta curcy
        ldx #3
-       lda exr,x
        sta rowpos,x
        lda t0x,x
        sta rowpos + 4,x
        dex
        bpl -
ac_row  ldy #0                  ; a row: cy, then its cells (cx, bit 7: its runs' address follows),
        lda (dp),y              ; $ff
        cmp #$ff
        bne +
        rts
+       sta cy
        inc dp
        bne +
        inc dp + 1
+       lda #$ff
        sta tzrow
        lda (dp),y
        and #$3f
        sta cx
        jsr rowstart
ac_cell lda full
        bne ac_skip
        ; render it: in the box, or its last content held the stick (PREV's bit 7; init: all)
        ldy #0
        lda (pp),y
        and #$80
        ora noshad
        bne ac_do
        lda cy
        cmp ry0
        bcc ac_skip
        lda cx
        cmp rx0
        bcc ac_skip
        lda rx1
        cmp cx
        bcc ac_skip
ac_do   jsr cellr
        lda skipc
        bne ac_skip
        jsr emit
ac_skip inc kc
        lda pp
        clc
        adc #9
        sta pp
        bcc +
        inc pp + 1
+
        ldy #0                  ; past its entry (1 byte, 3 with runs)
        lda (dp),y
        bpl +
        iny
        iny
+       tya
        sec
        adc dp
        sta dp
        bcc +
        inc dp + 1
+       ldy #0
        lda (dp),y
        cmp #$ff
        bne ac_next
        inc dp                  ; the row's end
        bne +
        inc dp + 1
+       jmp ac_row
        ; the next cell, to the right: + 64A, + 64E, + 32 sx, + 32 sz per four,
ac_next and #$3f
        sec                     ; then + 16A, ... per one
        sbc cx
        sta t1
        clc
        adc cx
        sta cx
-       lda t1
        cmp #4
        bcc ac_one
        sbc #4
        sta t1
        lda exc                 ; unrolled: the usual step
        clc
        adc c64x
        sta exc
        lda exc + 1
        adc c64x + 1
        sta exc + 1
        lda eyc
        clc
        adc c64y
        sta eyc
        lda eyc + 1
        adc c64y + 1
        sta eyc + 1
        lda tcr
        clc
        adc s32x
        sta tcr
        lda tcr + 1
        adc s32x + 1
        sta tcr + 1
        lda ecr
        clc
        adc s32z
        sta ecr
        lda ecr + 1
        adc s32z + 1
        sta ecr + 1
        jmp -
ac_one  ldx t1                  ; the rest: 1, 2 or 3 cells in one step (vadd)
        beq +
        lda cvx,x
        tax
        jsr vadd
+       jmp ac_cell

; mkcv: cvt = the steps of 1, 2, 3 cells right (c16x, c16y, s8x, s8z times 1, 2, 3)
mkcv    ldx #6
-       lda c16x,x
        sta cvt,x
        asl a
        sta cvt + 8,x
        lda c16x + 1,x
        sta cvt + 1,x
        rol a
        sta cvt + 9,x
        lda cvt + 8,x
        clc
        adc c16x,x
        sta cvt + 16,x
        lda cvt + 9,x
        adc c16x + 1,x
        sta cvt + 17,x
        dex
        dex
        bpl -
        rts

; vadd: exc, eyc, tcr, ecr += the step at cvt + X (X = 0, 8, 16: 1, 2, 3 cells)
vadd    lda exc
        clc
        adc cvt,x
        sta exc
        lda exc + 1
        adc cvt + 1,x
        sta exc + 1
        lda eyc
        clc
        adc cvt + 2,x
        sta eyc
        lda eyc + 1
        adc cvt + 3,x
        sta eyc + 1
        lda tcr
        clc
        adc cvt + 4,x
        sta tcr
        lda tcr + 1
        adc cvt + 5,x
        sta tcr + 1
        lda ecr
        clc
        adc cvt + 6,x
        sta ecr
        lda ecr + 1
        adc cvt + 7,x
        sta ecr + 1
        rts
cvt     .fill 24

; rowstart: the position from the last row's start (curcx, curcy) to (cx, cy): rows down (8 2B,
; -8 2D; t, e have no row part), cells left or right (16A, 16E, 8 sx, 8 sz)
rowstart
        .for i := 0, i < 8, i += 1
        lda rowpos + i
        sta exc + i
        .endfor
rs_y    lda curcy
        cmp cy
        beq rs_x
        inc curcy
        lda exc
        clc
        adc r8x
        sta exc
        lda exc + 1
        adc r8x + 1
        sta exc + 1
        lda eyc
        clc
        adc r8y
        sta eyc
        lda eyc + 1
        adc r8y + 1
        sta eyc + 1
        jmp rs_y
rs_x    lda cx                  ; right: up to three cells a step (vadd)
        sec
        sbc curcx
        beq rs_out
        bcc rs_l
        cmp #4
        bcc +
        lda #3
+       tax
        clc
        adc curcx
        sta curcx
        lda cvx,x
        tax
        jsr vadd
        jmp rs_x
rs_l    dec curcx               ; a cell left
        ldx #6
-       lda exc,x
        sec
        sbc c16x,x
        sta exc,x
        lda exc + 1,x
        sbc c16x + 1,x
        sta exc + 1,x
        dex
        dex
        bpl -
        jmp rs_x
rs_out                          ; this row's start, for the next
        .for i := 0, i < 8, i += 1
        lda exc + i
        sta rowpos + i
        .endfor
        rts

; ---- cellr: the cell (cx, cy): its 64 pixels into CB, then its colours and bitmap into cbyte ----
        ; its runs: the row's next entry when it is this cell's (its address' bit 15: base top
        ; pixels among them)
cellr   ldy #0
        sty rp
        sty skipc
        sty rp + 1
        sty hastop
        sty shall
        lda (dp),y              ; bit 7: the runs' address follows
        bpl cr_none
        iny
        lda (dp),y
        sta rp
        iny
        lda (dp),y
        and #$80
        sta hastop
        lda (dp),y
        and #$7f
        sta rp + 1
        lda hastop              ; base top pixels: none in effect when the shadow cannot reach them
        beq +
        lda noshad
        bne cr_nt
        jsr shcell
        bcs cr_nt
        jsr shclass
        bcc +
cr_nt   lda #0
        sta hastop
+       lda hastop              ; static pixels: no shadow, as sent static and the sprite away:
        ora noshad              ; the same again
        bne cr_go
        ldy #0
        lda (pp),y
        bmi cr_go
        jsr reject
        bcc cr_go
cr_skip lda #1
        sta skipc
        rts
cr_none jsr reject              ; no static pixels: does the sprite reach the cell?
        bcc cr_go
        ldy #0                  ; no: as sent all 0 (not at init), else all 0
        lda (pp),y
        and #$80
        ora noshad
        beq cr_skip
        ldx #8
        lda #0
        sta sdyn
-       sta cbyte,x
        dex
        bpl -
        rts
cr_go   lda hastop              ; tzmake uses cbi, pj
        beq +
        jsr tzmake
+       jsr sbdec
        lda #0
        sta smax
        sta ngap
        sta sred
        sta sdyn
        sta pj
        lda #$ff                ; no sprite row yet: still $ff at the end, no sprite pixel
        sta lrow
        lda exc
        sta ex
        lda exc + 1             ; ex's high byte + $80, as rx0m
        eor #$80
        sta ex + 1
        lda eyc
        sta ey
        lda eyc + 1             ; ey's high byte less EYMIN: the sprite row
        sec
        sbc #EYMIN
        sta ey + 1
        ldx #0
cr_row                          ; X: the row j (CB, SB: pixel i of row j at 8 i + j)
        lda hastop
        beq +
        jsr shrow               ; the shadow's t, e, qx, qz at the row's first pixel
+       #px 0
pxs1    #px 1
pxs2    #px 2
pxs3    #px 3
        lda ex                  ; the next row: + 2B, - 2D (steps wrote the operands)
        clc
crb     adc #0
        sta ex
        lda ex + 1
crb1    adc #0
        sta ex + 1
        lda ey
        sec
crd     sbc #0
        sta ey
        lda ey + 1
crd1    sbc #0
        sta ey + 1
        inx
        cpx #8
        bcs +
        jmp cr_row
+       lda lrow                ; a sprite pixel: the cell is dynamic
        cmp #$ff
        beq +
        lda #1
        sta sdyn
+       jmp quant

; sbdec: SB = the cell's static pixels from its runs (none: 0)
sbdec   ldy #$f0                ; no shadow: no base top flags
        lda hastop
        beq +
        ldy #$f8
+       sty sbm
        ldx #0
        lda rp + 1
        bne sd_run
        cmp sbz                 ; no runs: all 0 (unless it is already)
        bne sd_out
        dec sbz
-       sta SB,x
        inx
        cpx #32
        bcc -
sd_out  rts
sd_run  ldy #0
        sty sbz
sd_nx   lda (rp),y
        iny
        sta t0
        and #7
        stx cbi                 ; cbi: the run's end, X + its length
        sec
        adc cbi
        sta cbi
        lda t0
        and sbm
-       sta SB,x
        inx
        cpx cbi
        bcc -
        cpx #32
        bcc sd_nx
        rts

; shrow: the shadow's t, e at the first pixel of row X (tcr + qz sz, ecr - qz sx), qz (qxr:
; shclass); X kept
shrow   txa
        sta pj
        asl a
        tay
        lda tcr
        clc
        adc TZT,y
        sta trow
        lda tcr + 1
        adc TZT + 1,y
        sta trow + 1
        lda ecr
        sec
        sbc TZT + 16,y
        sta erow
        lda ecr + 1
        sbc TZT + 17,y
        sta erow + 1
        lda cy
        asl a
        asl a
        asl a
        clc
        adc pj
        tay
        lda pzt - PZ0,y
        sec
        sbc #<P0Z
        sta qz
        rts

; px: pixel I of the row (unrolled; X the row's first pixel): CB = its shade << 4 | the row's
; Bayer offset (0: a gap; quant adds I), counts it
px      .macro i
        .if \i == 0             ; the sprite: row ey - EYMIN < NR, ex - x0 < the row's width
        lda ey + 1
        .else
        lda ey                  ; pixel I: + I 2A, + I 2E: pxset wrote the operands
        cmp #0                  ; + 3: 256 - the low byte (C: the sum's carry)
        lda ey + 1
        adc #0                  ; + 7: the high byte
        .endif
        cmp #NR
        bcs _stat
        tay
        .if \i == 0
        lda ex + 1
        .else
        lda ex
        cmp #0                  ; + 16
        lda ex + 1
        adc #0                  ; + 20 (ex + $80: no carry out; clear above too)
        .endif
        sbc rx0m,y              ; both + $80; one more off: C clear
        cmp rwt,y
        bcc _spr
_stat   lda SB + 8 * \i,x       ; the static pixel
        beq _gap
        bit m08                 ; the base top: the shadow
        beq _shade
        ldy #2 * \i
        jsr shtop
        bcc _shade              ; shtop: C clear
_gap    sta CB + 8 * \i,x
        inc ngap                ; the gaps are fewer than the shaded pixels
        jmp _next
_spr    cpy lrow                ; k = ex - x0: the byte k >> 1 (C: the high nibble)
        beq +
        sty lrow
        sta t0
        lda rpl,y
        sta spr
        lda rph,y
        sta spr + 1
        lda t0
+       lsr a
        tay
        lda (spr),y
        bcc +
        lsr a
        lsr a
        lsr a
        lsr a
+       and #15
        beq _gap                ; the ink
        tay
        cpy #NGREY + 1
        bcc +
        inc sred
+       lda lumt,y
_shade  cmp #14 << 4            ; the sprite's pixels fall through: the most
        bcc +
        sta smax
+       sta CB + 8 * \i,x       ; the Bayer position: quant reads codet + 4 (j & 3) + I
_next
        .endm

; reject: C = no sprite texel can fall in the cell. Its ex, ey ranges (the corners' high bytes,
; + $80): ey misses the sprite's rows, ex its columns, or no row in the ey range meets the ex range.
; (A range that seems to wrap: kept.)
reject  lda eyc
        clc
        adc eyl
        lda eyc + 1
        adc eyl + 1
        eor #$80
        sta eylo
        lda eyc
        clc
        adc eyh
        lda eyc + 1
        adc eyh + 1
        eor #$80
        sta eyhi
        cmp eylo
        bcc rj_no
        cmp #EYMIN + 128
        bcc rj_yes
        lda #EYMAX + 128
        cmp eylo
        bcc rj_yes
        lda exc
        clc
        adc exl
        lda exc + 1
        adc exl + 1
        eor #$80
        sta t1
        lda exc
        clc
        adc exh
        lda exc + 1
        adc exh + 1
        eor #$80
        sta t1 + 1
        cmp t1
        bcc rj_no
        cmp #EXMIN + 128
        bcc rj_yes
        lda #EXMAX + 128
        cmp t1
        bcc rj_yes
        lda eylo                ; the rows max(lo, EYMIN) - EYMIN .. min(hi, EYMAX) - EYMIN
        sec
        sbc #EYMIN + 128
        bcs +
        lda #0
+       tax
        lda eyhi
        sec
        sbc #EYMIN + 128
        cmp #NR
        bcc +
        lda #NR - 1
+       sta eyhi
-       lda rx0m,x              ; x0 <= the greatest ex and the least ex <= the end: it meets
        cmp t1 + 1
        bcs +
        adc rwt,x               ; the end: x0 + w - 1
        cmp t1
        bcs rj_no
+       cpx eyhi
        inx
        bcc -
rj_yes  sec
        rts
rj_no   clc
        rts

; offadd: the word at X onto the least (at Y) or the greatest (at Y + 2) bound by its sign
offt2   ldx #t2
offadd  lda 1,x
        bmi +
        iny
        iny
+       lda 0,x
        clc
        adc 0,y
        sta 0,y
        lda 1,x
        adc 1,y
        sta 1,y
        rts

; ---- quant: the cell's type and its bitmap (joystick.cell): per pixel its code from the table of
; its level base (b) by shade << 4 | Bayer position ----
quant   lda ngap
        cmp #32
        bne +
        ldx #8                  ; nothing shaded: type 0, all 0
        lda #0
-       sta cbyte,x
        dex
        bpl -
        rts
+       ldy #0                  ; the ramp: red when 2 red > n (2 red + gaps > 32)
        lda sred
        asl a
        clc
        adc ngap
        cmp #33
        bcc +
        ldy #2
+       lda smax                ; b: 2 when a shade reaches 14
        cmp #14 << 4
        bcc +
        iny
+       sty cbyte               ; the type: red * 2 + b - 1
        ldx #0                  ; C: b = 2
        bcs q_b2
        jmp q_b1
; per bitmap row j: the pixels' codes, in place (codet), at codet + 4 (j & 3) + i: the Bayer
; position. Rows j and j + 4 by turns (X = 0, 4)
qrow    .macro r
        ldy CB + \r,x
        lda codet + 4 * \r,y
        ldy CB + 8 + \r,x
        ora codet + 4 * \r + 1,y
        ldy CB + 16 + \r,x
        ora codet + 4 * \r + 2,y
        ldy CB + 24 + \r,x
        ora codet + 4 * \r + 3,y
        sta cbyte + 1 + \r,x
        .endm
q_b2    ldx #31                 ; b = 2: the shades that give the same levels at b = 1 (q2t)
-       lda CB,x
        lsr a
        lsr a
        lsr a
        lsr a
        tay
        lda q2t,y
        sta CB,x
        dex
        bpl -
        inx
q_b1    jsr +                   ; rows 0-3, then 4-7
        ldx #4
+       #qrow 0
        #qrow 1
        #qrow 2
        #qrow 3
        rts

; ---- emit: against PREV[kc]; the record if it changed and fits; GFL ----
emit    lda noshad              ; init: keep it as sent
        beq em_cmp
        jmp em_keep
em_cmp  ldy #1                  ; the first and last changed rows
-       lda cbyte,y
        cmp (pp),y
        bne +
        iny
        cpy #9
        bcc -
        ldy #0                  ; none: a record only when the type changed (with row 0)
        lda (pp),y
        and #$7f
        cmp cbyte
        beq em_out
        iny
        sty first
        bne ++
+       sty first
        ldy #8
-       lda cbyte,y
        cmp (pp),y
        bne +
        dey
        bne -
+       sty last
        tya                     ; the record's length: 3 + rows (last - first + 1), at most
        sec
        sbc first
        sta t0
        clc
        adc #4
        adc wfn_qoff            ; fits: (qoff - 1) + length <= MAXB
        bcs em_full
        cmp #MAXB + 2
        bcc em_fits
em_full lda #1
        sta full
em_out  rts
        ; the record's head: (last - first) << 5 | (first - 1) << 2 | k less the last one's
em_fits lda t0
        ; (1 .. 3), or 0: then k, with bit 7 when the type changed (bit 7 of the one as sent: the
        ; stick, held), then it too
        asl a
        asl a
        asl a                   ; C clear
        adc first
        sbc #0                  ; C clear: less 1
        asl a
        asl a
        sta t0
        ldy #0
        lda (pp),y
        and #$7f
        cmp cbyte
        bne em_ty
        lda kc
        sec
        sbc lastk
        cmp #4
        bcs em_k
        ora t0
        jsr put
        jmp em_rws
em_k    lda t0
        jsr put
        lda kc
        jsr put
        jmp em_rws
em_ty   lda t0
        jsr put
        lda kc
        ora #$80
        jsr put
        lda cbyte
        jsr put
em_rws  lda kc
        sta lastk
        ldx first
em_r    lda cbyte,x
        jsr put
        cpx last
        inx
        bcc em_r
em_keep ldy #8                  ; as sent now; bit 7 of its type: it held the stick or the shadow
-       lda cbyte,y
        sta (pp),y
        dey
        bne -
        lda sdyn
        beq +
        lda #$80
+       ora cbyte
        sta (pp),y
        rts

; tzmake: the cell row's qz sz and qz sx for its 8 pixel rows (qz = planez - P0Z): two products at
; its first row, then + sz, + sx per unit qz grows (planez grows down the screen: 2 or 3 a row)
tzmake  lda cy
        cmp tzrow
        bne +
        rts
+       sta tzrow
        asl a
        asl a
        asl a
        sta pj                  ; the screen row
        tay
        lda pzt - PZ0,y
        sec
        sbc #<P0Z
        sta t0
        ldy #0
        cmp #$80
        bcc +
        dey
+       sty t0 + 1
        lda sz
        jsr mulsb
        lda pr
        sta TZT
        lda pr + 1
        sta TZT + 1
        lda sx
        jsr mulsb
        lda pr
        sta TZT + 16
        lda pr + 1
        sta TZT + 17
        ldx #0
        ; row j + 1 from row j (X = 2 j): + dz sz, + dz sx (dz = 2 or 3: tzs)
tz_row  ldy pj
        lda pzt - PZ0 + 1,y
        sec
        sbc pzt - PZ0,y
        lsr a
        ldy #0
        bcc +
        ldy #4
+       lda TZT,x
        clc
        adc tzs,y
        sta TZT + 2,x
        lda TZT + 1,x
        adc tzs + 1,y
        sta TZT + 3,x
        lda TZT + 16,x
        clc
        adc tzs + 2,y
        sta TZT + 18,x
        lda TZT + 17,x
        adc tzs + 3,y
        sta TZT + 19,x
        inc pj
        inx
        inx
        cpx #14
        bcc tz_row
        rts
tzs     .fill 8                 ; 2 sz, 2 sx, 3 sz, 3 sx (shsetup)

; isqrt: root = floor(sqrt(sq)) (sq used up)
isqrt   lda #0
        sta root
        sta srem
        sta srem + 1
        ldx #8
-       asl sq
        rol sq + 1
        rol srem
        rol srem + 1
        asl sq
        rol sq + 1
        rol srem
        rol srem + 1
        asl root
        lda root
        asl a
        sta t2
        lda #0
        rol a
        sta t2 + 1
        inc t2
        lda srem
        sec
        sbc t2
        tay
        lda srem + 1
        sbc t2 + 1
        bcc +
        sta srem + 1
        sty srem
        inc root
+       dex
        bne -
        rts

; shclass: the shadow against the cell's corners (pixels 0, 3 of rows 0, 7: the cell is a rectangle
; in the plane, e and t linear over it). C = all four beyond the band (and the caps) on one side: no
; pixel shaded. Else shall = $80 when all four are in the band's straight part (0 <= t <= n2,
; |e| <= lim: convex, so every pixel)
shclass jsr tzmake
        lda cx                  ; qx = 8 cx - FX - P0X (shrow's, once a cell)
        asl a
        asl a
        asl a
        sec
        sbc #<(FX + P0X)
        sta qxr
        lda #0
        sbc #>(FX + P0X)
        sta qxr + 1
        lda #0
        sta cin
        lda #3
        sta cout
        lda #0
        jsr sc_row
        lda #7
        jsr sc_row
        lda #0
        sta pj
        lda cout
        cmp #1                  ; C: a side
        bcs +
        lda cin
        cmp #4
        ror a
        and #$80
        sta shall
        clc
+       rts
sc_row  tax
        jsr shrow
        ldy #0
        jsr sc_px
        ldy #6
sc_px   jsr shco
        lda tt + 1              ; in the straight part
        bmi sc_e
        lda n2
        cmp tt
        lda n2 + 1
        sbc tt + 1
        bcc sc_e
        jsr shtest              ; t in range: the band
        bcc sc_e
        inc cin
        ; the side beyond the band it is on: bit 0, e >= l2p; bit 1, -e >= l2p
sc_e    ldx #1
        ldy ee
        lda ee + 1
        bpl +
        lda #0
        sec
        sbc ee
        tay
        lda #0
        sbc ee + 1
        ldx #2
+       cpy l2p
        sbc l2p + 1
        bcs +
        ldx #0
+       txa
        and cout
        sta cout
        rts


        .include "ktab.inc"     ; planez, the sprite (rx0m, rwt, rpl, rph, its data), shd, sqt,
                                ; bayer, colt, the limit tables (limg, limn and their addresses)
        .cerror * > DDATA, format("the kernel runs into this drive's data: $%04x", *)

        * = LOWTAB              ; a record of its own in the RAM stream mode leaves free
        .include "klow.inc"     ; pzt (planez for the base top's rows), shd, sqt, bayer, colt
lastp   .fill 16                ; the last frame's parameters
shcx0   .byte ?                 ; the shadow's box: its cells' columns, qz + $80
shcx1   .byte ?
shz0    .byte ?
shz1    .byte ?
sbm     .byte ?                 ; sbdec's mask: $f8, or $f0 when no shadow
sbz     .byte ?                 ; SB is all 0 ($ff)
l2p     .word ?                 ; lim + SHRAD + 1 (shclass)
cin     .byte ?                 ; shclass: the corners in the band, the sides all corners are beyond
cout    .byte ?
lastk   .byte ?                 ; the last record's cell
shall   .byte ?                 ; $80: every pixel of the cell in the shadow

; shcell: C = the shadow's box misses the cell (cx, cy): its columns, or the qz of its rows
; (planez grows down the screen)
shcell  lda cx
        cmp shcx0
        bcc sc_yes
        lda shcx1
        cmp cx
        bcc sc_yes
        lda cy
        asl a
        asl a
        asl a
        tay
        lda pzt - PZ0 + 7,y     ; its greatest qz < the box's least?
        sec
        sbc #<P0Z
        eor #$80
        cmp shz0
        bcc sc_yes
        lda pzt - PZ0,y         ; its least > the box's greatest?
        sec
        sbc #<P0Z
        eor #$80
        sta t0
        lda shz1
        cmp t0
        bcc sc_yes
        clc
        rts
sc_yes  sec
        rts


; shr3: A = (A, t0) >> 3, the low byte
shr3    lsr a
        ror t0
        lsr a
        ror t0
        lsr a
        ror t0
        lda t0
        rts

; sx8: A/Y = 8 A (A signed)
sx8     ldy #0
        cmp #$80
        bcc +
        dey
+       sty t0
        asl a
        rol t0
        asl a
        rol t0
        asl a
        rol t0
        ldy t0
        rts

; shco: the shadow's tt, ee at pixel Y / 2 of the row (shrow's; qx: shq, only the ends need it)
shco    lda trow
        clc
        adc sxm,y
        sta tt
        lda trow + 1
        adc sxm + 1,y
        sta tt + 1
        lda erow
        clc
        adc szm,y
        sta ee
        lda erow + 1
        adc szm + 1,y
        sta ee + 1
        rts

        .cerror * > $0500, format("the low tables end at $%04x", *)

        * = DDATA
DCELLS
        .include DRIVEINC
        .cerror * > WFK_END, format("the drive's data ends at $%04x", *)


; ---- the shadow's tests in RAM the framework does not use once the job runs (stream mode):
; page 1's lockstep handlers (FRAMEF from $0139, the pass and SAFE frame code from $0194; the
; ROM's IRQ vector at $0192 and the stack from $01e0 stay). The upload writes them (wf_kernel; the
; UPLOAD handler below $0139 is the framework's until wf_job) ----
        * = $0139
sh_cap1 jsr shq
        lda qx                  ; (qx - sx)^2 + (qz - sz)^2 <= SHRAD^2
        sec
        sbc sx
        pha
        lda sx
        ldy #0
        cmp #$80
        bcc +
        dey
+       sty t1
        lda qx + 1
        sbc t1
        tay
        lda qz
        sec
        sbc sz
        bvs c_no2
        tax
        pla
; circ: C = A/Y (a word) and X (a byte) within SHRAD of 0
circ    cpy #0                  ; |a| <= SHRAD
        beq +
        cpy #$ff
        bne c_no
        eor #$ff
        clc
        adc #1
        beq c_no
+       cmp #SHRAD + 1
        bcs c_no
        sta t1
        txa
        bpl +
        eor #$ff
        clc
        adc #1
+       cmp #SHRAD + 1
        bcs c_no
        tax
        ldy t1
        lda sqt,y
        clc
        adc sqt,x
        bcs c_no
        sta t1
        lda #SHRAD * SHRAD      ; C: SHRAD^2 >= the sum
        cmp t1
        rts
c_no2   pla
c_no    clc
        rts
        .cerror * > $0192, format("page 1's first part ends at $%04x", *)

        * = $0194
; shtest: C = the pixel in the shadow (joystick.shadow_fn): 0 <= t <= n2 and |e| <= lim, or the
; ends' circles (radius SHRAD)
shtest  lda tt + 1
        bmi sh_cap0
        lda n2                  ; t <= n2?
        cmp tt
        lda n2 + 1
        sbc tt + 1
        bcc sh_cap1
        lda ee + 1              ; |e| <= lim: e < 0, lim + e >= 0 (the carry); else lim >= e
        bpl +
        lda ee
        clc
        adc lim
        lda ee + 1
        adc lim + 1
        rts
+       lda lim
        cmp ee
        lda lim + 1
        sbc ee + 1
        rts                     ; C: lim >= |e|
; shq: qx = qxr + Y (pixel Y / 2 of the row), for the ends
shq     tya
        clc
        adc qxr
        sta qx
        lda qxr + 1
        adc #0
        sta qx + 1
        rts
sh_cap0 jsr shq
        lda qx                  ; qx^2 + qz^2 <= SHRAD^2
        ldy qx + 1
        ldx qz
        jmp circ
cvx     .byte 0, 0, 8, 16       ; cells (1, 2, 3) to cvt's offset (vadd)
rowpos  .fill 8                 ; exc, eyc, tcr, ecr at the last row's start
        .cerror * > $01e0, format("page 1's second part ends at $%04x", *)

        * = QUEUE
; ---- k_init: every cell as sent = its static content; no box yet. In the queue's page: it runs
; once, before any frame puts a packet there. First shtop to the broadcast receiver's place
; (wf_kernel's: free once the kernels are in) ----
k_init  ldx #shtop_end - shtop
-       lda shtop_img - 1,x
        sta shtop - 1,x
        dex
        bne -
        lda #$ff                ; no box yet: empty; no sprite row cached
        sta lrow
        sta px0
        sta py0
        lda #0
        sta px1
        sta sbz
        sta full                ; the drive's RAM holds anything: nothing is assumed
        sta wasfull
        lda #8
        sta m08
        ; the static map: A = 128 (2A = $0100), no D, E; EY far off the sprite
        lda #0
        sta a2
        sta d2
        sta d2 + 1
        sta b2
        sta b2 + 1
        sta e2
        sta e2 + 1
        lda #1
        sta a2 + 1
        jsr steps
        jsr mkcv
        lda #0
        sta eyr
        lda #$80
        sta eyr + 1
        lda #1
        sta noshad              ; init: render every cell, no shadow, emit none, keep it as sent
        jsr allcells
        lda #0
        sta noshad
        rts
shtop_img
        .logical WFP_BCAST81
; shtop: A = the base top pixel I's shade << 4 (A: SB's, Y = 2 I), shaded in the shadow; X kept,
; C clear. The band's test inline (shco, shtest); the ends' circles through shtest
shtop   sta t0
        bit shall               ; the cell all in the shadow
        bmi st_in
        lda trow                ; t
        clc
        adc sxm,y
        sta tt
        lda trow + 1
        adc sxm + 1,y
        sta tt + 1
        bmi st_cap              ; t < 0: the near end
        lda n2
        cmp tt
        lda n2 + 1
        sbc tt + 1
        bcc st_cap              ; t > n2: the far end
        lda erow                ; e: |e| <= lim
        clc
        adc szm,y
        sta ee
        lda erow + 1
        adc szm + 1,y
        sta ee + 1
        bpl st_ep
        lda ee                  ; e < 0: lim + e >= 0
        clc
        adc lim
        lda ee + 1
        adc lim + 1
        bcs st_in
        bcc st_base
st_ep   lda lim
        cmp ee
        lda lim + 1
        sbc ee + 1
        bcs st_in
st_base lda t0                  ; C clear
        and #$f0
        rts
st_cap  stx sv
        jsr shtest              ; tt: its ends' circles
        ldx sv
        bcc st_base
st_in   lda #1
        sta sdyn
        lda t0
        lsr a
        lsr a
        lsr a
        lsr a
        tay
        lda shd16,y
        clc                     ; for px: C clear
        rts
shtop_end
        .endlogical
        .cerror shtop_end > WFP_GETBYTE81, format("shtop runs into the core's getbyte: $%04x", shtop_end)
        .cerror * > QUEUE + $100, "k_init runs past the queue's page"
