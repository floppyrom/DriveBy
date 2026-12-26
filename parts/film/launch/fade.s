; parts/film/launch/fade.s - the NUFLIX picture's fade-out, a CRT turned off: darkness closes in
; from the top and the bottom edge to the middle line (fade_scan.py: its data at FADET, this code
; after it at FADET + $a40, both in PHXC under the picture). launch.s calls go once a frame from
; NUFLIX's main loop; it takes the next FADEN steps (fewer frames' worth if the picture's
; interrupts leave less time: they just come later) and returns C = 1 when the picture is black.
;
; The order (fade_scan.py schedule()): at time t (0 to 49 + STEPS * GAP) the line pair at distance d
; from the nearer edge takes shade k (0 to STEPS - 1) when t = d + k * GAP, the top pair (d) first,
; then the bottom one (99 - d). A step: the pair's screen row (40 bytes) and its colour sources a
; shade darker through the darker-colour table; with its last shade also its final steps: its sprite
; colour stores whose value also goes to $d011 or $d018 write $d03f from then on (unused, the same
; cycles: the register keeps the black of the store before it), and its $d011 values get bit 6 (ECM:
; with the bitmap mode an invalid mode, black, the FLI bug's light grey in the first three columns
; too; the bad lines and the scroll stay). The sprites still show in those lines: the pair's colour
; sources go to 0 with its last shade, so they are black there too.

        .weak
FADET   = $c400
FADEN   = 3                     ; steps a frame
        .endweak
STEPS   = 2                     ; fade_scan.py
GAP     = 1                     ; t - k * GAP below: 1
LEDOFF  = $80fd                 ; driveby_start.s NUFLIX_LEDOFF
FPTL    = FADET + $100          ; by line pair its record (low, high bytes)
FPTH    = FADET + $164

src     = $fb                   ; 2 (launch.s's, free while it waits)
dst     = $fd                   ; 2

        * = FADET + $a40
        ; the intro's LED hook writes no lamps from now on: they stay as they are and go dark with
        ; their lines
go      lda #1
        sta LEDOFF
        lda #FADEN
        sta count
fd_one  lda tt                  ; the next step: d = t - k * GAP, a line pair if 0 <= d < 50
        cmp #50 + STEPS * GAP
        bcs fd_end
        lda kk
        sta d
        lda tt
        sec
        sbc d
        bcc fd_adv              ; d < 0
        cmp #50
        bcs fd_adv
        ldx side
        beq +
        eor #$ff                ; 99 - d
        clc
        adc #100
+       jsr pair
        dec count
        php
        jsr adv
        plp
        bne fd_one
        clc
        rts
fd_adv  jsr adv
        jmp fd_one
fd_end  sec
        rts

; adv: the next (side, k, t)
adv     lda side
        eor #1
        sta side
        bne +
        inc kk
        lda kk
        cmp #STEPS
        bcc +
        lda #0
        sta kk
        inc tt
+       rts

; pair: line pair A a shade darker; with the last shade (k = STEPS - 1) its final steps
pair    tax
        lda FPTL,x
        sta src
        lda FPTH,x
        sta src + 1
        ldy #0
        lda (src),y
        sta dst
        iny
        lda (src),y
        sta dst + 1
        ora dst
        beq pr_s                ; 0: a screen row another line pair shows too, darkened with it
        ldy #39
-       lda (dst),y
        tax
        lda FADET,x
        sta (dst),y
        dey
        bpl -
pr_s    ldy #2
pr_c    jsr word                ; its colour sources, 0 ends: a shade darker; with the last shade
        ; black (the sprites still show in the invalid mode's black lines: their colours must be
        ; black there)
        beq pr_f
        ldx #0
        lda kk
        cmp #STEPS - 1
        beq +
        lda (dst,x)
        tax
        lda FADET,x
        ldx #0
        .byte $2c               ; bit abs: skips the lda #0
+       lda #0
        sta (dst,x)
        jmp pr_c
pr_f    lda kk
        cmp #STEPS - 1
        bne pr_x
pr_r    jsr word                ; the stores to retire: their target $d03f; bit 15: a colour
        beq pr_e                ; source (the store before one in the bottom half) to 0
        lda dst + 1
        bmi pr_z
        lda #$3f
        ldx #0
        sta (dst,x)
        jmp pr_r
pr_z    and #$7f
        sta dst + 1
        lda #0
        tax
        sta (dst,x)
        jmp pr_r
pr_e    jsr word                ; the $d011 values: ECM on
        beq pr_x
        ldx #0
        lda (dst,x)
        ora #$40
        sta (dst,x)
        jmp pr_e
pr_x    rts

; word: dst = the record's next word at Y (Y moves on); Z = 1 when it is 0
word    lda (src),y
        sta dst
        iny
        lda (src),y
        sta dst + 1
        iny
        ora dst
        rts

tt      .byte 0
kk      .byte 0
side    .byte 0
d       .byte 0
count   .byte 0
        .cerror * > $d000, "the fade's code runs into the I/O area"
