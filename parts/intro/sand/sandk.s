; parts/intro/sand/sandk.s - the sand dissolver's 1581 kernel (Wulf64 stream mode, one node,
; WF_JF_VARLEN). The reference is parts/intro/sand/model.py (its docstring has the rules and the
; bytes); check.py compares them in py65, step by step.
;
; The C64 sends the grains with wf_bcast after wf_kernel: at HDR their count (word), at GX and GY
; their columns and rows in their order. The first frame builds the occupancy (the funnel's walls,
; the grains); each frame is one step: the bytes go to the queue page, its first byte their count.
; A job has one unit per node; unit 0's node computes.
;
; Inside, a column is x + 1: the occupancy has a column of wall on each side of the screen and the
; rows under the bottom one are floor, so a cell test needs no bounds.
;
; Memory: the entry and the grains' arrays and the occupancy in the kernel window ($0c00-$1fff),
; the code in RAM stream mode leaves free ($0382-$04ff, $0600-$08ff, page 1's lockstep handlers;
; the queue page for the first frame's build).

        .cpu "6502"
WF_TYPE = WF_1581
        .include "wfkernel.inc"

QUEUE   = $0500
W       = 160
H       = 100
HOLE0   = 48
HOLE1   = 107
MID     = 80
TOPW    = 56
MAXB    = 160
RATE    = 6
MORE    = 148
TERM    = 5
JIT     = 28
THREE   = 3                     ; model.py WAYS
SLOW    = 7
MAXG    = 1450
DIE     = 56
STAY    = 57
LONG    = 58
SEEK    = 59
QFULL   = MAXB - 7              ; the queue's next byte when a step ends (MAXB - 8 bytes out)
QMORE   = MORE + 1              ; and when it lets no more grains go
S       = W + 2                 ; the occupancy: 8 rows a byte, a group of S bytes per 8 rows
GROUPS  = 13                    ; rows 0-103: 100 and on are floor

HDR     = WFK_START + 9
NG      = HDR                   ; the grains (word)
GX      = HDR + 2               ; x + 1 once built
GY      = GX + MAXG + 1         ; $ff: in the drive
OCC     = GY + MAXG + 1
KTOP    = OCC + GROUPS * S      ; code: the last steps' counts, the lamp
        .cerror KTOP > WFK_END, format("the occupancy ends at $%04x", KTOP)

; zero page
        .virtual WFK_ZP
gxp     .word ?                 ; the page of the grains' columns and rows
gyp     .word ?
ilo     .byte ?                 ; the grain's index
ihi     .byte ?
el      .byte ?                 ; run's end
eh      .byte ?
vm1     .byte ?                 ; and its speed less 1
nskip   .byte ?                 ; 1 + the grains that rest since the last byte
cx      .byte ?                 ; the grain (x + 1, y)
cy      .byte ?
ty      .byte ?                 ; a column
op      .word ?                 ; a row's group in the occupancy
op2     .word ?
quick   .byte ?                 ; bit 7: try a fall of TERM rows first
dd      .byte ?                 ; the move: dy ($ff: into the drive), dx
ddx     .byte ?
code    .byte ?
cnt     .byte ?
tmp     .byte ?
qx      .byte ?                 ; the queue's next byte
lastx   .byte ?                 ; the queue's end after the last move (rests after it: not sent)
rnl     .byte ?                 ; the random generator
rnh     .byte ?
lim     .byte ?                 ; run stops at this queue byte
ready   .byte ?                 ; the occupancy is built
eat     .byte ?                 ; a grain went into the drive this step
fl      .byte ?                 ; the grains before it are all in the drive
fh      .byte ?
nl      .byte ?                 ; the grains let go
nh      .byte ?
sgx     .byte ?
bl      .fill TERM              ; n one step ago, two, ...
bh      .fill TERM
rbit    .fill H + 4             ; the rows' bits in their group's bytes (build)
zpend
        .endv
        .cerror zpend > $100, format("the zero page runs to $%04x", zpend)

; op = row X's group (its pointer)
group   .macro
        lda rlo,x
        sta op
        lda rhi,x
        sta op + 1
        .endm
; the same after inx, when it is a new one
down    .macro
        inx
        lda rbit,x
        lsr a
        bcc +
        #group
+
        .endm

        * = WFK_START
        jmp k_init
        jmp k_frame
        jmp k_begin

        * = $0600

k_init  lda #0
        sta ready
        rts

k_begin rts

; ---- k_frame: one step. Unit 0 only: with more nodes (drives switched on beside drive 8) the
; others send an empty block. The first one builds the occupancy (the grains are in by then; the
; overlay sets wfn_first after k_begin) ----
k_frame lda wfn_first
        beq +
        lda #0
        sta QUEUE
        rts
+       lda ready
        bne +
        jsr build               ; in the queue page: before this step's bytes
        inc ready
+       lda #<GX                ; goto sets the pages
        sta gxp
        lda #<GY
        sta gyp
        lda #1
        sta lastx
        lda #0
        sta eat
        jsr first
        lda #QFULL
        sta lim
        ; every grain let go before, the oldest first: those of more than 5 steps ago fall
        lda fl
        ldy fh                  ; TERM = 5 rows a step; then 4, 3, 2
        jsr goto
        ldx #TERM - 1
kf_sg   stx sgx
        stx vm1
        cpx #TERM - 1           ; C: the fastest
        ror a
        sta quick
        lda bl,x
        sta el
        lda bh,x
        sta eh
        cpy el
        lda ihi
        sbc eh
        bcs +
        jsr runq
+       ldx sgx
        dex
        bne kf_sg
        stx vm1                 ; the last two steps' ones: 1 row
        lda nl
        sta el
        lda nh
        sta eh
        jsr runq
        ; and the next ones, while there is room (none after a step cut short: it is full)
        lda #QMORE
        sta lim
        jsr next
        jsr runq
        cpy nl                  ; n: to where they went
        lda ihi
        sbc nh
        bcc kf_end
        sty nl
        lda ihi
        sta nh
kf_end  ldx lastx
        dex                     ; the count
        stx QUEUE
        jmp led

; run: the grains from Y, ihi to el, eh, until the bytes are full; out: Y, ihi the next one
rn_rest inc nskip
        bne rn_adv
        jsr rn_255
rn_mvd  lda qx                  ; more bytes: full?
        cmp lim
        bcs rn_full
rn_adv  iny
        bne run
        inc gxp + 1
        inc gyp + 1
        inc ihi
        bne run
rn_full iny                     ; full: on to the next one and out
        bne rn_y
        inc gxp + 1
        inc gyp + 1
        inc ihi
rn_y    rts
runq    lda qx                  ; run, unless they are full already
        cmp lim
        bcs rn_y
run     cpy el
        bne +
        lda ihi
        cmp eh
        beq rn_y
+       lda (gyp),y
        bmi rn_rest             ; in the drive
        sta cy
        sty ilo
        lda (gxp),y
        sta cx
        jmp move                ; out at rn_r: it rests; or rn_ok: A = the code, dd and ddx the move
rn_r    ldy ilo
        jmp rn_rest
; the rests before the move: LONG n for 8 or more, 3 << 6 | STAY for 4 to 7, then up to 3 with the
; code
rn_sk   sta code
        iny
        cpy #5
        bcc rn_s3
        cpy #9
        bcc rn_4
        lda #LONG
        sta QUEUE,x
        inx
        dey
        tya
        sta QUEUE,x
        inx
        ldy #1
        bne rn_s3
rn_4    lda #3 << 6 | STAY
        sta QUEUE,x
        inx
        dey
        dey
        dey
        dey
rn_s3   lda code
        ora sk6 - 1,y
        ldy #1
        sty nskip
        bne rn_out
rn_ok   ldx qx
        ldy nskip
        dey
        bne rn_sk
rn_out  sta QUEUE,x
        inx
        stx qx
        stx lastx
        ldx cy                  ; the old cell clear
        ldy cx
        #group
        lda rbit,x
        eor (op),y
        sta (op),y
        lda dd
        bmi rn_die
        clc                     ; the new cell set
        adc cy
        tax
        lda ddx
        bne rn_sd
        #group
        lda rbit,x
        ora (op),y
        sta (op),y
        txa
        ldy ilo
        sta (gyp),y
        jmp rn_mvd
rn_sd   clc                     ; to the side
        adc cx
        tay
        #group
        lda rbit,x
        ora (op),y
        sta (op),y
        tya
        ldy ilo
        sta (gxp),y
        txa
        sta (gyp),y
        jmp rn_mvd
rn_die  ldy ilo                 ; into the drive ($ff)
        sta (gyp),y
        sta eat
        jmp rn_mvd

; the rows (0-103): their group in the occupancy
rlo     .byte <(OCC + S * (range(H + 4) >> 3))
rhi     .byte >(OCC + S * (range(H + 4) >> 3))

; quickf: move's fall of TERM rows, if they are free: 8 rows of a column are a byte (X = y + 1, op
; its group)
quickf  txa
        and #7
        tax
        lda (op),y
        and t5,x
        bne qf_no
        lda t5b,x               ; the rows in the next group
        beq +
        lda op
        clc
        adc #S
        sta op2
        lda op + 1
        adc #0
        sta op2 + 1
        lda (op2),y
        and t5b,x
        bne qf_no
+       lda cy
        clc
        adc #TERM
        tax
        lda #TERM
        jmp mv_d5
qf_no   ldx cy                  ; or as the others
        inx
        jmp mv_f1
        .cerror * > $0900, format("k_frame, run and the tables run into the core: $%04x", *)

        * = QUEUE               ; the first k_frame runs it once, before it fills the queue

; build: the occupancy (the sides, the floor, the walls, the grains), x + 1 in GX; t = 0, the
; generator
build   ldx #H + 3
        lda #1 << (H + 3 & 7)
-       sta rbit,x
        lsr a
        bne +
        lda #$80
+       dex
        bpl -
        lda #<OCC               ; clear (exactly the occupancy: past $1fff the RAM repeats)
        sta op
        lda #>OCC
        sta op + 1
        ldx #>(GROUPS * S)
        ldy #0
        tya
-       sta (op),y
        iny
        bne -
        inc op + 1
        dex
        bne -
-       cpy #<(GROUPS * S)
        beq +
        sta (op),y
        iny
        bne -
+       ldx #(GROUPS - 1) * 8   ; the sides
-       lda rlo,x
        sta op
        lda rhi,x
        sta op + 1
        lda #$ff
        ldy #0
        sta (op),y
        ldy #W + 1
        sta (op),y
        txa
        sec
        sbc #8
        tax
        bcs -
        ldx #H                  ; the floor: rows 100-103
        lda rlo,x
        sta op
        lda rhi,x
        sta op + 1
        ldy #W + 1
-       lda (op),y
        ora #$f0
        sta (op),y
        dey
        cpy #$ff
        bne -
        ; the walls: k cells from either side, from row TOPW + (H - TOPW) k /
        lda #0
        sta ty                  ; HOLE0 down (cnt: the row, tmp: the remainder)
        sta tmp
        lda #TOPW
        sta cnt
bw_col  ldx cnt
-       ldy ty
        iny
        jsr setc
        lda #W
        sec
        sbc ty
        tay
        jsr setc
        inx
        cpx #H
        bne -
        lda tmp
        clc
        adc #H - TOPW
        cmp #HOLE0
        bcc +
        sbc #HOLE0
        inc cnt
+       sta tmp
        inc ty
        lda ty
        cmp #HOLE0
        bne bw_col
        lda #<GX                ; the grains
        sta gxp
        lda #>GX
        sta gxp + 1
        lda #<GY
        sta gyp
        lda #>GY
        sta gyp + 1
        lda NG
        sta tmp
        lda NG + 1
        sta cnt
        ldy #0
-       lda tmp
        ora cnt
        beq +
        lda (gyp),y
        tax
        lda (gxp),y
        clc
        adc #1
        sta (gxp),y
        tay
        jsr setc
        ldy #0
        inc gxp
        bne *+4
        inc gxp + 1
        inc gyp
        bne *+4
        inc gyp + 1
        lda tmp
        bne *+4
        dec cnt
        dec tmp
        jmp -
+       ldx #rbit - fl          ; nothing let go yet
        lda #0
-       sta fl - 1,x
        dex
        bne -
        lda #$e1
        sta rnl
        lda #$ac
        sta rnh
        rts

        .cerror * > QUEUE + $100, format("build runs out of the queue page: $%04x", *)

        * = $0382

; move: the grain at (cx, cy): out at rn_r when it rests, else at rn_ok, A = its code and dd, ddx
; its move (dd = $ff: into the drive)
move    ldx cy
        inx                     ; below free: fall
        ldy cx
        #group
        bit quick               ; the falling ones: all TERM rows at once
        bpl mv_f1
        jmp quickf
mv_f1   lda (op),y
        and rbit,x
        bne mv_diag
        lda vm1
        beq mv_d
        sta cnt
-       #down
        lda (op),y
        and rbit,x
        bne +
        dec cnt
        bne -
        beq mv_d
+       dex
mv_d    txa                     ; X = y + d
        sec
        sbc cy
mv_d5   sta dd
        lda #0
        sta ddx
        asl rnl                 ; (rand8) now and then a cell to the side
        rol rnh
        bcc +
        lda rnl
        eor #$2d
        sta rnl
+       lda rnl
        cmp #2 * JIT
        bcs mv_v
        cmp #JIT
        bcs +
        iny
        lda #1
        bne ++
+       dey
        lda #$ff
+       sta tmp
        #group
        lda (op),y
        and rbit,x
        bne mv_v
        lda dd                  ; its code: 8 + 8 dy + 3 (left) or 4
        asl a
        asl a
        asl a
        adc #11                 ; C clear
        ldx tmp
        stx ddx
        bmi +
        adc #1
+       jmp rn_ok
mv_v    lda dd                  ; straight down: the code is dy
        jmp rn_ok
; something below (X = y + 1, Y = cx): the first free cell of the ways to go, towards the middle:
; the fast ones from the first way on or from THREE on (rand8's lowest bit)
mv_diag cpx #H
        beq mv_bot
mv_dg   lda vm1
        cmp #2
        lda #SLOW               ; the slow ones: only the last ways
        bcc +
        asl rnl
        rol rnh
        lda #0
        bcc +
        lda rnl
        eor #$2d
        sta rnl
        lda #THREE
+       cpy #MID + 1
        bcc +
        adc #WAYS               ; C set: + 1
+       sta cnt
        tax
-       lda wdx,x
        beq mv_no
        clc
        adc cx
        sta ty
        lda wdy,x
        clc
        adc cy
        tax
        #group
        ldy ty
        lda (op),y
        and rbit,x
        beq +
        inc cnt
        ldx cnt
        bne -
mv_no   jmp rn_r                ; none: it rests
+       ldx cnt
        lda wdx,x
        sta ddx
        lda wdy,x
        sta dd
        lda wcode,x
        jmp rn_ok

mv_bot  lda cx                  ; the bottom row: over the slot into the drive
        cmp #HOLE0 + 1
        bcc mv_dg
        cmp #HOLE1 + 2
        bcs mv_dg
        lda #$ff
        sta dd
        lda #DIE
        jmp rn_ok

; the ways (model.py): towards the right, then towards the left; 0: the end
WAYS    = 10
way_x   = [4, 4, 4, 3, 3, 2, 2, 1, -1, 1]
way_y   = [4, 3, 2, 3, 2, 2, 1, 1, 1, 0]
wdx     .char way_x, 0
        .for i := 0, i < WAYS, i += 1
        .char -way_x[i]
        .endfor
        .byte 0
wdy     .byte way_y, 0, way_y
wcode   .for i := 0, i < WAYS, i += 1
        .byte 8 + 8 * way_y[i] + (way_x[i] < 0 ? way_x[i] + 4 : way_x[i] + 3)
        .endfor
        .byte 0
        .for i := 0, i < WAYS, i += 1
        .byte 8 + 8 * way_y[i] + (way_x[i] > 0 ? 4 - way_x[i] : 3 - way_x[i])
        .endfor

        .cerror * > $0500, format("move runs into the queue: $%04x", *)

        * = $0139               ; page 1's lockstep handlers: stream mode does not run them

; goto: on to grain Y A: SEEK and its index after the last move's byte, the pointers; out: Y, ihi
goto    sty ihi
        tay
        ldx lastx
        lda #SEEK
        sta QUEUE,x
        inx
        tya
        sta QUEUE,x
        inx
        lda ihi
        sta QUEUE,x
        inx
        stx qx
        clc
        adc #>GX
        sta gxp + 1
        lda ihi
        clc
        adc #>GY
        sta gyp + 1
        lda #1
        sta nskip
        rts

; rn_255: 255 grains rest: LONG 255 at once
rn_255  ldx qx
        lda #LONG
        sta QUEUE,x
        inx
        lda #255
        sta QUEUE,x
        inx
        stx qx
        lda #1
        sta nskip
        rts
        .cerror * > $0192, format("goto runs into the IRQ vector: $%04x", *)

        * = $0194               ; page 1's second lockstep part

; setc: the cell (column Y, row X) occupied. Keeps X
setc    #group
        lda rbit,x
        ora (op),y
        sta (op),y
        rts

; first: fl, fh on to the first grain not in the drive (or n)
first   lda fl
        cmp nl
        lda fh
        sbc nh
        bcs fs_x
        lda fh
        adc #>GY                ; C clear
        sta gyp + 1
        ldy fl
        lda (gyp),y
        bpl fs_x
        inc fl
        bne first
        inc fh
        bne first
fs_x    rts

sk6     .byte 0, $40, $80, $c0
t5      .byte (((1 << TERM) - 1) << range(8)) & $ff
t5b     .byte (((1 << TERM) - 1) << range(8)) >> 8
        .cerror * > $01e0, format("page 1's second part runs into the stack: $%04x", *)

        * = KTOP                ; the kernel window's top, past the occupancy

; next: the end of the grains that go: n and RATE more, at most all; the counts of the last steps on
next    ldx #TERM - 2
-       lda bl,x
        sta bl + 1,x
        lda bh,x
        sta bh + 1,x
        dex
        bpl -
        lda nh
        sta bh
        lda nl
        sta bl
        clc
        adc #RATE
        sta el
        lda nh
        adc #0
        sta eh
        lda el
        cmp NG
        lda eh
        sbc NG + 1
        bcc +
        lda NG
        sta el
        lda NG + 1
        sta eh
+       rts
led     lda $4000               ; the drive LED: on while it eats
        and #~$40 & $ff
        ldy eat
        beq +
        ora #$40
+       sta $4000
        rts
        .cerror * > WFK_END, format("next runs past the kernel window: $%04x", *)
