; parts/joystick/gyro.s - the gyro beside the joystick: an attitude indicator that the stick banks
; and pitches (gyro.py: the exact model, the art, the tables). The C64 works it out while the drives
; are busy with the stick's next picture (host.s calls gy_step between its polls) and draws it in
; one go when the beam is where it can (gbtry), so that no frame shows a part of the next ball.
;
; the columns' offsets are kept + GUO, the lines' heights less GUB: none is below 0
GUO     = GU0 - 128 + GUB

        .weak
GM40X   = 0
        .endweak

; Every byte of the ball is a table's: lda (gpp + 2 b),y / sta: y the line's height over the horizon
; (gurow), a column's pointer its offset and its table: by the slope there, for the even or the odd
; lines (the dither), with or without the ladder's marks. The 44 tables (GTABS) are made for the
; look when they are first wanted (gmake), the rest one or two a picture (gy_idle). A look change
; (gy_look) forgets them; its colours come once the ball is drawn in it, on black glass. The code
; for the whole ball is made at the start (gygen), each byte's place and mask in it: a row's part
; calls gyrow for the row's pointers, then draws it.
;
; With $01 at $35: BASIC and the KERNAL out (GYB and gparr on lie under the one, QXL and QXH under
; the other). In: gtx, gtz (the tilt), gpress, gslip, glook. The sprites: 0 and 1 the fight's
; (gunsight.s), 2 the pointer, 3 and 4 the weapon's sight, 5 and 6 its edge, 7 the slip ball.
; Sections: gyb the code, gyc and gyd its tables, gyi and gyj what runs once (gy_init and its data:
; host.s puts them where the pattern tables go later).

; zero page
gz      = $a7
; the step: 0 the geometry, GS_TAB the tables it wants, GS_SPR the sprites and the lamp, then done
gst     = gz
GS_TAB  = 1
GS_SPR  = 2
gp      = gz + 1                ; 2: a pointer
ga      = gz + 3                ; 2
gn      = gz + 5                ; 2: 8.8
gl      = gz + 7                ; 2: a cell's change along the row, 8.8, less 1
gg      = gz + 9                ; 2: and its change a cell row
glad    = gz + 11               ; 2: the ladder's column, 8.8
gla     = gz + 13               ; 2: its change a cell row
gbase   = gz + 16               ; 128 - GUB + the pitch
gqh     = gz + 17
gk      = gz + 18
gy      = gz + 19
gend    = gz + 20
gt      = gz + 21
gpg     = gz + 22               ; the table made: its number
gsp     = gz + 23               ; bit 7: the pitch down (the bend the other way)
grw     = gz + 24               ; the cell row
; 26: the columns' pointers (the bytes at $c0 and $dc: the ladder's, off the window)
gpp     = $c1
gph     = $dd                   ; 13: their tables, before the ladder
; the lines' heights over the horizon without the bend, from the middle up
gup     = gph + 13
gdn     = gph + 14              ; and down
        .cerror gz + 25 > gpp - 1

        .section gyi
; gy_init: the runtime parts to their places, the products' tables, the sprites; the first look
gy_init ldx #gte - GTB          ; three tables and some code to their place after the variables
-       lda gtload - 1,x
        sta GTB - 1,x
        dex
        bne -
        jsr gygen
        ldx #51                 ; gparr: (level * square + 128) >> 8, a column (52) a level
gi_r    lda gsqr,x
        ldy #15
        jsr gi_col
        stx gp
        lda #>gparr
        sta gp + 1
        .cerror (<gparr) != 0
        ldy #0
-       lda gprod,y
        sty gend
        ldy #0
        sta (gp),y
        lda gp
        clc
        adc #52
        sta gp
        bcc +
        inc gp + 1
+       ldy gend
        iny
        cpy #15
        bne -
        dex
        bpl gi_r
        ldx #6                  ; gparc, gslc: 32 levels of 7
gi_c    lda gsqc,x
        ldy #<gparc
        jsr gi_c1
        lda gslm,x              ; 48 m: over 255 for m = 6: the high byte below
        ldy #<gslc
        jsr gi_c1
        dex
        bpl gi_c
        lda #<(128 + 54 * -128) ; gpgt: the slope's tables by quarter lines
        sta gn
        lda #>(128 + 54 * -128)
        sta gn + 1
        ldx #0
gi_s    lda gn + 1              ; (54 v + 128) >> 8 within -GNS2 .. GNS2
        clc
        adc #GNS2
        bpl +
        lda #0
+       cmp #2 * GNS2 + 1
        bcc +
        lda #2 * GNS2
+       asl a
        asl a
        ora #>GTABS
        sta gpgt,x
        lda gn
        clc
        adc #54
        sta gn
        bcc +
        inc gn + 1
+       inx
        bne gi_s
        .cerror (>GTABS) & $3f, "gpgt"
        .if CARD
        rts                     ; the title card's sprites and colours are still on: st_on calls gy_vic
        .endif
gy_vic  lda #0                  ; the sprites
        sta $d015
        sta $d01c
        sta $d017
        sta $d01d
        sta $d01b
        ldx #7
-       lda gblk,x
        sta SCREEN + $3f8,x
        lda gsco,x
        sta $d027,x
        dex
        bpl -
        jsr gu_init
        lda #12                 ; the tube's and the lamp's third colour
        ldx #6
-       sta $d800 + 40 * (GROW + 15) + GCOL + 4,x
        sta $d800 + 40 * (GROW + 16) + GCOL + 4,x
        dex
        bpl -
        ldx #1
-       sta $d800 + 40 * (GROW + 16) + GCOL + 2,x
        sta $d800 + 40 * (GROW + 17) + GCOL + 2,x
        dex
        bpl -
        lda #0
        sta gtx
        sta gtz
        sta gpress
        sta gslip
        sta glook
        sta gbp
        sta gblim
        lda #255
        sta gpnow
        jmp gy_look
; gi_col: gprod + 0 .. Y - 1: (k * A + 128) >> 8 (X kept)
gi_col  sta gt
        sty gend
        lda #128
        sta gn
        lda #0
        sta gn + 1
        tay
-       lda gn + 1
        sta gprod,y
        lda gn
        clc
        adc gt
        sta gn
        bcc +
        inc gn + 1
+       iny
        cpy gend
        bne -
        rts
; gygen: the ball's code to GBC, made once: straight on, a row after the other: ldx #row / jsr gyrow
; (its columns' pointers), then its even lines and its odd ones: ldy gurow + line / by cell: lda
; (pointer),y / and #mask / ora #rim / sta bitmap: only what the glass shows, the mask and the rim
; where there are any; before the odd lines the pointers go a page on (inc). gmks: by cell what it
; is masked with (gyro.py asm). What lies where a title card may still be (its sprites, its screen,
; the bitmap) goes to GTMP first: gy_put
gygen   lda #<GBC
        sta gp
        sta ga
        lda #>GBC
        sta gp + 1
        sta ga + 1
        lda #0
        sta grw
        sta gk
gg_row  lda #$a2                ; ldx #row
        jsr gg_e
        lda grw
        jsr gg_e
        lda #$20                ; jsr gyrow
        ldx #<gyrow
        ldy #>gyrow
        jsr gg_e3
        ldx grw
        lda gmul40l,x           ; its first cell in the bitmap: its place on the screen * 8
        clc
        adc grow0,x
        sta gg
        lda gmul40h,x
        adc #0
        ldy #3
-       asl gg
        rol a
        dey
        bne -
        sta gg + 1
        .cerror BITMAP != 8 * SCREEN
        lda grow0,x
        asl a
        adc #gpp
        sta gy                  ; its pointer in the zero page
        lda grown,x
        sta gqh
        ldx #0                  ; the cells' masks: gma what is anded, gmo what is ored (0: none)
-       ldy gk
        inc gk
        lda gmks,y
        pha
        and #$7f
        sta gma,x
        pla
        asl a
        lda #0
        bcc +
        iny
        inc gk
        lda gmks,y
+       sta gmo,x
        inx
        cpx gqh
        bne -
        lda #0
gg_ln   sta gt                  ; the line: 0, 2, 4, 6, 1, 3, 5, 7
        lda #0
        sta gsp
        tax
gg_c    stx gend
        lda gma,x
        beq gg_all
        jsr gg_m
        bne gg_v                ; 0: nothing of the glass
        jmp gg_nx
gg_all  lda #255
gg_v    sta gn
        ldy #0                  ; its code into gbf:
        lda gsp
        bne +
        inc gsp                 ; ldy gurow + line, with the line's first cell,
        lda #$ac
        sta gbf
        lda grw
        asl a
        asl a
        asl a
        adc gt
        adc #<gurow
        sta gbf + 1
        .cerror (<gurow) + 104 > 256
        lda #>gurow
        sta gbf + 2
        ldy #3
+       lda #$b1                ; lda (),y,
        sta gbf,y
        iny
        lda gend
        asl a
        adc gy
        sta gbf,y
        iny
        ldx gn
        cpx #255
        beq +
        lda #$29                ; and #,
        sta gbf,y
        iny
        txa
        sta gbf,y
        iny
+       ldx gend
        lda gmo,x
        beq +
        sty glad
        jsr gg_m
        ldy glad
        tax
        beq +
        lda #$09                ; ora #,
        sta gbf,y
        iny
        txa
        sta gbf,y
        iny
+       lda #$8d                ; sta
        sta gbf,y
        iny
        lda gend
        asl a
        asl a
        asl a
        ora gt
        clc
        adc gg
        sta gbf,y
        iny
        lda gg + 1
        adc #0
        sta gbf,y
        tya                     ; and that to the code: at once within a page
        sec
        adc ga
        bcs gg_sl
        sta gg_n + 1
        php
        sei
        ldx $01
        lda #$34                ; it may lie under the I/O area
        sta $01
-       lda gbf,y
        sta (ga),y
        dey
        bpl -
        stx $01
        plp
gg_n    lda #0
        sta ga
        bcc gg_nx               ; always
gg_sl   sty glad
        ldx #0
-       lda gbf,x
        jsr gg_e
        inx
        cpx glad
        bcc -
        beq -
gg_nx   ldx gend
        inx
        cpx gqh
        beq +
        jmp gg_c
+       lda gt
        clc
        adc #2
        cmp #8
        bcc gg_j
        bne gg_rd
        ldx gqh                 ; the pages' inc
        ldy gy
-       iny
        lda #$e6
        jsr gg_e
        tya
        jsr gg_e
        iny
        dex
        bne -
        lda #1
gg_j    jmp gg_ln
gg_rd   inc grw
        lda grw
        cmp #13
        beq +
        jmp gg_row
+       lda #$60
; gg_e: A to the code (X and Y kept), gg_e3: A, X, Y
gg_e    php
        sei
        sty gg_y + 1
        ldy $01
        sty gg_1 + 1
        ldy #$34
        sty $01
        ldy #0
        sta (ga),y
gg_1    ldy #0
        sty $01
        plp
        inc ga
        bne gg_y
        inc gp + 1              ; the next page: where it goes for now
        ldy gp + 1
        lda gpgs - (>GBC),y
        sta ga + 1
gg_y    ldy #0
        rts
gg_e3   jsr gg_e
        txa
        jsr gg_e
        tya
        jmp gg_e
; gg_m: mask A's byte for the line
gg_m    ldy #0
        sty gl + 1
        asl a
        asl a
        rol gl + 1
        asl a
        rol gl + 1
        adc #<(gmload - 8)
        sta gl
        lda gl + 1
        adc #>(gmload - 8)
        sta gl + 1
        ldy gt
        lda (gl),y
        rts
gbf     .fill 12
gma     .fill 13
gmo     .fill 13
gpgs    .byte (>GBC) + range($d0 - (>GBC)), (>GTMP) + range(2), $d2 + range(10), (>GTMP) + 2 + range(5)
        .cerror (<GBC) != 0 || (<GTMP) != 0 || GBC + GBCLEN > $e0b8
; gy_put: what waits at GTMP to its place, once nothing of a title card is on any more ($01 at $35,
; the part's own interrupt)
gy_put  lda #$34
        sta $01
        ldx #0
-       lda GTMP,x
        sta $d000,x
        lda GTMP + $100,x
        sta $d100,x
        .for i := 0, i < 4, i += 1
        lda GTMP + $200 + 256 * i,x
        sta $dc00 + 256 * i,x
        .endfor
        inx
        bne -
        ldx #<(GBC + GBCLEN)
        .cerror GBC + GBCLEN <= $e000
-       lda GTMP + $600 - 1,x
        sta $e000 - 1,x
        dex
        bne -
        lda #$35
        sta $01
uqm     = GBC + GBCLEN          ; behind it: the big blast's quarter, mirrored (gunsight.s us_big)
        .cerror uqm + 63 > $e0b8
        ldy #60
-       .for i := 0, i < 3, i += 1
        lda uq + i,y
        jsr u_mir
        sta uqm + 2 - i,y
        .endfor
        dey
        dey
        dey
        bpl -
        rts
        .include "gyrogen.inc"
        .send gyi
        .section gyr
gmul40h .byte >(SCREEN + 40 * (GROW + 2 + range(13)) + GCOL + 1)
gparl   .byte <(gparr + 52 * range(15))
gparh   .byte >(gparr + 52 * range(15))
        .send gyr
        .section gyj
; gi_c1: a column of 32 rows of 7 at gparc's page + Y + X: by A (gslm's sixth is 288)
gi_c1   sty ga
        ldy #32
        jsr gi_col
        txa
        clc
        adc ga
        sta gp
        lda #>gparc
        adc #0
        sta gp + 1
        ldy #0
-       lda gprod,y
        sty gend
        cpx #6
        bne +
        ldy ga
        cpy #<gslc
        bne +
        clc                     ; + k: 288 = 256 + 32
        adc gend
+       ldy #0
        sta (gp),y
        lda gp
        clc
        adc #7
        sta gp
        bcc +
        inc gp + 1
+       ldy gend
        iny
        cpy #32
        bne -
        rts

gblk    .byte GBLK0, GBLK1, GBLK2, GBLK3, GBLK4, GBLK5, GBLK6, GBLK7
gsco    .byte 0, 0, 1, 0, 0, 0, 0, 0

        .include "gyroini.inc"
        .send gyj

        .section gyb
; gy_look: the look glook: every table to make again; the colours and the weapon's sight with the
; next drawing (gbtry)
gy_look lda #0
        ldx #GPAGES - 1
-       sta gval,x
        dex
        bpl -
        sta gnext
        inx
        inx
        stx gnewc
        rts
; gy_new: the picture's state (gtx .. glook, set by host.s): what there is to draw: the sprites and
; the lamp at least. The last drawing is over, but its ball may still wait for the beam (gbp)
gy_new  ldx #0
        lda gtx
        cmp gotx
        bne +
        lda gtz
        cmp gotz
        bne +
        lda gnewc
        bne +
        ldx #GS_SPR
+       stx gst
        lda gtx
        sta gotx
        lda gtz
        sta gotz
        rts

; gy_step: the next step; C = 1: nothing left to do, but for a ball that waits for the beam: the
; next picture's steps try it again, and only its geometry (step 0) cannot begin before
gy_step ldy gbp
        beq gs_go
        jsr gbtry
        bcs gs_ok
        lda gst
        cmp #GS_SPR
        beq gs_sp
        bcc gs_out
        lda gblim               ; a new look's is not left to the next picture
        cmp gbp
gs_out  rts
; gy_stn: a step, but not the ball (it takes most of a frame)
gy_stn  lda gst
        cmp #GS_SPR
        beq gs_sp
        lda gbp
        beq gs_go
        sec
        rts
gs_go   lda gst
        beq gs_set
        cmp #GS_SPR
        beq gs_sp
        bcs gs_out
        ldx gnext               ; a table that is wanted, if they are not all there
        cpx #GPAGES
        bcs gs_rdy
        jsr gw_tab
        bcs gs_ok
gs_rdy  inc gst
        ldy #1                  ; the ball is ready
        lda gnewc
        beq +
        ldx glook               ; in the new look
        stx gblook
        ldy #0
        sty gnewc
        ldy #3
+       sty gbp
gs_ok   clc
        rts
gs_sp   inc gst
        jsr gyspr
        clc
        rts
gs_set  inc gst
        jsr gyset
        lda gnext
        cmp #GPAGES
        bcs gs_rdy
        jmp gw_need
; gbtry: the ball into the picture on the screen if it waits for that (gbp: 1) and the beam is where
; it can: all of it between two passes of the beam: it starts when the beam has gone by the first
; row and stays behind it (a frame's time and more; the beam is back at the last row a frame and a
; third after). A new look: the glass goes black and the ball is drawn (3), then its colours come
; (2): both start below the ball, where the beam does not see it. C = 1: something done
GBTOP   = 51 + 8 * (GROW + 2)   ; the ball's first line
; it may start so many lines before (gyrow's time for the first row),
GBEARLY = 4
GBSOON  = 50                    ; or it waits so many for that
GBLATE  = 63                    ; and up to so many lines later (measured: it takes up to 350)
gbtry   ldy gbp
        beq gb_no
gb_try  lda $d011
        asl a
        lda $d012
        dey
        bne gb_new
        bcs gb_no
        sbc #GBTOP - GBEARLY - 1  ; C = 0: and one more
        cmp #<-GBSOON           ; it will be there at once: that is worth the wait
        bcs gbtry
        cmp #GBLATE
        bcs gb_no
        sty gbp
        lda #1
        sta gblim
gb_rows jsr gw_st
        lda #$34                ; it goes on under the I/O area
        sta $01
        jsr GBC
gb_io   lda #$35
        sta $01
        sec
        rts
gb_no   clc
        rts
gb_new  bcs +
        cmp #GBTOP + 104
        bcc gb_no
+       sty gbp                 ; 2, then 1 less: 0 with the colours
        dey
        beq gb_on
        ldx #0
        txa
        jsr gb_col
        jsr gu_sight
        jsr gb_rows
-       jsr gbtry
        bcc -
        rts
gb_on   sty gbp
        ldy gblook
        ldx gcram,y
        lda gcscr,y
; gb_col: the ball's cells: A on the screen, X in the colour RAM
gb_col  sta gt
        stx gn
        ldx #12
-       lda gmul40l,x
        clc
        adc grow0,x
        sta gp
        sta ga
        lda gmul40h,x
        adc #0
        sta gp + 1
        adc #>($d800 - SCREEN)
        sta ga + 1
        ldy grown,x
        dey
gb_a    lda gt
        sta (gp),y
        lda gn
        sta (ga),y
        dey
        bpl gb_a
        dex
        bpl -
        sec
        rts

; gy_idle: one more pair of tables, if any is still to make (and no ball waits that needs the last
; look's)
gy_idle lda gbp
        bne gd_out
        ldx gnext
        cpx #GPAGES
        bcs gd_out
        inc gnext
        inc gnext
        lda gval,x
        bne gy_idle
        txa
        jmp gmake
gd_out  rts

; gmake: the tables A and A + 1 (A even: the even lines', the odd lines') for the look. First the
; bytes at slope 0 by the look's bands (gb..: from the bottom up: the first entry over the upper
; edge in 256ths, + 255; the byte for the even and the odd lines); then, pixel by pixel (0 .. 3),
; the few entries round each edge where the slope puts the pixel over it before the middle, or
; after. Tables with the ladder's marks: a copy of those without, and the marks (every 14 lines, 1.1
; thick)
gmake   sta gpg
        and #2
        beq gm_pl
        lda gpg                 ; the ones without them first
        pha
        eor #2
        tax
        lda gval,x
        bne +
        txa
        jsr gmake
+       pla
        sta gpg
        jsr gm_at
        eor #2                  ; A: the odd lines' page
        sta gm_c1 + 2
        sta gm_c3 + 2
        eor #1
        sta gm_c0 + 2
        sta gm_c2 + 2
        ldy #GULO
gm_c0   lda GTABS,y
gm_d0   sta GTABS,y
gm_c1   lda GTABS,y
gm_d1   sta GTABS,y
gm_c2   lda GTABS + 1,y
gm_d2   sta GTABS + 1,y
gm_c3   lda GTABS + 1,y
gm_d3   sta GTABS + 1,y
        iny
        iny
        cpy #GUHI
        bcc gm_c0
        jmp gm_mk
gm_pl   jsr gm_at
        ldx glook               ; the bands
        lda gbl,x
        sta gp
        lda gbh,x
        sta gp + 1
        ldy #1
        ldx #GULO
gm_b    lda (gp),y              ; a band's end
        cmp #GUHI
        bcc +
        lda #GUHI
+       sta gend
        iny
        lda (gp),y              ; its bytes
        sta gm_v0 + 1
        iny
        lda (gp),y
        sta gm_v1 + 1
        cpx gend
        bcs gm_bn
gm_v0   lda #0                  ; four at once: what is too much the next band writes over
gm_s0   sta GTABS,x
gm_s1   sta GTABS + 1,x
gm_s2   sta GTABS + 2,x
gm_s3   sta GTABS + 3,x
gm_v1   lda #0
gm_s4   sta GTABS,x
gm_s5   sta GTABS + 1,x
gm_s6   sta GTABS + 2,x
gm_s7   sta GTABS + 3,x
        txa
        sbx #256 - 4
        cpx gend
        bcc gm_v0
        ldx gend
gm_bn   iny
        iny
        cpx #GUHI
        bne gm_b
        tya                     ; the edges between bands: up to this
        sec
        sbc #5
        sta gy
        lda #0
        sta gk
gm_k    jsr gm_px               ; pixel k: how much lower than the middle in ga, C = 1: not at all
        bcs gm_nk
        ldy gk
        lda gpix,y
        sta gm_p0 + 1
        sta gm_p1 + 1
        eor #$ff
        sta gm_a0 + 1
        sta gm_a1 + 1
        lda ga + 1              ; higher than the middle: over an edge before it: from the bottom up
        bpl gm_dn
        ldy #0
gm_u1   cpy gy
        beq gm_nk
        jsr gm_ed               ; X from where the pixel is over the edge, gend where the middle is
        tya
        clc
        adc #4                  ; the band over it
        tay
        cpx gend
        beq gm_u1
        jsr gm_se
        jmp gm_u1
gm_dn   ldy gy                  ; lower: after it: from the top down, the band under it
gm_d4   cpy #0
        beq gm_nk
        dey
        dey
        dey
        dey
        jsr gm_ed
        cpx gend
        beq gm_d4
        lda gend                ; from the middle's to the pixel's
        stx gend
        tax
        jsr gm_se
        jmp gm_d4
gm_nk   inc gk
        lda gk
        cmp #4
        bne gm_k
        rts
; gm_se: the band at Y: pixel k of the entries X .. gend - 1 (Y kept)
gm_se   iny
        iny
        lda (gp),y
gm_p0   and #0
        sta gm_o0 + 1
        iny
        lda (gp),y
gm_p1   and #0
        sta gm_o1 + 1
        dey
        dey
        dey
gm_l0   lda GTABS,x
gm_a0   and #0
gm_o0   ora #0
gm_t0   sta GTABS,x
gm_l1   lda GTABS,x
gm_a1   and #0
gm_o1   ora #0
gm_t1   sta GTABS,x
        inx
        cpx gend
        bne gm_l0
        rts
; gm_ed: the edge at Y (Y kept): X the pixel's place of it, gend the middle's
gm_ed   lda (gp),y
        clc
        adc ga
        iny
        lda (gp),y
        sta gend
        adc ga + 1
        tax
        dey
        rts
; gm_px: ga = - (2 k - 3) slope STEP; C = 1 at slope 0
gm_px   lda gpg
        lsr a
        lsr a
        cmp #GNS2
        beq +                   ; C = 1
        tay
        lda ge0l,y
        sta ga
        lda ge0h,y
        sta ga + 1
        ldx gk
        beq gm_p2
-       lda ga
        clc
        adc gesl,y
        sta ga
        lda ga + 1
        adc gesh,y
        sta ga + 1
        dex
        bne -
gm_p2   clc
+       rts
; gm_at: the stores to the pages of the tables gpg, gpg + 1; A = the second page
gm_at   ldx gpg
        lda #1
        sta gval,x
        txa
        ora #>GTABS
        .for gmst in gm_s0, gm_s1, gm_s2, gm_s3, gm_l0, gm_t0, gm_d0, gm_d2, gm_m0, gm_n0
        sta gmst + 2
        .endfor
        ora #1
        .for gmst in gm_s4, gm_s5, gm_s6, gm_s7, gm_l1, gm_t1, gm_d1, gm_d3, gm_m1, gm_n1
        sta gmst + 2
        .endfor
        rts
        .cerror (GTABS & $3fff) != 0
; the marks: pixel k's entries of the mark at height h: h + GU0 + ga's high byte with -+ 141 (0.55),
; + 255
gm_mk   lda #0
        sta gk
gm_mp   jsr gm_px
        bcc +
        lda #0
        sta ga
        sta ga + 1
+       lda ga
        clc
        adc #<(255 - 141)
        lda ga + 1
        adc #>(255 - 141)
        sta gt                  ; the first, less h + GU0
        lda ga
        clc
        adc #<(255 + 141)
        lda ga + 1
        adc #>(255 + 141)
        sec
        sbc gt
        sta gend                ; how many
        ldy gk
        lda gpix,y
        eor #$ff
        sta gm_k0 + 1
        sta gm_k1 + 1
        lda glook               ; its colour, over and under the horizon
        asl a
        asl a
        ora gk
        tax
        lda gmku,x
        sta gm_y
        lda gmkd,x
        ldx #GU0 - 6 * 14
gm_ml   sta gm_q0 + 1
        sta gm_q1 + 1
        ora #0
        beq gm_mn               ; none for this pixel
        txa
        clc
        adc gt
        tay
        lda gend
        sta gn
gm_m0   lda GTABS,y
gm_k0   and #0
gm_q0   ora #0
gm_n0   sta GTABS,y
gm_m1   lda GTABS,y
gm_k1   and #0
gm_q1   ora #0
gm_n1   sta GTABS,y
        iny
        dec gn
        bne gm_m0
gm_mn   txa
        sbx #256 - 14
        cpx #GU0 + 6 * 14 + 1
        bcs +
        lda gm_q0 + 1
        cpx #GU0
        bne gm_ml
        ldx #GU0 + 14           ; none at the horizon: over it from here on
        lda gm_y
        jmp gm_ml
+       inc gk
        lda gk
        cmp #4
        beq +
        jmp gm_mp
+       rts
gpix    .byte $c0, $30, $0c, $03

; gmul: gn = A * Y (A = gn + 1, the high byte; Y kept), + 128 with gmulr: A = (A * Y + 128) >> 8. By
; the quarter squares: f(a + b) - f(|a - b|); QXL, QXH: those of 256 on, under the KERNAL ($01 is
; $35)
gmul    sta gn
        sty gt
        sec
        sbc gt
        bcs +
        eor #$ff
        adc #1
+       tax
        tya
        clc
        adc gn
        tay
        bcs +
        lda QSL,y
        sec
        sbc QSL,x
        sta gn
        lda QSH,y
        sbc QSH,x
        sta gn + 1
        ldy gt
        rts
+       lda QXL,y               ; C = 1
        sbc QSL,x
        sta gn
        lda QXH,y
        sbc QSH,x
        sta gn + 1
        ldy gt
        rts
gmulr   jsr gmul
        lda gn
        asl a
        lda gn + 1
        adc #0
        rts

; gyset: the picture's geometry (gyro.py geometry)
gyset   lda gtx                 ; t = |tx|
        bpl +
        eor #$ff
        clc
        adc #1
+       sta ga
        lda #0                  ; the pitch P = - tz, |P|
        sec
        sbc gtz
        sta ga + 1
        sta gsp                 ; bit 7: P < 0
        clc
        adc #128 - GUB
        sta gbase
        ldy glook
        lda gbend,y
        beq +                   ; no bend: as if P = 0
        lda ga + 1
        bpl +
        eor #$ff
        clc
        adc #1
+       sta gqh                 ; p
        ldx ga                  ; the bend by columns: its level, signed
        ldy gfc,x
        jsr gmulr
        sta gt                  ; * 7
        asl a
        asl a
        asl a
        sec
        sbc gt
        ; column 6 +- m's (m = 1 .. 6) bend b and its slope v into gyrow's operands:
        tax
        ldy #0                  ; b + GBO, 2 (GUO - b), the slopes' table less and plus v
gb_l    lda gparc + 1,x
        bit gsp
        bpl +
        eor #$ff
        clc
        adc #1
+       clc
        adc #GBO
        sta gw_1 + 1,y
        asl a                   ; C = 0
        eor #$ff
        adc #2 * (GUO + GBO) + 1
        sta gw_2 + 1,y
        lda gslc + 1,x
        bit gsp
        bmi gb_n
        sta gw_4 + 1,y
        eor #$ff
        clc
        adc #1
        sta gw_3 + 1,y
        lda #>gpgt
        sta gw_4 + 2,y
        sbc #0                  ; C: v is 0
        sta gw_3 + 2,y
        bne gb_x                ; always
gb_n    sta gw_3 + 1,y          ; P < 0: the other way
        eor #$ff
        clc
        adc #1
        sta gw_4 + 1,y
        lda #>gpgt
        sta gw_3 + 2,y
        sbc #0
        sta gw_4 + 2,y
gb_x    inx
        tya
        clc
        adc #GWS
        tay
        cpy #6 * GWS
        bne gb_l
        .cerror (<gpgt) != 0
        lda gqh                 ; the bend's turn: a cell's change a cell row, 8.8
        ldx ga
        ldy gfg,x
        jsr gmul
        lda gn
        clc
        adc #8
        sta gn
        bcc +
        inc gn + 1
+       ldx #4
-       lsr gn + 1
        ror gn
        dex
        bne -
        lda gn
        sta gg
        lda gn + 1
        sta gg + 1
        lda gtx                 ; its sign: P's times tx's (0 counts as up, right)
        eor gsp
        bpl +
        ldx #gg
        jsr gneg
+       lda gg                  ; no turn: gyrow's two jumps are none
        ora gg + 1
        beq +
        lda #$4c ^ $2c
+       eor #$2c
        sta gw_e
        sta gw_x
        ldx ga                  ; L = -+ 8 sin
        lda gsin,x
        sta gl
        lda #0
        ldy #3
-       asl gl
        rol a
        dey
        bne -
        sta gl + 1
        bit gtx
        bmi +
        ldx #gl
        jsr gneg
+       ldx #6                  ; - 6 G
-       lda gl
        sec
        sbc gg
        sta gl
        lda gl + 1
        sbc gg + 1
        sta gl + 1
        dex
        bne -
        ldx ga                  ; the ladder's axis
        lda gtan,x
        sta gla
        lda #0
        sta gla + 1
        bit gtx
        bpl +
        ldx #gla
        jsr gneg
+       lda #128
        sta glad
        lda #6
        sta glad + 1
        ldx #6
-       lda glad
        sec
        sbc gla
        sta glad
        lda glad + 1
        sbc gla + 1
        sta glad + 1
        dex
        bne -
        sta glad0 + 1
        lda glad
        sta glad0
        lda gl                  ; gyrow wants it less 1
        sta gl0
        bne +
        dec gl + 1
+       dec gl0
        lda gl + 1
        sta gl0 + 1
        lda gqh                 ; the bend by lines: its level
        ldx ga
        ldy gfr,x
        jsr gmulr
        tay
        lda gparl,y
        sta gu1 + 1
        sta gu2 + 1
        sta gd1 + 1
        sta gd2 + 1
        lda gparh,y
        sta gu1 + 2
        sta gu2 + 2
        sta gd1 + 2
        sta gd2 + 2
        ; the lines: cos (j + 1 / 2), from the middle up and down (gcos: less 1, 256 at most: added
        ; with the carry set)
        ldx ga
        lda gcos,x
        sta gcl + 1
        sta gcl2 + 1
        lsr a
        adc #128
        sta gn
        ldx gbase
        stx gdn
        bcc +
        inx
        dec gdn
+       stx gup
        ldx #0
        ldy #51
        bit gsp
        bmi gsn1
        ; P >= 0: + h - r, - h - r (the carry stays set: nothing goes below 0)
-       lda gup
        sec
gu1     sbc gparr,x
        sta gurow,y
        lda gdn
gd1     sbc gparr,x
        sta gurow + 52,x
        lda gn
gcl     adc #0
        sta gn
        bcc +
        inc gup
        dec gdn
+       inx
        dey
        bpl -
        rts
gsn1                            ; P < 0: + h + r, - h + r (nor over 255)
-       lda gup
        clc
gu2     adc gparr,x
        sta gurow,y
        lda gdn
gd2     adc gparr,x
        sta gurow + 52,x
        lda gn
        sec
gcl2    adc #0
        sta gn
        bcc +
        inc gup
        dec gdn
+       inx
        dey
        bpl -
        rts
; gneg: the word at X negated
gneg    lda #0
        sec
        sbc 0,x
        sta 0,x
        lda #0
        sbc 1,x
        sta 1,x
        rts

; gyrow: cell row X: its columns' pointers. gl is the slope L - 1, and the carry stays set from
; column to column
GBO     = 31                    ; what makes the bend's offsets positive
gyrow
        ; bit without a turn of the bend: the first row's pages do for all, and its offsets
gw_e    jmp gw_nw
        txa
        beq gw_nw
        .for b := 0, b < 13, b += 1
        lda gph + b
        sta gpp + 2 * b + 1
        .endfor
        jmp gw_l
gw_nw   lda gl                  ; the slope: (L + 32) >> 6, + 128: Y
        sec
        adc #32
        sta gt
        lda gl + 1
        adc #0
        asl gt
        rol a
        asl gt
        rol a
        eor #$80
        tay                     ; the middle column: no offset
        lda gpgt,y
        sta gpp + 13
        lda #GUO
        sta gpp + 12
        sec
        ; column 6 + m: n - b, 6 - m: - n - b, both + GUO, n = (m L + 128) >> 8 (gyset wrote the
        ; operands: the tables by the slope less or plus the bend's, b's)
gwm     .for m := 1, m < 7, m += 1
        .if m == 1
        lda #128
        .else
        lda gn
        .endif
        adc gl
        sta gn
        .if m == 1
        lda #GUO + GBO
        .else
        lda gn + 1
        .endif
        adc gl + 1
        sta gn + 1
        .if m == 1
gw_1    = * + 1                 ; the operands' instructions
gw_2    = gw_1 + 2 + 2 + 2
gw_3    = gw_2 + 2 + 2
gw_4    = gw_3 + 3 + 2
        .endif
        sec
        sbc #0
        sta gpp + 2 * (6 + m)
        eor #$ff
        adc #0
        sta gpp + 2 * (6 - m)
        lda gpgt,y
        sta gpp + 2 * (6 + m) + 1
        lda gpgt,y
        sta gpp + 2 * (6 - m) + 1
        .endfor
GWS     = (* - gwm) / 6
gw_x    jmp gw_l
        ldx #12                 ; no turn: the pages for the next rows
        ldy #24
-       lda gpp + 1,y
        sta gph,x
        dey
        dey
        dex
        bpl -
gw_l    lda glad + 1            ; the ladder's cells' tables: two on
        asl a
        tax
        .for c := -GLADW, c <= GLADW, c += 1
        lda gpp + 1 + 2 * c,x
        ora #2
        sta gpp + 1 + 2 * c,x
        .endfor
gw_add  lda gl                  ; the next cell row's
        clc
        adc gg
        sta gl
        lda gl + 1
        adc gg + 1
        sta gl + 1
        lda glad
        clc
        adc gla
        sta glad
        lda glad + 1
        adc gla + 1
        sta glad + 1
        rts
        .if !GM40X              ; else with the exit's: host.s
gmul40l .byte <(SCREEN + 40 * (GROW + 2 + range(13)) + GCOL + 1)
        .endif

        .send gyb

        .section gyr
; gw_st: the first row's slope and ladder
gw_st   lda gl0
        sta gl
        lda gl0 + 1
        sta gl + 1
        lda glad0
        sta glad
        lda glad0 + 1
        sta glad + 1
        rts
; gw_tab: makes the next pair of them; C = 0: they are all there
gw_tab  ldx gw_n
-       lda gval,x
        beq +
        inx
        inx
        stx gw_n
        txa
        sec
        sbc #2
        cmp gw_y
        bcc -
        beq -
        clc
        rts
+       txa
        jsr gmake
        sec
        rts
        .send gyr
        .section gup            ; under the KERNAL
; gw_need: the slopes of the ball: from its first row's to its last one's, a row's at its two ends:
; gw_n the next table that may have to be made for them, gw_y the last
gw_need jsr gw_st
        ldx #0
        jsr gyrow
        jsr gw_ends
        sta gw_n
        sty gw_y
        ldx #11                 ; gyrow went on to the next
-       jsr gw_add
        dex
        bne -
        ldx #1                  ; without a turn: the same
        jsr gyrow
        jsr gw_ends
        cmp gw_n
        bcs +
        sta gw_n
+       cpy gw_y
        bcc +
        sty gw_y
        clc
+       rts
gw_ends lda gpp + 1             ; its pages, without the ladder's bit: A the least, Y the greatest
        and #$3c
        tay
        lda gpp + 25
        and #$3c
        sty gt
        cmp gt
        bcs +
        tay                     ; swapped
        lda gt
        sty gt
+       tay
        lda gt
        rts
        .send gup
        .section gyc
        .include "gyrotab.inc"
        .send gyc
        .section gyd
; gyspr: the fight's sprites (gunsight.s), the pointer, the slip ball, the lamp, the tube's colours
gyspr
        .if GLIDE
        lda #0
        sta glon                ; the interrupt keeps off them
        .endif
        jsr gu_spr
        ldy glook
        lda gtub,y
        ldx #6
-       sta SCREEN + 40 * (GROW + 15) + GCOL + 4,x
        sta SCREEN + 40 * (GROW + 16) + GCOL + 4,x
        dex
        bpl -
        lda #2 << 4 | 10
        ldx gpress
        cpx #3
        bcc +
        lda #10 << 4 | 1
+       sta SCREEN + 40 * (GROW + 16) + GCOL + 2
        sta SCREEN + 40 * (GROW + 16) + GCOL + 3
        sta SCREEN + 40 * (GROW + 17) + GCOL + 2
        sta SCREEN + 40 * (GROW + 17) + GCOL + 3
        lda gtx                 ; the pointer: its image: 4 -+ (t + 4) / 9
        bpl +
        eor #$ff
        clc
        adc #1
+       tax
        clc
        adc #4
        ldy #255
-       iny
        sec
        sbc #9
        bcs -
        sty gt
        lda #4
        bit gtx
        bmi +
        clc
        adc gt
        bcc ++                  ; always
+       sec
        sbc gt
+       cmp gpnow
        beq gp_ok
        sta gpnow
        stx gend
        tay                     ; * 22
        lda gpiml,y
        sta gp
        lda gpimh,y
        sta gp + 1
        ldy #0
        ldx #0
-       lda (gp),y
        sta $0240,x
        iny
        lda (gp),y
        sta $0241,x
        iny
        lda #0
        sta $0242,x
        inx
        inx
        inx
        cpx #33
        bne -
        lda #0
-       sta $0240,x
        inx
        cpx #63
        bne -
        ldx gend
gp_ok   stx gend                ; its place: 43 from the centre
        lda gcos,x
        ldy #GPR
        jsr gmulr
        sta gt
        lda #GCY - 5 + 50
        sec
        sbc gt
        sta $d005
        ldx gend
        lda gsin,x
        ldy #GPR
        jsr gmulr
        bit gtx
        bmi +
        eor #$ff                ; - t's
        clc
        adc #1
+       sta gt
        ldy #0
        ora #0
        bpl +
        dey
+       lda #<(GCX - 6 + 24)
        clc
        adc gt
        sta $d004
        tya
        adc #>(GCX - 6 + 24)
        sta ga                  ; its ninth bit
        lda gslip               ; the ball
        sta gt
        ldy #0
        ora #0
        bpl +
        dey
        eor #$ff
        clc
        adc #1
+       ldx #8 * (GROW + 16) + 2 - 4 + 50
        cmp #9
        bcc +
        dex
        cmp #16
        bcc +
        dex
+       stx $d00f
        lda #<(GCX - 4 + 24)
        clc
        adc gt
        sta $d00e
        tya
        adc #>(GCX - 4 + 24)
        ; the ninth bits: the ball's, the pointer's, the fight's and the sight's
        lsr a
        ror a
        ldy ga
        beq +
        ora #%00000100
+       ora umsb
        tax
        lda uen                 ; what goes off first, what comes on last
        and $d015
        sta $d015
        stx $d010
        lda uexpy
        sta $d017
        lda uexp
        sta $d01d
        lda uen
        sta $d015
        lda uhurt               ; hit: the border too, from the lower one on
        beq +
        lda #2
+       sta ubrd
        .if GLIDE
        jmp gl_on
        .else
        rts
        .endif
gpiml   .byte <(gpim + 22 * range(9))
gpimh   .byte >(gpim + 22 * range(9))
        .include "gyroband.inc"

        .send gyd

        .virtual gvars          ; the variables (gy_init sets what needs it)
gtx     .byte ?
gtz     .byte ?
gpress  .byte ?
gslip   .byte ?
glook   .byte ?
gotx    .byte ?                 ; the last picture's
gotz    .byte ?
gnewc   .byte ?                 ; 1: a new look, not drawn yet
gbp     .byte ?                 ; the ball that waits for the beam (gbtry)
gblook  .byte ?                 ; its look, if that is new
gl0     .word ?                 ; gl, glad for the first row
glad0   .word ?
gnext   .byte ?                 ; the first table that may not be made yet
gpnow   .byte ?
gw_n    .byte ?
gw_y    .byte ?
        ; the last state (gbp) that may stay for the next picture: 1; 0 after a ball was left out
gblim   .byte ?
gm_y    .byte ?
gval    .fill GPAGES            ; 1: the table is made
grest   .byte ?                 ; host.s's: whether this picture draws the ball
        .if GLIDE               ; the fight's sprites between two pictures (gunsight.s gl_way)
glon    .byte ?                 ; 1: they move (0 while a picture's places are written)
gle     .byte ?                 ; the frames since the fight's last step
glw     .fill 2                 ; the UFO's way: across, down, 32nds a frame
gldist  .byte ?                 ; its distance from the glass's middle
glm     .byte ?
glxf    .fill 2                 ; by sprite: its place, 16.8 across, 8.8 down
glxl    .fill 2
glxh    .fill 2
glyf    .fill 2
glyl    .fill 2
glvxl   .fill 2                 ; its way a frame
glvxh   .fill 2
glvxs   .fill 2
glvyl   .fill 2
glvyh   .fill 2
        .endif
gvars_end
        .endvirtual
