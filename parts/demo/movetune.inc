; parts/demo/movetune.inc - moves a tune while the exit's interrupt (parts/demo/xmusic.inc) plays it:
; all of it, while it plays on; the high bytes of its own addresses; then, right after a call, what
; changes as it plays, and the interrupt calls it at its new place from now on. movetune.py makes the
; lines for it (MT_*, mt_high, mt_vars). jsr mt_go, once, with $01 at $35; src and dst: 2 bytes of zero
; page each that the tune does not use. #mt_code is the code.

XM_COUNT = $0200                ; parts/demo/xmusic.inc has these two
XM_OP   = $03bb
mt_code .segment                ; a segment: its labels are global
mt_go   ldx #0
-       .for i := 0, i < >MT_LEN, i += 1
        lda MT_AT + 256 * i,x
        sta MT_TO + 256 * i,x
        .endfor
        inx
        beq +
        jmp -
+
-       lda MT_AT + (MT_LEN & $ff00),x
        sta MT_TO + (MT_LEN & $ff00),x
        inx
        cpx #<MT_LEN
        bne -
        lda #0                  ; the high bytes: a page at a time
        sta dst
        lda #>MT_TO
        sta dst + 1
mt_n    ldx mt_tab              ; so many in this page
        stx src
        txa
        beq +
mt_lo   ldy mt_tab,x
        lda (dst),y
        clc
        adc #MT_DELTA
        sta (dst),y
        dex
        bne mt_lo
+       lda mt_n + 1            ; behind them the next page's
        sec
        adc src
        sta mt_n + 1
        sta mt_lo + 1
        bcc +
        inc mt_n + 2
        inc mt_lo + 2
+       inc dst + 1
        lda dst + 1
        cmp #(>(MT_TO + MT_LEN - 1)) + 1
        bne mt_n
        lda XM_COUNT
-       cmp XM_COUNT
        beq -
        sei
        #mt_vars
        lda #<MT_PLAY
        sta XM_OP
        lda #>MT_PLAY
        sta XM_OP + 1
        cli
        rts
mt_tab  #mt_high
        .endsegment
