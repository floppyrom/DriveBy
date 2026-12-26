; parts/film/src/fxspr.s - the film's sprites (fx.s calls it while any is on), at SPCODE ---- the
; sprites, each its own code: 74 cycles a sprite on, 6 one off, 14 or more with gravity ----
fx_sprites
        lda fxmsb               ; $d010
        sta zt2
        .for n = 7, n >= 0, n = n - 1
        .block
        lda slife + n
        beq nx
        dec slife + n
        bne +
        ldx #n
        jsr sp_die              ; its last move does not show
+       clc
        lda sxl + n
        adc svxl + n
        sta sxl + n
        lda sxh + n
        adc svxh + n
        sta sxh + n
        asl a                   ; the VIC's x, its bit 8 in the carry
        sta $d000 + 2 * n
        bcc +
        lda #1 << n
        ora zt2
        sta zt2
        clc
+       lda syl + n
        adc svyl + n
        sta syl + n
        lda syh + n
        adc svyh + n
        sta syh + n
        sta $d001 + 2 * n
        lda sg + n              ; vy += g (signed)
        beq ga
        bmi gm
        clc
        adc svyl + n
        sta svyl + n
        bcc ga
        inc svyh + n
        bcs ga
gm      clc
        adc svyl + n
        sta svyl + n
        bcs ga
        dec svyh + n
ga      dec stick + n
        bne nx
        ldx #n
        jsr sp_step
nx
        .endblock
        .next
        lda zt2
        sta $d010
        rts
