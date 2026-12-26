; parts/demo/jellygo.s - loads the jelly part (parts/jelly) from the joystick part's exit, with the
; framework's loader, while the exit's interrupt (parts/demo/xmusic.inc) plays Dogfight's tune on.
; The teaser's code (tease.s) has moved that tune out of its bitmap's way, to HOLE, and put this
; script to page 2. The jelly's own bytes for HOLE are tables that it needs only when its drives are
; ready, and they pack well: they wait under the I/O beside the teaser's sprites (HELDAT), and the
; jelly unpacks them when the tune has faded (parts/jelly/host.s, fade.inc).
;
;   JELLYH  HOLE's bytes, packed: at $4000 first, then under the I/O
;   JELLYA  $0801 to HOLE, JELLYC from its end to $bfff, JELLYB $c000-$cfff
;
; The teaser at $d000 stays until the drives have their kernels.

        .weak
LDR_AT  = $0400
HELDAT  = $d200
HELDN   = 10                    ; pages
HELDTMP = $4000
        .endweak

        * = $0208               ; after xmusic.inc's variables
go      ldx #<rq_h
        ldy #>rq_h
        jsr LDR_AT
        ldx #HELDN
        ldy #0
-       sei                     ; a page at a time: the tune's calls come in time
        lda #$34                ; RAM under the I/O
        sta $01
from    lda HELDTMP,y
to      sta HELDAT,y
        iny
        bne from
        lda #$35
        sta $01
        cli
        inc from + 2
        inc to + 2
        dex
        bne -
        ldx #<rq_a
        ldy #>rq_a
        jsr LDR_AT + 9
        ldx #<rq_c
        ldy #>rq_c
        jsr LDR_AT + 9
        ldx #<rq_b
        ldy #>rq_b
        jsr LDR_AT + 9
        #fade_on                ; the tune fades while the drives get their kernels
        rts
        .include "fade.inc"
        #fade_code
        .include RQINC          ; parts/demo/build.py: rq_h, rq_a, rq_c, rq_b
        ; the jelly's wf_detect: the KERNAL waits until that byte is 0
        .cerror * > $02a1, "the script runs into the RS-232 flags"
