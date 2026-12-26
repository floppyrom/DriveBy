; parts/film/src/tsunpack.inc - ts_unpack: X/Y = a part packed in place (tscrunch -i, its raw tail
; made last literals: tsunpack.py): unpacked to where its first two bytes say; it returns with tsget
; on its end mark. For the film's pictures (film_host.s) and the film itself (launch/launch.s); each
; has its own tsinc: tsget to the next page, registers and flags kept. TSCrunch's decruncher
; (decrunch.asm, by Antonio Savona), the in-place variant as wulf64/src/c64/ldr.s has it, its zero
; page at $d0-$d6. Copyright Antonio Savona 2022, under the Apache License 2.0
; (wulf64/third_party/tscrunch)
tsget   = $d0                   ; 2 bytes
tstemp  = $d2
tsput   = $d3                   ; 2 bytes
lzput   = $d5                   ; 2 bytes
        .cpu "6502i"            ; lax, alr
ts_unpack
        stx tsget
        sty tsget + 1
        ldy #$ff
-       iny
        lda (tsget),y
        sta tsput,y             ; the last one trashes lzput: no matter
        cpy #3
        bne -
        pha
        lda lzput
        sta optrun + 1
        tya
        ldy #0
        beq ts_getonly
ts_entry
        lax (tsget),y
        bmi ts_rleorlz
        cmp #$20
        bcs ts_lz2
        inc tsget               ; literal
        beq ts_litovf
ts_litback
ts_lit  lda (tsget),y
        sta (tsput),y
        iny
        dex
        bne ts_lit
        tya
        tax
        ldy #0
ts_upd  adc tsput
        sta tsput
        bcs ts_puthi
ts_putok
        txa
ts_getonly
        adc tsget
        sta tsget
        bcc ts_entry
        jsr tsinc
        bcs ts_entry
ts_litovf
        jsr tsinc
        bcc ts_litback
ts_puthi
        inc tsput + 1
        clc
        bcc ts_putok
ts_rleorlz
        alr #$7f
        bcc ts_delz
        beq optrun              ; RLE
        ldx #2
        iny
        sta tstemp
        lda (tsget),y
        ldy tstemp
ts_runst
        sta (tsput),y
-       dey
        sta (tsput),y
        bne -
        lda tstemp
        bcs ts_upd
ts_done pla
        sta (tsput),y
        rts
ts_lz2  beq ts_done
        ora #$80
        adc tsput
        sta lzput
        lda tsput + 1
        sbc #0
        sta lzput + 1
        lda (lzput),y
        sta (tsput),y
        iny
        lda (lzput),y
        sta (tsput),y
        tya
        dey
        adc tsput
        sta tsput
        bcs ts_lz2hi
ts_skp  inc tsget
        bne ts_entry
        jsr tsinc
        jmp ts_entry
ts_lz2hi
        inc tsput + 1
        bcs ts_skp
ts_delz lsr a
        sta lzto + 1
        iny
        lda tsput
        bcc ts_long
        sbc (tsget),y
        sta lzput
        lda tsput + 1
        sbc #0
        ldx #2
ts_lzput
        sta lzput + 1
        ldy #0
        lda (lzput),y
        sta (tsput),y
        iny
        lda (lzput),y
        sta (tsput),y
-       iny
        lda (lzput),y
        sta (tsput),y
lzto    cpy #0
        bne -
        tya
        ldy #0
        jmp ts_upd
optrun  ldy #255
        sty tstemp
        ldx #1
        bne ts_runst
ts_long adc (tsget),y
        sta lzput
        iny
        lax (tsget),y
        ora #$80
        adc tsput + 1
        cpx #$80
        rol lzto + 1
        ldx #3
        bne ts_lzput
        .cpu "6502"
