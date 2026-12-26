; WF_DISK idle hook. One bit per visit to the bus wait loop. Wulf64
; reserves $60-$9f for this work, separate from the disk controller.
;   $60 a (each new product: a = 5a + 1), $61 bits left (0: start a new product)
;   $62/$63 the multiplicand, shifted left a bit per step; $64 the multiplier (a eor $a7)
;   $65/$66 the product so far; $67/$68 the products' sum, modulo 65536 (a checksum)
;   $69-$6c the count of finished products (32 bits)
idle_init                       ; all of $60-$6c to 0
        lda #0
        ldx #12
-       sta $60,x
        dex
        bpl -
        rts
idle_step
        lda $61
        bne math_bit            ; a product under way: its next bit
        lda $60
        asl
        asl
        clc
        adc $60
        clc
        adc #1
        sta $60
        sta $62
        eor #$a7
        sta $64
        lda #0
        sta $63
        sta $65
        sta $66
        lda #8                  ; a new product: a, b set, eight bits to go
        sta $61
        rts
math_bit                        ; one bit of the multiplier: add, shift
        lsr $64
        bcc +
        clc
        lda $65
        adc $62
        sta $65
        lda $66
        adc $63
        sta $66
+       asl $62
        rol $63
        dec $61
        bne math_return
        ; the product is done: into the checksum, count it
        clc
        lda $67
        adc $65
        sta $67
        lda $68
        adc $66
        sta $68
        inc $69
        bne math_return
        inc $6a
        bne math_return
        inc $6b
        bne math_return
        inc $6c
math_return
        rts
