; parts/demo/tease.s - a teaser screen while the next part loads (parts/demo/tease.py makes
; TEASE: the pieces, where they go, the VIC's registers). The exits load it packed and unpack it
; to STAGE with the framework's loader, then call it: the screen off, the pieces copied to their
; places in VIC bank 3 (a page at a time, the interrupts off while the RAM under the I/O is in),
; the registers, bank 3, the screen on. In: $01 at $35, the interrupt through $fffe. The tune of
; the part before plays on meanwhile.

        .weak
STAGE   = $4000
KEEP    = 0                     ; 1: that tune plays on; 0: silence (after the film)
MOVE    = 0                     ; 1: it lies where the bitmap goes: movetune.py's lines take it
                                ; elsewhere first
TZP     = $04                   ; 8 bytes of zero page the part before no longer uses, nor its tune
        ; while it plays on (not the tunes' $f8-$ff, nor the loader's $e0-$f0)
        .endweak
src     = TZP
dst     = TZP + 2
cnt     = TZP + 4
bank    = TZP + 6
ti      = TZP + 7

XM_MUTE = $0207                 ; parts/demo/xmusic.inc: XM_VARS + 7

        * = STAGE
go
        .if MOVE
        jsr mt_go
        ldx #0                  ; the script that loads the next part (jellygo.s)
-       lda mt_goes,x
        sta GOESAT,x
        inx
        cpx #mt_ends - mt_goes
        bne -
        .endif
        .if !KEEP
        sei
        lda #1
        sta XM_MUTE
        lda #0
        ldx #$18
-       sta $d400,x
        dex
        bpl -
        cli
        .endif
        lda #$0b                ; the screen off while it copies
        sta $d011
        lda #0
        sta $d015
        sta ti
bl_next ldx ti
        lda blocks,x
        beq bl_done
        sta bank
        lda blocks + 1,x
        sta src
        lda blocks + 2,x
        sta src + 1
        lda blocks + 3,x
        sta dst
        lda blocks + 4,x
        sta dst + 1
        lda blocks + 5,x
        sta cnt
        lda blocks + 6,x
        sta cnt + 1
        txa
        clc
        adc #7
        sta ti
        jsr copy
        jmp bl_next
bl_done
        ; bank 3 (a plain store: the loader keeps $dd00's bits 3-5 at 0 and drives the lines through
        ; $dd02; a read gives the lines, not those)
        lda #$00
        sta $dd00
-       bit $d011               ; in the lower border: its sprites not a frame before its picture
        bpl -
        ldx #0
-       ldy regs,x              ; (register, value) pairs, $ff ends; $d011 last: the screen on
        cpy #$ff
        beq +
        lda regs + 1,x
        sta $d000,y
        inx
        inx
        bne -
+       rts

; cnt bytes from src to dst, with $01 at bank (a page at a time)
copy    ldy #0
cp_page lda cnt + 1
        beq cp_tail
        php
        sei
        lda bank
        sta $01
-       lda (src),y
        sta (dst),y
        iny
        bne -
        lda #$35
        sta $01
        plp
        inc src + 1
        inc dst + 1
        dec cnt + 1
        jmp cp_page
cp_tail lda cnt
        beq cp_out
        php
        sei
        lda bank
        sta $01
-       lda (src),y
        sta (dst),y
        iny
        cpy cnt
        bne -
        lda #$35
        sta $01
        plp
cp_out  rts

        .if MOVE
        .include MOVETUNE
        .include "movetune.inc"
        #mt_code
mt_goes .binary GOES
mt_ends
        .endif
        .include TEASE
