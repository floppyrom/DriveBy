; parts/jelly/volcano.s - the volcano (models/jelly/volcano.py: the exact model, the pictures, the
; tables): a lake of lava in the crater, the jellies' heat, the smoke, the bubbles, the cry, their
; gags, the eruption; the stick, and the pilot when nobody is there.
;
; params (host.s) makes a frame's tilt and jumps; vo_step, once a picture is composed, takes the
; jellies' rows from it (vfr, vlr: host.s blob) and moves the game on; vo_show puts the eyes and the
; four other sprites into the picture's slot, for the flip; vo_lake, once a PAL frame, moves the
; lake towards its place and lists the sky's and its colour changes for irqs.
;
; Sections (host.s has the places): vca, vcb, vcl the code, vce, vcf, vcd the gags', vcc, vcd, vce
; tables; vcs what runs once.

; zero page
vheat   = $60                   ; 4: by jelly its heat,
vcry    = $64                   ; 4: what is left of its cry,
vbn     = $68                   ; 4: its bubble's age (VLIFE: none)
vbc     = $6c                   ; 4: and column
vfr     = $70                   ; 4: its first and
vlr     = $74                   ; 4: last row in the picture
vlook   = $78                   ; 4: where its eyes look
vr      = $7c                   ; 4: vo_rnd's
vt      = $42                   ; 2: pictures
vlev    = $44                   ; the lake: its level, where it goes, pictures to the next goal,
vgoal   = $45
vnxt    = $46
vwarn   = $47                   ; of bubbles before a surge, left of a splash,
vspl    = $48
vupt    = $49                   ; since all four jumped (0: no)
vert    = $4a                   ; the eruption's pictures (0: none)
vy      = $4b                   ; the lake's surface: a line of the picture,
vly     = $4c                   ; and where it is shown (vo_lake's)
vsm     = $4d                   ; the smoke's step, 0 .. 11
vjump   = $4e                   ; the burnt ones' jumps, for the next params
vk      = $4f                   ; host.s blob: the jelly, its row
vrow    = $50
vn      = $51
vp      = $52
vbel    = $53
vst     = $54                   ; vl_list's place in v_glow and v_depth
v15     = $55                   ; a slot's bits: sprites on, behind the jellies, over 255
v1b     = $56
v10     = $57
; vo_show: the lines a jelly's eyes, or its word, are lower; its word (0: none)
vbob    = $24
vword   = $25
vlaugh  = $28                   ; pictures until the others laugh (0: no)
valone   = $26                  ; pictures the first two are alone side by side
vgag    = $3c                   ; 4: by jelly its gag (volcano.py; 0: none), for how long: vgt

        .section vcs
; vo_init: no lake yet. The sprites into the RAM under the I/O (VIC bank 3; the CPU's writes with
; $01 at $34), one at a time between the interrupts. They come packed (build.py lz): a byte n, n
; bytes, or, n + 128, n bytes as those the next byte back; 0 at the end
vo_init ldx #0
-       lda RSB,x
        sta LOWRAM,x
        inx
        bne -
        lda #0
        sta vlaugh
        sta vall
        sta valone
        sta sp
        ldx #$1f
-       sta vheat,x
        dex
        bpl -
        ldx #vk - vt
-       sta vt,x
        dex
        bpl -
        ldx #3
-       lda vi_rnd,x
        sta vr,x
        lda #VLIFE
        sta vbn,x
        lda #VDIZZY             ; their heads spin
        sta vgag,x
        lda #0
        sta vgt,x
        sta vbore,x
        dex
        bpl -
        lda #2                  ; picture 1 has no jellies: last row 0
        sta vrow
        lda #VDRY
        sta vlev
        sta vgoal
        sta vy
        sta vly
        lda #VFIRST
        sta vnxt
        lda #1
        sta vpt
        lda #>VSPRAT
        sta sp + 1
vi_run  jsr vi_get
        tax
        beq vi_x
        php
        sei
        ldy #$34
        sty $01
        ldy #0
        asl a
        bcs +
-       jsr vi_get
        sta (sp),y
        iny
        dex
        bne -
        beq ++                  ; always
+       lsr a
        sta t0
        jsr vi_get
        eor #$ff
        sec
        adc sp
        sta cp
        lda sp + 1
        adc #$ff
        sta cp + 1
-       lda (cp),y
        sta (sp),y
        iny
        cpy t0
        bne -
+       lda #$35
        sta $01
        plp
        tya
        clc
        adc sp
        sta sp
        bcc vi_run
        inc sp + 1
        bne vi_run              ; always
vi_x    rts
vi_get  lda VLOAD               ; the next byte
        inc vi_get + 1
        bne +
        inc vi_get + 2
+       rts
vi_rnd  .byte $5a, $33, $c7, 0
        .cerror (<VLOAD) != 0 || (<VSPRAT) != 0
; vl_make: the lake's list, once xl_make is done: VLINE goes over it: by line of the picture the
; first from there on where $d021 may change, the raster line to ask for (the one before): not one
; after a badline, none where the tune's interrupts start
vl_make ldx #VDRY + VDEPTH[-1]
-       txa
        tay
        and #7
        cmp #1
        bne +
        iny
+       tya
        cmp #46
        bcc vl_ok
        cmp #50
        bcs +
        lda #50
+       cmp #124
        bcc vl_ok
        cmp #128
        bcs +
        lda #128
+       cmp #198                ; below the picture: 0
        bcc vl_ok
        lda #(-50) & 255
vl_ok   clc
        adc #50
        sta VLINE,x
        dex
        cpx #255
        bne -
        jsr vl_sky
        ; two of the units' tables (the physics' second table came in one's place)
        ldx #0
-       txa
        and #3
        sta RSH,x
        ora #>BG
        sta RSB,x
        inx
        bne -
        jmp vl_list
; vo_sync: CIA 1's timer B counts the cycles left of each line, for irqs: 63 less the cycle. Without
; interrupts, in the lower border (line 282 on: no badlines, no sprites): the loop finds a line's
; start to 7 cycles, then looks at the next three lines' starts make them 4, 2, 1
        .if (<(* + vs_loop - vo_sync)) + vs_end - vs_loop >= 256
        .align 256              ; its loop in one page
        .endif
vo_sync lda #62
        sta $dc06
        lda #0
        sta $dc07
-       bit $d011
        bpl -
-       lda $d012
        cmp #282 - 256
        bne -
        ldx #284 - 256
        .page
vs_loop
-       cpx $d012
        bne -
        inx
        ldy #9
-       dey
        bne -
        nop
        nop
        nop
        cpx $d012               ; 60 cycles after the last look's
        beq +
        nop
        bit t0
+       inx
        ldy #9
-       dey
        bne -
        nop
        nop
        nop
        cpx $d012
        beq +
        bit t0
+       inx
        ldy #10
-       dey
        bne -
        nop
        cpx $d012
        beq +
        nop
+       ldy #VSYNCD             ; cycle 4 of the line
-       dey
        bne -
vs_end
        .endp
        lda #$11
        sta $dc0f
        rts
; vo_cells: the thermometer's cells black, hires (colour RAM and CSH are filled by now)
vo_cells
        lda #0
        .for r := 0, r < VGH, r += 1
        .for c := 0, c < 3, c += 1
        sta CSH + 40 * (VGROW + r) + VGCOL + c
        sta CRAM + 40 * (VGROW + r) + VGCOL + c
        .endfor
        .endfor
        rts
        .send vcs

        .section vca
; vo_rnd: A = the next random byte (X, Y kept)
vo_rnd  inc vr + 3
        lda vr
        eor vr + 2
        eor vr + 3
        sta vr
        clc
        adc vr + 1
        sta vr + 1
        lsr a
        clc
        adc vr + 2
        eor vr
        sta vr + 2
        rts

; vo_step: the picture cnum is composed: the game goes on
vo_step inc vt
        bne +
        inc vt + 1
+       ldx vsm
        inx
        cpx #12
        bcc +
        ldx #0
+       stx vsm
        lda vt                  ; the end of a round
vs_rl   cmp #<VROUND
        lda vt + 1
vs_rh   sbc #>VROUND
        bcc +
        lda #0
        sta vt
        sta vt + 1
        lda #1
        sta vert
+       lda vert
        beq vs_lake
        inc vert                ; it erupts
        cmp #VRISE              ; they scream
        bne +
        lda #VSCREAM
        jsr vo_all
        lda #VRISE
+       cmp #VOVER - 1
        bcs vs_dr
        cmp #VFAST - 1
        lda vlev
        bcs +
        sbc #2                  ; C = 0: 3
        bcs vs_lev
        bcc vs_0                ; always
+       sbc #6
        bcs vs_lev
vs_0    lda #0
vs_lev  sta vlev
        jmp vs_spl
vs_dr   cmp #VREST - 1          ; the lake drains
        bcs vs_new
        lda vlev
        adc #10                 ; C = 0
        cmp #VDRY
        bcc vs_lev
        lda #VDRY
        bcs vs_lev              ; always
vs_new  lda #VDIZZY             ; the next round: they are dizzy
        jsr vo_all              ; A = 0
        sta vert
        sta vt
        sta vt + 1
        sta vwarn
        sta vupt
        lda #VDRY
        sta vgoal
        lda #VFIRST
        sta vnxt
        lda vhard
        cmp #VHARDST
        bcs +
        adc #VHARDER
        sta vhard
+       jmp vs_spl
vs_lake dec vnxt                ; the lake's next goal
        bne vs_go
        lda vt + 1              ; how hard: 0 .. 24, by the pictures
        cmp #3
        bcs +
        asl a
        asl a
        asl a
        sta vn
        lda vt
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        ora vn
        cmp #24
        bcc ++
+       lda #24
+       clc                     ; and by the rounds
        adc vhard
        sta vn
        jsr vo_rnd
        tay
        and #3
        cmp #3
        beq +
        tya
        lsr a
        lsr a
        and #7                  ; a surge, three times in four
        clc
        adc vn
        eor #$ff
        sec
        adc #180
        bne ++                  ; always
+       lda vn                  ; or low
        lsr a
        eor #$ff
        sec
        adc #190
+       sta vgoal
        clc
        adc #10
        cmp vlev
        bcs +
        lda #10                 ; it bubbles first: uh-oh
        sta vwarn
        lda #VUHOH
        sta vall
+       tya
        lsr a
        lsr a
        lsr a
        lsr a
        clc
        adc #38
        sta vnxt
vs_go   lda vwarn
        beq +
        dec vwarn
        jmp vs_spl
+       lda vlev
        cmp vgoal
        beq vs_spl
        bcs +
        inc vlev
        bcc vs_spl              ; always
+       dec vlev
vs_spl  ldx vspl                ; a splash
        beq +
        dex
        stx vspl
+       lda vlev
        sec
        sbc v_spl,x
        bcs +
        lda #0
+       sta vy
        lda vlaugh
        beq +
        dec vlaugh
        bne +
        lda #VHAHA
        sta vall
+       jsr vo_love
        lda vall                ; something for all of them, or for some: vo_gags
        ora vert
        ora fblock + 3
        sta vsome
        lda #0                  ; the jellies: who is in it
        sta vn
        ldx #3
vs_k    lda vcry,x
        beq +
        dec vcry,x
+       ldy vgag,x              ; its gag goes on; after an OOF! it is dizzy, after love a kiss
        beq +
        inc vgt,x
        lda vgt,x
        cmp v_gtim,y
        bcc +
        lda #VSTUNNED
        cpy #VOOF
        beq vs_kg
        lda #0
vs_kg   sta vgt,x
        lda v_next,y
        sta vgag,x
+       lda vlr,x
        asl a
        asl a
        asl a
        cmp vy
        bcc vs_dry
        lda #0                  ; not in the lava, but for the screams
        sta vbore,x
        ldy vert
        bne +
        sta vgag,x
+       inc vn
        inc vheat,x
        lda vheat,x
        cmp #VOUCH
        bcc vs_nk
        dec vheat,x             ; no hotter
        lda vert
        bne vs_nk
        lda #VAFTER             ; ouch
        sta vheat,x
        lda #VCRYT
        sta vcry,x
        lda vjump
        ora pbit,x
        sta vjump
        lda #VLAUGHT            ; the others laugh soon
        sta vlaugh
        bne vs_nk               ; always
vs_dry  jmp vo_gags             ; C = 0
vs_cool lda vheat,x
        beq vs_nk
        dec vheat,x
        beq vs_nk
        lda vt
        lsr a
        bcc vs_nk
        dec vheat,x
vs_nk   dex
        bmi +
        jmp vs_k
+       inx                     ; 0
        stx vall
        ldx vupt                ; all four jumped: two or more down in it again: it splashes
        beq vs_bub
        inx
        cpx #10
        bcc +
        lda vn
        cmp #2
        bcc +
        lda #14
        sta vspl
        ldx #0
        beq +
+       cpx #60
        bne +
        ldx #0
+       stx vupt
vs_bub  ldx #3                  ; the bubbles
-       lda vbn,x
        cmp #VLIFE
        bcs +
        inc vbn,x
+       dex
        bpl -
        jsr vo_rnd
        tay
        lda vlev
        cmp #192
        bcs vs_x
        tya
        and #7
        beq vs_one
        lsr a
        bcc vs_x
        lda vwarn
        ora vert
        beq vs_x
vs_one  tya                     ; one more, if this jelly's sprite has none, where the lake is open
        lsr a
        lsr a
        lsr a
        and #3
        tax
        jsr vo_rnd
        and #31
        clc
        adc #4
        sta vp
        lda vbn,x
        cmp #VLIFE
        bcc vs_x
        lda vy
        adc #6                  ; C = 1: 7
        lsr a
        lsr a
        lsr a
        cmp #24
        bcc +
        lda #24
+       tay
        lda ROWL,y
        sta vs_bg + 1
        lda ROWH,y
        clc
        adc #>BG
        sta vs_bg + 2
        lda vp
        clc
        adc #ROWY
        tay
vs_bg   lda BG,y
        bne vs_x
        sta vbn,x
        lda vp
        sta vbc,x
vs_x    rts

; vo_pilot: nobody at the stick: A its bits
vo_pilot
        dec vpt
        bne +
        jsr vo_rnd              ; the side it tilts to, for how long
        tay
        and #7
        tax
        lda v_side,x
        sta vside
        tya
        lsr a
        lsr a
        lsr a
        lsr a
        clc
        adc #14
        sta vpt
+       inc vpup
        bne +
        dec vpup
+       inc vpf
        bne +
        dec vpf
+       ldy #0                  ; how many are hot
        ldx #3
-       lda vheat,x
        cmp #VHOT + 1
        bcc +
        iny
+       dex
        bpl -
        lda #VHOP               ; from fire to fire
        cpy #1
        bcc ++
        beq +
        lda vpup
        cmp #VUPS
        bcs vp_up
        lda #VMANY
        bne ++
+       lda #VFEW
+       sta vp
        lda vpup
        cmp #20
        bcc +
        lda vpf
        cmp vp
        bcc +
        lda #0
        sta vpf
        lda vside
        ora #16
        rts
+       lda vside
        rts
vp_up   lda #0
        sta vpup
        lda vside
        ora #1
        rts

; vo_lake: once a PAL frame (host.s irq, the tune may cut in; vbel and vst are its own): the lake
; goes half the way that is left; its list if it moved
vo_lake lda vy
        sec
        sbc vly
        beq vl_same
        bcc +
        adc #0                  ; C = 1: down: up to the next whole line
        lsr a
        bpl ++                  ; always
+       sec
        ror a
+       clc
        adc vly
        sta vly
        jsr vl_list
        lda SKL
        sta $d012
vl_same rts
; vl_sky: all the sky's changes (Y kept)
vl_sky  ldx #SKYN - 1
-       lda v_skyl,x
        sta SKL,x
        lda v_skyc,x
        sta SKC,x
        dex
        bpl -
        rts
        .send vca

        .section vcb
; vo_show: the picture's eyes and the other sprites, into slot cnum & 1 (SPX ..), their pictures
; into its screen. The eyes are in the slot already (host.s eyes: Y its place, t1 the bits 8)
vo_show lda scrh
        clc
        adc #3
        sta vw_ep + 2
        sta vw_sp + 2
        lda #$0f
        sta v15
        lda #0
        sta v1b
        lda t1
        sta v10
        tya
        clc
        adc #3
        tay
        lda vgag
        ora vgag + 1
        ora vgag + 2
        ora vgag + 3
        beq +
        jsr vo_anim
+       ldx #3
vw_k    lda vgag,x              ; the eyes: by the gag,
        beq vw_heat
        jsr vo_gag
        bcc vw_ep
        bcs +                   ; always
vw_heat sta vword
+       lda vheat,x             ; by the heat
        cmp #VHOT + 1
        bcc vw_cool
        cmp #VRED
        lda #7
        bcc +
        lda vt
        lsr a
        lda #10
        bcc +
        lda #2
+       sta SPC,y
        lda #VPTR
        bne vw_ep               ; always
vw_cool lda #1
        sta SPC,y
        ; it blinks, C = 0
        lda vt
        adc v_blnk,x
        and #$3a
        bne +
        lda #VPTR + VCLOSED
        bne vw_ep               ; always
+       lda vlook,x
        cpx pnext               ; the next one to jump looks up
        bne +
        lda vert
        bne +
        sty vp
        ldy vlook,x
        lda v_up,y
        ldy vp
        jmp ++
+       lda vlook,x
+       clc
        adc #EYEPTR
vw_ep   sta SCR0 + $3f8,x
        lda vcry,x              ; its other sprite: the cry,
        beq +
        lda #0
        sta vbob
        lda #VPTR + VCRYP
        sta vword
        lda #VCRYT
        sec
        sbc vcry,x
        bpl vw_w                ; always
+       lda vword               ; or its gag's word,
        beq vw_nw
        lda vgt,x
vw_w    jsr vo_pop
        lda #1
        sta SPC + 4,y
        lda vfr,x
        cmp #2
        bcc +
        asl a
        asl a
        asl a
        adc #50 - 11
        bne ++                  ; always
+       lda vlr,x               ; no room above: below
        asl a
        asl a
        asl a
        adc #50 + 12
+       clc
        adc vbob
        sta SPY + 4,y
        lda vword
        jmp vw_sp
vw_nw
        lda vheat,x             ; its smoke,
        cmp #VHOT + 1
        bcc vw_bub
        jsr vw_at
        lda v1b
        ora v_bit4,x
        sta v1b
        lda vsm                 ; a picture of six, each jelly's at another
        clc
        adc v_k3,x
        cmp #12
        bcc +
        sbc #12
+       lsr a
        sta vp
        lda vfr,x
        asl a
        asl a
        asl a
        adc #50 - 17            ; C = 0
        sec
        sbc vp
        sta SPY + 4,y
        stx vk
        ldx vp
        lda v_smoke,x
        sta SPC + 4,y
        txa
        ldx vk
        clc
        adc #VPTR + VPUFF
        bne vw_sp               ; always
vw_bub  lda vbn,x               ; or a bubble
        cmp #VLIFE
        bcs vw_st
        lda v15
        ora v_bit4,x
        sta v15
        lda v1b
        ora v_bit4,x
        sta v1b
        lda vbc,x
        adc #2                  ; C = 0
        asl a
        asl a
        asl a
        sta SPX + 4,y
        bcc +
        lda v10
        ora v_bit4,x
        sta v10
+       stx vk
        lda vbn,x
        tax
        lda vy
        clc
        adc v_buby,x
        sta SPY + 4,y
        lda v_bubc,x
        sta SPC + 4,y
        lda v_bubp,x
        ldx vk
        jmp vw_sp
vw_st   lda vgag,x              ; or its gag's stars, sweat, hearts, Zs
        beq vw_n
        jsr vo_cld
vw_sp   sta SCR0 + $3fc,x
vw_n    dey
        dex
        bmi +
        jmp vw_k
+       iny                     ; the slot's bits
        tya
        lsr a
        lsr a
        lsr a
        tay
        lda v15
        sta SPON,y
        lda v1b
        sta SPBACK,y
        lda v10
        sta SPMSB,y
        rts
; vw_at: jelly X's other sprite on, at its eyes' x
vw_at   lda v15
        ora v_bit4,x
        sta v15
        lda SPX,y
        sta SPX + 4,y
        lda t1
        and pbit,x
        beq +
        lda v10
        ora v_bit4,x
        sta v10
+       rts

; vo_love: the red one and the yellow one alone side by side? (The last picture's slot has their
; eyes' places)
vo_love lda vgag
        ora vgag + 1
        bne vv_no
        lda #VHOT
        cmp vheat
        bcc vv_no
        cmp vheat + 1
        bcc vv_no
        lda cnum
        and #1
        eor #1
        tay
        lda SPMSB,y
        sta vn
        tya
        asl a
        asl a
        asl a
        tay
        lsr vn                  ; half their x
        lda SPX,y
        ror a
        sta vp
        lsr vn
        lda SPX + 1,y
        ror a
        sec
        sbc vp
        bcs +
        eor #$ff
        adc #1
+       cmp #60
        bcs vv_no
        lda SPY,y
        sec
        sbc SPY + 1,y
        bcs +
        eor #$ff
        adc #1
+       cmp #64
        bcs vv_no
        inc valone
        rts
vv_no   lda #0
        sta valone
        rts
        .send vcb

        .section vcc
; vo_all: A all the jellies' gag
vo_all  ldx #3
-       sta vgag,x
        dex
        bpl -
        lda #0
        ldx #3
-       sta vgt,x
        sta vbore,x
        dex
        bpl -
        rts
        .send vcc

; vl_quick: vl_list with the lake below all of the sky's changes and FORBID: no two are too close
; then, no badline to flag. Unrolled, where there is room (the last three before vl_end). A = the
; glow's row, X = vly
        .cerror VSKYMAX + 2 >= VQUICK, "vl_quick: the sky's last change is too low for it"
vl_row  .macro                  ; the lake's change \1; below the picture: to \2
        lda VLINE + vdepths[\1],x
        beq \2
        sta SKL + SKYN + \1
        iny
        .endmacro
vl_colr .macro                  ; its colour
        lda v_glow + \1,y
        sta SKC + SKYN + \1
        .endmacro
vdepths = VDEPTH
        .section vcd
vl_quick
        tay
        .for i := 0, i < 5, i += 1
        #vl_colr i
        .endfor
        jmp vl_q2
        .send vcd
        .section vcb
vl_q2   .for i := 5, i < VDEEP, i += 1
        #vl_colr i
        .endfor
        lda #VSKYLC             ; the end came after it, maybe
        sta SKC + SKYN - 1
        ldy #SKYN
        .for i := 0, i < VDEEP - 3, i += 1
        #vl_row i, vl_q3
        .endfor
        jmp vl_rest
vl_q3   jmp vl_end
        .send vcb

; ---- LOWRAM: comes in the place of RSB, vo_init takes it down ----
        .section vcl
; vl_list: the colour changes for irqs, from the top (SKL, SKC: volcano.py lake): the sky's above
; the lake (they are there but when it stood over some: vsky), then the lake's: by depth VLINE's
; line, two or more below the last one
vl_list ldx vly
        lda #0                  ; the glow by the lake's level
        cpx #VHEAT0 + 1
        bcs +
        lda #VDEEP
        cpx #VHEAT1 + 1
        bcs +
        lda #2 * VDEEP
        cpx #VHEAT2 + 1
        bcs +
        lda #3 * VDEEP
+       ldy vsky
        bne +
        cpx #VQUICK             ; nearly always
        bcc +
        jmp vl_quick
+       sta vst
        ldy #SKYN
        lda VLINE,x
        beq +                   ; no lake
        sec
        sbc #2
-       cmp v_skyl - 1,y
        bcs +
        dey
        bne -
+       lda vsky                ; the lake was over some of the sky's: they come back
        beq +
        jsr vl_sky
        ldx vly
+       tya
        eor #SKYN
        sta vsky
        lda #1                  ; the first line that may be next
        cpy #0
        beq +
        lda v_skyc - 1,y        ; the end came after it, maybe
        sta SKC - 1,y
        lda SKL - 1,y
        adc #1                  ; C = 1
+       sta vbel
        ldx vst                 ; by the glow's row: the depth, the colour
        clc
        lda v_depth,x
vl_glow adc vly                 ; C = 0
        stx vst
        tax
        lda VLINE,x
        beq vl_end              ; below the picture, and so are the rest
        ldx vst
        cmp vbel
        beq vl_two
        bcc vl_fix
vl_one  sta SKL,y
        adc #1                  ; C = 1: 2
        sta vbel
vl_col  lda v_glow,x
        sta SKC,y
        iny
        inx
        lda v_depth,x
        bne vl_glow             ; 0: the next row's first; C = 0
        beq vl_end              ; always
vl_fix  ldx vbel                ; too close below the last one: the next line where one may be
        lda VLINE - 50,x
        beq vl_end
        ldx vst
        cmp vbel
        bne vl_one              ; C = 1
        ; two below the last one, a badline between them: the last one's bit 7, irqs stays for it
vl_two  sta SKL,y
        adc #1
        sta vbel
        and #7
        cmp #6
        clc
        bne vl_col
        jsr vl_flag
        jmp vl_col
vl_rest .for i := VDEEP - 3, i < VDEEP, i += 1  ; vl_quick's
        #vl_row i, vl_end
        .endfor
vl_end  lda #250                ; the end: 0, and bit 7 of the last one
        sta SKL,y
        lda #0
        sta SKC,y
vl_flag lda SKC - 1,y
        ora #$80
        sta SKC - 1,y
        rts
; xsig: wf_frame's compute signal. The resident's x_signal has the interrupts off for its pulse, 50
; cycles and what the VIC takes: irqs would be too late. So not while a change is asked for on this
; line or one of the next three, nor when the tune's next call is near (it would start late, on a
; change's line)
xsig
        .if MUSIC
        lda $dc05
        beq xsig
        .endif
        ldx irqc + 1
        lda SKL - (<SKC),x
        sec
        sbc $d012
        adc #4                  ; C = 0: that one has just been: its successor may be near
        cmp #9
        bcc xsig
        jmp WF_XSIGNAL
; xgate: before wf_wait and each block of the gather (wf_gate): Wulf64 wakes the nodes there with a
; pulse of ATN, some 30 cycles without interrupts, one to four lines on: not while a change is asked
; for on this line or one of those
xgate   ldx irqc + 1
        lda SKL - (<SKC),x
        sec
        sbc $d012
        cmp #5
        bcc xgate
        rts
        .send vcl

        .section vcc
v_side  .byte 4, 4, 4, 8, 8, 8, 0, 0
v_bit4  .byte 16, 32, 64, 128
v_k3    .byte 0, 3, 6, 9
v_up    .byte 0, 1, 2, 0, 1, 2, 0, 1, 2
        .include "vtab.inc"
vside   .byte 0                 ; the pilot: the side it tilts to, pictures until the next,
vpt     .byte 1
vpup    .byte 0                 ; since up, since fire
vpf     .byte 0
vsky    .byte 0                 ; not 0: the lake is over some of the sky's changes
vhard   .byte 0                 ; how much harder the round is
vall    .byte 0                 ; a gag for all of them (0: none)
vsome   .byte 0                 ; not 0: that, an eruption or a jump
vgt     .byte 0, 0, 0, 0        ; by jelly how long its gag has been there,
vbore   .byte 0, 0, 0, 0        ; how long it has had nothing to do
        .send vcc

        .section vcd
        ; irqs' list: the colours (bit 7: the next one is the end, or only two lines on and a
        ; badline between them; 0: the end), the lines to ask for (the one before the change; at the
        ; end 250)
SKC     .byte [0] x SKYN, 0, [0] x VDEEP
SKL     .byte [0] x SKYN, 250, [0] x VDEEP
        .send vcd

; ---- the gags (volcano.py: moment, alone, move, sprite) ----
        .section vce
        .include "vgags.inc"
        ; by gag: the lines the eyes and the word are lower, from side to side,
v_bob   .byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
v_shk   .byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
v_clp   .byte 0, 0, 0, 0, 0, 0, 0  ; its cloud's picture
; vo_anim: the gags' pictures and places by the time
vo_anim lda vsm
        lsr a
        pha
        lsr a
        pha
        clc
        adc #VPTR + VZS         ; the Zs and the hearts rise, a picture of three,
        sta v_clp + VZZZ
        adc #VHEART - VZS
        sta v_clp + VLOVE
        pla
        and #1                  ; the heart beats, the dizzy eyes turn,
        sta v_bob + VLOVE
        ora #VPTR + VSWIRL
        sta v_geye + VDIZZY
        pla                     ; the stars and the sweat fly, one of three,
        cmp #3
        bcc +
        sbc #3
+       clc
        adc #VPTR + VSTARS
        sta v_clp + VDIZZY
        adc #VSWEAT - VSTARS + 256
        sta v_clp + VUHOH
        lda vt                  ; who laughs or screams shakes,
        and #2
        sta v_bob + VHAHA
        sta v_bob + VSCREAM
        lda vt                  ; who is afraid shivers,
        asl a
        and #2
        sta v_shk + VUHOH
        sta v_shk + VSCREAM
        lda vt                  ; who sleeps breathes
        and #16
        beq +
        lda #1
+       sta v_bob + VZZZ
        rts
        .cerror (VPTR + VSWIRL) & 1, "the dizzy eyes' first picture has an odd number"
        .send vce

        .section vce
; vo_gags: jelly X is out of the lake (C = 0): a gag for it now? Back to vs_cool, or if it is not
; hot vs_nk
vo_gags ldy vgag,x              ; most gags are not cut short
        cpy #VPHEW
        bcs vm_r
        lda vheat,x
        bne vm_hot
vm_flat lda vlr,x               ; C = 0
        sbc vfr,x
        sbc #1                  ; its rows less 3: flat?
        cmp #VFLAT - 2
        bcc vm_oof
        lda vsome
        ora vcry,x
        bne vm_some
vm_no   tya                     ; it has a gag
        bne vm_r
        cpx #2                  ; nothing to do: in love,
        bcs +
        lda valone
        cmp #VNEAR
        ldy #VLOVE
        bcs vm_gag
+       lda vheat,x
        bne vm_0
        inc vbore,x             ; or asleep
        lda vbore,x
        cmp #VBORED
        bcs vm_zzz
        jmp vs_nk
vm_hot  cmp #VRED
        bcc +
        lda vlr,x               ; well out of it, and it was red hot
        asl a
        asl a
        asl a
        adc #16
        cmp vy
        ldy #VPHEW
        bcc vm_ert
        bcs vm_r                ; always
+       cmp #VHOT + 1
        bcc vm_flat
vm_r    jmp vs_cool
vm_zzz  ldy #VZZZ
        bne vm_gag              ; always
vm_oof  ldy #VOOF
vm_ert  lda vert
        bne vm_r
vm_gag  tya
        sta vgag,x
        lda #0
        sta vgt,x
vm_0    lda #0
        sta vbore,x
        beq vm_r                ; always
vm_some lda vert
        bne vm_r
        ldy vall
        bne vm_gag
        ldy #VHMPH              ; its cry is over: it sulks
        lda vcry,x
        cmp #1
        beq vm_gag
        ldy vgag,x
        lda fblock + 3          ; it jumps:
        and pbit,x
        beq vm_no
        ldy #VWHEE              ; with all the others, or it is the one that loves it
        lda fblock + 3
        cmp #15
        beq vm_gag
        cpx #VFAN
        beq vm_gag
        ldy vgag,x
        lda #0
        sta vgag,x
        cpy #VZZZ               ; it wakes up
        bne vm_0
        ldy #VHUH
        bne vm_gag              ; always
        .send vce

        .section vcf
; vo_gag: gag A of jelly X (slot place Y): its word, how it moves the eyes, A their picture; C = 1:
; the heat has another
vo_gag  cmp #VDIZZY             ; four of them at once in every round: at once
        beq vg_diz
        sty vp
        tay
        lda v_word,y
        cpy #VHAHA
        bcc +
        stx vword               ; HA HA and the screams: each has its own; C = 1
        adc vword
        bne vg_w                ; always
+       cpy #VUHOH
        bne vg_w
        cpx pnext               ; UH-OH says the next one to jump
        beq vg_w
        lda #0
vg_w    sta vword
        lda v_geye,y
        sta vg_e + 1
        lda v_shk,y
        sta vg_s + 1
        lda v_bob,y
        sta vbob
        lda #1                  ; white, but for the hearts
        cpy #VLOVE
        bne +
        lda #10
+       ldy vp
        sta SPC,y
        lda SPX,y
vg_s    eor #0
        sta SPX,y
        lda SPY,y
        clc
        adc vbob
        sta SPY,y
        lda vgag,x
        cmp #VSCREAM            ; it screams, but its eyes are hot
        bcc vg_e
        lda vheat,x
        cmp #VHOT + 1
vg_e    lda #0
        rts
vg_diz  lda #0
        sta vword
        lda #1
        sta SPC,y
        lda v_geye + VDIZZY
        clc
        rts
        .send vcf

        .section vce
; vo_pop: a word A pictures old: it pops up (vbob: its place); PHEW! goes on up; the sprite on
vo_pop  sty vp
        tay
        lsr a
        eor #$ff
        sta vk
        cpy #4
        bcc +
        ldy #4
+       lda v_pop,y
        clc
        adc vbob
        ldy vword
        cpy #VPTR + VPHEWP
        bne +
        sec
        adc vk
+       sta vbob
        ldy vp
        jmp vw_at
        .send vce

        .section vcb
; vo_cld: jelly X's Zs, hearts, stars or sweat, over its head: A the picture (Y the slot's place)
vo_cld  jsr vw_at
        sty vp
        ldy vgag,x
        lda v_clp,y
        sta vword
        lda vfr,x
        asl a
        asl a
        asl a
        adc v_cly,y             ; C = 0
        cmp #50
        bcs +
        lda #50
+       sta vbob
        sbc #50 + 72            ; C = 1; or C = 0 and it is far from 72
        cmp #36
        lda v_clc,y
        bcs +
        cpy #VLOVE              ; the hearts dark where the sky is light
        bne +
        lda #2
+       ldy vp
        sta SPC + 4,y
        lda vbob
        sta SPY + 4,y
        lda vword
        rts
        .send vcb
