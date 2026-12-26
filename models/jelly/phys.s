; phys.s - one jelly blob's physics for a frame, as models/jelly/model.py computes it (exact).
; A standalone build for py65 (models/jelly/check_phys.py): flat memory, the tables put in
; by the harness at the addresses below.
;
; Entry: jsr frame, with TILT, JUMP (0 or 1), SIDE (16 bits) set and the others' outlines in OX,
; OY (NO of them, N points each). The blob in zero page: X, Y, QX, QY (units, 16 bits).

N       = 8
Q       = N / 4
PUSH    = 8
CPUSH   = 24                    ; the cores'
MARGIN  = 1
DENT    = 0
GQ      = 23
JUMPUP  = 672
XMIN    = 2 * 64
XMAX    = 317 * 64
YMIN    = 2 * 64
GTOP    = $1200                 ; below the highest ground (GROUND's least, 73 pixels, in units)

; ---- tables and parameters (the harness or the kernel puts them in) ----
; Defaults for the standalone build; a kernel defines PHYS_ORG, ZB, OX, WB, WB2 and the tables.
        .weak
PHYS_ORG = $1000                ; the code
ZB      = $10                   ; zero page (ZEND - ZB bytes)
OX      = $5000                 ; every blob's outline (NOM x 2 N: x >> 1, then y), as exchanged
WB      = $5040                 ; the parameters (WBEND - WB bytes)
WB2     = $5080                 ; the others, prepared each frame (WB2END - WB2 bytes)
TL      = $4000                 ; floor((i - 256)^2 / 4), i 0-511: low bytes (page aligned)
TH      = $4200                 ; high bytes (page aligned)
FT      = $4400                 ; the edge factor by (ex^2 + ey^2) >> 7 (256, signed)
DT      = $4600                 ; a distance by its square >> 7 (256)
ATQ     = $4800                 ; the angle of (x, y) < 16 at y * 16 + x, 256 a turn
SIN     = $4900                 ; 127 sin, 256 a turn (cos: at a + 64)
GROUND  = $4b40                 ; ground y in pixels by two pixel columns (160)
        .endweak
NOM     = 4                     ; blobs at most
A2REST  = WB                    ; the rest area (2 A)
KA      = A2REST + 2            ; the area gain
NO      = KA + 1                ; blobs (at most NOM)
OWN     = NO + 1                ; this blob (its outline is skipped)
CORE    = OWN + 1               ; by other: how close the two centres may come (model.py core)
TILT    = CORE + NOM
JUMP    = TILT + 1
SIDEL   = JUMP + 1
SIDEH   = SIDEL + 1
DAMP    = SIDEH + 1             ; 0: this frame's substep 0 without damping (model.damped)
WBEND   = DAMP + 1
OCXL    = WB2                   ; the others, prepared each frame (prep): centre x (pixels, 16 bits)
OCXH    = OCXL + NOM
OCY     = OCXH + NOM            ; centre y
OX0L    = OCY + NOM             ; the box: x0 - 2, x1 + 2 (16 bits), y0 - 2, y1 + 2 (clamped)
OX0H    = OX0L + NOM
OX1L    = OX0H + NOM
OX1H    = OX1L + NOM
OY0     = OX1H + NOM
OY1     = OY0 + NOM
OSKIP   = OY1 + NOM             ; by other: 1 when own box cannot reach it
OANG    = OSKIP + NOM           ; each point's angle (N + 1 an other: the first again last)
ORAD    = OANG + NOM * (N + 1)  ; and radius
GXA     = ORAD + NOM * (N + 1)  ; area: g by point
GYA     = GXA + N
PXLA    = GYA + N               ; obox: each point's pxy (pxl, pxh, pyv, pyok), for cp_p
PXHA    = PXLA + N
PYVA    = PXHA + N
PYOKA   = PYVA + N
OY      = OX + N
WB2END  = PYOKA + N

; ---- zero page (ZEND - ZB bytes) ----
XL      = ZB                    ; positions (units), the last positions
XH      = XL + N
YL      = XH + N
YH      = YL + N
QXL     = YH + N
QXH     = QXL + N
QYL     = QXH + N
QYH     = QYL + N
RX      = QYH + N + 1           ; area: the points about the centre (pixels + 128), the last one
RY      = RX + N + 2            ; again at - 1 and the first at + N
ma      = RY + N + 1            ; smul8
pl      = ma + 1                ; a product
ph      = pl + 1
p2      = ph + 1
t0      = p2 + 1                ; a 16-bit value
t1      = t0 + 1
t2      = t1 + 1
t3      = t2 + 1
ii      = t3 + 1
jj      = ii + 1
ex      = jj + 1
ey      = ex + 1
gxl     = ey + 1                ; gravity (units a substep^2, 16 bits)
gyl     = gxl + 1
gxh     = gyl + 1
a2l     = gxh + 1               ; the area sum (24 bits)
a2m     = a2l + 1
a2h     = a2m + 1
cxl     = a2h + 1               ; the centre (units)
cxh     = cxl + 1
cyl     = cxh + 1
cyh     = cyl + 1
ok      = cyh + 1               ; the other
ob      = ok + 1                ; its outline (2 N ok)
b9      = ob + 1                ; its angles and radii (N + 1 ok)
dxv     = b9 + 1                ; a difference (pixels, signed)
dyv     = dxv + 1
ang     = dyv + 1
dep     = ang + 1
pxl     = dep + 1               ; a point (pixels)
pxh     = pxl + 1
pyv     = pxh + 1
rb      = pyv + 1
ccxl    = rb + 1                ; own centre (pixels)
ccxh    = ccxl + 1
ccy     = ccxh + 1
ax_     = ccy + 1
ay_     = ax_ + 1
mxl     = ay_ + 1               ; a move (units)
mxh     = mxl + 1
myl     = mxh + 1
myh     = myl + 1
kk      = myh + 1
dd      = kk + 1
gyh     = dd + 1
bx0l    = gyh + 1               ; obox
bx0h    = bx0l + 1
bx1l    = bx0h + 1
bx1h    = bx1l + 1
by0     = bx1h + 1
by1     = by0 + 1
pp      = by1 + 1               ; pmul: TL + 128 + b, TH + 128 + b, TL + 128 - b, TH + 128 - b
pph     = pp + 2
pm      = pph + 2
pmh     = pm + 2
odone   = pmh + 2               ; by other: 1 when OANG, ORAD have it (prepp, since prep)
ZEND    = odone + NOM

        .if PHYS_ORG != 0
        * = PHYS_ORG
        .endif

; ---- arithmetic ----
; pset: b = A (signed, -127..127) for pmul; pmul: signed A x b -> pl ph; Y used, X kept
; ((s^2) >> 2 at TL/TH + 256 + s: a b = q(a + b) - q(a - b), by pointers to TL/TH + 128 +- b)
pset    .macro
        eor #$80
        sta pp
        sta pph
        eor #$ff
        clc
        adc #1
        sta pm
        sta pmh
        .endm
pmul    .macro
        eor #$80
        tay
        lda (pp),y
        sec
        sbc (pm),y
        sta pl
        lda (pph),y
        sbc (pmh),y
        sta ph
        .endm

; signed A x signed Y (-127..127) -> pl ph (X kept; sets pmul's b); smulp: A x the same b
smul8   sta ma
        tya
        #pset
        lda ma
smulp   #pmul
        rts

; signed 16 (t0 t1) x signed A -> pl ph p2 (24 bits; X kept)
smul16  sta dd
        lda t0                  ; t0 unsigned: (t0 - 128) A + 128 A
        eor #$80
        ldy dd
        jsr smul8
        lda pl
        sta t2
        lda ph
        sta t3
        lda t1
        jsr smulp               ; t1 A, x 256
        lda ph
        sta p2
        clc                     ; + (t0 - 128) A, sign extended
        lda pl
        adc t3
        sta ph
        lda t2
        sta pl
        lda t3
        and #$80
        beq +
        lda #$ff
+       adc p2
        sta p2
        lda dd                  ; + 128 A = (A >> 1) 256 + (A & 1) 128, A signed
        cmp #$80
        ror a                   ; A >> 1 (signed), C = A & 1
        sta t2
        lda #0
        ror a                   ; (A & 1) 128
        clc
        adc pl
        sta pl
        lda t2
        adc ph
        sta ph
        lda t2
        and #$80
        beq +
        lda #$ff
+       adc p2
        sta p2
        rts

; A = clamp8(t0 t1) (signed 16 -> -127..127)
clamp8  lda t1
        bmi c8n
        bne c8p
        lda t0
        bmi c8p
        rts
c8p     lda #127
        rts
c8n     cmp #$ff
        bne c8m
        lda t0
        bpl c8m
        cmp #$80
        beq c8m
        rts
c8m     lda #$81
        rts

; t0 t1 >>= Y (signed)
sar     lda t1
        cmp #$80
        ror t1
        ror t0
        dey
        bne sar
        rts




; aread's move: XL, XH at X += 64 (ph, a difference: C = 0 when it is below 0)
de_mv   lda #0
        sta pl
        sbc #0                  ; its bits 8 on
        lsr a
        ror ph
        ror pl
        lsr a
        ror ph
        ror pl
        clc
        lda XL,x
        adc pl
        sta XL,x
        lda XH,x
        adc ph
        sta XH,x
        rts



; A = clamp8(A - Y) for unsigned A, Y (in t2)
subu8c  sty t2
        sec
        sbc t2
        bcc +
        cmp #$80
        bcc ++
        lda #127
        rts
+       cmp #$81
        bcs +
        lda #$81
+       rts

; the angle of (dxv, dyv) (signed, |v| <= 127) -> A, 256 a turn
angle8  lda dxv
        bpl +
        eor #$ff
        clc
        adc #1
+       sta ax_
        lda dyv
        bpl +
        eor #$ff
        clc
        adc #1
+       sta ay_
        lda ax_                 ; both >> 1 until below 16 (|v| <= 127: 3 at most)
        ora ay_
        cmp #16
        bcc an_3
        cmp #32
        bcc an_2
        cmp #64
        bcc an_1
        lsr ax_
        lsr ay_
an_1    lsr ax_
        lsr ay_
an_2    lsr ax_
        lsr ay_
an_3    lda ay_
        asl a
        asl a
        asl a
        asl a
        ora ax_
        tay
        lda ATQ,y
        ldy dxv
        bmi an_l
        ldy dyv
        bpl +
        eor #$ff                ; 256 - q
        clc
        adc #1
+       rts
an_l    ldy dyv
        bmi +
        eor #$ff                ; 128 - q
        sec
        adc #128
        rts
+       clc                     ; 128 + q
        adc #128
        rts

; the distance of (dxv, dyv) -> A (pixels); X kept
dist    lda dxv                 ; dxv^2 + dyv^2: TL/TH at 256 + 2 v
        asl a
        tay
        bcs +
        lda TL + 256,y
        sta t2
        lda TH + 256,y
        sta t3
        bcc ++                  ; always
+       lda TL,y
        sta t2
        lda TH,y
        sta t3
+       lda dyv
        asl a
        tay
        bcs +
        lda TL + 256,y
        adc t2                  ; C = 0
        sta t2
        lda TH + 256,y
        adc t3
        bcc ++                  ; always
+       lda TL,y
        clc
        adc t2
        sta t2
        lda TH,y
        adc t3
+       asl t2                  ; >> 7: (L << 1) >> 8 (L < 32768)
        rol a
        tay
        lda DT,y
        rts

; the next other: ob its outline, ok its number
nexto   lda ob
        clc
        adc #2 * N
        sta ob
        inc ok
        rts

; ---- the frame: substep 0 (damping, the jump, area), 1, 2 (area, contacts) ----
; frame: prep, then framenp (a kernel with two blobs preps once for both)
        .if PHYS_ORG != 0
frame   jsr prep
        .endif
framenp lda #>TL                ; pmul's pointers
        sta pp + 1
        sta pm + 1
        lda #>TH
        sta pph + 1
        sta pmh + 1
        ldx TILT                ; gravity: (SIN[t] GQ) >> 7, (COS[t] GQ) >> 7, sign extended
        lda SIN,x
        ldy #GQ
        jsr smul8
        lda pl
        asl a
        lda ph
        rol a
        sta gxl
        jsr sext
        sta gxh
        lda TILT                ; cos
        clc
        adc #64
        tax
        lda SIN,x
        ldy #GQ
        jsr smul8
        lda pl
        asl a
        lda ph
        rol a
        sta gyl
        jsr sext
        sta gyh
        jsr verlet0             ; three substeps (model.py: 50 a second; area on 0 and 2)
        jsr edges
        jsr area
        jsr bounds
        jsr verlet
        jsr edges
        jsr cores
        jsr bounds
        jsr verlet
        jsr edges
        jsr aread               ; the dents out first
        jsr cores
        jsr contacts
        jmp bounds

; A = the sign extension of A ($ff or 0)
sext    asl a
        lda #$ff
        adc #0
        eor #$ff
        rts

; ---- 1. Verlet: v = p - q; q = p; p += v + g (substeps 1, 2) ----
; substep 0: v -= v >> 5 (when DAMP is not 0), and the jump (vy -= JUMPUP, vx += SIDE)
; verlet: the same without both (the two jsr damp5 patched to jmp past them; without damping
; only, to bit abs)
verlet  lda #$4c                ; jmp
        ldx #<vl_xs
        ldy #>vl_xs
        jsr vl_pat
        ldx #<vl_ys
        ldy #>vl_ys
        bne vl_pt2              ; always
verlet0 lda DAMP
        beq +
        lda #$20 ^ $2c          ; jsr damp5, or bit damp5
+       eor #$2c
        ldx #<damp5
        ldy #>damp5
        jsr vl_pat
vl_pt2  sta vl_yd
        stx vl_yd + 1
        sty vl_yd + 2
        ldx #N - 1
-       sec
        lda XL,x
        sbc QXL,x
        sta t0
        lda XH,x
        sbc QXH,x
        sta t1
vl_xd   jsr damp5
        lda JUMP
        beq vl_xs
        clc
        lda t0
        adc SIDEL
        sta t0
        lda t1
        adc SIDEH
        sta t1
vl_xs   lda XL,x
        sta QXL,x
        clc
        adc t0
        sta XL,x
        lda XH,x
        sta QXH,x
        adc t1
        sta XH,x
        clc
        lda XL,x
        adc gxl
        sta XL,x
        lda XH,x
        adc gxh
        sta XH,x
        sec
        lda YL,x
        sbc QYL,x
        sta t0
        lda YH,x
        sbc QYH,x
        sta t1
vl_yd   jsr damp5
        lda JUMP
        beq vl_ys
        sec
        lda t0
        sbc #<JUMPUP
        sta t0
        lda t1
        sbc #>JUMPUP
        sta t1
vl_ys   lda YL,x
        sta QYL,x
        clc
        adc t0
        sta YL,x
        lda YH,x
        sta QYH,x
        adc t1
        sta YH,x
        clc
        lda YL,x
        adc gyl
        sta YL,x
        lda YH,x
        adc gyh
        sta YH,x
        dex
        bmi +
        jmp -
+       rts

vl_pat  sta vl_xd               ; the x axis's call: A X Y (opcode, address)
        stx vl_xd + 1
        sty vl_xd + 2
        rts

; t0 t1 -= (t0 t1) >> 5 (signed): (v << 3) >> 8 for the low byte, the top 3 bits for the high
damp5   lda t1
        sta t3
        lda t0
        asl a
        rol t3
        asl a
        rol t3
        asl a
        rol t3                  ; t3: (v >> 5) & 255
        lda t1
        and #$e0
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        bit t1
        bpl +
        ora #$f8
+       sta t2                  ; (v >> 5) >> 8
        sec
        lda t0
        sbc t3
        sta t0
        lda t1
        sbc t2
        sta t1
        rts

; ---- 2. Edges i, i + 1 ----
; A = clamp8(v >> 5) + 128 for v = t0 (low), A (high): (v + 4096) << 3, its high byte; X, Y kept
shb5m   .macro
        clc
        adc #$10
        cmp #$20
        bcs c
        asl t0
        rol a
        asl t0
        rol a
        asl t0
        rol a
        bne d
        lda #1                  ; -128: -127
        bne d
c       cmp #$90                ; past the range: v's high byte + 16
        lda #$ff
        bcc d
        lda #1
d
        .endm

; A, pl = the high and low bytes of (Y - 128) x b (pset's), signed; Y kept
pmulb   .macro
        lda (pp),y
        sec
        sbc (pm),y
        sta pl
        lda (pph),y
        sbc (pmh),y
        .endm

; (A pl) >>= 1 (signed), \1 times
sarm    .macro
        .rept \1
        cmp #$80
        ror a
        ror pl
        .endrept
        .endm

; edges: the ring's edges, 0-1 to 7-0, pulled or pushed to their length (model.py Blob.edges)
edges   ldx #0
        ldy #1
ed_n    stx ii
        sty jj
        sec                     ; ex = clamp8((x[j] - x[i]) >> 5)
        lda XL,y
        sbc XL,x
        sta t0
        lda XH,y
        sbc XH,x
        #shb5m
        sta ex                  ; ex, ey: + 128
        sec
        lda YL,y
        sbc YL,x
        sta t0
        lda YH,y
        sbc YH,x
        #shb5m
        sta ey
        asl a                   ; ey^2 + ex^2: TL/TH at 256 + 2 e
        tay
        bcs +
        lda TL,y
        sta t2
        lda TH,y
        sta t3
        bcc ++                  ; always
+       lda TL + 256,y
        sta t2
        lda TH + 256,y
        sta t3
+       lda ex
        asl a
        tay
        bcs +
        lda TL,y
        adc t2
        sta t2
        lda TH,y
        adc t3
        bcc ++                  ; always: below 32768
+       lda TL + 256,y
        clc
        adc t2
        sta t2
        lda TH + 256,y
        adc t3
+       asl t2                  ; >> 7: (L2 << 1) >> 8 (L2 < 32768)
        rol a
        tay
        lda FT,y
        #pset                   ; f
        ldy ex                  ; (ex f) >> 3
        #pmulb
        #sarm 3
        sta ph
        ldx ii
        ldy jj
        clc
        lda XL,x
        adc pl
        sta XL,x
        lda XH,x
        adc ph
        sta XH,x
        sec
        lda XL,y
        sbc pl
        sta XL,y
        lda XH,y
        sbc ph
        sta XH,y
        ldy ey
        #pmulb
        #sarm 3
        sta ph
        ldy jj
        clc
        lda YL,x
        adc pl
        sta YL,x
        lda YH,x
        adc ph
        sta YH,x
        sec
        lda YL,y
        sbc pl
        sta YL,y
        lda YH,y
        sbc ph
        sta YH,y
        tya                     ; the next edge: i = j (done when j was 0)
        beq ed_x
        tax
        iny
        cpy #N
        bne +
        ldy #0
+       jmp ed_n
ed_x    rts

; ---- 3. Area ----
; the centre (units): (p0 + pQ + p2Q + p3Q) >> 2 (signed: a point may be past a wall until bounds)
centre  ldx #XL
        jsr csum
        lda t0
        sta cxl
        lda t1
        sta cxh
        ldx #YL
        jsr csum
        lda t0
        sta cyl
        lda t1
        sta cyh
        rts

; t0 t1 = (the sum of the 16-bit values at X + 0, Q, 2Q, 3Q (low), + N (high)) >> 2, signed:
; each biased by $8000 (unsigned, 18 bits), the sum >> 2, less $8000
csum    lda #0
        sta t2
        lda N,x
        eor #$80
        sta t1
        lda 0,x
        sta t0
        lda t0
        clc
        adc 1 * Q,x
        sta t0
        lda N + 1 * Q,x
        eor #$80
        adc t1
        sta t1
        bcc +
        inc t2
+       lda t0
        clc
        adc 2 * Q,x
        sta t0
        lda N + 2 * Q,x
        eor #$80
        adc t1
        sta t1
        bcc +
        inc t2
+       lda t0
        clc
        adc 3 * Q,x
        sta t0
        lda N + 3 * Q,x
        eor #$80
        adc t1
        sta t1
        bcc +
        inc t2
+       lsr t2
        ror t1
        ror t0
        lsr t2
        ror t1
        ror t0
        lda t1
        eor #$80
        sta t1
        rts

; A = clamp8(v >> 6) + 128 for v = t0 (low), A (high): (v + 8192) << 2, its high byte
shb6m   .macro
        clc
        adc #$20
        cmp #$40
        bcs c
        asl t0
        rol a
        asl t0
        rol a
        bne d
        lda #1                  ; -128: -127
        bne d
c       cmp #$a0
        lda #$ff
        bcc d
        lda #1
d
        .endm

; A = clamp8(\1,x - \2,x) (both + 128)
subb8m  .macro
        lda \1,x
        sec
        sbc \2,x
        bcc n
        bpl d
        lda #127
        bne d
n       cmp #$81                ; below 0: -127 at least
        bcs d
        lda #$81
d
        .endm

area    jsr arel
        jmp asum
; arel: the points about the centre, RX and RY (pixels + 128), and aends each end's neighbour
arel    jsr centre
        ldx #N - 1              ; r = clamp8((p - centre) >> 6)
-       sec
        lda XL,x
        sbc cxl
        sta t0
        lda XH,x
        sbc cxh
        #shb6m
        sta RX,x
        sec
        lda YL,x
        sbc cyl
        sta t0
        lda YH,x
        sbc cyh
        #shb6m
        sta RY,x
        dex
        bpl -
aends   lda RX                  ; each end's neighbour
        sta RX + N
        lda RX + N - 1
        sta RX - 1
        lda RY
        sta RY + N
        lda RY + N - 1
        sta RY - 1
        rts
; the area after the dents (model.py dents): a point more than DENT nearer to the centre than the
; middle between its neighbours goes to that middle, in p and in RX, RY
aread   jsr arel
        ldx #N - 1
de_p    lda RX,x
        eor #$80
        sta dxv
        lda RY,x
        eor #$80
        sta dyv
        jsr dist
        adc #DENT + 1           ; C = 0
        sta p2
        clc
        lda RX - 1,x
        adc RX + 1,x
        ror a
        eor #$80
        sta dxv
        clc
        lda RY - 1,x
        adc RY + 1,x
        ror a
        eor #$80
        sta dyv
        jsr dist
        cmp p2
        bcc de_n
        lda dxv
        eor #$80
        tay
        sec
        sbc RX,x
        sta ph
        sty RX,x
        jsr de_mv
        lda dyv
        eor #$80
        tay
        sec
        sbc RY,x
        sta ph
        sty RY,x
        txa                     ; YL, YH: at XL, XH + 2 N
        ora #2 * N
        tax
        jsr de_mv
        txa
        and #N - 1
        tax
de_n    dex
        bpl de_p
        jsr aends
asum    lda #0                  ; A2 = sum rx[i] gx[i], gx[i] = clamp8(ry[i+1] - ry[i-1]),
        sta a2l                 ; gy[i] = clamp8(rx[i-1] - rx[i+1]) kept for the push
        sta a2m
        sta a2h
        ldx #N - 1
-       #subb8m RX - 1, RX + 1
        sta GYA,x
        #subb8m RY + 1, RY - 1
        sta GXA,x
        #pset
        ldy RX,x
        #pmulb
        sta ph
        clc
        lda a2l
        adc pl
        sta a2l
        lda a2m
        adc ph
        sta a2m
        bcc +
        inc a2h
+       lda ph
        bpl +
        dec a2h
+       dex
        bmi +
        jmp -
+       sec                     ; dA = clamp16(A2REST - A2), in t0 t1
        lda A2REST
        sbc a2l
        sta t0
        lda A2REST + 1
        sbc a2m
        sta t1
        lda #0
        sbc a2h
        bmi ar_neg
        bne ar_hi
        lda t1
        bpl ar_ok
ar_hi   lda #$ff
        sta t0
        lda #$7f
        sta t1
        bne ar_ok               ; always
ar_neg  cmp #$ff
        bne ar_lo
        lda t1
        bpl ar_lo
        cmp #$80
        bne ar_ok
        lda t0
        bne ar_ok
ar_lo   lda #1
        sta t0
        lda #$80
        sta t1
ar_ok   lda KA                  ; e = clamp8((dA KA) >> 11)
        jsr smul16
        lda ph
        sta t0
        lda p2
        sta t1
        ldy #3
        jsr sar
        jsr clamp8
        #pset
        ldx #N - 1              ; p += (e g) >> 4
-       lda GXA,x
        eor #$80
        tay
        #pmulb
        #sarm 4
        sta ph
        clc
        lda XL,x
        adc pl
        sta XL,x
        lda XH,x
        adc ph
        sta XH,x
        lda GYA,x
        eor #$80
        tay
        #pmulb
        #sarm 4
        sta ph
        clc
        lda YL,x
        adc pl
        sta YL,x
        lda YH,x
        adc ph
        sta YH,x
        dex
        bmi +
        jmp -
+       rts

; ---- the others, from their outlines: centre, box, each point's angle and radius ----
prep    lda #0
        sta ok
        sta ob
        ldx #NOM - 1
-       sta odone,x
        dex
        bpl -
pr_o    lda ok
        cmp NO
        bne +
        rts
+       ldx ob                  ; centre: x = (xs0 + xs3 + xs6 + xs9) >> 2, xs = 2 xb + 1
        lda #0
        sta t1
        lda OX,x
        clc
        adc OX + Q,x
        rol t1
        clc
        adc OX + 2 * Q,x
        bcc +
        inc t1
+       clc
        adc OX + 3 * Q,x
        bcc +
        inc t1
+       sta t0                  ; sum xb; sum xs = 2 sum xb + 4; >> 2: (sum xb + 2) >> 1
        clc
        adc #2
        sta t0
        bcc +
        inc t1
+       lsr t1
        ror t0
        ldy ok
        lda t0
        sta OCXL,y
        lda t1
        sta OCXH,y
        lda #0
        sta t1
        lda OY,x
        clc
        adc OY + Q,x
        rol t1
        clc
        adc OY + 2 * Q,x
        bcc +
        inc t1
+       clc
        adc OY + 3 * Q,x
        bcc +
        inc t1
+       lsr t1
        ror a
        lsr t1
        ror a
        sta OCY,y
        lda #$ff                ; the box
        sta t0                  ; x0 (xb)
        sta t2                  ; y0
        lda #0
        sta t1                  ; x1
        sta t3                  ; y1
        ldx ob
        ldy #N
-       lda OX,x
        cmp t0
        bcs +
        sta t0
+       cmp t1
        bcc +
        sta t1
+       lda OY,x
        cmp t2
        bcs +
        sta t2
+       cmp t3
        bcc +
        sta t3
+       inx
        dey
        bne -
        ldy ok                  ; x0 - 2 = 2 xb + 1 - 2 = 2 xb - 1 (at least 0 matters not)
        lda t0
        asl a
        sta OX0L,y
        lda #0
        rol a
        sta OX0H,y
        lda OX0L,y
        sec
        sbc #1
        sta OX0L,y
        lda OX0H,y
        sbc #0
        sta OX0H,y
        lda t1                  ; x1 + 2 = 2 xb + 3
        asl a
        sta OX1L,y
        lda #0
        rol a
        sta OX1H,y
        lda OX1L,y
        clc
        adc #3
        sta OX1L,y
        lda OX1H,y
        adc #0
        sta OX1H,y
        lda t2
        sec
        sbc #2
        bcs +
        lda #0
+       sta OY0,y
        lda t3
        clc
        adc #2
        bcc +
        lda #$ff
+       sta OY1,y
        jsr nexto
        jmp pr_o

; the others own box can reach (OSKIP 0): each point's angle and radius from the centre
prepp   lda #0
        sta ok
        sta ob
pp_o    lda ok
        cmp NO
        bne +
        rts
+       tay
        lda OSKIP,y
        ora odone,y
        bne pp_nx
        lda #1                  ; a kernel's other blob has it done then
        sta odone,y
        lda ob
        lsr a
        adc ok                  ; C = 0
        sta b9
        ldx ob                  ; each point: clamp8(x - cx), clamp8(y - cy) -> angle, radius
pr_p    stx kk
        txa                     ; OANG, ORAD: N + 1 a blob, the first again last
        sec
        sbc ob
        clc
        adc b9
        sta jj
        lda OX,x                ; x = 2 xb + 1
        asl a
        sta t0
        lda #0
        rol a
        sta t1
        inc t0                  ; even: no carry
        ldy ok
        sec
        lda t0
        sbc OCXL,y
        sta t0
        lda t1
        sbc OCXH,y
        sta t1
        jsr clamp8
        sta dxv
        ldx kk
        lda OY,x
        sec
        sbc OCY,y
        sta t0
        lda #0
        sbc #0
        sta t1
        jsr clamp8
        sta dyv
        jsr angle8
        ldx jj
        sta OANG,x
        jsr dist
        ldx jj
        sta ORAD,x
        ldx kk
        inx
        txa
        sec
        sbc ob
        cmp #N
        bne pr_p
        ldx b9
        lda OANG,x
        sta OANG + N,x
        lda ORAD,x
        sta ORAD + N,x
pp_nx   jsr nexto
        jmp pp_o

; the other ok's radius at angle ang -> A, C = 0; C = 1: none
radius  lda ob                  ; i at ob / 2 + ok (j = i + 1)
        lsr a
        adc ok                  ; C = 0
        tax
        adc #N
        sta jj
rd_n    lda OANG + 1,x          ; da = ang[j] - ang[i]
        sec
        sbc OANG,x
        sta t2
        lda ang                 ; t = a - ang[i]
        sec
        sbc OANG,x
        cmp t2
        bcc rd_in
        inx
        cpx jj
        bne rd_n
        sec
        rts
rd_in   ldy #8                  ; frac = (t << 8) // da (t < da: below 256), t in A, da in t2
-       asl a                   ; A: the remainder; t3: the quotient
        bcs +                   ; 256 or more: at least da
        cmp t2
        bcc ++
+       sbc t2                  ; C = 1
        sec
+       rol t3
        dey
        bne -                   ; t3: frac
        lda ORAD + 1,x          ; d = clamp8(rad[j] - rad[i]) (unsigned radii)
        ldy ORAD,x
        stx kk
        jsr subu8c
        sta dd
        lda t3                  ; d frac (frac unsigned) = d (frac - 128) + 128 d
        eor #$80
        ldy dd
        jsr smul8
        lda dd
        cmp #$80
        ror a                   ; d >> 1, C = d & 1
        sta t2
        lda #0
        ror a
        clc
        adc pl
        lda t2
        adc ph                  ; the product >> 8
        ldx kk
        clc
        adc ORAD,x
        clc
        rts

; ---- 4. The cores (substeps 1, 2) and the contacts ----
cores   jsr centre              ; own centre in pixels
        lda cxl                 ; >> 6: << 2, the upper bytes (x: at least 0)
        asl a
        sta t0
        lda cxh
        rol a
        asl t0
        rol a
        sta ccxl
        lda #0
        rol a
        sta ccxh
        lda cyl
        asl a
        sta t0
        lda cyh
        rol a
        asl t0
        rol a
        sta ccy
        lda #0
        sta ok
co_o    lda ok
        cmp NO
        bne +
        rts
+       tay
        cpy OWN                 ; its own outline: skipped
        bne co_go
        jmp co_nx
co_go
        sec                     ; dx = cx - cx' (|dx| < core)
        lda ccxl
        sbc OCXL,y
        sta t0
        lda ccxh
        sbc OCXH,y
        sta t1
        jsr absl                ; A = |dx| if < 256 and t1 = 0, else C = 1
        bcs co_nx
        cmp CORE,y
        bcs co_nx
        lda t0
        sta dxv
        lda ccy
        sec
        sbc OCY,y
        sta t0
        lda #0
        sbc #0
        sta t1
        jsr absl
        bcs co_nx
        cmp CORE,y
        bcs co_nx
        lda t0
        sta dyv
        jsr dist
        ldy ok
        cmp CORE,y
        bcs co_nx
        sta dd                  ; m = min(core - d, CPUSH)
        lda CORE,y
        sec
        sbc dd
        cmp #CPUSH
        bcc +
        lda #CPUSH
+       sta dep
        jsr angle8
        sta ang
        jsr movexy
        lda mxh                 ; the cores push half as far: >> 2 in all
        cmp #$80
        ror mxh
        ror mxl
        lda myh
        cmp #$80
        ror myh
        ror myl
        ldx #N - 1
-       clc
        lda XL,x
        adc mxl
        sta XL,x
        lda XH,x
        adc mxh
        sta XH,x
        clc
        lda YL,x
        adc myl
        sta YL,x
        lda YH,x
        adc myh
        sta YH,x
        dex
        bpl -
co_nx   inc ok
        jmp co_o

contacts
        jsr obox                ; the others own box (+ 2 PUSH) does not reach: skipped
        jsr prepp
        ; each other's outline, each point against it (a point's pushes depend on it alone, in the
        ; others' order, as the model's)
        lda #0
        sta ok
        sta ob
cp_o    ldy ok
        cpy NO
        bne +
        rts
+       lda OSKIP,y
        beq +
        jmp cp_onx
+       ldx #0
        beq cp_p
cp_sk   ldx ii
        inx
        cpx #N
        bne cp_p
        jmp cp_onx
cp_p    stx ii
        lda PYOKA,x             ; (pxy, from obox) y < 0 or > 255: outside y0 - 2 .. y1 + 2 (0-255)
        bne cp_sk
        ldy ok
        lda PYVA,x
        sta pyv
        cmp OY0,y
        bcc cp_sk
        lda OY1,y
        cmp pyv
        bcc cp_sk
        lda PXHA,x              ; x0 - 2 <= px <= x1 + 2 (16 bits, signed)
        sta pxh
        lda PXLA,x
        sta pxl
        cmp OX0L,y
        lda pxh
        sbc OX0H,y
        bvc +
        eor #$80
+       bmi cp_sk
        lda OX1L,y
        cmp pxl
        lda OX1H,y
        sbc pxh
        bvc +
        eor #$80
+       bmi cp_sk
        sec                     ; dx = px - cx' (|dx| <= 127)
        lda pxl
        sbc OCXL,y
        sta t0
        lda pxh
        sbc OCXH,y
        sta t1
        jsr fits8
        bcs cp_nx
        sta dxv
        lda pyv
        sec
        sbc OCY,y
        sta t0
        lda #0
        sbc #0
        sta t1
        jsr fits8
        bcs cp_nx
        sta dyv
        jsr angle8
        sta ang
        jsr radius
        bcs cp_nx
        sta rb
        jsr dist
        sta dd                  ; d < rb + MARGIN
        lda rb
        clc
        adc #MARGIN
        sta rb
        lda dd
        cmp rb
        bcs cp_nx
        lda rb                  ; m = min(rb + MARGIN - d, PUSH)
        sec
        sbc dd
        cmp #PUSH
        bcc +
        lda #PUSH
+       sta dep
        jsr movexy
        ldx ii
        clc
        lda XL,x
        adc mxl
        sta XL,x
        lda XH,x
        adc mxh
        sta XH,x
        clc
        lda YL,x
        adc myl
        sta YL,x
        lda YH,x
        adc myh
        sta YH,x
        jsr pxya                ; moved
cp_nx   jmp cp_sk
cp_onx  jsr nexto
        jmp cp_o

; own box in pixels (x 16 bits signed; y clamped to 0-255), widened by 2 PUSH (the pushes from
; the others before), against each other's box: OSKIP[o] = 1 when apart
BXO     = 16
        ; the points' least and greatest x >> 1 and y >> 1, + BXO (they are never as far as 2 BXO
        ; pixels off the screen)
obox    lda #$ff
        sta bx0l
        sta by0
        lda #0
        sta bx1l
        sta by1
        ldx #N - 1
-       jsr pxya
        lda XL,x
        asl a
        lda XH,x
        rol a
        clc
        adc #BXO
        cmp bx0l
        bcs +
        sta bx0l
+       cmp bx1l
        bcc +
        sta bx1l
+       lda YL,x
        asl a
        lda YH,x
        rol a
        clc
        adc #BXO
        cmp by0
        bcs +
        sta by0
+       cmp by1
        bcc +
        sta by1
+       dex
        bpl -
        ; in pixels, 2 (v - BXO) and 1 more at the greatest, widened by 2 PUSH
        lda bx0l
        sec                     ; x: 16 bits, signed; y: clamped
        sbc #BXO + PUSH
        jsr bxw
        sta bx0l
        sty bx0h
        lda bx1l
        sec
        sbc #BXO - PUSH
        jsr bxw
        ora #1
        sta bx1l
        sty bx1h
        lda by0
        sec
        sbc #BXO + PUSH
        jsr byw
        sta by0
        lda by1
        sec
        sbc #BXO - PUSH
        jsr byw
        ora #1
        sta by1
        ldy #0
ob_o    cpy NO
        bne +
        rts
+       lda #1
        sta OSKIP,y
        cpy OWN                 ; its own outline: skipped
        beq ob_n
        lda by1                 ; apart: by1 < OY0, by0 > OY1, bx1 < OX0, bx0 > OX1
        cmp OY0,y
        bcc ob_n
        lda OY1,y
        cmp by0
        bcc ob_n
        lda bx1l
        cmp OX0L,y
        lda bx1h
        sbc OX0H,y
        bvc +
        eor #$80
+       bmi ob_n
        lda OX1L,y
        cmp bx0l
        lda OX1H,y
        sbc bx0h
        bvc +
        eor #$80
+       bmi ob_n
        lda #0
        sta OSKIP,y
ob_n    iny
        bne ob_o                ; always

; 2 A for A = v (C = 0: below 0): A low, Y high; or A alone, 0 below 0, 255 past it
bxw     ldy #0
        bcs +
        dey
+       asl a
        sta t0
        tya
        rol a
        tay
        lda t0
        rts
byw     bcs +
        lda #0
+       asl a
        bcc +
        lda #$ff
+       rts

; point X in pixels: PXLA, PXHA x >> 6 (signed), PYVA (y >> 6) & 255, PYOKA 0 if 0 <= y >> 6 < 256
pxya    lda XH,x
        sta t1
        lda XL,x
        asl a
        rol t1
        asl a
        rol t1
        lda t1
        sta PXLA,x
        lda XH,x
        asl a
        rol a
        rol a
        and #3
        cmp #2
        bcc +
        ora #$fc
+       sta PXHA,x
        lda YH,x
        sta t1
        and #$c0
        sta PYOKA,x
        lda YL,x
        asl a
        rol t1
        asl a
        rol t1
        lda t1
        sta PYVA,x
        rts

; mx, my = (dep COS[ang]) >> 1, (dep SIN[ang]) >> 1
movexy  lda ang                 ; cos
        clc
        adc #64
        tax
        lda SIN,x
        ldy dep
        jsr smul8
        lda ph
        cmp #$80
        ror a
        sta mxh
        lda pl
        ror a
        sta mxl
        ldx ang
        lda SIN,x
        jsr smulp
        lda ph
        cmp #$80
        ror a
        sta myh
        lda pl
        ror a
        sta myl
        rts

; t0 t1 (signed): A = |v|, C = 0 if |v| < 256... (only |v| < 128 needed): C = 1 if |v| > 255
absl    lda t1
        bmi +
        bne ++
        lda t0
        clc
        rts
+       cmp #$ff
        bne +
        lda t0
        beq +                   ; -256
        eor #$ff
        clc
        adc #1
        clc
        rts
+       sec
        rts

; t0 t1 (signed): A = t0 and C = 0 if -127 <= v <= 127, else C = 1
fits8   lda t1
        bmi +
        bne f8no
        lda t0
        bmi f8no
        clc
        rts
+       cmp #$ff
        bne f8no
        lda t0
        bpl f8no
        cmp #$80
        beq f8no
        clc
        rts
f8no    sec
        rts

; ---- 5. Walls and ground ----
bounds  ldx #N - 1
bd_n    lda XH,x                ; x < XMIN (signed) -> XMIN
        bmi bd_x0
        cmp #>XMIN
        bcc bd_x0
        bne +
        lda XL,x
        cmp #<XMIN
        bcs +
bd_x0   lda #<XMIN
        sta XL,x
        lda #>XMIN
        sta XH,x
+       lda #<XMAX              ; x > XMAX -> XMAX
        cmp XL,x
        lda #>XMAX
        sbc XH,x
        bcs +
        lda #<XMAX
        sta XL,x
        lda #>XMAX
        sta XH,x
+       lda YH,x                ; y < YMIN (signed) -> YMIN
        bmi bd_y0
        cmp #>YMIN
        bcc bd_y0
        bne +
        lda YL,x
        cmp #<YMIN
        bcs +
bd_y0   lda #<YMIN
        sta YL,x
        lda #>YMIN
        sta YH,x
+       lda YH,x                ; above the highest ground (73 pixels: 4672 units): no test
        cmp #>GTOP
        bcc bd_nx
        lda XL,x                ; g = GROUND[x >> 7] 64; x >> 7 = XH << 1 | XL >> 7
        asl a
        lda XH,x
        rol a
        tay
        lda GROUND,y
        sta t2                  ; ground y (pixels)
        lsr a
        lsr a
        sta t3                  ; g high
        lda t2
        asl a
        asl a
        asl a
        asl a
        asl a
        asl a
        sta t2                  ; g low
        lda t2                  ; y > g?
        cmp YL,x
        lda t3
        sbc YH,x
        bcs bd_nx
        lda t2
        sta YL,x
        lda t3
        sta YH,x
        sec                     ; friction: qx += ((x - qx) 77) >> 8
        lda XL,x
        sbc QXL,x
        sta t0
        lda XH,x
        sbc QXH,x
        sta t1
        stx kk
        lda #77
        jsr smul16
        ldx kk
        clc
        lda QXL,x
        adc ph
        sta QXL,x
        lda QXH,x
        adc p2
        sta QXH,x
bd_nx   dex
        bmi +
        jmp bd_n
+       rts
