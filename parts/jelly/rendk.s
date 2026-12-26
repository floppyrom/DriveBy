; rendk.s - a jelly drawing drive (parts/jelly/README.md):
; two blobs, 2 (slot - 2) and the next one, drawn by models/jelly/rend.s (exact against draw.py),
; pipelined: frame f's outlines come in the exchange of frame f and are drawn in the waits after
; it; frame f + 1 sends them. One unit a frame (WF_JF_VARLEN): the length L, then L bytes
; (draw.py: what they are), so many for frame 1: two empty blocks.
;
; The exchange (XCHG_VLEN, every node the same lengths): the physics drives (slots 0 and 1) talk
; their blobs' outlines, 32 bytes each, then the drawing drives (slots 2 and 3) the L each sends
; in this frame's gather, one byte each, so that every drawing drive sets both blocks' wfn_plen.
;
; Memory (WF_JF_Q1 | WF_JF_Q1L: one queue page, blocks up to 255 bytes, so $0380-$03ff is the
; queue's): $0400-$06ff a record (build.py rtab: SQ, LOG, AT), $0700 and $0800 the window (WD, WS);
; code, the other tables and the work area from WFK_START, k_init where that is; more of it in page
; 2 (WFK_P2); zero page from WFK_ZP (rend.s, then this file's).

        .weak
WF_TYPE = WF_1581
TRAP    = 0                     ; tests: count CLK released before the exchange (clkchk)
        .endweak
        .include "wfkernel.inc"

ZB      = WFK_ZP
SQ      = $0400                 ; build.py rtab
LOG     = $0500
AT      = $0600
WD      = $0700                 ; dr_init clears it; rend.s leaves it 0 after every blob
WS      = $0800

; ---- the kernel ----
        * = WFK_START - 2
        .word WFK_START
        jmp k_init
        jmp k_frame
        jmp k_begin
        jmp idle_wait           ; k_wait (WF_JF_IDLE)
        .include "xchg81blk.inc"  ; first: its loops in one page without padding
XCHG_VLEN = 1
        .include "xchg81.inc"
IDLE_MIXED = 0                  ; four 1581s only
IDLE_PASSES = 0                 ; one pass a frame
IDLE_ALLBLK = 1                 ; a block every frame: no wait for the marker
        .include "idle81.inc"

; k_begin: the last outlines drawn, the next ones in, both blocks' lengths agreed
; TRAP (tests): CLK released (the port's CLK bit 3 clear) where it must still be held, counted
; in \1
clkchk  .macro
        .if TRAP
        lda $4001
        and #8
        bne +
        inc \1
+
        .endif
        .endm

k_begin lda idle_busy           ; a drawing the pulse cut off: finish it (counted, for tests)
        beq +
        inc lated
+       jsr idle_sync
        #clkchk trapped
        lda rdone
        bne +
        jsr render              ; not begun in the waits
+
        #clkchk trapped
        ldx wfn_slot
        lda on
        sta OB + 64 - 2,x       ; this drive's L at its place in the exchange
        lda #<OB
        sta xc_buf
        lda #>OB
        sta xc_buf + 1
        lda #0                  ; the bytes by slot: xc_lens
        ldx #4
        jsr xchg
        ; every block's length: 1 + L of its sender (the plan's order, the sender's slot in wfn_pflg
        ; bits 0-1)
        ldx #0
-       cpx wfn_nplan
        beq +
        lda wfn_pflg,x
        and #3
        tay
        lda OB + 64 - 2,y
        clc
        adc #1
        sta wfn_plen,x
        inx
        bne -
+       lda #0
        sta rdone
        rts

; k_frame: the unit, L then the L bytes, straight into the queue page ($0300); the block ends
; there. Every byte xored with the bus key (wf_bkey: the C64's loop leaves out its eor)
k_frame lda on
        eor wfn_bkey
        sta WFP_SCRATCH
        ldy on                  ; from the end down, two at a time
        tya
        lsr a
        bcc +
        lda OUT - 1,y
        eor wfn_bkey
        sta WFP_SCRATCH,y
        dey
+
-       lda OUT - 1,y
        eor wfn_bkey
        sta WFP_SCRATCH,y
        lda OUT - 2,y
        eor wfn_bkey
        sta WFP_SCRATCH - 1,y
        dey
        dey
        bne -
        jmp WFK_FULL            ; the core sends 1 + L bytes: wfn_plen

; k_idle: draw this frame's outlines (what the next frame sends)
k_idle  lda rdone
        bne +
render  jsr draw
        inc rdone
+       rts

; ---- the drawing ----
        .include "rend.s"

; ---- the kernel's zero page, after rend.s's, and page 2 ----
rdone   = ZEND                  ; 1: the outlines in OB are drawn
OWN0    = rdone + 1             ; the first own blob
pvalid  = OWN0 + 1              ; 1: PCX, PCY hold the last frame's
PCX     = pvalid + 1            ; by 3 own the last middle: x, y at + 1
PCY     = PCX + 1
lated   = PCX + 6               ; tests: frames whose drawing was not done in the waits
trapped = lated + 1
IDLE_SAVEAT = trapped + 1       ; the drawing's saved frames: idle81.inc
        .cerror IDLE_SAVEAT + IDLE_STACK > $100, "zero page"
SFX     = WFK_P2                ; the samples' places in their cells
SFY     = SFX + 64
BXL     = SFY + 64              ; the boxes
BXR     = BXL + 4
BXT     = BXR + 4
BXB     = BXT + 4
        .cerror BXB + 4 > WFK_P2_END, "page 2"
CODEEND = *

; ---- tables and the work area ----
        .include "rtab.inc"     ; build.py: PROD, OFF, GLYPH0, KY, K9, FACE, SKYL, SKYE, EYEY
KX      = KY + 6
OB      .fill 66                ; the exchange: the four outlines, then the two drawing drives' L
        .cerror (>OB) != (>(* - 1)), "the exchange buffer crosses a page"
INIT    = *                     ; k_init: until the frames run
EAN     = INIT                  ; the segments' angles, by sample
NSL     = EAN + 64              ; the spans of blobs 0-2
NSE     = NSL + 75
CL      = NSE + 75              ; the cells sure of their colour
CE      = CL + 50
HIST    = CE + 50               ; what the screens have (rend.s)
OUT     = HIST + 300            ; the unit
k_init  jsr idle_init
        jsr xchg_init
        ldx #3
-       lda xlens,x
        sta xc_lens,x
        dex
        bpl -
        lda wfn_slot            ; the own blobs
        sec
        sbc #2
        asl a
        sta OWN0
        ldx #UEMPTY - 1         ; frame 1 sends no blobs and no eyes
-       lda empty,x
        sta OUT,x
        dex
        bpl -
        lda #UEMPTY
        sta on
        lda #1
        sta rdone
        jmp dr_init
xlens   .byte 4 * N, 4 * N, 1, 1
empty   .byte 0, 0, 0, 0, 0, 0, END, END, 0
UEMPTY  = * - empty
        #dr_initm
        .cerror * > CL, "k_init runs past the spans"
        .cerror OUT + OUTMAX + 1 > WFK_END, format("the kernel runs past WFK_END: $%04x", OUT + OUTMAX + 1)
