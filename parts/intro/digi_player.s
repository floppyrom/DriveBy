; DRIVE BY's player of the speech, after the classic 8-bit player of Wil's Digi Converter V3.0 (its
; player-asm/8bitdigiplayer.s); the 8-bit SID digi technique by Pex "Mahoney" Tufvesson. Credited in
; CREDITS.md. The data: digi_book, a codebook of 4 pages (a page: a sample of every vector),
; digi_stream, a byte a vector, both on a page of their own ends: the book from a page's start, the
; stream to a page's end (digi_end). Call digi_start: it returns at once; digi_active becomes zero
; on the final interrupt. PAL 7800 Hz nominal (126 cycles, two raster lines), CIA 1's timer A, $d418
; volume output.
;
; The interrupt is one of four handlers in the zero page (dz_h0-3), one a sample of the vector: each
; has the vector as the low byte of its own load, the next one's address for $fffe, and the A it
; saves in itself. An RTI read at $dc0c ends them: its second cycle reads $dc0d, which acknowledges
; the interrupt. The fourth fetches the next vector for all four. It is longer and acknowledges
; early: with the sprites' fetches the next sample can be due before it ends, and would be lost. 48
; cycles a sample, 73 with a new vector (entry included).
;
; As a sample starts on the same place of every second line, each handler also puts a colour into
; $d021, late enough in the line that it changes in the border: from DIGI_BG, 40 bytes a handler, 39
; a frame. The screen writes the colours, and starts the four over once a frame (digi_top,
; voice/voice.s). While the borders are open, the sprites' fetches put some of those stores on the
; first pixel of the line, where an 8565 shows any store into a colour register as a grey dot: there
; they go to $d03f, which is none (digi_ink).
;
; Uses the $fffe/$ffff RAM IRQ vector with $01=$35, VIC interrupts disabled. $72 up is the KERNAL's
; too: saved, given back at the end. Never run the loader or serial disk I/O during playback.
;
DIGI_BG = $fe40
DZ      = $72
digi_start
        inc digi_active
        sei
        lda $01
        sta digi_old_mapping
        lda #$35
        sta $01
        ldx #dz_len - 1
-       lda DZ,x
        sta dz_save,x
        lda dz_image,x
        sta DZ,x
        dex
        bpl -
        lda #0                  ; black
        ldx #159
-       sta DIGI_BG,x
        dex
        cpx #$ff
        bne -

        jsr digi_reset_sid
        lda $d01a
        sta digi_old_vicirq
        lda $fffe
        sta digi_old_irq_lo
        lda $ffff
        sta digi_old_irq_hi

        lda #$0f
        sta $d405
        sta $d40c
        sta $d413
        lda #$ff
        sta $d406
        sta $d40d
        sta $d414
        lda #$49
        sta $d404
        sta $d40b
        sta $d412
        lda #$ff
        sta $d415
        sta $d416
        lda #3
        sta $d417

        lda digi_stream         ; the first vector
        .for k = 0, k < 4, k += 1
        sta dz_h[k] + DZ_V
        .next
        lda #<dz_h[0]
        sta $fffe
        lda #0
        sta $ffff
        sta $d01a
        lda #125
        sta $dc04
        lda #0
        sta $dc05
        lda #$40                ; the RTI
        sta $dc0c
        lda #$81
        sta $dc0d
        lda $dc0d

        ; Preserve the original player's raster phase alignment.
        lda $d011
        lsr
        lda #1
        bcc digi_unequal
digi_equal
        bit $d012
        beq digi_equal
digi_wait_zero
        bit $d012
        bne digi_wait_zero
        jmp digi_start_timer
digi_unequal
        bit $d012
        bne digi_unequal
digi_wait_one
        bit $d012
        beq digi_wait_one
digi_start_timer
        .fill DIGI_DELAY, $ea   ; the colours change in the border: tests/intro/voice.py --samples
        lda #$11
        sta $dc0e
        cli
        rts

; digi_reset_sid: every SID register 0
digi_reset_sid
        lda #0
        ldx #$18
digi_reset_loop
        sta $d400,x
        dex
        bpl digi_reset_loop
        rts

; the four colour tables from their start (between two samples, at the same place of every frame; 20
; cycles)
digi_top .macro
        .for k = 0, k < 4, k += 1
        lda #<(DIGI_BG + 40*k)
        sta dz_h[k] + DZ_C
        .next
        .endmacro

; the four handlers' colours go to register A of the VIC: $21, or none ($3f)
digi_ink .macro
        .for k = 0, k < 4, k += 1
        sta dz_h[k] + DZ_I
        .next
        .endmacro

DZ_V    = 3                     ; in a handler: its vector,
DZ_W    = 5                     ; its store into $d418,
DZ_C    = 9                     ; the place in its colours,
DZ_I    = 12                    ; the register they go to
dz_image
        .logical DZ
dz_put  .macro k, back          ; back: the A it saves
        sta \back + 1
        lda digi_book + 256*\k
        sta $d418
_c      lda DIGI_BG + 40*\k
        sta $d021
        inc _c + 1
        .endmacro
dz_h0
        #dz_put 0, dz_a0
        lda #<dz_h1
        sta $fffe
dz_a0
        lda #0
        jmp $dc0c
dz_h1
        #dz_put 1, dz_a1
        lda #<dz_h2
        sta $fffe
dz_a1
        lda #0
        jmp $dc0c
dz_h2
        #dz_put 2, dz_a2
        lda #<dz_h3
        sta $fffe
dz_a2
        lda #0
        jmp $dc0c
dz_h3
        #dz_put 3, dz_a3
        bit $dc0d
dz_next
        lda digi_stream + 1     ; the next vector, into all four
        .for k = 0, k < 4, k += 1
        sta dz_h[k] + DZ_V
        .next
        inc dz_next + 1
        beq dz_page
dz_go
        lda #<dz_h0
        sta $fffe
dz_a3
        lda #0
        rti
dz_page                         ; a page further; from the last one to digi_last (digi_look)
        inc dz_next + 2
dz_turn
        jmp dz_go
        .here
dz_len = * - dz_image
        .cerror dz_len > 128, "the player's zero page part"
dz_h = [dz_h0, dz_h1, dz_h2, dz_h3]
dz_save .fill dz_len

        ; that was the last vector: after its four samples the end, in place of
digi_last
        lda #$4c                ; the next fetch
        sta dz_next
        lda #<digi_finished
        sta dz_next + 1
        lda #>digi_finished
        sta dz_next + 2
        jmp dz_go

; once a frame: is the stream in its last page? Its end is digi_last's then
digi_look .macro
        lda dz_next + 2
        cmp #>(digi_end - 1)
        bne +
        lda #<digi_last
        sta dz_turn + 1
        lda #>digi_last
        sta dz_turn + 2
+
        .endmacro

digi_finished
        lda #0
        sta $d021
        sta $d418
        sta digi_active
        lda dz_a3 + 1
        pha
        txa
        pha
        ldx #dz_len - 1
-       lda dz_save,x
        sta DZ,x
        dex
        bpl -
        lda digi_old_irq_hi
        sta $ffff
        lda digi_old_irq_lo
        sta $fffe
        lda digi_old_vicirq
        sta $d01a
        lda digi_old_mapping
        sta $01
        lda #$7f
        sta $dc0d
        lda $dc0d
        jsr digi_reset_sid
        pla
        tax
        pla
        rti

digi_active .byte 0
digi_old_mapping .byte 0
digi_old_vicirq .byte 0
digi_old_irq_lo .byte 0
digi_old_irq_hi .byte 0
