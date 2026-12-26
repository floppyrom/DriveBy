; sid_is_8580: carry set on an 8580, clear on a 6581. Changes A, X, Y and voice 3.
;
; Voice 3 with pulse and sawtooth together (no gate, so silent): the 6581's combined waveform
; reads back as zero all through its cycle, the 8580's comes out in a good part of it. Count the
; non-zero reads of $D41B among 256 over about one cycle: x64sc gives 0 on the 6581 and 52 to 60
; on the 8580 (reSID and reSIDfp). Sixteen or more is an 8580. Interrupts may run meanwhile.
sid_is_8580
        lda #$99                ; about one cycle in the 256 reads
        sta $d40e
        lda #$19
        sta $d40f
        lda #$08                ; half-way pulse
        sta $d411
        sta $d412               ; the test bit: the oscillator at zero
        lda #$60                ; pulse and sawtooth, no gate
        sta $d412
        ldx #0
        ldy #0
_read   lda $d41b
        beq +
        iny
+       dex
        bne _read
        stx $d412               ; (x = 0) voice 3 off
        cpy #16
        rts
