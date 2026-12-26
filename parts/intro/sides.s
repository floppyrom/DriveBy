; parts/intro/sides.s - do the drives run side by side? On the starting grid, once drives 9-11 wait
; in Wulf64's boot receiver (wulf64/src/drive/boot81.s) and the framework's loader runs on drive 8,
; which brings this from disk 1 (driveby_start.s). Real drives always do. VICE before version 3.11
; lets its drives run one after the other for as long as an instruction of the C64 takes, and that
; is over 40 microseconds where the VIC stops it, on every eighth line of the picture. Then what the
; drives say to each other gets lost, and the parts that need it, Soft landing and First sunset,
; would wait for ever.
;
; The test goes to all three receivers at once and starts at the same time in each (the last bit's
; change of CLK), in the middle of the picture. Drive 9 changes DATA every 16 microseconds, SD_N
; times: 50 lines, six of them the VIC's. Drives 10 and 11 look between every two changes. The C64
; leaves the bus alone. Who has seen them all says so: drive 10 with DATA, drive 11 with CLK. Then
; they wait in the receiver again.
;
; Entry with X/Y = vs_want's address (gate.s: the line of text wanted). It returns once they have
; passed. SD_TRIES failed tests in a row, and two lines on the grid in turn say what to do; it goes
; on testing meanwhile.

        .cpu "6502"
        .weak
SD_AT   = $5000                 ; the digi's spent bytes
        .endweak
SD_TRIES = 3
SD_LN1  = 14                    ; the lines' numbers in gate.s's vs_lines (they point here)
SD_LN2  = 15
SD_N    = 200
; the line of the picture where the last byte goes out (after gate.s's interrupt on line 100)
SD_GO   = 140

        * = SD_AT
        jmp sides
        jmp lv_go               ; leave.s
        jmp lv_dark
; the lines as gate.s's (voice/voice.py SIDES)
        .include "sides_lines.s"
sd_l1   #sd_say1                ; this vice runs its drives one by one.
        .fill SD_AT + 52 - *, $ff
sd_l2   #sd_say2                ; please update vice to version 3.11.
        .fill SD_AT + 96 - *, $ff

sides   stx sd_w + 1
        sty sd_w + 2
sd_again
        jsr sd_test
sd_judge                        ; tests/intro/sides.py
        bne +
        rts                     ; they run side by side
+       dec sd_try
        bne sd_again
        inc sd_try              ; from now on a line after each
        lda sd_line
        eor #SD_LN1 ^ SD_LN2
        sta sd_line
sd_w    sta $ffff
        ldx #200                ; 4 s
        jsr sd_frames
        jmp sd_again
sd_try  .byte SD_TRIES
sd_line .byte SD_LN2

; sd_test: Z = 1: passed
        ; the receivers' go: CLK alone, then DATA alone, for 4 frames each (they count 61 ms)
sd_test lda #$2f
        jsr sd_hold
        lda #$1f
        jsr sd_hold
        lda #$3f
        sta $dd02
        sta sd_clk
        jsr sd_short
        lda #0
        sta sd_sum
        lda sd_len              ; minus the length
        jsr sd_byte
        lda sd_len + 1
        jsr sd_byte
        ldx #3                  ; three pages, of no use, to $0900: the program is at $0c00 (COREGO)
        ldy #0
-       lda #0
        jsr sd_byte
        iny
        bne -
        dex
        bne -
-       lda sd_drv,y
        pha
        eor sd_sum
        sta sd_sum
        pla
        jsr sd_byte
        iny
        cpy #sd_drv_end - sd_drv
        bne -
-       lda $d012
sd_row  cmp #SD_GO
        bne -
        lda sd_sum
        jsr sd_byte             ; its last change of CLK starts them
        lda #$3f                ; all released: the one access more, at once
        sta $dd02
        ; the bus left alone to the end of the next frame; they answer from 4 to 54 ms on
sd_sent ldx #2
        jsr sd_frames
        lda $dd00               ; CLK and DATA asserted?
        and #$c0
        pha
        ldx #3
        jsr sd_frames
        pla
        rts
sd_frames                       ; X times the next lower border
-       bit $d011
        bmi -
-       bit $d011
        bpl -
        dex
        bne --
        rts

sd_hold sta $dd02
        ldx #5
        bne sd_frames           ; always

; sd_byte: A to the receivers, the low bit first: DATA (asserted: 1), then CLK changes. X, Y kept
sd_byte sta sd_v
        stx sd_xs
        ldx #8
-       lsr sd_v
        lda sd_clk              ; CLK as it is, DATA released
        bcc +
        and #$df
+       sta $dd02
        nop
        nop
        nop
        eor #$10
        sta $dd02
        ora #$20
        sta sd_clk
        dex
        bne -
        ldx sd_xs
sd_short                        ; they store the byte
        txa
sd_pace ldx #12
-       dex
        bne -
        tax
        rts
sd_v    .byte 0
sd_xs   .byte 0
sd_sum  .byte 0
sd_clk  .byte 0
sd_len  .word (-($300 + sd_drv_end - sd_drv)) & $ffff

; ---- in the drives, at $0c00, 2 MHz
PORT    = $4001                 ; DATA in 1, out 2; CLK in 4, out 8
SD_DZ   = $10                   ; their zero page is free
sd_drv
        .logical $0c00
        ldy #SD_N
-       lda PORT                ; the C64 may hold DATA for its last bit still
        lsr a
        bcs -
        lda $4000               ; which drive: bits 3-4, 1 to 3
        and #$18
        cmp #$08
        beq sd_talk
        tax
        lda #1
        sta SD_DZ               ; what DATA must be
-       lda PORT                ; the first change: seen up to 9 cycles late
        lsr a
        bcc -
        nop
        nop
        .page
sd_look lda PORT                ; 32 cycles: 12 to 21 after a change
        eor SD_DZ
        lsr a
        bcs sd_no
        lda SD_DZ
        eor #1
        sta SD_DZ
        nop
        nop
        nop
        nop
        dey
        bne sd_look
        .endp
        lda #2                  ; it has seen them all: drive 10 DATA, drive 11 CLK
        cpx #$18
        bcc +
        lda #8
+       sta PORT
        ldy #80                 ; for 50 ms (less than the receiver's 61)
        ldx #0
-       dex
        bne -
        dey
        bne -
        sty PORT
sd_no   jmp $0300               ; the receiver (it releases the lines)
sd_talk ldx #100                ; the others wait by now
-       dex
        bne -
        stx SD_DZ
        .page
-       lda SD_DZ               ; 32 cycles
        eor #2
        sta SD_DZ
        sta PORT
        nop
        nop
        nop
        nop
        nop
        nop
        bit SD_DZ
        dey
        bne -
        .endp
        jmp $0300               ; an even number of changes: DATA is released
        .cerror SD_N & 1
        .endlogical
sd_drv_end
        .cerror * > SD_AT + $200, "the check is more than two pages"

        .include "leave.s"
