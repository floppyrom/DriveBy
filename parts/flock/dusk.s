; parts/flock/dusk.s - the sunset sets (dusk.py says how, and has its tables): the sky darkens from
; the top, the sun goes down behind the hill, the stars come out. All of it by XOR in the bitmap, as
; the birds, a little at a time, and only when the C64 would wait (host.s loop): it never costs a
; frame. At DUSK (host.s copies it there, over the framework's setup part).
;
; A tick is half a second (commit counts dk_due up): each of the 64 thresholds once, the sun, a
; star.

; dusk: the next bit of work. A = its time, in rounds of the main loop (slack: this work can wait,
; so it is time left over)
dusk    ldx dk_m
        bpl dk_go
        lda dk_tw               ; between ticks: once a step a star twinkles
        beq +
        jmp dk_twk
+       lda dk_due              ; the next tick
        beq +
        dec dk_due
        ldy dk_t
        iny
        beq +                   ; 255, odd, for ever: all is done
        sty dk_t
        lda #0
        sta dk_m
+       lda #1
        rts
dk_go   cpx #64
        bcs dk_sun
; eight thresholds at most, or one that comes to its next line
dk_p    lda LINE,x
        cmp LAST,x
        bcs dk_nx
        lda NEXT,x
        clc
        adc RATE,x
        bcc dk_st
        sta t1
        lda LINE,x
        lsr a
        lsr a
        lsr a
        tay
        txa
        lsr a
        lsr a
        lsr a
        lsr a
        cmp ROWB,y
        bne dk_nx               ; the row is not this dither's yet
        lda t1
        sta NEXT,x
        jsr dk_turn
        inx
        stx dk_m
        lda #10
        rts
dk_st   sta NEXT,x
dk_nx   inx
        txa
        and #7
        bne dk_p
        stx dk_m
        lda #2
        rts

; the sun: a line down every other tick; its lines, eight at most at a time: the pixels between its
; width now and then
dk_sun  bne dk_sl
        lda dk_t
        cmp #DK_SUN0
        bcc dk_star
        lsr a
        bcs dk_star
        lda dk_c
        cmp #DK_SY + DK_SUN1
        bcs dk_star
        sbc #2 * DK_SR - 1      ; C = 0
        sta dk_y
        inc dk_m
dk_sl   ldx dk_y
        jsr dk_row
        sec                     ; its half width + 1 here: with its middle at dk_c, a line lower
        jsr dk_wid
        sta t0
        clc
        jsr dk_wid
        cmp t0
        bcc +
        ldx t0
        sta t0
        txa
+       sta t1
-       lda t1
        cmp t0
        bcs dk_sn
        lda #DK_SX
        adc t1                  ; C = 0
        jsr dk_px
        lda t1
        beq +                   ; its middle: once
        lda #DK_SX
        sec
        sbc t1
        jsr dk_px
+       inc t1
        bne -                   ; always
dk_sn   inc dk_y
        lda dk_y
        cmp #DK_BOT
        bcs +
        and #7
        bne dk_sl
        beq dk_o6               ; always
+       inc dk_c
; a star, every other tick, once its row is all blue; the tick is over
dk_star lda #$80
        sta dk_m
        lda dk_t
        cmp #DK_STAR0
        bcc dk_o1
        lsr a
        bcc dk_o1
        ldy dk_s
        cpy #len(DK_STARY)
        bcs dk_o1
        ldx STARY,y
        txa
        lsr a
        lsr a
        lsr a
        tay
        lda ROWB,y
        bpl dk_o1
        jsr dk_row
        ldy dk_s
        inc dk_s
        lda STARX,y
        jsr dk_tg
dk_o1   lda #1
        rts
dk_o6   lda #6
        rts

; dk_wid: line dk_y's distance from dk_c (C = 1) or from a line below it (C = 0): the sun's half
; width there + 1, 0 outside
dk_wid  lda dk_y
        sbc dk_c
        bcs +
        eor #$ff
        adc #1
+       tax
        lda WID,x
        rts
; dk_px: the pixel at mc x A of line dk_y (its place in p0), if it is above the hill; dk_tg: at mc x
; A, in any case
dk_px   tax
        lda dk_y
        cmp FLOOR - (DK_SX - DK_SR),x
        bcs dk_pr
        txa
dk_tg   pha
        and #3
        tay
        lda dk_pm,y
        sta t3
        pla
        and #$fc
        asl a                   ; its byte: 8 a cell
        tay
        bcc +
        inc p0 + 1
+       lda (p0),y
        eor t3
        sta (p0),y
dk_pr   rts
dk_pm   .byte $c0, $30, $0c, $03
; dk_row: p0 = line X in the bitmap
dk_row  lda ROWLO + F_TOP,x
        sta p0
        lda ROWHI + F_TOP,x
        sta p0 + 1
        rts

; dk_turn: threshold X's pixel turned over in its line, the line after it next; a row done: its
; colours the next dither's
dk_turn stx t3
        sty t2
        lda LINE,x
        pha
        clc
        adc #4
        sta LINE,x
        txa
        and #15
        tay
        lda dk_bm,y
        sta t1
        pla
        tax
        jsr dk_row
        ldy #0                  ; C = 0, from the adc
-       lda (p0),y              ; 32 columns
        eor t1
        sta (p0),y
        tya
        adc #8
        tay
        bcc -
        inc p0 + 1
        ldy #56
-       lda (p0),y              ; and 8 (C = 1 till the last)
        eor t1
        sta (p0),y
        tya
        sbc #8
        tay
        bcs -
        ldx t2
        inc DONE,x
        lda DONE,x
        cmp #32
        bne dk_tr
        lda #0
        sta DONE,x
        dec ROWB,x
        ldy ROWB,x
        iny
        lda dk_pr0,y
        pha
        txa
        jsr dk_scr
        pla
        ldy #39
-       sta (p1),y
        dey
        bpl -
dk_tr   ldx t3
        rts
dk_bm   .byte DK_BM
dk_pr0  .byte DK_PAIR
; dk_scr: p1 = row A of the screen
dk_scr  asl a
        asl a
        asl a
        sta p1
        ldy #0
        sty p1 + 1
        asl a
        rol p1 + 1
        asl a
        rol p1 + 1
        adc p1                  ; C = 0
        sta p1
        lda p1 + 1
        adc #>SCREEN
        sta p1 + 1
        rts

; dk_twk: the next star in its next colour
dk_twk  ldx dk_i
        inx
        cpx dk_s
        bcc +
        inc dk_r
        ldx #0
+       stx dk_i
        lda #0
        sta dk_tw
        lda STARY,x
        lsr a
        lsr a
        lsr a
        jsr dk_scr
        lda STARX,x
        lsr a
        lsr a
        pha
        txa
        clc
        adc dk_r
        and #3
        tax
        pla
        tay
        lda dk_tc,x
        sta (p1),y
        lda #1
        rts
dk_tc   .byte DK_TWINKLE
