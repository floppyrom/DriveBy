; parts/end/kernel.s - the end part's 1581 kernel (Wulf64 ABI v2, the bus key, background work):
; the glass jelly's lens, one quarter a unit: of its hires sprite the bytes this level's lens
; reaches, the last KNT bytes of the quarter's order (KPERMn; model.py unit, live_offsets). The
; reference is parts/end/model.py; check_kernel.py compares them in py65, byte for byte.
;
; Pipelined: frame f brings picture f's parameters and sends picture f - 1, drawn in the waits
; after frame f - 1 (k_idle, wulf64/src/drive/idle81.inc); frame 0 sends an empty picture. The
; parameters (k_begin): S (the scroll; its low byte, carried on: S grows by less than 256 a
; picture), the jelly's feet (x - XMIN / 16, y) and squash level as the C64 has them for the
; picture's PAL frame (it runs the physics), and NTX text bytes for the ring (NS slots of SLOT
; bytes: x0, the characters, 0; PAD: none). A picture: the source rows the
; quarter's lens reaches (by direction, from the ellipse's middle) point at the columns of their
; text lines over the quarter's window (NCOL columns from the middle out, built from the ring
; when a line is first met); each lens pixel reads its column's bit.
;
; A lockstep job with WF_JF_Q1, WF_JF_IDLE and WF_JF_VARLEN (one queue page, $0300; each block
; its length, then the unit): memory, code and tables from $0c00 (kdata.inc, the ring), the small
; tables at $0382-$04ff (klow.inc), four ring slots at $0500, the line columns and row tables at
; $0600-$08dd.

        .cpu "6502"
WF_TYPE = WF_1581
        .include "wfkernel.inc"
        .include "kconst.inc"

CB      = $0600                 ; the quarter's lines: NCB slots of NCOL low (rows 0-7), NCOL high
CBSZ    = 2 * NCOL
NCB     = 6
ROWT    = $0800                 ; the source rows by direction: pointer low, high, mask (KROWS each)
UPL     = ROWT
UPH     = ROWT + KROWS
UPM     = ROWT + 2 * KROWS
DNL     = ROWT + 3 * KROWS
DNH     = ROWT + 4 * KROWS
DNM     = ROWT + 5 * KROWS
        .cerror CB + NCB * CBSZ > ROWT || DNM + KROWS > $0900, "the line tables overflow"

        .virtual WFK_ZP
; this frame
scr     .word ?                 ; S
jx      .word ?                 ; the feet
jy      .byte ?
level   .byte ?
; the ring
rslot   .byte ?                 ; the slot the next line goes to
roff    .byte ?                 ; the next byte's offset in it (0: a line starts)
rptr    .word ?
; a quarter
quad    .byte ?
bot     .byte ?                 ; 0: top half, 21: bottom half (its first pixel row)
ey      .byte ?                 ; the ellipse's middle (raster line; the rows above it are "up")
hyc     .byte ?                 ; the first pixel row below the middle
xa      .word ?                 ; the window's first x
yrow    .word ?                 ; a source row's content row
kmx     .byte ?
zr      .byte ?
savx    .byte ?
; a line's columns
gx      .word ?                 ; the glyph's first column
gwid    .byte ?                 ; its width
gp      .word ?                 ; its columns (rows 0-7; rows 8-10 GCN after)
gph     .word ?
cp      .word ?                 ; the next character
dd      .byte ?                 ; the column's x less the glyph's first (signed)
cbp     .word ?                 ; the slot's columns
ncl     .byte ?
; the pixels
ti      .word ?
tj      .word ?
rp      .word ?
zox     .byte ?
qyj     .byte ?
nrw     .byte ?
ob      .byte ?
rb      .fill 3
hr      .byte ?
nrp     .word ?                 ; this level's NROWT, QYT
qyp     .word ?
t0      .word ?
t1      .word ?
cbph    .word ?                 ; the slot's high columns
coff    .byte ?                 ; the character's offset in its ring slot
lnb     .byte ?                 ; the source row's line (low byte)
curslot .byte ?                 ; its column slot ($ff: not looked up yet)
savy    .byte ?
savy2   .byte ?
cbtl    .fill NCB               ; the column slots' tags: the line, the window's x, its high byte
cbtx    .fill NCB               ; with the side in bit 7 ($ff: none); kept from picture to picture
cbth    .fill NCB
cbu     .fill NCB               ; used this picture
oi      .byte ?                 ; the picture's next byte in OUTB
myq     .byte ?                 ; this node's quarter (wfn_first)
rdone   .byte ?                 ; 0: a picture to draw (k_idle)
zm      .word ?                 ; a row's bytes; k_frame: n, the first sent
slev    .byte ?                 ; the level of the picture to send
ob3     .byte ?                 ; the row's first byte in OUTB
kpp     .word ?                 ; k_frame: the send order
zpend
        .endv
        .cerror zpend > $100, format("the zero page runs to $%04x", zpend)

        * = WFK_START - 2
        .word WFK_START
        jmp k_init
        jmp k_frame
        jmp k_begin
        jmp idle_wait           ; k_wait (WF_JF_IDLE)
IDLE_MIXED = 0                  ; four 1581s only
IDLE_PASSES = 0                 ; one pass a frame
IDLE_ALLBLK = 1                 ; a block every frame: no wait for the marker
        .include "idle81.inc"

; ---- k_init: the ring's slots empty, an empty picture for frame 0 ----
k_init  jsr idle_init
        lda #0
        sta scr                 ; S carries on from 0
        sta scr + 1
        ldx #63 - 1
-       sta OUTB,x
        dex
        bpl -
        lda #ROUND              ; the empty picture's level
        sta level
        lda #1
        sta rdone
        ldx #NS - 1
-       lda rgl,x
        sta rptr
        lda rgh,x
        sta rptr + 1
        lda #0
        tay
        sta (rptr),y            ; x0 at offset 0, the end at 1: an empty line
        iny
        sta (rptr),y
        dex
        bpl -
        lda #0
        sta rslot
        sta roff
        rts

; ---- k_begin: the last picture finished, the parameters of the next, every block's length ----
k_begin jsr idle_sync           ; a picture the pulse cut off: finish it
        lda rdone
        bne +
        lda myq
        jsr quarter             ; late: not done in the waits
        lda #1
        sta rdone
+       lda level               ; the level of the picture this frame sends
        sta slev
        lda wfn_param           ; S: its low byte, on from the last S (it grows by less than 256)
        cmp scr
        bcs +
        inc scr + 1
+       sta scr
        lda wfn_param + 1       ; jx - XMIN / 16
        clc
        adc #<(XMIN / 16)
        sta jx
        lda #0
        adc #>(XMIN / 16)
        sta jx + 1
        lda wfn_param + 2       ; jy, level
        sta jy
        lda wfn_param + 3
        sta level
        ldx #0
-       lda wfn_param + 4,x
        cmp #PAD
        beq +
        jsr rput
+       inx
        cpx #NTX
        bne -
        ; the blocks' lengths: 1 + their units' bytes at the level sent (the plan's order, the
        ; sender's slot in wfn_pflg bits 0-1: its quarter)
        ldx #0
kb_len  cpx wfn_nplan
        beq kb_end
        lda wfn_pflg,x
        and #3
        asl a
        asl a
        asl a
        ora slev
        tay
        lda KNT,y
        clc
        adc #1
        sta wfn_plen,x
        inx
        bne kb_len
kb_end  lda #0                  ; the next picture: drawn in the waits
        sta rdone
        rts

; rput: A = a text byte into the ring (X kept)
rput    ldy roff
        bne +
        pha                     ; a line starts: its slot
        ldy rslot
        lda rgl,y
        sta rptr
        lda rgh,y
        sta rptr + 1
        pla
        ldy #0
        sta (rptr),y            ; x0
        iny
        sty roff
        rts
+       sta (rptr),y
        iny
        sty roff
        cmp #0
        bne +
        sta roff                ; the line's end: the next slot
        lda rslot
        clc
        adc #1
        and #NS - 1
        sta rslot
+       rts

; ---- k_frame: the unit (quarter wfn_first, one a node): its length n, then the last picture's n
; bytes, straight into the queue page, every byte xored with the bus key (wf_bkey) ----
        .weak
KFAST   = 0                     ; tests: 1: no drawing, empty pictures, the C64's side alone
        .endweak
k_frame lda wfn_first
        and #3
        sta myq
        tax
        lda kpl,x               ; its order
        sta kpp
        lda kph,x
        sta kpp + 1
        txa
        asl a
        asl a
        asl a
        ora slev
        tay
        lda KNT,y               ; n: the last n of the order
        sta zm
        lda kml,x               ; the order's length
        sec
        sbc zm
        sta zm + 1              ; the first one sent
        ldy wfn_qoff
        lda zm
        eor wfn_bkey
        sta (wfn_qptr),y
        sty oi
-       ldy zm + 1
        lda (kpp),y
        tax
        lda OUTB,x
        eor wfn_bkey
        inc oi
        ldy oi
        sta (wfn_qptr),y
        inc zm + 1
        dec zm
        bne -
        jmp WFK_FULL            ; the core sends 1 + n bytes: wfn_plen
kpl     .byte <KPERM0, <KPERM1, <KPERM2, <KPERM3
kph     .byte >KPERM0, >KPERM1, >KPERM2, >KPERM3
kml     .byte NLT, NLT, NLB, NLB

; ---- k_idle: the next picture (the waits after k_frame) ----
k_idle  lda rdone
        bne +
        .if !KFAST
        lda myq
        jsr quarter
        .endif
        lda #1
        sta rdone
+       rts

; quarter: A = the quarter (0 top left, 1 top right, 2 bottom left, 3 bottom right) into OUTB,
; its sprite's bytes (the rows no level reaches left as they are)
quarter sta quad
        ldy #0
        sty ob3
        and #2
        beq +
        ldy #21
+       sty bot
        ldx level
        lda jy                  ; the ellipse's middle
        sec
        sbc SQB,x
        sta ey
        lda HYCT,x
        sta hyc
        lda qxlo,x              ; this level's tables
        sta px_qx + 1
        lda qxhi,x
        sta px_qx + 2
        lda nrlo,x
        sta nrp
        lda nrhi,x
        sta nrp + 1
        lda qylo,x
        sta qyp
        lda qyhi,x
        sta qyp + 1
        lda quad                ; the window: right, x = jx on; left, x = jx - NCOL on
        and #1
        beq +
        lda jx
        sta xa
        lda jx + 1
        sta xa + 1
        lda #$c8                ; iny: the columns from the middle out
        ldy #0
        ldx #$66                ; ror ob: the pixels from the middle go to the right
        bne ++
+       sec
        lda jx
        sbc #NCOL
        sta xa
        lda jx + 1
        sbc #0
        sta xa + 1
        lda xa + 1              ; the side in the column slots' tags
        ora #$80
        sta xa + 1
        lda #$88                ; dey
        ldy #NCOL - 1
        ldx #$26                ; rol ob
+       sta bc_s1
        sta bc_s2
        sta bc_s3
        sta bc_s4
        sty bl_y0 + 1
        stx px_rot
        ldy #NCB - 1            ; the column slots: those not used last time are dropped
-       lda cbu,y
        bne +
        lda #$ff
        sta cbth,y
+       lda #0
        sta cbu,y
        dey
        bpl -
        ; the source rows
        lda bot
        bne +
        ldx level               ; the top half: up only
        lda KUPT,x
        jsr rowsup
        jmp ++
+       ldx level
        lda KUPB,x
        bmi +                   ; none up
        jsr rowsup
+       ldx level
        lda KDNB,x
        jsr rowsdn
+                               ; the pixel rows
        lda #0
        sta hr
pr_row  lda bot
        clc
        adc hr                  ; hy
        tax
        ldy LIVT,x              ; a row no level reaches is never sent
        bne +
        jmp pr_next
+       cmp hyc
        bcs pr_dn
        eor #$ff                ; up: j = hyc - 1 - hy
        adc hyc                 ; C = 0
        ldx #<UPL
        ldy #<UPH
        bne pr_j
pr_dn   sbc hyc                 ; down: j = hy - hyc (C = 1)
        ldx #<DNL
        ldy #<DNH
pr_j    stx px_rpl + 1
        sty px_rph + 1
        cmp #NJ
        bcs pr_zero
        tay
        lda (nrp),y
        beq pr_zero
        sta nrw
        lda (qyp),y
        sta qyj
        lda til,y               ; tj = T + 32 j
        sta tj
        lda tih,y
        sta tj + 1
        lda px_rpl + 1          ; the mask table: KROWS after the high bytes
        clc
        adc #2 * KROWS
        sta px_rpm + 1
        lda #0
        sta rb
        sta rb + 1
        sta rb + 2
        lda nrw                 ; from the top of n's byte down
        sec
        sbc #1
        ora #7
        tax
        jsr pixels
        ldy ob3                 ; the row's bytes: rb from the middle out
        lda quad
        lsr a
        bcs +
        lda rb + 2              ; left: right to left
        sta OUTB,y
        lda rb + 1
        sta OUTB + 1,y
        lda rb
        sta OUTB + 2,y
        jmp pr_next
+       lda rb
        sta OUTB,y
        lda rb + 1
        sta OUTB + 1,y
        lda rb + 2
        sta OUTB + 2,y
        jmp pr_next
pr_zero ldy ob3
        lda #0
        sta OUTB,y
        sta OUTB + 1,y
        sta OUTB + 2,y
pr_next lda ob3
        clc
        adc #3
        sta ob3
        inc hr
        lda hr
        cmp #21
        bcs +
        jmp pr_row
+       rts

; pixels: X = the first i (n - 1 | 7), down to 0: the row's pixels into rb (byte i / 8)
pixels
px_l    cpx nrw
        bcs px_z
px_qx   lda QXT,x               ; this level's qx
        adc qyj                 ; C = 0: i < n
        tay                     ; q
        lda til,x
        sta ti
        lda tih,x
        sta ti + 1
        lda (ti),y              ; ox
        sta zox
        lda (tj),y              ; oy
        tay
px_rpl  lda UPL,y               ; UPL or DNL
        sta rp
px_rph  lda UPH,y
        sta rp + 1
px_rpm  lda UPM,y
        ldy zox
        and (rp),y
        cmp #1                  ; C: the pixel
px_rot  ror ob                  ; ror or rol
        txa
        and #7
        bne +
        txa
        lsr a
        lsr a
        lsr a
        tay
        lda ob
        sta rb,y
+       dex
        bpl px_l
        rts
px_z    clc
        bcc px_rot

; rowsup, rowsdn: the row tables for k = 0 .. A (the source rows above the middle, then below)
rowsup  sta kmx
        lda #<UPL
        sta mr_l + 1
        lda #<UPH
        sta mr_h + 1
        lda #<UPM
        sta mr_m + 1
        sta mr_m0 + 1
        lda #$c6                ; dec: up the text
        sta mr_d
        lda ey                  ; the content row of line ey - 1: S + ey - 1 - TOP
        sec
        sbc #TOP + 1
        jmp rows
rowsdn  sta kmx
        lda #<DNL
        sta mr_l + 1
        lda #<DNH
        sta mr_h + 1
        lda #<DNM
        sta mr_m + 1
        sta mr_m0 + 1
        lda #$e6                ; inc: down
        sta mr_d
        lda ey                  ; S + ey - TOP
        sec
        sbc #TOP
rows    clc
        adc scr
        sta yrow
        lda scr + 1
        adc #0
        sta yrow + 1
        lda yrow + 1            ; the first row's line: (row >> 4) & 255
        sta t0
        lda yrow
        lsr t0
        ror a
        lsr t0
        ror a
        lsr t0
        ror a
        lsr t0
        ror a
        sta lnb
        lda #$ff
        sta curslot
        ldx #0
mr_k    lda yrow
        and #15
        sec
        sbc #ROW0
        cmp #GHEIGHT
        bcs mr_none
        sta zr
        ldy curslot             ; the line's columns (looked up once a line)
        bpl +
        lda lnb
        jsr getcb
        sty curslot
+       lda zr
        cmp #8                  ; rows 8-10: the high bytes
        lda cbal,y
        bcc +
        adc #NCOL - 1
+
mr_l    sta UPL,x
        lda cbah,y
        adc #0
mr_h    sta UPH,x
        ldy zr
        lda bitr,y
mr_m    sta UPM,x
        jmp mr_n
mr_none lda #0
mr_m0   sta UPM,x
mr_n    lda mr_d
        cmp #$c6
        bne mr_inc
        lda yrow                ; up: the row before (and the line before after its row 0)
        and #15
        bne +
        dec lnb
        lda #$ff
        sta curslot
+       lda yrow
        bne +
        dec yrow + 1
+       dec yrow
        jmp mr_x
mr_inc  inc yrow                ; down: the next row
        bne +
        inc yrow + 1
+       lda yrow
        and #15
        bne mr_x
        inc lnb
        lda #$ff
        sta curslot
mr_x    inx
        cpx kmx
        beq mr_k
        bcc mr_k
        rts
mr_d    .byte 0

; getcb: A = a line (low byte): Y = the column slot of it over this window and side, built when
; no slot has it (X kept)
getcb   sta t1
        ldy #NCB - 1
-       lda cbtl,y
        cmp t1
        bne +
        lda cbtx,y
        cmp xa
        bne +
        lda cbth,y
        cmp xa + 1
        bne +
        lda #1
        sta cbu,y
        rts
+       dey
        bpl -
        ldy #NCB - 1            ; a slot not used this picture
-       lda cbu,y
        beq +
        dey
        bpl -
        .byte $02               ; none: the quarter reaches more lines than NCB; cannot happen
+       lda #1
        sta cbu,y
        lda t1
        sta cbtl,y
        lda xa
        sta cbtx,y
        lda xa + 1
        sta cbth,y
        stx savx
        sty savy
        lda t1
        jsr build
        ldx savx
        ldy savy
        rts

; build: the columns xa .. xa + NCOL - 1 of line A (ring slot A mod NS) into slot Y (right: from
; its start; left: from its end), rows 0-7 low, rows 8-10 NCOL bytes after
build   and #NS - 1
        tax
        lda cbal,y
        sta cbp
        clc
        adc #NCOL
        sta cbph
        lda cbah,y
        sta cbp + 1
        adc #0
        sta cbph + 1
        lda rgl,x
        sta cp
        lda rgh,x
        sta cp + 1
        ldy #0
        lda (cp),y              ; x0
        sta gx
        sty gx + 1
bs_l    iny                     ; the glyphs left of the window: gx + w + 1 <= xa
        lda (cp),y
        bne +
        jmp bl_zero             ; the line ends first
+       tax
        lda gx
        sec
        adc GW - CH0,x
        sta t0
        lda gx + 1
        adc #0
        sta t0 + 1
        lda xa
        cmp t0
        lda xa + 1
        and #$7f                ; the side bit off
        sbc t0 + 1
        bcc bs_in
        lda t0
        sta gx
        lda t0 + 1
        sta gx + 1
        jmp bs_l
bs_in   sty coff
        txa
        jsr gset
        sec                     ; dd = xa - gx: at most the width; before the line: -NCOL or less
        lda xa                  ; is all of the window
        sbc gx
        sta dd
        lda xa + 1
        and #$7f
        sbc gx + 1
        beq bl_go               ; 0 .. w
        cmp #$ff
        bne bl_zero
        lda dd
        cmp #256 - NCOL + 1
        bcc bl_zero
bl_go   lda #NCOL
        sta ncl
bl_y0   ldy #0                  ; the first column's index: 0 or NCOL - 1
        lda dd
        bpl bc_gl
bc_z    lda #0                  ; before the line
        sta (cbp),y
        sta (cbph),y
bc_s1   iny                     ; iny or dey
        dec ncl
        beq bc_end
        inc dd
        bne bc_z
bc_gl   ldx dd
bc_g    cpx gwid
        bcs bc_gap
bc_lo   lda $ffff,x             ; the glyph's columns: rows 0-7
        sta (cbp),y
bc_hi   lda $ffff,x             ; rows 8-10
        sta (cbph),y
        inx
bc_s2   iny
        dec ncl
        bne bc_g
bc_end  rts
bc_gap  lda #0                  ; the gap after a glyph
        sta (cbp),y
        sta (cbph),y
bc_s3   iny
        dec ncl
        beq bc_end
        sty savy2               ; the next glyph
        inc coff
        ldy coff
        lda (cp),y
        beq bc_rest
        jsr gset
        ldy savy2
        ldx #0
        jmp bc_g
bc_rest ldy savy2               ; the line's end: the rest 0
        lda #0
-       sta (cbp),y
        sta (cbph),y
bc_s4   iny
        dec ncl
        bne -
        rts
bl_zero ldy #CBSZ - 1           ; nothing of the line in the window
        lda #0
-       sta (cbp),y
        dey
        bpl -
        rts

; gset: A = a character: its width, and its columns into bc_lo, bc_hi
gset    sec
        sbc #CH0
        tax
        lda GW,x
        sta gwid
        lda GOL,x
        sta bc_lo + 1
        clc
        adc #<GCN
        sta bc_hi + 1
        lda GOH,x
        sta bc_lo + 2
        adc #>GCN
        sta bc_hi + 2
        rts

; ---- tables ----
        ; a glyph row's bit (rows 8-10 in the high byte)
bitr    .byte 1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4
til     .byte <(T + 32 * range(NI))
tih     .byte >(T + 32 * range(NI))
cbal    .byte <(CB + CBSZ * range(NCB))
cbah    .byte >(CB + CBSZ * range(NCB))
RSLOTS  = [RING + SLOT * range(NS - 4)] .. [$0500 + SLOT * range(4)]
rgl     .byte <RSLOTS
rgh     .byte >RSLOTS
qxlo    .byte <(QXT + NI * range(8))
qxhi    .byte >(QXT + NI * range(8))
nrlo    .byte <(NROWT + NJ * range(8))
nrhi    .byte >(NROWT + NJ * range(8))
qylo    .byte <(QYT + NJ * range(8))
qyhi    .byte >(QYT + NJ * range(8))

        .include "kdata.inc"
RING    .fill (NS - 4) * SLOT   ; four more slots: RSLOTS
OUTB    .fill 63                ; the picture drawn in the waits (its sprite)
kend
        .cerror kend > WFK_END, format("the kernel runs to $%04x", kend)

        * = $0382
        .include "klow.inc"
        .cerror * > $0500, format("the low tables run to $%04x", *)
        .cerror $0500 + 4 * SLOT > $0600, "the ring's low slots overflow"
