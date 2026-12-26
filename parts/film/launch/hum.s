; hum: the sound under the picture, once a frame (the end of the picture's LED hook, which jumps to
; $8206). Each lamp lights with a soft note (voice 3: E, G, B, E), over a low hum on the E the
; film's song starts on: a sawtooth (voice 1) through the low-pass filter, a triangle an octave
; above it (voice 2) and one on the B (voice 3). The sawtooth swells, and its filter opens as long
; as the picture stays. When the picture fades, the voices fade faster and the filter closes; the
; rest rings on through the title card without the CPU, until the film takes the SID. Its numbers
; for the filter come with the LED hook (NUFLIX_HUM: a 6581's, or an 8580's).
HUME    = 1448                  ; 85 Hz, the song's E
HUMG    = 1722
HUMB    = 2170
HUMV1   = HUME / 2              ; the octave below
HUMV2   = HUME + 2              ; one slow swell with voice 1 in 8.5 s
HUMPK   = 3                     ; a note's attack, frames
; the sawtooth's attack stops here (their release is 24 s: they hold),
HUMA1   = 250
HUMA2   = 64                    ; the triangle's here
HUMB1   = 72                    ; the B's starts and stops
HUMB2   = 116
hum_cut = NUFLIX_HUM            ; the filter, * 32: where it starts,
hum_top = NUFLIX_HUM + 2        ; where it stops (the high byte),
hum_up  = NUFLIX_HUM + 3        ; a frame's step up,
hum_dn  = NUFLIX_HUM + 4        ; and down with the fade,
hum_low = NUFLIX_HUM + 5        ; to here

hum     lda NUFLIX_LEDOFF
        bne hum_end
        ldx hum_n
        bne +
        lda #8                  ; their waves from the start: the swell
        sta $d404
        sta $d40b
        ldy #24                 ; the first frame: all registers, the waveforms after the envelopes
-       lda hum_sid,y
        sta $d400,y
        dey
        bpl -
+       inx
        cpx #$ff
        beq hum_opn
        stx hum_n
        ldy hum_p
-       lda hum_at,y            ; what this frame writes
        cmp hum_n
        bne +
        ldx hum_rg,y
        lda hum_vl,y
        sta $d400,x
        iny
        bne -
+       sty hum_p
hum_opn lda hum_cut + 1
        cmp hum_top
        bcs hum_x
        lda hum_cut
        adc hum_up
        tay
        lda hum_cut + 1
        adc #0
        bne hum_set
hum_end lda #$fd                ; the picture fades: the voices, let go long ago, now go in 9 s
        sta $d406
        sta $d40d
        sta $d414
        sec
        lda hum_cut
        sbc hum_dn
        tay
        lda hum_cut + 1
        sbc #0
        cmp hum_low
        bcc hum_x
hum_set sty hum_cut
        sta hum_cut + 1
        sta $d416
        tya
        asl a                   ; its top three bits
        rol a
        rol a
        rol a
        sta $d415
hum_x   jmp $ea81

hum_n   .byte 0                 ; the frame (to 254)
hum_p   .byte 0                 ; the next write: (frame, register, value)
; the lamps' frames
hum_ev  := [(9, 14, <(HUME * 4)), (9, 15, >(HUME * 4)), (9, 18, $11), (9 + HUMPK, 18, $10)]
hum_ev  ..= [(17, 14, <(HUMG * 4)), (17, 15, >(HUMG * 4)), (17, 18, $11), (17 + HUMPK, 18, $10)]
hum_ev  ..= [(25, 14, <(HUMB * 4)), (25, 15, >(HUMB * 4)), (25, 18, $11), (25 + HUMPK, 18, $10)]
hum_ev  ..= [(33, 14, <(HUME * 8)), (33, 15, >(HUME * 8)), (33, 18, $11), (33 + HUMPK, 18, $10)]
hum_ev  ..= [(HUMA2, 11, $10)]
hum_ev  ..= [(HUMB1, 14, <HUMB), (HUMB1, 15, >HUMB), (HUMB1, 19, $f0), (HUMB1, 20, $ff)]
hum_ev  ..= [(HUMB1, 18, $11), (HUMB2, 18, $10)]
hum_ev  ..= [(HUMA1, 4, $20), (255, 0, 0)]
hum_at  .byte hum_ev[:, 0]
hum_rg  .byte hum_ev[:-1, 1]
hum_vl  .byte hum_ev[:-1, 2]
hum_sid .word HUMV1, 0
        .byte $21, $f0, $ff
        .word HUMV2, 0
        .byte $11, $f0, $ff
        .word 0, 0
        .byte $10, $99, $09
        .byte $ff, $ff, $41, $1f
