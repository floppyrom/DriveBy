; idle.inc - the demo's auto-advance: a part goes on to the next by itself once the joystick in port
; 2 has been still for a while (nobody is playing), as space does; any move or fire starts the
; count again. The end part has none: it loops.
;
; #idle LIMIT, COUNT (a word of the part's RAM): call once per check (each part checks once a
; picture or a step, so LIMIT is in checks: the part's rate times the seconds); C = 1 once the
; stick has been still for LIMIT checks. A, the flags change; X and Y are kept. $dc00 must read
; the stick (no keyboard column selected). IDLEOFF ($0313, an unused KERNAL byte) at $5a turns it
; off: the tests (tests/demo/chain.py) measure each part for longer than its LIMIT.
IDLEOFF = $0313
idle    .macro limit, count
        lda IDLEOFF
        cmp #$5a
        beq _moved
        lda $dc00
        and #$1f
        cmp #$1f
        beq _still
_moved  lda #0                  ; moved: from 0 again
        sta \count
        sta \count + 1
        clc
        bcc _done
_still  inc \count
        bne +
        inc \count + 1
+       lda \count              ; C = 1: count >= limit
        cmp #<(\limit)
        lda \count + 1
        sbc #>(\limit)
_done
        .endm
