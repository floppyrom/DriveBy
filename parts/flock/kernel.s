; kernel.s - the flock kernel for the 1581 (parts/flock/flock.py is the exact reference). Every node
; knows every bird's place and last move in x, y and depth and moves its own BPN birds (slot s:
; birds s * BPN on), one step a frame: each looks at up to KMAX neighbours in the 3 x 3 cells around
; it (and within RZ in depth), the roost and the hawk (frame parameters) and the walls, turns
; towards that by at most TURN, steers its depth speed, and flies on (faster near the camera).
;
; A frame (k_begin): the step the background has computed since the last one is finished; the nodes
; give each other its moves in the framework's in-frame exchange (xchg81.inc: x and y, a byte a
; bird, each node's sprite birds, and every other step the depth moves since the last time, a nibble
; a bird), so every node has every bird where it is; k_frame sends the node's part to the C64 and
; takes the parameters, and the next step runs in the background while the C64 gathers.
;
; The sprite birds: each node picks its SPN nearest birds and projects them (sp_sel, sp_out); with
; all of them exchanged every node puts them in line order and leaves out those off the screen or
; piled up (merge), and sends its 4 of the list. So the C64 neither follows depths nor multiplies
; nor sorts.
;
; Its block for the C64: a move byte a bird, dx + 8 | (dy + 8) << 4, then 4 entries of the list, 4
; bytes each (flock.py), all xored with the bus key (wf_bkey: the C64's loop leaves out its eor).
;
; Frame parameters (flock.py PARAMS): hawk x, y, z, roost x, y, z, the mode (bit 7: formation,
; bits 0-5: the strike's age), the formation's depth offset, the shape's stream: k, then points
; k's and k + N / 2's x, y offsets and depth. A bird can tumble (caught by the hawk), panic (in the
; strike's wave), fly on scared, fly to its point (formation) or flock (flock.py). The birds caught
; this step: a bit in each entry's second byte (bit 7).
;
; Memory (WF_JF_Q1: one queue page): every bird's place and move and the grid's lists in
; $0400-$087f, atan in $0880-$08ff; own birds' state in page 2, $0380-$03ff and zero page; code and
; tables from $0c00, then the move table; the last two pages: k_init first, then the grid's cells
; and the exchange's second buffer.

        .weak
WF_TYPE = WF_1581
        .endweak
        .include "wfkernel.inc"

N       = 4 * F_BPN
        .cerror F_BPN != 48 || F_SPN != 4, "the buffers and first are for 48 birds, 4 sprite birds a node"
PX      = WFK_Q1                ; every bird's x, y, z, its last depth move + 8
PY      = PX + N
PZ      = PY + N
MDZ     = PZ + N
; and its last move: dx + 8 | (dy + 8) << 4, as exchanged (in one page)
MXY     = MDZ + N
        .cerror (>MXY) != (>(MXY + N - 1)), "the exchange's buffer crosses a page"
NEXT    = MXY + N               ; the grid's lists
ATN     = NEXT + N              ; atan by 8 m + M - 8 (the larger M 8-15, the smaller m)
        .cerror ATN + 128 > WFK_TAB + $200, "the birds run past $08ff"
OFX     = WFK_P2                ; own birds: sub-pixel x, y, depth speed
OFY     = OFX + F_BPN
OVZ     = OFY + F_BPN
ENT     = OVZ + F_BPN           ; this node's 4 entries of the sprite birds' list
        .cerror ENT + 4 * F_SPN > WFK_P2_END, "own state runs past page 2's part"
FPX     = WFK_Q1R               ; own birds' formation points (offsets from the roost), depths below
FPY     = FPX + F_BPN
        .cerror FPY + F_BPN > WFK_Q1R + 128, "own state runs past the queue page"
HEAD    = $1e00                 ; the last pages: the grid's cells (16 x 15): first bird or $ff
LORD    = HEAD + F_GW * F_GH    ; merge: the records in line order (4 F_SPN)
PAGE2   = $1f00
; the exchange's other buffers: the depth moves, 24 bytes a node (every other step), and the sprite
; birds, 16 a node (in one page)
XBZ     = PAGE2
XBR     = XBZ + 4 * F_BPN / 2
OUT     = XBR + 16 * F_SPN      ; this node's moves
REC     = OUT + F_BPN           ; and its sprite birds: bird, code, x, y
LCX     = REC + 4 * F_SPN       ; merge: the list's centres
LCY     = LCX + 4 * F_SPN
        .cerror LORD + 4 * F_SPN > PAGE2 || LCY + 4 * F_SPN > WFK_END, "the last pages"

; ---- zero page ----
st      = WFK_ZP + $00          ; 0: the block is ready, 2: the step to do
bi      = WFK_ZP + $01          ; the bird
oi      = WFK_ZP + $02          ; its place among this node's
xi      = WFK_ZP + $03
yi      = WFK_ZP + $04
kl      = WFK_ZP + $05          ; neighbours still to take
sx      = WFK_ZP + $06          ; sums: places, moves, separation (signed bytes)
sy      = WFK_ZP + $07
ax      = WFK_ZP + $08
ay      = WFK_ZP + $09
qx      = WFK_ZP + $0a
qy      = WFK_ZP + $0b
ddx     = WFK_ZP + $0c
ddy     = WFK_ZP + $0d
gx      = WFK_ZP + $0e
gy      = WFK_ZP + $0f
gxs     = WFK_ZP + $10
gxe     = WFK_ZP + $11
gye     = WFK_ZP + $12
dxl     = WFK_ZP + $13          ; D, 16 bits signed
dxh     = WFK_ZP + $14
dyl     = WFK_ZP + $15
dyh     = WFK_ZP + $16
vl      = WFK_ZP + $17
vh      = WFK_ZP + $18
ml      = WFK_ZP + $19          ; atan: the smaller and the larger magnitude
mh      = WFK_ZP + $1a
bgl      = WFK_ZP + $1b
bgh      = WFK_ZP + $1c
sw      = WFK_ZP + $1d          ; bit 7: swapped
na      = WFK_ZP + $1e          ; the new heading
hx      = WFK_ZP + $3c          ; the step's parameters, in the frame's order
hy      = WFK_ZP + $3d
hz     = WFK_ZP + $3e
rx      = WFK_ZP + $3f
ry      = WFK_ZP + $40
rz      = WFK_ZP + $41
first   = WFK_ZP + $23          ; this node's first bird
zy      = WFK_ZP + $24          ; decode: the depth moves' byte
zr      = WFK_ZP + $25          ; sp_out: the row
rsz     = WFK_ZP + $26          ; and size
best    = zy                    ; merge: the least line, its record, the list's length
bx      = zr
li      = WFK_ZP + $43          ; merge: the next in LORD
nh      = rsz
stepc   = ey + 1                ; steps so far (low byte)
cnt     = stepc + 1             ; decode: byte pairs left
LTOP    = cnt + 1               ; merge: the list so far: top line, size
LSIZ    = LTOP + 4 * F_SPN
        .cerror LSIZ + 4 * F_SPN > $100, "zero page"
OA      = sgn + 1               ; own birds' headings
mode    = OA + F_BPN            ; the step's mode (bit 7: formation), the strike's age
age     = mode + 1
scx     = age + 1               ; the strike's centre
scy     = scx + 1
mxv     = scy + 1               ; fm: the move is mxv, myv (formation, tumbling)
myv     = mxv + 1
fm      = myv + 1
ncaught = fm + 1                ; birds caught this step
tl      = ncaught + 1           ; turn: the most, its negative
ntl     = tl + 1
lim     = ntl                   ; within: the limit (never with turn)
zoff    = ntl + 1               ; the formation's depth offset
ex      = zoff + 1              ; the bird from the strike's centre
ey      = ex + 1
ptn     = tl                    ; panic, flee: the most turn (turn takes it in Y)
        .cerror ey > $ff, "zero page 2"
s_i     = WFK_ZP2 + 1           ; the sprite birds (SPN): the bird, its start x, y, z, heading
s_x     = s_i + F_SPN
s_y     = s_x + F_SPN
s_z     = s_y + F_SPN
s_a     = s_z + F_SPN
kk      = s_a + F_SPN           ; pj: the factor, the sign
sgn     = kk + 1
scl     = WFK_ZP2               ; entries the bird may still examine, + 1 (the 1581's $40-$ff: ZP2)
rs      = WFK_ZP + $27          ; init: the generator (word)
tq      = WFK_ZP + $29
tc      = WFK_ZP + $2a
ty      = WFK_ZP + $2b
xm      = WFK_ZP + $2c          ; the neighbour box's corner
ym      = WFK_ZP + $2d
ns      = WFK_ZP + $2e          ; separations on x and y
ccx     = WFK_ZP + $2f          ; merge: the centre
sb      = ccx                   ; dsum
ccy     = WFK_ZP + $42
zi      = WFK_ZP + $30
sz      = WFK_ZP + $31          ; depth sums (biased)
az      = WFK_ZP + $32
qz      = WFK_ZP + $33
nz      = WFK_ZP + $34          ; separations in depth
zm      = WFK_ZP + $35
ddz     = WFK_ZP + $36
dzl     = WFK_ZP + $37          ; Dz, 16 bits signed
dzh     = WFK_ZP + $38
zc      = WFK_ZP + $3a          ; the bird's depth class
nzv     = WFK_ZP + $3b          ; the new depth speed
        .cerror li + 1 > WFK_ZPEND, "zero page"

; ---- the kernel ----
        * = WFK_START - 2
        .word WFK_START
        jmp k_init
        jmp k_frame
        jmp k_begin
        jmp idle_wait           ; k_wait (WF_JF_IDLE)
        .include "xchg81blk.inc"  ; first: its loops in one page without padding
        .include "xchg81.inc"
IDLE_MIXED = 0                  ; four 1581s only
IDLE_PASSES = 0                 ; one pass a frame
IDLE_ALLBLK = 1                 ; every node sends a block every frame: no marker
IDLE_STACK = 24
        .include "idle81.inc"

; k_begin: the step if the background has not done it; its moves exchanged, every bird moved, the
; sprite birds' list
k_begin jsr idle_sync
        lda st
        beq +
        jsr step
+       ldy first               ; this node's moves
        ldx #0
-       lda OUT,x
        sta MXY,y
        iny
        inx
        cpx #F_BPN
        bne -
        lda #<MXY
        sta xc_buf
        lda #>MXY
        ldy #F_BPN
        jsr xch
        lda wfn_slot            ; its sprite birds
        asl a
        asl a
        asl a
        asl a
        tay
        ldx #0
-       lda REC,x
        sta XBR,y
        iny
        inx
        cpx #4 * F_SPN
        bne -
        lda #<XBR
        sta xc_buf
        lda #>XBR
        ldy #4 * F_SPN
        jsr xch
        lda stepc               ; every other step the depths
        lsr a
        bcs +
        jsr depths
+       jsr decode
        jmp merge
; depths: every bird's depth move since the last time, a nibble a bird (+ 8), and its depth
depths  lda first               ; this node's: from the last node's bird down
        clc
        adc #F_BPN - 1
        tax
        lsr a
        tay
        lda #F_BPN / 2
        sta cnt
        lda #F_BPN - 1
        sta oi
dp_b    jsr dp_n                ; the odd bird's: the high nibble
        asl a
        asl a
        asl a
        asl a
        sta tq
        jsr dp_n
        ora tq
        sta XBZ,y
        dey
        dec cnt
        bne dp_b
        lda #<XBZ
        sta xc_buf
        lda #>XBZ
        ldy #F_BPN / 2
        jsr xch
        ldy #N - 1
        ldx #N / 2 - 1
-       lda XBZ,x
        .byte $4b, $f0          ; alr #$f0: the high nibble (C = 0 throughout)
        lsr a
        lsr a
        lsr a
        #dcz
        dey
        lda XBZ,x
        .byte $0b, $0f          ; anc #$0f: (C = 0)
        #dcz
        dey
        dex
        bpl -
        rts
dp_n    stx tc                  ; A = own bird oi's move + 8 (bird X); the next one down (Y kept)
        ldx oi
        lda OPZ,x
        ldx tc
        sec
        sbc PZ,x
        clc
        adc #8
        dex
        dec oi
        rts
; xch: every node's Y bytes at A high (xc_buf: low)
xch     sta xc_buf + 1
        tya
        ldx #4
        jmp xchg

; k_frame: the block; this frame's parameters are the next step's, which the background computes
; while the C64 gathers this one
k_frame ldx #0
-       lda OUT,x
        eor wfn_bkey
        jsr WFK_EMIT
        inx
        cpx #F_BPN
        bne -
        ldx #0
-       lda ENT,x
        eor wfn_bkey
        jsr WFK_EMIT
        inx
        cpx #4 * F_SPN
        bne -
        ldx #5
-       lda wfn_param,x
        sta hx,x
        dex
        bpl -
        lda wfn_param + 6
        sta mode
        and #63
        cmp #1                  ; a strike's first step: its centre, the hawk's place
        bne +
        lda hx
        sta scx
        lda hy
        sta scy
+       lda wfn_param + 7
        sta zoff
        lda wfn_param + 8       ; the shape's points k, k + N / 2: this node's
        ldy #0
        jsr point
        ldy #3
        jsr point
        lda #2
        sta st
        rts
; point: bird A's point (its bytes at wfn_param + 9 + Y) if it is this node's; A = A + N / 2
point   pha
        sec
        sbc first
        cmp #F_BPN
        bcs +
        tax
        lda wfn_param + 9,y
        sta FPX,x
        lda wfn_param + 10,y
        sta FPY,x
        lda wfn_param + 11,y
        sta FPZ,x
+       pla
        clc
        adc #N / 2
        rts

; k_idle: the next step
k_idle  lda st
        beq +
        jsr step
+       rts

; decode: every bird moved by the exchanged moves, and the grid for the next step: each cell's list
; by bird, the lowest first (so from the last bird down)
dcz     .macro                  ; bird Y: z by the nibble A + 8 (C = 0)
        sta MDZ,y
        adc PZ,y
        sec
        sbc #8
        sta PZ,y
        .endm
dcxy    .macro                  ; bird Y: x, y, its cell
        lda MXY,y
        .byte $0b, $0f          ; anc #$0f (C = 0)
        adc PX,y
        sec
        sbc #8
        sta PX,y
        lsr a
        lsr a
        lsr a
        lsr a
        sta vl
        lda MXY,y
        .byte $4b, $f0          ; alr #$f0 (C = 0 throughout)
        lsr a
        lsr a
        lsr a
        adc PY,y
        sec
        sbc #8
        sta PY,y
        and #$f0                ; cell = (y >> 4) * 16 + x >> 4
        ora vl
        tax
        lda HEAD,x
        sta NEXT,y
        tya
        sta HEAD,x
        dey
        .endm
; decode: the grid of cells made new: each cell's list of birds (HEAD, NEXT) from where the birds
; are
decode  ldx #F_GW * F_GH / 2 - 1
        lda #$ff
-       sta HEAD,x
        sta HEAD + F_GW * F_GH / 2,x
        dex
        bpl -
        ldy #N - 1
-       #dcxy
        #dcxy
        cpy #$ff
        bne -
        rts

; the end of k_init (decode makes the grid over it): the first step from the start, with
; the default parameters
ini2    lda #0
        sta stepc
        jsr decode
        lda #2
        sta st
        rts

; merge: the nodes' sprite birds in line order (equal lines: the lower node, the nearer first), but
; those off the screen and those whose centre sits well inside one's already in the list; this
; node's 4 entries of the list to ENT
merge   lda #255                ; no entry: 255, 0, 255, 255
        ldx #4 * F_SPN - 1
-       sta ENT,x
        dex
        bpl -
        lda #0
        sta ENT + 1
        sta ENT + 5
        sta ENT + 9
        sta ENT + 13
        sta nh
        ldy #0                  ; the records by line (stable: the lower node, the nearer first)
mg_i    tya
        asl a
        asl a
        tax
        stx bx
        lda XBR + 3,x
        sta best
        sty li
mg_s    ldx LORD - 1,y          ; LORD - 1 .. : from the end
        cpy #0
        beq mg_p
        lda best
        cmp XBR + 3,x
        bcs mg_p
        txa
        sta LORD,y
        dey
        bpl mg_s                ; always
mg_p    lda bx
        sta LORD,y
        ldy li
        iny
        cpy #4 * F_SPN
        bne mg_i
        lda #$ff
        sta li
mg_r    inc li
        ldy li
        cpy #4 * F_SPN
        bcc +
mg_e    jmp mg_ct
+
        ldx LORD,y
        stx bx
        lda XBR + 3,x
        sta best
        cmp #235                ; below the picture, and all after it
        bcs mg_e
        cmp #2
        bcc mg_r
        lda XBR + 2,x           ; x: 4 .. 203
        cmp #4
        bcc mg_r
        cmp #204
        bcs mg_r
        lda XBR + 1,x           ; its size: (code mod 15) / 5
        sec
-       sbc #15
        bcs -
        ldy #0
        cmp #256 - 10
        bcc +
        iny
        cmp #256 - 5
        bcc +
        iny
+       sty tc
        lda XBR + 2,x
        clc
        adc t_hwh,y
        sta ccx
        lda best
        clc
        adc t_hh,y
        sta ccy
        ldy nh                  ; the list, from its end
mg_k    dey
        bmi mg_ok
        lda best                ; in line order: one more than 46 lines above ends the search
        sec
        sbc LTOP,y
        cmp #47
        bcs mg_ok
        lda LSIZ,y              ; the limits by the sizes
        asl a
        adc LSIZ,y
        adc tc
        tax
        lda ccx
        sec
        sbc LCX,y
        bcs +
        eor #$ff
        adc #1
+       cmp t_lx,x
        bcs mg_k
        lda ccy
        sec
        sbc LCY,y
        bcs +
        eor #$ff
        adc #1
+       cmp t_ly,x
        bcs mg_k
mg_n    jmp mg_r
mg_ok   ldx nh                  ; into the list
        lda best
        sta LTOP,x
        lda ccx
        sta LCX,x
        lda ccy
        sta LCY,x
        lda tc
        sta LSIZ,x
        inc nh
        txa                     ; this node's entry?
        lsr a
        lsr a
        cmp wfn_slot
        bne mg_n
        txa
        and #3
        asl a
        asl a
        tax
        ldy bx
        lda XBR,y
        sta ENT,x
        lda XBR + 1,y
        sta ENT + 1,x
        lda XBR + 2,y
        sta ENT + 2,x
        lda best
        sta ENT + 3,x
        jmp mg_r
mg_ct   lda ncaught             ; the catches (at most 15): bit k in entry k's second byte
        cmp #16
        bcc +
        lda #15
+       ldx #1
-       lsr a
        bcc +
        tay
        lda ENT,x
        ora #$80
        sta ENT,x
        tya
+       inx
        inx
        inx
        inx
        cpx #4 * F_SPN + 1
        bcc -
        rts
; ---- step: every own bird, from the grid that decode made ----
step
        jsr sp_sel
        lda #0
        sta ncaught
        sta oi
-       lda oi
        clc
        adc first
        sta bi
        jsr bird
        inc oi
        lda oi
        cmp #F_BPN
        bne -
        jsr sp_out
        inc stepc
        lda #0
        sta st
        rts

; sp_sel: this node's SPN nearest birds at the step's start (depth, then index: kept in that
; order by insertion), their start
sp_sel  ldy #F_SPN - 1
        lda #$ff
-       sta s_z,y
        dey
        bpl -
        ldx #0
ss_b    lda OPZ,x
        cmp s_z + F_SPN - 1
        bcs ss_nx               ; not nearer than the last kept
        ldy #F_SPN - 1
-       cmp s_z - 1,y
        bcs ss_put              ; equal: the earlier bird stays first
        pha
        lda s_z - 1,y
        sta s_z,y
        lda s_i - 1,y
        sta s_i,y
        pla
        dey
        bne -
ss_put  sta s_z,y
        txa
        clc
        adc first
        sta s_i,y
ss_nx   inx
        cpx #F_BPN
        bne ss_b
        ldy #F_SPN - 1
-       ldx s_i,y
        lda PX,x
        sta s_x,y
        lda PY,x
        sta s_y,y
        txa
        sec
        sbc first
        tax
        lda OA,x
        sta s_a,y
        dey
        bpl -
        rts

; sp_out: their 4 bytes each to REC (flock.py): the bird, 15 row + 5 size + bank (the bank from the
; step's turn, the row the depth's step of the projection), (x + 64) / 2 and the top line of the
; sprite, both projected from the centre by PKX, PKY of the depth
sp_out  lda #F_SPN - 1
        sta tc
so_r    ldy tc
        lda s_i,y               ; the bank (the turn: at most TURN either way here)
        sec
        sbc first
        tax
        lda OA,x
        sec
        sbc s_a,y
        bmi +
        cmp #F_TURN + 1
        bcc ++
        lda #F_TURN
        bne ++
+       cmp #256 - F_TURN
        bcs +
        lda #256 - F_TURN
+       clc
        adc #F_TURN
        tax
        lda t_bank,x
        sta tq
        ldx #0                  ; the size
        lda s_z,y
        cmp #20
        bcc +
        inx
        cmp #42
        bcc +
        inx
+       stx rsz
        lda s_z,y               ; the depth projected from (a formation: NEARK, unprojected)
        bit mode
        bmi +
        cmp #F_NEARK
        bcc ++
+       lda #F_NEARK
+       tax
        lda t_pky,x
        pha
        lda t_pkx,x
        sta kk
        lda t_zrow,x            ; 5 (3 row + size) + bank
        ldx rsz
        clc
        adc t_5,x
        adc tq
        sta tq
        lda s_x,y               ; x: (184 + (x - 128) PKX / 128 - half width + 64) / 2, 0 .. 255
        sec
        sbc #128
        jsr pj
        ldx rsz
        lda vl
        clc
        adc t_xo,x
        sta vl
        lda vh
        adc #0
        bmi so_x0
        cmp #2
        bcs so_x1
        lsr a
        lda vl
        ror a
        jmp +
so_x0   lda #0
        beq +
so_x1   lda #255
+       sta ccx
        pla
        sta kk
        lda s_y,y               ; y: CY + 15 + (y - CY) PKY / 128 - half height, 0 .. 255
        sec
        sbc #F_CY
        jsr pj
        ldx rsz
        lda vl
        clc
        adc t_yo,x
        sta vl
        lda vh
        adc #0
        bmi so_y0
        beq +
        lda #255
        bne ++
so_y0   lda #0
        beq ++
+       lda vl
+       pha
        lda s_i,y
        pha
        tya                     ; its record
        asl a
        asl a
        tax
        pla
        sta REC,x
        lda tq
        sta REC + 1,x
        lda ccx
        sta REC + 2,x
        pla
        sta REC + 3,x
        dec tc
        bmi +
        jmp so_r
+       rts
        ; by size; x's offset (+ 64 - half width), y's; half width in half pixels, half height
t_5     .byte 0, 5, 10
t_xo    .byte 184 + 64 - 24, 184 + 64 - 12, 184 + 64 - 12
t_yo    .byte F_CY + 15 - 21, F_CY + 15 - 10, F_CY + 15 - 10
t_hwh   .byte 12, 6, 6
t_hh    .byte 21, 10, 10

; pj: vh:vl = A (signed) * kk / 128, the magnitude rounded down (Y kept)
pj      sta sgn
        cmp #$80
        bcc +
        eor #$ff
        adc #0                  ; C set: + 1
+       sta ml
        ldx #8
        lda #0
-       lsr ml
        bcc +
        clc
        adc kk
+       ror a
        ror vl
        dex
        bne -
        asl vl
        rol a
        sta vl
        lda #0
        sta vh
        bit sgn
        bpl +
        sec
        sbc vl
        sta vl
        lda #0
        sbc #0
        sta vh
+       rts

; ---- one bird (bi, oi) ----
bird    ldx bi
        lda PX,x
        sta xi
        lda PY,x
        sta yi
        ldx oi
        lda OPZ,x
        sta zi
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        sta zc
        lda #0
        sta fm
        lda mode                ; a strike: caught (its first CATCHG steps), the wave
        and #63
        sta age
        beq b_st
        cmp #F_CATCHG + 1
        bcs b_wv
        lda FST,x               ; tumbling: not caught again
        beq +
        bpl b_fall
+       lda xi                  ; close to the hawk: caught
        sec
        sbc hx
        ldy #F_CATCHR
        jsr within
        bcs b_wv
        lda yi
        sec
        sbc hy
        ldy #F_CATCHR
        jsr within
        bcs b_wv
        lda zi
        sec
        sbc hz
        ldy #F_CATCHRZ
        jsr within
        bcs b_wv
        lda #F_FALLN
        sta FST,x
        inc ncaught
        bne b_fall              ; always
b_wv    lda FST,x
        beq +
        bpl b_fall
+       lda age
        cmp #F_GMAX + 1
        bcs b_st
        jsr wave
        bcc b_pan
b_st    lda FST,x               ; tumbling
        beq +
        bpl b_fall
+       jsr flee                ; near the hawk: away at once
        bcs +
        lda #$80 + F_FLEES
        ldy #F_FLEETURN
        bne b_pn                ; always
+       ldx oi
        lda FST,x               ; scared: flies on (its heading, the nearest speed)
        beq b_form
        dec FST,x
        lda FST,x
        cmp #$80
        bne +
        lda #0
        sta FST,x
+       lda OA,x
        sta na
        jmp b_fly0
; tumbling: down FALLV a step, the heading spinning, the depth kept
b_fall  dec FST,x
        lda OA,x
        clc
        adc #F_FALLSPIN
        sta OA,x
        sta na
        lda #0
        sta OVZ,x
        sta mxv
        lda #F_FALLV
        sta myv
        inc fm
        bne b_fly               ; always
; panic: away from the strike's centre by at most PTURN, then scared for SCARE steps
b_pan   lda #$80 + F_SCARE
        ldy #F_PTURN
b_pn    sty ptn
        ldx oi
        sta FST,x
        lda OA,x
        sta na
        lda ex
        ora ey
        beq b_fly0
        ldx ex
        ldy ey
        jsr angs
        ldy ptn
        jsr turn
        ldx oi
        sta OA,x
b_fly0  lda #0                  ; the nearest speed
        sta zc
b_fly   lda #0                  ; no depth steering
        sta dzl
        sta dzh
        jmp b_depth
; formation: a quarter of the way to its point (the roost + its offset), at most the nearest
; speed; the heading towards that move; the depth towards FZ
b_form  bit mode
        bmi +
        jmp b_flock
+
        lda FPX,x
        ldy rx
        jsr offs
        sec
        sbc xi
        ldy OFX,x
        jsr fdel
        sta mxv
        lda FPY,x
        ldy ry
        jsr offs
        cmp #F_H
        bcc +
        lda #F_H - 1
+       sec
        sbc yi
        ldy OFY,x
        jsr fdel
        sta myv
        inc fm
        lda OA,x
        sta na
        lda mxv
        ora myv
        beq +
        ldx mxv
        ldy myv
        jsr angs
        jsr turn12
        ldx oi
        sta OA,x
        ; the depth speed: half the way to the point's depth + the offset (0 .. 127), at most VZMAX
+       lda FPZ,x
        clc
        adc zoff
        bpl +
        lda zoff
        asl a
        lda #127
        bcc +
        lda #0
+       sec
        sbc zi
        cmp #$80
        ror a
        bmi +
        cmp #F_VZMAX + 1
        bcc ++
        lda #F_VZMAX
        bne ++
+       cmp #256 - F_VZMAX
        bcs +
        lda #256 - F_VZMAX
+       sta OVZ,x
        jmp b_fly
b_flock lda zc
        cmp #F_ZALT             ; far (class ZALT on) and (steps + bird) odd: it flies on
        bcc +
        lda stepc
        clc
        adc bi
        lsr a
        bcc +
        ldy oi
        lda OA,y
        sta na
        lda OVZ,y
        sta nzv
        jmp dz_set
+       ldy zc                  ; the separation box on x, y for its depth class
        lda t_rsb,y
        sta b_s1 + 1
        sta b_s2 + 1
        lda t_rsc,y
        sta b_c1 + 1
        sta b_c2 + 1
        lda #0
        sta sx
        sta sy
        sta sz
        sta ax
        sta ay
        sta az
        sta qx
        sta qy
        sta qz
        sta ns
        sta nz
        lda #F_KMAX
        sta kl
        lda #F_SCANMAX + 1
        sta scl
        ldx bi                  ; the bird itself out of its own scan (PZ bit 7)
        lda PZ,x
        ora #$80
        sta PZ,x
        lda xi                  ; the box's corner: a neighbour's biased offset is 0 .. 2 R
        sec
        sbc #F_R
        sta xm
        lda yi
        sec
        sbc #F_R
        sta ym
        lda zi
        sec
        sbc #F_RZ
        sta zm
        lda yi                  ; rows: cy - 1 .. cy + 1 inside 0 .. GH - 1
        lsr a
        lsr a
        lsr a
        lsr a
        tax
        inx
        cpx #F_GH
        bcc +
        ldx #F_GH - 1
+       stx gye
        tax
        beq +
        dex
+       stx gy
        lda xi                  ; columns: cx - 1 .. cx + 1 inside 0 .. 15
        lsr a
        lsr a
        lsr a
        lsr a
        tax
        inx
        cpx #F_GW
        bcc +
        ldx #F_GW - 1
+       stx gxe
        tax
        beq +
        dex
+       stx gxs
b_row   lda gxs
        sta gx
b_col   lda gy
        asl a
        asl a
        asl a
        asl a
        ora gx
        tax
        ldy HEAD,x
; the sums are biased (offsets + R or RZ, moves + 8: no signs, no carries) and put right at b_sum
b_cand  cpy #$ff                ; the cell's end
        bne +
        jmp b_ncell
+       dec scl                 ; SCANMAX entries examined: done
        bne +
        jmp b_sum
+       lda PZ,y                ; depth first: it rejects most (the bird itself: bit 7 set, out)
        sec
        sbc zm
        cmp #2 * F_RZ + 1
        bcs b_nj
        sta ddz
        lda PX,y
        sec
        sbc xm
        cmp #2 * F_R + 1
        bcs b_nj
        tax                     ; dx + R
        lda PY,y
        sec
        sbc ym
        cmp #2 * F_R + 1
        bcs b_nj
        sta ddy                 ; dy + R; C = 0 from here on
        lda ddz
        adc sz
        sta sz
        lda ddy
        adc sy
        sta sy
        txa
        adc sx
        sta sx
        lda MXY,y
        and #15
        adc ax
        sta ax
        lda MXY,y
        lsr a
        lsr a
        lsr a
        lsr a
        clc
        adc ay
        sta ay
        lda MDZ,y
        adc az
        sta az
        lda ddz                 ; separation in depth: within RSEPZ
        sbc #F_RZ - F_RSEPZ - 1 ; C = 0: one more
        cmp #2 * F_RSEPZ + 1
        bcs b_ns
        lda ddz
        adc qz
        sta qz
        inc nz
        txa                     ; and on x and y: both offsets within the class's box
b_s1    sbc #0
b_c1    cmp #0
        bcs b_ns
        lda ddy
b_s2    sbc #0
b_c2    cmp #0
        bcs b_ns
        txa
        adc qx
        sta qx
        lda ddy
        adc qy
        sta qy
        inc ns
b_ns    dec kl
        bne b_nj
        jmp b_sum
b_nj    lda NEXT,y
        tay
        jmp b_cand
b_ncell inc gx
        lda gxe
        cmp gx
        bcc +
        jmp b_col
+       inc gy
        lda gye
        cmp gy
        bcc b_sum
        jmp b_row

; D = s + 4 a + 8 q, + 4 (roost - p) on x and y, + (roost z - z) >> 3 in depth, + the hawk near
; it, + the walls. First the sums without their biases
b_sum   ldx bi
        lda PZ,x
        and #$7f
        sta PZ,x
        lda #F_KMAX
        sec
        sbc kl
        tax
        lda sx
        sec
        sbc t_kr,x
        sta sx
        lda sy
        sec
        sbc t_kr,x
        sta sy
        lda sz
        sec
        sbc t_krz,x
        sta sz
        lda ax
        sec
        sbc t_k8,x
        sta ax
        lda ay
        sec
        sbc t_k8,x
        sta ay
        lda az
        sec
        sbc t_k8,x
        sta az
        ldx ns
        lda t_kr,x
        sec
        sbc qx
        sta qx
        lda t_kr,x
        sec
        sbc qy
        sta qy
        ldx nz
        lda t_krz,x
        sec
        sbc qz
        sta qz
        lda qx
        sta tq
        ldx #dxl
        lda sx
        ldy ax
        jsr dsum
        lda rx                  ; + 4 (rx - x)
        sec
        sbc xi
        jsr droost
        lda qy
        sta tq
        ldx #dyl
        lda sy
        ldy ay
        jsr dsum
        lda ry
        sec
        sbc yi
        ldx #dyl
        jsr droost
        lda qz
        sta tq
        ldx #dzl
        lda sz
        ldy az
        jsr dsum
        lda rz                  ; + (rz - z) >> 3
        sec
        sbc zi
        jsr drz
        lda xi                  ; the hawk: within HAWKR on x and y, HAWKRZ in depth
        sec
        sbc hx
        ldy #F_HAWKR
        jsr within
        bcs b_wall
        lda yi
        sec
        sbc hy
        ldy #F_HAWKR
        jsr within
        bcs b_wall
        lda zi
        sec
        sbc hz
        ldy #F_HAWKRZ
        jsr within
        bcs b_wall
        jsr hawk
b_wall  lda xi                  ; the walls (rare)
        cmp #F_WALLM
        bcc +
        cmp #F_W - F_WALLM
        bcc ++
+       jsr wallx
+       lda yi
        cmp #F_WALLM
        bcc +
        cmp #F_WALLB + 1
        bcc ++
+       jsr wally
+
; the heading: towards D by at most TURN
        ldy oi
        lda OA,y
        sta na
        lda dxl
        ora dxh
        ora dyl
        ora dyh
        beq b_depth
        jsr angle
        jsr turn12
        ldy oi
        sta OA,y
; the depth speed: one towards Dz's sign past the dead zone, at most VZMAX; z moves by it and
; stops at 0 or 127 (the speed then 0)
b_depth ldy oi
        lda OVZ,y
        sta nzv
        lda dzh
        bmi dz_neg
        bne dz_pos
        lda dzl
        cmp #F_ZDEAD + 1
        bcc dz_set
dz_pos  lda nzv
        cmp #F_VZMAX
        beq dz_set
        inc nzv
        bne dz_set              ; always: -VZMAX + 1 .. VZMAX
        beq dz_set
dz_neg  cmp #$ff
        bne +
        lda dzl
        cmp #256 - F_ZDEAD
        bcs dz_set
+       lda nzv
        cmp #256 - F_VZMAX
        beq dz_set
        dec nzv
dz_set  lda zi
        clc
        adc nzv
        bpl +                   ; 0 .. 127: inside
        lda #0                  ; out: back to the edge it crossed, the speed 0
        sta nzv
        lda zi
        cmp #64
        lda #0
        bcc +
        lda #127
+       sta OPZ,y
        lda nzv
        sta OVZ,y
; the move: s = fx + V[a] (the depth class's share of the nearest speed: 0 all, 1 V - (V >> 2), 2
; and 3 V >> 1), x += s >> 4, fx = s & 15; past the field's edge x and fx stop there (flock.py's
; clamp); the same for y. The places themselves move with the exchange (decode)
b_move  lda fm
        bne mv_go
        ldx na
        lda na
        sec
        sbc #64
        tay                     ; sin a = cos (a - 64)
        lda zc
        beq mv_0
        cmp #1
        beq mv_1
        lda VXT,x
        cmp #$80
        ror a
        sta mxv
        lda VXT,y
        cmp #$80
        ror a
        jmp mv_y
mv_1    lda VXT,x
        jsr v34
        sta mxv
        lda VXT,y
        jsr v34
        jmp mv_y
mv_0    lda VXT,x
        sta mxv
        lda VXT,y
mv_y    sta myv
mv_go   ldy oi
        lda mxv
        clc
        adc OFX,y
        tax
        and #15
        sta OFX,y
        txa
        eor #$80                ; (s >> 4) + 8
        lsr a
        lsr a
        lsr a
        lsr a
        sta ddx
        lda xi                  ; near an edge: the clamp
        cmp #8
        bcc mv_cx
        cmp #248
        bcs mv_cx
mv_xd   lda myv
        clc
        adc OFY,y
        tax
        and #15
        sta OFY,y
        txa
        eor #$80
        lsr a
        lsr a
        lsr a
        lsr a
        sta ddy
        lda yi
        cmp #8
        bcc mv_cy
        cmp #F_H - 8
        bcs mv_cy
mv_yd   lda ddy
        asl a
        asl a
        asl a
        asl a
        ora ddx
        sta OUT,y
        rts
mv_cx   ldx #255                ; x + d outside 0 .. 255?
        lda ddx
        jsr clamp
        bcc mv_xd
        sta ddx
        txa
        sta OFX,y
        lda #128                ; a scared bird: 128 - a
        jsr mirr
        jmp mv_xd
mv_cy   ldx #F_H - 1
        lda yi
        sta xi                  ; xi is done with
        lda ddy
        jsr clamp
        bcc mv_yd
        sta ddy
        txa
        sta OFY,y
        lda #0                  ; - a
        jsr mirr
        jmp mv_yd
; mirr: a scared bird at the field's edge turns back, its heading mirrored (A - a), and flocks again
mirr    ldx FST,y               ; tumbling, or not scared: as it is
        bpl +
        sec
        sbc OA,y
        sta OA,y
        lda #0
        sta FST,y
+       rts
; clamp: a place at xi moved by A - 8, the last one X: C = 1 when outside: A = the move to the edge
; + 8, X = the sub-pixel there
clamp   sta tq
        cmp #8
        bcc cl_n
        sbc #8                  ; to the right: how far to the edge
        sta vl
        txa
        sec
        sbc xi
        cmp vl
        bcs cl_in
        adc #8                  ; C = 0
        ldx #15
        sec
        rts
cl_n    lda #8                  ; to the left
        sbc tq                  ; C = 0: one less
        cmp xi                  ; d - 1 < x: inside
        bcc cl_i2
        lda #8
        sec
        sbc xi                  ; C stays 1
        ldx #0
        rts
cl_in   clc
cl_i2   rts
; v34: A - (A >> 2) (signed)
v34     sta vl
        cmp #$80
        ror a
        cmp #$80
        ror a
        sta vh
        lda vl
        sec
        sbc vh
        rts

; ---- helpers (16-bit signed) ----
sxv     .macro                  ; vl vh = A sign-extended
        sta vl
        and #$80
        beq +
        lda #$ff
+       sta vh
        .endm
addvx   .macro                  ; (X) += v
        lda 0,x
        clc
        adc vl
        sta 0,x
        lda 1,x
        adc vh
        sta 1,x
        .endm
; dsum: (X) = A + 4 Y + 8 tq (signed bytes; flock.py ALI, SEP): 4 (Y + 2 tq) + A
dsum    sta sb
        lda #0                  ; 2 tq, 9 bits signed
        sta vh
        asl tq
        bcc +
        dec vh
+       tya                     ; + Y
        bpl +
        dec vh
+       clc
        adc tq
        bcc +
        inc vh
+       asl a
        rol vh
        asl a
        rol vh
        ldy sb                  ; + A
        bpl +
        dec vh
+       clc
        adc sb
        sta 0,x
        lda vh
        adc #0
        sta 1,x
        rts
; droost: after a - b of bytes (C = no borrow): (X) += the 9-bit difference * 4 (flock.py: 4 (roost
; - p))
droost  tay
        lda #0
        sbc #0                  ; 0 or $ff
        sta vh
        tya
        asl a
        rol vh
        asl a
        rol vh
        sta vl
        #addvx
        rts
; drz: after a - b of bytes (C = no borrow): Dz += the 9-bit difference >> 3 (arithmetic)
drz     tay
        lda #0
        sbc #0
        sta vh
        sty vl
        ldy #3
-       lda vh
        cmp #$80
        ror vh
        ror vl
        dey
        bne -
        ldx #dzl
        #addvx
        rts
; hawk: D += 12 (p - hawk) on x and y, Dz += 4 (z - hawk z)
hawk    lda zi
        sec
        sbc hz
        jsr d9
        asl vl
        rol vh
        asl vl
        rol vh
        ldx #dzl
        #addvx
        lda xi
        sec
        sbc hx
        jsr d9
        jsr x12
        ldx #dxl
        #addvx
        lda yi
        sec
        sbc hy
        jsr d9
        jsr x12
        ldx #dyl
        #addvx
        rts
; wallx, wally: x < WALLM: D += (WALLM - x) * 16; x > W - 1 - WALLM: D -= (x - (W - 1 - WALLM)) * 16
wallx   ldx #dxl
        lda xi
        cmp #F_WALLM
        bcs +
        lda #F_WALLM
        sec
        sbc xi
        jsr x16
        #addvx
        rts
+       sbc #F_W - 1 - F_WALLM
        jsr x16
        jmp subv
wally   ldx #dyl
        lda yi
        cmp #F_WALLM
        bcs +
        lda #F_WALLM
        sec
        sbc yi
        jsr x16
        #addvx
        rts
+       sbc #F_WALLB
        jsr x16
        jmp subv
subv    lda 0,x
        sec
        sbc vl
        sta 0,x
        lda 1,x
        sbc vh
        sta 1,x
        rts
; d9: after a - b of bytes (C = no borrow): v = the 9-bit difference, signed
d9      sta vl
        lda #0
        sbc #0
        sta vh
        rts
; x12: v *= 12
x12     asl vl
        rol vh
        asl vl
        rol vh                  ; 4 v
        lda vl
        sta ml
        lda vh
        sta mh
        asl vl
        rol vh                  ; 8 v
        lda vl
        clc
        adc ml
        sta vl
        lda vh
        adc mh
        sta vh
        rts
; x16: v = A * 16 (A unsigned)
x16     sta vl
        lda #0
        sta vh
        asl vl
        rol vh
        asl vl
        rol vh
        asl vl
        rol vh
        asl vl
        rol vh
        rts

; within: after a - b of bytes (C = no borrow), Y = the limit: C = 0 when -Y < the difference < Y
within  sty lim
        bcc +
        cmp lim
        rts
+       clc
        adc lim
        beq +
        bcc +
        clc
        rts
+       sec
        rts
; sxt: A = the sign byte of A (0 or $ff)
sxt     and #$80
        beq +
        lda #$ff
+       rts
; half: after a - b of bytes (C = no borrow): C = 0 when -128 < the difference < 128 (A: it)
half    bcc +
        cmp #128
        rts
+       cmp #129
        bcs +
        sec
        rts
+       clc
        rts
; wave: C = 0 when the bird is in the strike's ring (radius age * WAVEV, WAVEB wide), the
; distance |e|max + |e|min / 2; ex, ey its offset from the centre
wave    lda xi
        sec
        sbc scx
        jsr half
        bcs wv_no
        sta ex
        lda yi
        sec
        sbc scy
        jsr half
        bcs wv_no
        sta ey
        jsr dist
        sta mh
        lda age                 ; r = 6 age
        asl a
        adc age
        asl a
        sec
        sbc mh                  ; r - d: 0 .. WAVEB - 1
        bcc wv_no
        cmp #F_WAVEB
        rts
wv_no   sec
        rts
; dist: A = |ex|max + |ex, ey|min / 2, with A = ey
dist    jsr absa
        sta ml
        lda ex
        jsr absa
        cmp ml                  ; A = |ex|, ml = |ey|
        bcc +
        lsr ml                  ; |ex| the larger
        clc
        adc ml
        rts
+       lsr a                   ; |ey| the larger
        clc
        adc ml
        rts
; absa: A = |A| (A signed, not -128)
absa    cmp #$80
        bcc +
        eor #$ff
        adc #0                  ; C set: + 1
+       rts
; offs: A = Y + A (signed) within 0 .. 255
offs    sty ml
        cmp #$80
        bcs +
        adc ml
        bcc ++
        lda #255
        rts
+       clc
        adc ml
        bcs +
        lda #0
+       rts
; fdel: after t - p of bytes (C = no borrow), Y = the sub-pixel: A = ((t - p) 16 + 8 - Y) >> 2
; within -SPEED .. SPEED (the formation's move)
fdel    sty ml
        jsr d9
        asl vl
        rol vh
        asl vl
        rol vh
        asl vl
        rol vh
        asl vl
        rol vh
        lda vl
        ora #8
        sec
        sbc ml
        sta vl
        lda vh
        sbc #0
        cmp #$80
        ror a
        ror vl
        cmp #$80
        ror a
        ror vl
        tay
        bmi fd_n
        bne fd_p
        lda vl
        cmp #F_SPEED + 1
        bcc +
fd_p    lda #F_SPEED
+       rts
fd_n    iny
        bne fd_m
        lda vl
        cmp #256 - F_SPEED
        bcs +
fd_m    lda #256 - F_SPEED
+       rts
; turn12, turn (Y: the most): A = the angle to turn to; na turns towards it by at most that
; (flock.py TURN, PTURN); A = na
turn12  ldy #F_TURN
turn    sty tl
        sec
        sbc na
        bmi +
        cmp tl
        bcc ++
        lda tl
        jmp ++
+       pha
        lda #0
        sec
        sbc tl
        sta ntl
        pla
        cmp ntl
        bcs +
        lda ntl
+       clc
        adc na
        sta na
        rts

; ---- angle of D: by octant and the table, 0 .. 255 (angs: of X, Y, signed bytes) ----
angs    stx dxl
        sty dyl
        txa
        jsr sxt
        sta dxh
        tya
        jsr sxt
        sta dyh
angle   lda dxh                 ; |Dx| in bgl bgh, |Dy| in ml mh (for now)
        sta bgh
        lda dxl
        sta bgl
        bit dxh
        bpl +
        lda #0
        sec
        sbc dxl
        sta bgl
        lda #0
        sbc dxh
        sta bgh
+       lda dyh
        sta mh
        lda dyl
        sta ml
        bit dyh
        bpl +
        lda #0
        sec
        sbc dyl
        sta ml
        lda #0
        sbc dyh
        sta mh
+       lda #0
        sta sw
        lda bgl                 ; |Dy| > |Dx|: swap
        cmp ml
        lda bgh
        sbc mh
        bcs +
        ldx ml
        lda bgl
        stx bgl
        sta ml
        ldx mh
        lda bgh
        stx bgh
        sta mh
        dec sw                  ; $ff
+
        lda bgh                 ; while M >= 16: both >> 1
        beq +
-       lsr a
        ror bgl
        lsr mh
        ror ml
        tax
        bne -
+       lda bgl
-       cmp #16
        bcc +
        lsr a
        lsr ml
        bpl -                   ; always
+       sta bgl
-       lda bgl                 ; M 8 .. 15 (the same angle)
        cmp #8
        bcs +
        asl bgl
        asl ml
        bcc -                   ; always
+       lda ml
        asl a
        asl a
        asl a
        adc bgl                 ; C = 0
        sbc #7                  ; less 8
        tax
        lda ATN,x               ; 0 .. 32 from the major axis
        bit sw
        bpl +
        eor #$ff                ; 64 - t
        sec
        adc #64
+       bit dxh
        bpl +
        eor #$ff                ; 128 - t
        sec
        adc #128
+       bit dyh
        bpl +
        eor #$ff                ; - t
        clc
        adc #1
+       rts

; flee: C = 0 when the bird is near the hawk: |e|max +
; |e|min / 2 < FLEER on x and y (any depth), ex, ey its offset from the hawk
flee    lda xi
        sec
        sbc hx
        sta ex
        ldy #F_FLEER
        jsr within
        bcs fl_no
        lda yi
        sec
        sbc hy
        sta ey
        ldy #F_FLEER
        jsr within
        bcs fl_no
        lda ey
        jsr dist
        cmp #F_FLEER
        rts
fl_no   sec
        rts
        .include "flocktab.inc" ; the model's constants and tables (tables.py)
CODEEND = *
; the move by heading, nearest class, sixteenths of a pixel (x; y: the heading - 64); own birds'
; state (0; 1 .. FALLN: tumbling, steps left; $80 + n: scared, n left); their formation depths,
VXT     = CODEEND
FST     = VXT + 256
FPZ     = FST + F_BPN
OPZ     = FPZ + F_BPN           ; their depths now
        .cerror OPZ + F_BPN > HEAD, format("own state runs into the last pages: $%04x", OPZ + F_BPN)

; ---- once: k_init and its tables, in the last pages (the exchange's and the grid's after) ----
        .fill HEAD - *, 0
        ; the tables: atan, the move table from its quarter (cos a, 0 .. 64: 128 - a, 128 + a its
        ; negative, 256 - a the same)
k_init  ldx #127
-       lda t_atn,x
        sta ATN,x
        dex
        bpl -
        ldx #0
-       lda t_q,x
        sta VXT,x
        txa
        eor #$ff
        sta tq                  ; 255 - a
        tay
        iny
        lda t_q,x
        sta VXT,y               ; (256 - a) & 255
        txa
        ora #128
        tay
        lda t_q,x
        eor #$ff
        clc
        adc #1
        sta VXT,y               ; 128 + a
        pha
        lda tq
        sec
        sbc #127
        tay
        pla
        sta VXT,y               ; 128 - a
        inx
        cpx #65
        bne -
        jsr idle_init
        jsr xchg_init
        ldx wfn_slot
        lda t_first,x
        sta first
        jsr start
        jmp ini2

; start: every bird's place, depth and heading from the generator, the same on every node
start   lda #<$1234
        sta rs
        lda #>$1234
        sta rs + 1
        ldx #0
st_b    jsr rnd                 ; x = 64 + r / 2
        lsr a
        clc
        adc #64
        sta PX,x
        jsr rnd                 ; y = 70 + r * 100 / 256
        jsr m100
        clc
        adc #70
        sta PY,x
        jsr rnd                 ; z = 64 + r / 4
        lsr a
        lsr a
        clc
        adc #64
        sta PZ,x
        lda #$88                ; no move yet (+ 8)
        sta MXY,x
        lda #8
        sta MDZ,x
        jsr rnd                 ; the heading (kept for an own bird)
        tay
        txa
        sec
        sbc first
        cmp #F_BPN
        bcs +
        sta oi
        tya
        ldy oi
        sta OA,y
        lda #8
        sta OFX,y
        sta OFY,y
        lda #0
        sta OVZ,y
        sta FST,y
        sta FPX,y
        sta FPY,y
        sta FPZ,y
        lda PZ,x
        sta OPZ,y
+       inx
        cpx #N
        bne st_b
        ldx #5                  ; the default parameters: the hawk away, the roost in the middle
-       lda t_dpar,x
        sta hx,x
        dex
        bpl -
        lda #0
        sta mode
        sta scx
        sta scy
        rts
t_dpar  .byte 0, 255, 127, 128, 118, 96

; rnd: the 16-bit xorshift (7, 9, 8); A = its low byte; X kept
rnd     lda rs + 1              ; s ^= s << 7
        lsr a
        lda rs
        ror a
        eor rs + 1
        sta rs + 1
        lda #0
        ror a
        eor rs
        sta rs
        lda rs + 1              ; s ^= s >> 9
        lsr a
        eor rs
        sta rs
        eor rs + 1              ; s ^= s << 8
        sta rs + 1
        lda rs
        rts

; m100: A = A * 100 >> 8 (X kept)
m100    sta vl
        lda #0
        sta vh
        ldy #8
        lda #0
-       lsr vl
        bcc +
        clc
        adc #100
+       ror a
        ror vh
        dey
        bne -
        rts

        .include "flockini.inc" ; t_atn, t_q (tables.py)
        .cerror * > WFK_END, format("the kernel runs past WFK_END: $%04x", *)
