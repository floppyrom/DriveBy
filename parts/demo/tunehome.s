; parts/demo/tunehome.s - Dogfight's tune starts under the part's title card, in the place of the
; part's picture (boot.s), as its own is under the card's bitmap. When the card is off the part calls
; this (parts/joystick/host.s st_on): the tune goes to its place while it plays on (movetune.inc),
; then the picture, which has waited packed behind this code, goes to its own.
;
; It loads to XM_CARDT (parts/demo/xmusic.inc); the part copies it to AT when its drives have their
; kernels. $01 at $35, the interrupt through $fffe.

src     = $e0                   ; the loader's zero page: not in use then
dst     = $e2

        * = AT
        jsr mt_go
        ldx #<packed
        ldy #>packed
        jmp LDR_AT + 6          ; ld_unpack
        .include MOVETUNE
        .include "movetune.inc"
        #mt_code
packed  .binary PICTURE, 2
