; physk.s - a jelly physics drive (parts/jelly/README.md): two blobs, 2 slot and 2 slot + 1, by
; models/jelly/phys.s (exact against model.py). The drive gets no units: in k_begin it finishes the
; frame's physics if the background has not, exchanges its blobs' outlines (the two physics drives
; talk, slots 0 and 1, 32 bytes each; then the render drives, rendk.s, one byte each) and takes the
; next frame's tilt and jumps from the frame's parameters (wfn_param + 0, + 1); the next frame's
; physics then runs in the waits (k_idle).
;
; Memory: the tables at $0400 (build.py ptab: squares low and high, the blobs' edge table) and the
; start data at PSLOT (build.py pslot), both records of the role's kernel set entry; the other
; blob's state at WFK_Q1R; code, the other tables, the work area, idle81.inc and the exchange
; from WFK_START; zero page from WFK_ZP (phys.s, then this file's).

        .weak
WF_TYPE = WF_1581
PSLOT   = $0260
        .endweak
        .include "wfkernel.inc"
        .include "jconst.inc"   ; M_SIDE

ZB      = WFK_ZP
TL      = WFK_Q1                ; $0400 (build.py ptab)
TH      = TL + $200
FT      = TL + $400
PHYS_ORG = 0                    ; phys.s goes where it is included

SAVEB   = WFK_Q1R               ; the other blob's state, as XL .. QYH (64 bytes)
OX      = WFK_Q1R + 64          ; the exchange: every blob's outline (64 bytes, one page)
WB2     = WFK_P2                ; phys.s's prepared others (160 bytes: over the start data, which
                                ; k_init has read by then)
P_A2    = PSLOT                 ; the start data (build.py pslot)
P_KA    = PSLOT + 2
P_CORE  = PSLOT + 3
P_ST    = PSLOT + 7             ; the first blob: x low, x high, y low, y high (32 bytes); the
                                ; second's start state and the start outlines are at SAVEB and OX
                                ; already (build.py pq1r)

; ---- the kernel ----
        * = WFK_START - 2
        .word WFK_START
        jmp k_init
        jmp k_rts               ; k_frame (no units)
        jmp k_begin
        jmp idle_wait           ; k_wait (WF_JF_IDLE)
        .include "xchg81blk.inc"  ; first: its loops in one page without padding

k_init  jsr idle_init
        jsr xchg_init
        lda #4 * N              ; the exchange's bytes by slot (rendk.s): 32, 32, then the render
        ; drives' lengths, 1 each (they land at TL, TL + 1 here, past OX: square table entries for
        ; -256 and -255, which the products of -127..127 never read)
        sta xc_lens
        sta xc_lens + 1
        lda #1
        sta xc_lens + 2
        sta xc_lens + 3
        lda P_A2
        sta A2REST
        lda P_A2 + 1
        sta A2REST + 1
        lda P_KA
        sta KA
        lda #4
        sta NO
        ldx #3
-       lda P_CORE,x
        sta CORE,x
        dex
        bpl -
        ldx #31                 ; the first blob at rest (q = p)
-       lda P_ST,x
        sta XL,x
        sta QXL,x
        dex
        bpl -
        lda #0
        sta pdone
        sta phf
        sta lated
        sta cur
        sta jumps
        sta TILT
        jmp setside

; k_begin: the frame's physics done, its outlines (mkout) out, the next frame's parameters in
k_begin jsr idle_sync           ; a step the pulse cut off: finish it
        lda pdone
        bne +
        jsr physall             ; late: not done in the waits
        inc lated               ; counted, for tests
+       lda #<OX
        sta xc_buf
        lda #>OX
        sta xc_buf + 1
        ; xc_lens: two blobs' outlines a physics drive, then the render drives' lengths
        lda #0
        ldx #4
        jsr xchg
        lda wfn_param
        sta TILT
        lda wfn_param + 1
        sta jumps
        jsr setside
        lda #0
        sta pdone
        rts

; k_idle: the next frame's physics, from this frame's outlines
k_idle  lda pdone
        bne k_rts
        jsr physall
        inc pdone
k_rts   rts

; both blobs: the one in zero page, then the other (which stays in zero page for the next frame)
physall inc phf                 ; model.damped: 3 frames in 4
        lda phf
        and #3
        sta DAMP
        jsr prep                ; every outline's centre and box, once for both
        jsr oneblob
        jsr swap
        jsr oneblob
        jmp mkout               ; the outlines, for the next frame's exchange: OX is free now
; oneblob: the blob in zero page, this drive's first or second (cur): whose it is, whether it jumps;
; its frame
oneblob lda wfn_slot
        asl a
        ora cur
        sta OWN
        tax
        lda jumps               ; this blob's bit
-       dex
        bmi +
        lsr a
        bpl -                   ; always: jumps < 128
+       and #1
        sta JUMP
        jmp framenp

; the blob in zero page and the saved one change places
swap    ldx #4 * 2 * N - 1
-       ldy XL,x
        lda SAVEB,x
        sta XL,x
        tya
        sta SAVEB,x
        dex
        bpl -
        lda cur
        eor #1
        sta cur
        rts

; SIDE by the tilt: JUMP_SIDE when tilt <= 0, else - JUMP_SIDE
setside lda TILT
        beq +
        bmi +
        lda #<-M_SIDE
        ldx #>-M_SIDE
        bne ++                  ; always
+       lda #<M_SIDE
        ldx #>M_SIDE
+       sta SIDEL
        stx SIDEH
        rts

; both blobs' outlines into the exchange buffer: blob k at OX + 16 k (x >> 7, then y >> 6, at
; least 0: model.Blob.outline)
mkout   lda #<XL
        ldx #>XL
        ldy cur
        jsr outl
        lda #<SAVEB
        ldx #>SAVEB
        ldy cur
        iny
outl    sta optr                ; the blob at X A (XL .. YH), its number in the slot Y & 1
        stx optr + 1
        tya
        and #1
        sta t3
        lda wfn_slot
        asl a
        ora t3
        asl a
        asl a
        asl a
        asl a
        tax                     ; X: OX + 16 k
        ldy #0
-       lda (optr),y            ; x >> 7 = XH << 1 | XL >> 7
        asl a
        tya
        ora #N
        tay
        lda (optr),y
        rol a
        sta OX,x
        tya
        ora #3 * N              ; y >> 6
        tay
        lda (optr),y
        bpl +
        lda #0
        beq ++
+       sta t1
        tya
        and #N - 1
        ora #2 * N
        tay
        lda (optr),y
        asl a
        rol t1
        asl a
        rol t1
        lda t1
+       sta OX + N,x
        inx
        tya
        and #N - 1
        tay
        iny
        cpy #N
        bne -
        rts

; ---- the physics ----
        .include "phys.s"

; ---- the kernel's zero page, after the physics', then phys.s's parameters ----
pdone   = ZEND                  ; 1: the next frame's physics is done
cur     = ZEND + 1              ; the blob in zero page: 0 (the slot's first) or 1
jumps   = ZEND + 2              ; the next frame's jumps (bit k: blob k)
optr    = ZEND + 3              ; mkout's blob (2 bytes)
phf     = ZEND + 5              ; the frames computed
lated   = ZEND + 6              ; tests: frames not done in the waits
WB      = ZEND + 7
        .cerror WBEND > $100, "zero page"
        .cerror WB2END > WFK_P2_END, "phys.s's prepared others run past page 2"

XCHG_VLEN = 1
        .include "xchg81.inc"
IDLE_MIXED = 0                  ; four 1581s only
IDLE_PASSES = 0                 ; one pass a frame
IDLE_NOBLK = 1                  ; no units: every gather ends with the C64's marker
; the task's saved frames in zero page, after phys.s's: room in the code
IDLE_SAVEAT = WBEND
        .cerror WBEND + IDLE_STACK > $100, "idle81.inc's save area runs past zero page"
        .include "idle81.inc"
CODEEND = *

; ---- tables at the top (page aligned: no page crossing in their lookups) ----
        * = WFK_END - 3 * 256 - 160
        .cerror CODEEND > *, format("the code runs into the tables: $%04x", CODEEND)
        .include "jtab.inc"     ; DT, ATQ, SIN (a page each), GROUND (160)
        .cerror (<DT) != 0 || (<ATQ) != 0 || (<SIN) != 0 || * != WFK_END, "jtab.inc's tables off their pages"
