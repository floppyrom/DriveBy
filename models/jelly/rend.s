; rend.s - the jelly drawing drive (parts/jelly/README.md): from the exchanged outlines its unit, as
; models/jelly/draw.py makes it (Drive.unit, exact). Included by parts/jelly/rendk.s and, for py65,
; by models/jelly/check_render.py's harness, which define the addresses below (the tables:
; draw.py tables).
;
; The outlines at OB: blob k at OB + 16 k: x >> 1 by point, then y. draw makes the unit's bytes at
; OUT, on of them, for the blobs OWN0 (0 or 2) and OWN0 + 1; dr_init first: nothing drawn yet.
;
; Positions are in 1/32 pixel, 256 a cell (cx fx, cy fy); a segment's half step hx, hy goes by a
; second difference ddx, ddy a segment, which holds for the four segments of a raw edge.
;
; By blob and row (index 25 k + row, blobs 0-2) the new spans' first and last columns are at NSL,
; NSE (first 255: none). By own blob and row: what the screen three pictures back has (three rings
; of 100 bytes at HIST: 25 firsts, 25 lasts by own blob) and the cells sure to have their colour
; (CL, CE).

N       = 8                     ; points an outline
END     = 255                   ; draw.py's
LISTC    = 180
LISTMSK   = 220
ROWMSK    = 221
        .weak
OUTMAX  = 223                   ; the unit's most bytes
        .endweak
ROOM    = 20                    ; left free by the restores: the longest record

; ---- zero page ----
k       = ZB                    ; the blob
own     = k + 1                 ; 0, 1: an own blob
fx      = own + 1               ; the position
cx      = fx + 1
fy      = cx + 1
cy      = fy + 1
hxl     = cy + 1                ; the half step
hxh     = hxl + 1
hyl     = hxh + 1
hyh     = hyl + 1
ddxl    = hyh + 1               ; its step a segment
ddxh    = ddxl + 1
ddyl    = ddxh + 1
ddyh    = ddyl + 1
ex      = ddyh + 1              ; this raw edge
ey      = ex + 1
ei      = ey + 1                ; its number
seg     = ei + 1                ; segments left of it
sid     = seg + 1               ; the sample's number (2 a segment)
t0      = sid + 1
t1      = t0 + 1
t2      = t1 + 1
row     = t2 + 1                ; encode: the row
wra     = row + 1               ; the window's cell of the row's column 0 (8 bits: wraps)
rend    = wra + 1               ; the row's end in the window
wtop    = rend + 1              ; the window: first row, last row, first column, width
wbot    = wtop + 1
wx0     = wbot + 1
ww      = wx0 + 1
rpl     = ww + 1                ; the row's position (40 row)
rph     = rpl + 1
last    = rph + 1               ; the last record's first column + 3 (bit 7: no record yet)
dl      = last + 1              ; the span's first column less that
left    = dl + 1                ; the span: first, last column
right   = left + 1
ncb     = right + 1             ; its cells so far
wi      = ncb + 1               ; the window's cell
ang     = wi + 1                ; the last edge cell's angle
ngap    = ang + 1               ; the runs without samples, the first one's place, cells, value
n1      = ngap + 1
nf      = n1 + 1
gv      = nf + 1
gs      = gv + 1                ; a gap's first cell in the window
ol      = gs + 1                ; the old span
oe      = ol + 1
ca      = oe + 1                ; the cells sure of their colour
cb      = ca + 1
np      = cb + 1                ; lower blobs in the row: PL, PE
lowi    = np + 1                ; 1: a lower one meets the span
rl      = lowi + 1              ; cells to put back before and after the span
rr      = rl + 1
ra      = rr + 1                ; runs: a range of columns
rb      = ra + 1
on      = rb + 1                ; the unit's bytes so far
nr      = on + 1                ; the restores: from OUT + nr to OUTMAX, the last one first
hlp     = nr + 1                ; the ring: the own blob's firsts, lasts (2 each)
hep     = hlp + 2
ring    = hep + 2               ; its place now: 0, 100, 200
; the ring's rows with spans, by its three pictures and own blob: first,
rtop    = ring + 1
rbot    = rtop + 6              ; last (more than any: none)
rx      = rbot + 6              ; this one's place there
rmax    = rx + 1                ; the last row to look at
; the other blobs near this one, the highest first: the number, or, of
no      = rmax + 1
oj      = no + 1                ; a lower one, its spans' place in NSL with bit 7 set
ci      = oj + 3                ; the own blob's row in CL, in NSL
ni      = ci + 1
a1      = ni + 1                ; the body's first and last column
b1      = a1 + 1
n2      = b1 + 1
mb      = n2 + 1                ; a mask's byte
cf      = mb + 1
PL      = cf + 1                ; the lower ones in the row
PE      = PL + 3
PX      = PE + 3                ; the outline, its first two points again at the end
PY      = PX + N + 2
WROW     = PY + N + 2           ; by row: the window's cell of column 0
CODES   = WROW + 25             ; the row's codes by column (from left)
ZEND    = CODES + 24
        .cerror ZEND > $100, "zero page"
; elsewhere: BXL, BXR, BXT, BXB: the boxes by blob, in cells: first, last column, first, last row

; ---- the outline's walk ----
; walk0: blob k's outline: the start, the first half step
walk0   lda k
        asl a
        asl a
        asl a
        asl a
        tax
        ldy #0
-       lda OB,x
        sta PX,y
        lda OB + N,x
        sta PY,y
        inx
        iny
        cpy #N
        bne -
        lda PX
        sta PX + N
        lda PX + 1
        sta PX + N + 1
        tay
        lda PY
        sta PY + N
        lda PY + 1
        sta PY + N + 1
        lda PX                  ; x = 8 (5 x0 + 3 x1 + 4)
        jsr mix
        asl a
        rol t1
        asl a
        rol t1
        asl a
        rol t1
        sta fx
        lda t1
        sta cx
        lda PY                  ; y = 4 (5 y0 + 3 y1 + 4)
        ldy PY + 1
        jsr mix
        asl a
        rol t1
        asl a
        rol t1
        sta fy
        lda t1
        sta cy
        lda #0
        sta ei
        sta sid
        lda PX + 1              ; hx = 8 e, hy = 4 f
        sec
        sbc PX
        sta ex
        jsr times4
        asl a
        sta hxl
        lda t1
        rol a
        sta hxh
        lda PY + 1
        sec
        sbc PY
        sta ey
        jsr times4
        sta hyl
        lda t1
        sta hyh
        rts
; A, t1 = 5 A + 3 Y + 4
mix     sta t0
        sty t2
        ldy #0
        sty t1
        asl a
        rol t1
        asl a
        rol t1
        adc t0                  ; C = 0
        bcc +
        inc t1
        clc
+       ldy #3
-       adc t2
        bcc +
        inc t1
        clc
+       dey
        bne -
        adc #4
        bcc +
        inc t1
+       rts
; A, t1 = 4 A (signed)
times4  ldy #0
        cmp #$80
        bcc +
        dey
+       sty t1
        asl a
        rol t1
        asl a
        rol t1
        rts

; edge: raw edge ei's second differences: ddx = 2 (e' - e), ddy = f' - f
edge    ldx ei
        lda PX + 2,x
        sec
        sbc PX + 1,x
        tay
        sec
        sbc ex
        sty ex
        asl a
        sta ddxl
        lda #0
        adc #$ff
        eor #$ff
        sta ddxh
        lda PY + 2,x
        sec
        sbc PY + 1,x
        tay
        sec
        sbc ey
        sty ey
        sta ddyl
        cmp #$80
        lda #0
        adc #$ff
        eor #$ff
        sta ddyh
        lda #4
        sta seg
        rts

step    .macro                  ; the position a half step on
        lda fx
        clc
        adc hxl
        sta fx
        lda cx
        adc hxh
        sta cx
        lda fy
        clc
        adc hyl
        sta fy
        lda cy
        adc hyh
        sta cy
        .endm
hstep   .macro                  ; the next segment's half step
        lda hxl
        clc
        adc ddxl
        sta hxl
        lda hxh
        adc ddxh
        sta hxh
        lda hyl
        clc
        adc ddyl
        sta hyl
        lda hyh
        adc ddyh
        sta hyh
        .endm

; ---- blob k's spans alone ----
spmark  .macro                  ; the sample's column into its row's span
        ldy cy
        lda cx
        cmp (hlp),y
        bcs +
        sta (hlp),y
+       cmp (hep),y
        bcc +
        sta (hep),y
+
        .endm
spans   ldx k
        lda K25,x
        clc                     ; hlp, hep: free until encode
        adc #<NSL
        sta hlp
        lda #>NSL
        adc #0
        sta hlp + 1
        lda hlp
        clc
        adc #NSE - NSL
        sta hep
        lda hlp + 1
        adc #0
        sta hep + 1
        lda K25,x
        tax
        jsr noneat
        jsr walk0
sp_e    jsr edge
sp_s    #spmark
        #step
        #spmark
        #step
        #hstep
        dec seg
        beq +
        jmp sp_s
+       inc ei
        lda ei
        cmp #N
        beq +
        jmp sp_e
+       rts
; the 25 spans from X on: none
noneat  ldy #5
-       lda #255
        .for i := 0, i < 25, i += 5
        sta NSL + i,x
        .endfor
        lda #0
        .for i := 0, i < 25, i += 5
        sta NSE + i,x
        .endfor
        inx
        dey
        bne -
        rts

; ---- an own blob's window: by cell its best sample's closeness (WD; 0: none) and number (WS) ----
wmark   .macro                  ; \1: 0, 1: the segment's first or second sample
        ldy cy
        lda WROW,y
        clc
        adc cx
        tay
        ldx fx
        lda SQ,x
        ldx fy
        clc
        adc SQ,x
        cmp WD,y
        bcc +
        sta WD,y
        ldx sid
        txa
        .if \1
        ora #1
        .endif
        sta WS,y
        lda fx                  ; in 1/4 pixel
        lsr a
        lsr a
        lsr a
        sta SFX + \1,x
        lda fy
        lsr a
        lsr a
        lsr a
        sta SFY + \1,x
+
        .endm
; mark: the outline walked, 64 steps: each one's column and row, and the normal of its segment
mark    jsr walk0
mk_e    jsr edge
mk_s    #wmark 0
        #step
        #wmark 1
        #step
        ldx hxl                 ; the segment's angle: its normal (hy, -hx) in 24 steps
        lda hxh
        beq +
        jsr absx
+       lda LOG,x
        sta t0
        ldx hyl
        lda hyh
        beq +
        jsr absx
+       lda t0
        sec
        sbc LOG,x
        eor #$80
        tax
        lda AT,x                ; 0-6
        bit hyh
        bmi mk_dn
        bit hxh
        bmi mk_a
        eor #$ff                ; 24 - q (0: 0)
        sec
        adc #24
        cmp #24
        bne mk_a
        lda #0
        beq mk_a
mk_dn   bit hxh
        bmi +
        clc                     ; 12 + q
        adc #12
        bne mk_a
+       eor #$ff                ; 12 - q
        sec
        adc #12
mk_a    ldx sid
        sta EAN,x               ; by sample
        inx
        sta EAN,x
        inx
        stx sid
        #hstep
        dec seg
        beq +
        jmp mk_s
+       inc ei
        lda ei
        cmp #N
        beq +
        jmp mk_e
+       rts
; X = |v| for v = A (high, not 0) X (low), at most 255
absx    cmp #$ff
        bne +
        txa
        eor #$ff
        tax
        inx
        bne ++
+       ldx #255
+       rts

; ---- the box of blob k's points: t0 the least x, t1 the greatest, t2 y, wi y; in cells: BXL - BXB
; ----
rawbox  lda k
        asl a
        asl a
        asl a
        asl a
        tay
        lda #$ff
        sta t0
        sta t2
        lda #0
        sta t1
        sta wi
        ldx #N
-       lda OB,y
        cmp t0
        bcs +
        sta t0
+       cmp t1
        bcc +
        sta t1
+       lda OB + N,y
        cmp t2
        bcs +
        sta t2
+       cmp wi
        bcc +
        sta wi
+       iny
        dex
        bne -
        ldx k
        lda t0
        lsr a
        lsr a
        sta BXL,x
        lda t1
        lsr a
        lsr a
        sta BXR,x
        lda t2
        lsr a
        lsr a
        lsr a
        sta BXT,x
        lda wi
        lsr a
        lsr a
        lsr a
        cmp #25
        bcc +
        lda #24
+       sta BXB,x
        rts
; C = 1 when blob X's box comes within 2 columns of blob Y's, in the same rows
near    lda BXB,x
        cmp BXT,y
        bcc nn_no
        lda BXB,y
        cmp BXT,x
        bcc nn_no
        lda BXR,x
        adc #1                  ; C = 1: + 2
        cmp BXL,y
        bcc nn_no
        lda BXR,y
        adc #1
        cmp BXL,x
nn_no   rts

; ---- the unit ----
; dr_init: before the first frame (a macro: a kernel has it where the work area is then, but not in
; WD, HIST, CL or CE)
dr_initm .segment
dr_init lda #0                  ; nothing drawn: the ring's spans none, no colour sure
        sta ring
        sta pvalid
        tax
-       sta WD,x
        inx
        bne -
        ldx #5
-       lda #255
        sta rtop,x
        lda #0
        sta rbot,x
        dex
        bpl -
        ldx #24
-       lda #255
        .for i := 0, i < 6, i += 1
        sta HIST + 50 * i,x
        .endfor
        sta CL,x
        sta CL + 25,x
        lda #0
        .for i := 0, i < 6, i += 1
        sta HIST + 25 + 50 * i,x
        .endfor
        sta CE,x
        sta CE + 25,x
        dex
        bpl -
        rts
        .endsegment

draw    ldx #3                  ; every blob's box, the own ones' eyes
-       stx k
        jsr rawbox
        lda k
        sec
        sbc OWN0
        cmp #2
        bcs +
        jsr eyes
+       ldx k
        dex
        bpl -
        ; the spans of the lower blobs of the other drive that come near an own
        lda OWN0
        beq +                   ; one: 0 and 1 for the second drive
        inx                     ; X = 0
-       stx k
        ldy #2
        jsr near
        bcs dr_sp
        iny
        jsr near
        bcc dr_ns
dr_sp   jsr spans
dr_ns   ldx k
        inx
        cpx #2
        bne -
+       lda #6                  ; the head: eyes
        sta on
        lda #OUTMAX
        sta nr
        lda #0
        sta own
        lda OWN0
        sta k
        jsr blob
        inc own
        inc k
        jsr blob
        lda ring                ; the next picture's screen
        clc
        adc #100
        bcc +
        lda #0
+       sta ring
        lda #1
        sta pvalid
        ldx on                  ; the restores after the blocks, and their count
        ldy nr
        cpy on                  ; written over by the blocks, never seen: none
        bcs +
        ldy #OUTMAX
        sty nr
+
-       cpy #OUTMAX
        beq +
        lda OUT,y
        sta OUT,x
        inx
        iny
        bne -
+       lda #OUTMAX
        sec
        sbc nr
        lsr a
        sta OUT,x
        inx
        stx on
        rts

; own blob k's eyes (its number less OWN0 in A), at 3 of it: the box's middle and its move
eyes    sta mb
        asl a
        adc mb
        tax
        lda t0
        clc
        adc t1
        ror a
        jsr eymid
        sty mb
        asl a                   ; x = 2 cx + 13
        ldy #0
        bcc +
        iny
        clc
+       adc #13
        sta OUT,x
        bcc +
        iny
+       sty n2                  ; bit 8
        lda t2
        clc
        adc wi
        ror a
        inx
        jsr eymid
        dex
        pha
        tya                     ; 3 (ly + 1) + lx + 1
        sty cf
        asl a
        adc cf
        adc mb
        lsr n2
        bcc +
        ora #$80
+       sta OUT + 2,x
        pla
        ldy k
        clc
        adc EYEY,y              ; + 40 - the blob's offset
        sta OUT + 1,x
        rts

; the middle A, the last frame's at PCX + X (no last frame: this one): Y = its move's sign + 1; A
; kept
eymid   ldy pvalid
        bne +
        sta PCX,x
+       ldy #1
        cmp PCX,x
        beq +
        iny
        bcs +
        ldy #0
+       sta PCX,x
        rts

; own blob k (own): its block
blob    ldy k                   ; the window: the box in cells
        lda BXL,y
        sta wx0
        lda BXR,y
        sec
        sbc wx0
        adc #0                  ; C = 1: + 1
        sta ww
        lda BXT,y
        sta wtop
        lda BXB,y
        sta wbot
        ldx wtop
        lda #0
        sec
        sbc wx0
-       sta WROW,x
        clc
        adc ww
        cpx wbot
        inx
        bcc -
        jsr mark
        ; fall through: the block

        ; the rows to look at: the window's and those of the last three pictures'
encode  ldx own
        lda wtop                ; spans
        sta row
        lda wbot
        sta rmax
        ldy #3
-       lda rtop,x
        cmp row
        bcs +
        sta row
+       lda rbot,x
        cmp rmax
        bcc +
        sta rmax
+       inx
        inx
        dey
        bne -
        ldx own                 ; now this picture's: rtop, rbot + own, + 2 or + 4 by the ring
        lda ring
        beq +
        inx
        inx
        cmp #100
        beq +
        inx
        inx
+       stx rx
        lda wtop
        sta rtop,x
        lda wbot
        sta rbot,x
        ldy #0                  ; the other blobs near it
        ldx #3
-       cpx k
        beq en_ox
        sty no
        ldy k
        jsr near
        ldy no
        bcc en_ox
        txa
        cpx k
        bcs +
        lda K25,x
        ora #$80
+       sta oj,y
        iny
en_ox   dex
        bpl -
        sty no
        lda own                 ; the ring: 50 own past ring
        beq +
        lda #50
+       clc
        adc ring
        adc #<HIST              ; C = 0
        sta hlp
        lda #>HIST
        adc #0
        sta hlp + 1
        lda hlp
        clc
        adc #25
        sta hep
        lda hlp + 1
        adc #0
        sta hep + 1
        lda own
        beq +
        lda #25
+       clc
        adc row
        sta ci
        ldx k
        lda K25,x
        clc
        adc row
        sta ni
        lda own                 ; the first own blob's spans: from here
        bne +
        lda K25,x
        tax
        jsr noneat
+       lda row                 ; 40 row
        asl a
        asl a
        asl a
        sta t0
        ldx #0
        stx rph
        asl a
        rol rph
        asl a
        rol rph
        adc t0                  ; C = 0
        bcc +
        inc rph
+       sta rpl
        lda #$80                ; no last record
        sta last
        lda #END                ; the first row, once there is one
        ldx on
        sta OUT,x

; ---- a row ----
er      ldy row
        lda (hlp),y
        sta ol
        lda (hep),y
        sta oe
        cpy wtop
        bcc er_no
        cpy wbot
        beq +
        bcs er_no
+       lda WROW,y              ; the row in the window: its first edge cell
        sta wra
        clc
        adc wx0
        tay
        clc
        adc ww
        sta rend
-       lda WD,y
        bne er_f
        iny
        cpy rend
        bne -
er_no   ldy row                 ; none: the old span's cells go back
        lda #255
        sta (hlp),y
        lda #0
        sta (hep),y
        ldx ci
        sta CE,x
        lda #255
        sta CL,x
        cmp ol
        beq er_nx
        lda ol
        sta ra
        lda oe
        sta rb
        jsr runs
er_nx   inc ci
        inc ni
        lda rpl
        clc
        adc #40
        sta rpl
        bcc +
        inc rph
+       inc row
        lda rmax
        cmp row
        bcc +
        jmp er
+       ldx on                  ; the block's end (END at its start when it has no row)
        lda #END
        sta OUT,x
        inx
        stx on
        rts

er_f    tya
        sec
        sbc wra
        sta left
        ldx #0
        stx ncb
        stx ngap
        stx n1
; ---- the row's cells: the edges' codes into CODES by column (from left) ----
en_c    sty wi
        ldx WS,y                ; the best sample: its segment's angle, its place in the cell
        lda #0
        sta WD,y
        ldy EAN,x
        lda SFX,x               ; the cell's middle from the line, by the two axes' products
        eor KX,y
        sta t0
        lda SFY,x
        eor KY,y
        tax
        lda PROD,x
        ldx t0
        clc
        adc PROD,x
        tax                     ; in 1.5-pixel steps + 4, and the angle's row: the code
        lda OFF,x
        clc
        adc K9,y
        tax
        lda GLYPH0,x
        ldx ncb
        sta CODES,x
        inc ncb
        sty ang
        ldy wi
        iny
        cpy rend
        beq en_re
        lda WD,y
        bne en_c
        sty gs                  ; cells without samples: up to the next edge cell, if any
-       iny
        cpy rend
        beq en_re
        lda WD,y
        beq -
        sty wi
        ldx WS,y                ; the body when the edge before faces left and this one right
        ldy EAN,x
        ldx ang
        lda FACE,x              ; bit 7: left, bit 6: right
        bpl en_in
        lda FACE,y
        asl a
        bpl en_in
        lda #1
        bne en_g
en_in   jsr gapin
en_g    sta gv
        lda wi                  ; its cells
        sec
        sbc gs
        inc ngap
        ldx ngap
        cpx #1
        bne +
        sta nf                  ; the first: kept apart
        lda ncb
        sta n1
        clc
        adc nf
        sta ncb
        lda gv
        beq en_fi               ; not the body: into the list now
        ldy wi
        jmp en_c
+       cpx #2                  ; more than one: a list, all written
        bne en_f2
        pha
        lda #1                  ; the first was the body
        jsr fill
        pla
en_f2   tay
        ldx ncb
        lda gv
-       sta CODES,x
        inx
        dey
        bne -
        stx ncb
        ldy wi
        jmp en_c
en_fi   jsr fill                ; A = 0
        inc ngap                ; no body row
        ldy wi
        jmp en_c
en_re   jmp row_out
; the first gap's cells: A
fill    ldx n1
        ldy nf
-       sta CODES,x
        inx
        dey
        bne -
        rts

; the cells between two edge cells of angles X (left) and Y (right), not facing away from each
; other: A = 1 the body (draw.py inside)
gapin   lda FACE,x              ; left faces left: by its angle; else right faces right: by its
        bmi gi_x
        lda FACE,y
        asl a
        bmi gi_y
        cpx #6                  ; neither: only a flat top or bottom
        beq gi_dn
        cpx #18
        beq gi_up
        cpy #6
        beq gi_dn
        cpy #18
        beq gi_up
        lda #0
        rts
gi_y    tya
        tax
gi_x    lda FACE,x              ; bits 0, 1: within 2 steps of straight down, up; else sure
        lsr a
        bcs gi_dn
        lsr a
        bcs gi_up
        lda #1
        rts
gi_up   jsr under
        eor #1
        rts
gi_dn                           ; under's
; A = 1 when the cell under the gap's first or last one is an edge
under   ldy row
        cpy wbot
        beq un_0
        lda gs
        clc
        adc ww
        tay
        lda WD,y
        bne un_1
        lda wi
        clc
        adc ww
        tay
        dey
        lda WD,y
        bne un_1
un_0    lda #0
        rts
un_1    lda #1
        rts

; C = 1 when a lower blob has column A
lower   ldx np
        beq lw_no
-       cmp PL - 1,x
        bcc +
        cmp PE - 1,x
        bcc lw_yes
        beq lw_yes
+       dex
        bne -
lw_no   clc
        rts
lw_yes  sec
        rts

; the columns ra - rb: back to the background
runs    lda nr                  ; room, with the longest record?
        sec
        sbc on
        bcc rn_x
        cmp #ROOM
        bcc rn_x
        ldx nr
        dex
        dex
        stx nr
        lda rb
        sec
        sbc ra
        adc #0                  ; C = 1: + 1
        asl a
        asl a
        sta t0
        lda rpl
        clc
        adc ra
        sta OUT,x
        lda rph
        adc #0
        ora t0
        sta OUT + 1,x
        rts
rn_x    ldx rx                  ; no: kept as part of the span, for the next picture on this screen
        lda #0
        sta rtop,x
        lda #24
        sta rbot,x
        ldy row
        lda ra
        cmp (hlp),y
        bcs +
        sta (hlp),y
+       lda rb
        cmp (hep),y
        bcc +
        sta (hep),y
+       rts

; ---- the row's record ----
row_out lda left
        clc
        adc ncb
        sbc #0                  ; C = 0: less 1
        sta right
        ldy row
        lda last                ; the block's first row: before its first record
        bpl +
        tya
        ldx on
        sta OUT,x
        inc on
        lda #20 + 3             ; the first record's column: from column 20
        sta last
+       lda right               ; the ring, the first own blob's spans
        sta (hep),y
        ldx own
        bne +
        ldx ni
        sta NSE,x
        lda left
        sta NSL,x
+       lda left
        sta (hlp),y
        sta ra
        sec
        sbc last
        sta dl
        lda right
        sta rb
        lda #0
        sta lowi
        sta rl
        sta rr
        sta np
        ldx ci                  ; the old sure cells
        lda CL,x
        sta ca
        lda CE,x
        sta cb
        ; the new: the span less what the others near have or, higher ones, may
        ldx no
        beq co_e                ; have (ra - rb); the lower ones: PL, PE
co_n    lda oj - 1,x
        bmi co_l
        tay                     ; a higher one: its box
        lda row
        cmp BXT,y
        bcc co_x
        lda BXB,y
        cmp row
        bcc co_x
        lda BXR,y
        sta t1
        lda BXL,y
        bcs co_c                ; always
co_l    and #$7f
        clc
        adc row
        tay
        lda NSE,y
        sta t1
        lda NSL,y
        cmp #255
        beq co_x
        ldy np
        sta PL,y
        lda t1
        sta PE,y
        inc np
        cmp left                ; does it meet the span?
        bcc co_x
        lda PL,y
        cmp right
        beq +
        bcs co_x
+       inc lowi
co_c    cmp rb                  ; A - t1 and ra - rb meet?
        beq +
        bcs co_x
+       ldy t1
        cpy ra
        bcc co_x
        cmp ra
        beq +
        bcs co_d
+       iny                     ; over its start
        sty ra
        bne co_x
co_d    cpy rb
        bcc +
        sbc #1                  ; over its end (C = 1)
        sta rb
        bcs co_x
+       ldy rb                  ; in the middle: none
        iny
        sty ra
co_x    dex
        bne co_n
co_e    ldx ci
        lda rb
        cmp ra
        bcs +
        lda #255
        sta CL,x
        lda #0
        sta CE,x
        beq ++
+       sta CE,x
        lda ra
        sta CL,x
+
; the old span's cells before and after the new one
        lda ol
        cmp #255
        bne +
        jmp rs_x
+       cmp left
        bcs rs_r
        ldx left                ; before: ol - min(oe, left - 1)
        dex
        cpx oe
        beq +
        bcc +
        sta ra                  ; apart from it: runs
        lda oe
        sta rb
        jsr runs
        jmp rs_x
+       stx rb                  ; next to it: up to 2 with the record
-       lda rb
        jsr lower
        bcs rl_l
        inc rl
        dec rb
        bmi rs_r
        lda rb
        cmp ol
        bcc rs_r
        lda rl
        cmp #2
        bne -
rl_l    lda rb                  ; then past a lower blob's
        jsr lower
        bcc rl_r
        dec rb
        bmi rs_r
        lda rb
        cmp ol
        bcs rl_l
        bcc rs_r
rl_r    lda ol
        sta ra
        jsr runs
rs_r    lda right               ; after: max(ol, right + 1) - oe
        cmp oe
        bcs rs_x
        adc #1                  ; C = 0
        cmp ol
        bcs +
        lda ol                  ; apart from it
        sta ra
        bcc rs_ro
+       sta ra
-       lda ra
        jsr lower
        bcs rr_l
        inc rr
        inc ra
        lda oe
        cmp ra
        bcc rs_x
        lda rr
        cmp #2
        bne -
rr_l    lda ra
        jsr lower
        bcc rs_ro
        inc ra
        lda oe
        cmp ra
        bcs rr_l
        bcc rs_x
rs_ro   lda oe
        sta rb
        jsr runs
rs_x
; ---- its kind ----
        lda ngap                ; edges, body, edges, 1-3 1-15 1-3 of them?
        cmp #1
        bne ro_l
        lda n1
        cmp #4
        bcs ro_lf
        lda nf
        cmp #16
        bcs ro_lf
        lda ncb
        sec
        sbc n1
        sec
        sbc nf
        sta n2
        cmp #4
        bcc ro_b
ro_lf   lda #1                  ; a list: the body's cells too
        jsr fill
ro_l    jmp list
ro_b    lda left                ; the body's columns
        clc
        adc n1
        sta a1
        lda right
        sec
        sbc n2
        sta b1
        ldy #1                  ; its colours: sure when in ca - cb and no lower blob has a cell
        lda a1
        cmp ca
        bcc ro_c
        lda cb
        cmp b1
        bcc ro_c
        dey
        ldx np
        beq ro_c
-       lda b1
        cmp PL - 1,x
        bcc +
        lda PE - 1,x
        cmp a1
        bcs ro_c1
+       dex
        bne -
        beq ro_c
ro_c1   ldy #1
ro_c    sty cf
        lda lowi                ; a mask: which edges a lower blob has
        beq ro_nm
        lda #0
        sta mb
        ldx n2                  ; the last edge first, into bit 0 by turns
        stx t0
        lda right
        sta t1
-       jsr mbit
        dec t0
        bne -
        lda n1
        sta t0
        lda a1
        sec
        sbc #1
        sta t1
-       jsr mbit
        dec t0
        bne -
        lda mb
        bne rowm
ro_nm   lda dl                  ; d - 3: d -2..2?
        cmp #256 - 5
        bcc rowm0
        ldy #3                  ; what the C64 looks at
        lda cf
        bne ro_v
        dey
        ldx row
        lda left
        cmp SKYL,x
        bcc ro_v
        lda SKYE,x
        cmp right
        bcc ro_v
        dey
        lda left
        cmp ca
        bcc ro_v
        lda cb
        cmp right
        bcc ro_v
        dey
ro_v    ldx rr                  ; d + 2 + 5 rl + 15 rr + 45 v (T45: 5 more)
        lda T45,y
        clc
        adc T15,x
        ldx rl
        adc T5,x
        adc dl
        ldx on
        sta OUT,x
        inx
        jsr shape
        sta OUT,x
        inx
ro_cd   ldy #0                  ; the codes: the edges before
-       lda CODES,y
        sta OUT,x
        inx
        iny
        cpy n1
        bne -
        tya                     ; and after the body
        clc
        adc nf
        tay
-       lda CODES,y
        sta OUT,x
        inx
        iny
        cpy ncb
        bne -
ro_e    stx on
        lda left                ; C = 1
        adc #2
        sta last
        jmp er_nx
rowm0   lda #0
        sta mb
rowm    ldx on                  ; a row with a mask
        lda #ROWMSK
        sta OUT,x
        lda dl
        sta OUT + 1,x
        jsr shape
        sta OUT + 2,x
        lda cf
        lsr a
        ror a
        ldy rr
        ora T16,y
        ora rl
        sta OUT + 3,x
        lda mb
        sta OUT + 4,x
        txa                     ; C = 0: the ror
        adc #5
        tax
        jmp ro_cd
; mb = mb << 1 with 1 when a lower blob has column t1; t1 one less
mbit    lda t1
        jsr lower
        rol mb
        dec t1
        rts
; A = the row's shape: 16 nf + 4 (n1 - 1) + n2 - 1
shape   lda nf
        asl a
        asl a
        ora n1
        asl a
        asl a
        adc n2                  ; C = 0
        sbc #4                  ; less 5
        rts

; a list: every cell's code
list    lda lowi
        bne li_m
        lda ncb
        cmp #17
        bcs li_m
        ldx on                  ; without a mask
        lda dl
        clc
        adc #LISTC + 20 + 3
        sta OUT,x
        ldy rr
        lda T64,y
        ldy rl
        ora T16,y
        clc
        adc ncb                 ; + the cells less 1
        sbc #0
        sta OUT + 1,x
        inx
        inx
li_cd   ldy #0
-       lda CODES,y
        sta OUT,x
        inx
        iny
        cpy ncb
        bne -
        jmp ro_e
li_m    ldx on                  ; with one
        lda #LISTMSK
        sta OUT,x
        lda dl
        sta OUT + 1,x
        lda left
        sta t1                  ; the column
        lda ncb
        sta OUT + 2,x
        ldy rr
        lda T16,y
        ora rl
        sta OUT + 3,x
        txa
        clc
        adc #4
        sta on
li_o    lda #$80                ; 8 cells a byte, bit 0 first
        sta mb
li_b    clc
        lda right
        cmp t1
        bcc li_z                ; past the span: 0
        lda np
        beq li_z
        lda t1
        jsr lower
        bcs li_y
li_z    clc
li_y    inc t1
        ror mb
        bcc li_b                ; the 1 it began with is out: 8 bits
        ldx on
        lda mb
        sta OUT,x
        inx
        stx on
        lda right
        cmp t1
        bcs li_o
        jmp li_cd

K25     .byte 0, 25, 50, 75
T5      .byte 0, 5, 10
T15     .byte 0, 15, 30
T45     .byte 5, 50, 95, 140
T16     .byte 0, 16, 32
T64     .byte 0, 64, 128
