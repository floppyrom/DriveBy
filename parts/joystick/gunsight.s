; parts/joystick/gunsight.s - the fight on the gyro's glass (gunsight.py: the exact model, the
; pictures, the tables). Once a picture host.s has gu_step move the UFO by the stick's tilt and see
; to the weapon; with the ball's drawing (gyro.s gyspr) gu_spr puts the fight's two sprites there: 1
; the UFO or its blast, 0 before it the shot, the missile's box, the blast's heart; the missile's
; big blast takes the sight's sprites 3, 4, 5 too. A weapon goes with the look (glook: 0 the gun, 1
; the laser, 2 the missile). With nobody at the stick gu_pilot flies.
;
; In: gtx, gtz (the tilt), glook, joy, un (the picture's steps of two PAL frames). Sections: guc and
; gum the code, its tables, the pictures; gus more pictures, under BASIC, gup under the KERNAL; gyi
; what runs once.

; zero page
ux      = $30                   ; 2: the UFO's place from the nose, 8.8: right,
uy      = ux + 2                ; 2: down
uv      = ux + 4                ; its way a step, 64ths; (uv + 2: down)
utm     = ux + 5                ; steps to the move's next line
udist   = ux + 7                ; steps it has come nearer
; the shot: 0 none (the gun: 1; the laser: steps left; the missile: steps on its way)
ushot   = $38
uhold   = $39                   ; the lock's steps
uhit    = $3a                   ; the steps on the UFO
uten    = $3b                   ; the UFOs shot down, two digits
uone    = $3c
ucnt    = $3d                   ; the pictures
uph     = $3e                   ; the tracers' phase
ufire   = $3f                   ; fire at this picture, whether it was pressed now
upr     = $40
ublow   = $41                   ; 0: a UFO is there; else the steps since the hit
urnd    = $42                   ; 4: u_rnd's
usx     = $46                   ; its place on the glass from the middle: right, down (signed)
usy     = $47
unear   = $48                   ; its picture: 0 near .. 2 far
useen   = $49                   ; 1: on the glass
uon     = $4a                   ; 1: in the sight
un      = $4b
ud      = $4c                   ; 2
usin    = $4e
ucos    = $4f
uw      = $50                   ; 3
urow    = $53
ugone   = $54                   ; a picture's quarters that are gone,
ufst    = $55                   ; from this line on
; the sprites' bits: on, twice as wide, over 255 (uexpy: twice as high)
uen     = $56
uexp    = $57
umsb    = $58
uspr    = $59
udx     = $5a                   ; a sprite's place from the glass's middle
udy     = $5b
ucol    = $5c
uexpy   = $5d
uwas    = $5e                   ; 2: the pictures in their blocks (over 127: not one to keep)
; the text row's: a text for a while (0: none), since when; the one shown
umsg    = $02
umst    = $03
tseen   = $04
uscl    = $05                   ; the script's line
umir    = $06
uhole   = $07                   ; the last random byte that made holes
uline   = $0c                   ; the move's next line in umvt
uturn   = $0d                   ; bit 0: left for right, 1: up for down
ulev    = $0e                   ; 0 .. 3: how good they are by now
uaim    = $0f                   ; the UFO shoots with this move
ubolt   = $6b                   ; its bolt's steps, from where it came,
ubx     = $26
uby     = $27
uhurt   = $6c                   ; steps left of a hit's red
uax     = $28                   ; where u_at puts a picture
uay     = $29
uhalo   = $2a                   ; not 0: the big blast is in the sight's sprites
MSGGUN  = 4                     ; host.s: the three weapons' texts, the one that counts
MSGHIT  = 7
MSGHURT = 8
USL     = 64 * GBLK3            ; the sight's halves, its edge's
USR     = 64 * GBLK4
UEL     = 64 * GBLK5
UER     = 64 * GBLK6
USHB    = 64 * GBLK0            ; the shot's block, the UFO's
USAUC   = 64 * GBLK1

        .section gyi
; gu_init: no UFO yet; the first weapon with gy_look
gu_init ldx #$2f
        lda #0
-       sta ux,x
        dex
        bpl -
        ldx #63                 ; the pointer's block: gu_sight leans on its end
-       sta 64 * GBLK2,x
        dex
        bpl -
        sta umsg
        sta tseen
        sta uhole
        sta uturn
        sta ubolt
        sta uhurt
        sta uhalo
        lda #UMVEND
        sta uline
        lda #UNEXT - 1
        sta ublow
        ldx #3
-       lda ui_rnd,x
        sta urnd,x
        dex
        bpl -
        stx uwas
        stx uwas + 1
        rts
ui_rnd  .byte $5a, $33, $c7, 0
        .send gyi

        .section gum
; gu_next: the next weapon and its look
gu_next ldx glook
        inx
        cpx #GLOOKS
        bcc +
        ldx #0
+       stx glook
        txa
        clc
        adc #MSGGUN             ; what it does: the text row
        jsr gu_say
        jsr u_clear
        jmp gy_look

; gu_pilot: nobody at the stick: A the bits of joy that bring the UFO into the sight, and fire
gu_pilot
        lda ublow
        beq +
        lda #0
        rts
+       lda tx                  ; where it will be: the stick takes a while
        cmp #$80
        ror a
        sta ud
        lda ux + 1
        sec
        sbc ud
        ldx #0
        cmp #0
        bmi +
        cmp #5
        bcc ++
        ldx #8                  ; right
        bne ++
+       cmp #<-4
        bcs +
        ldx #4                  ; left
+       stx ud + 1
        lda tz
        cmp #$80
        ror a
        sta ud
        lda uy + 1
        sec
        sbc ud
        bmi +
        cmp #4
        bcc up_fire
        inc ud + 1              ; the nose down
        bne up_fire
+       cmp #<-3
        bcs up_fire
        inc ud + 1              ; and up
        inc ud + 1
up_fire lda ubolt               ; its bolt comes: out of the way (the UFO's side is in bit 7)
        cmp #9
        bcc up_aim
        jsr u_flat
        bcs up_aim
        lda tx
        cmp #$80
        ror a
        sta ud
        lda ux + 1
        sec
        sbc ud
        asl a
        lda #4
        bcc +
        asl a
+       sta ud + 1
up_aim  ldx glook
        cpx #2
        bne +
        lda uhold               ; the missile: once the box has closed,
        cmp #ULOCK
        bcc up_no
        bcs up_one
        ; the others: with the UFO in the sight; the gun as long as it is, and at its bolt
+       lda uon
        bne +
        txa
        bne up_no
        lda ubolt
        cmp #5
        bcc up_no
+       txa
        beq up_yes
up_one  lda ufire               ; the rest a press each
        bne up_no
up_yes  lda #$10
        ora ud + 1
        rts
up_no   lda ud + 1
        rts

; u_ways: some way round for a move, by the random byte in ud
u_ways  lda ud
        lsr a
        lsr a
        lsr a
        and #3
        sta uturn
        rts
; u_dart: it darts off
u_dart  jsr u_ways
        lda #UDART
        sta uline
        lda #0
        sta utm
        rts
; u_fast: A, signed, and an eighth of it more for each of ulev (Y kept)
u_fast  sta uw
        cmp #$80
        ror a
        cmp #$80
        ror a
        cmp #$80
        ror a
        sta uw + 1
        lda uw
        ldx ulev
        beq +
-       clc
        adc uw + 1
        dex
        bne -
+       rts
        .if GLIDE
; The fight's two sprites go on between two pictures, a PAL frame at a time (gl_add, gl_put: the
; interrupt): the UFO, its blast and the missile's box as gu_step would move them with this tilt,
; the bolt and the missile on their way. Each has its way a frame (glv..: 8.8) and its place (glx.,
; gly.); gl_set leaves there how far it has come since the fight's last step, u_reg adds where it
; was then. gl_way: before a picture's: the frames since that step; the UFO's way
gl_way  lda ticks
        sec
        sbc gclk
        cmp #16
        bcc +
        lda #16
+       sta gle
        lda uv                  ; 32nds: (4 uv - 9 gtx) / 16, (4 uv - 8 gtz) / 16
        cmp #$80
        ror a
        sta ud
        lda gtx
        ldx #3
-       cmp #$80
        ror a
        dex
        bne -
        clc
        adc gtx
        sta ud + 1
        lda ud
        sec
        sbc ud + 1
        cmp #$80
        ror a
        tax
        lda uv + 2
        cmp #$80
        ror a
        sec
        sbc gtz
        cmp #$80
        ror a
        jsr u_turn              ; on the glass
        ; near the rim it stays rather than go over it; so it does at the end of the laser's beam,
        ; and
        ldy gldist
        cpy #UGLIM              ; the big blast, of five sprites
        bcs gw_no
        ldy glook
        beq gw_go
        dey
        bne +
        ldy ushot
        jmp ++
+       ldy ublow
+       beq gw_go
gw_no   lda #0
        tax
gw_go   stx glw
        sta glw + 1
        ldy #0                  ; sprite 0 stays, but for gl_ufo, gl_bolt, gl_miss
        sty ud
        sty ud + 1
        jsr gl_set
        ldy #1
        bne +
; gl_ufo: sprite 0 goes as the UFO
gl_ufo  ldy #0
+       lda glw
        sta ud
        lda glw + 1
        sta ud + 1
; gl_set: sprite Y's way: ud across, ud + 1 down, 32nds
gl_set  lda ud + 1
        jsr gl_8
        sta glvyh,y
        lda uw
        sta glvyl,y
        lda ud
        jsr gl_8
        sta glvxh,y
        txa
        sta glvxs,y
        lda uw
        sta glvxl,y
gl_ahd  lda #$80                ; and that gle times
        sta glxf,y
        sta glyf,y
        lda #0
        sta glxl,y
        sta glxh,y
        sta glyl,y
        ldx gle
        beq +
-       jsr gl_a1
        dex
        bne -
+       rts
; gl_bolt: sprite 0 is the bolt: 14 / 256 of the way from where it came a step, and a line down
gl_bolt lda uby
        jsr gl_m7
        lda ud
        clc
        adc #$80
        sta glvyl
        lda ud + 1
        adc #0
        sta glvyh
        lda ubx
        jsr gl_m7
        jmp gl_x0
; gl_miss: the missile: 10 / 256 of the way to the UFO a step
gl_miss lda usy
        sec
        sbc #34
        jsr gl_5
        sta glvyh
        lda ud
        sta glvyl
        lda usx
        jsr gl_5
gl_x0   lda ud
        sta glvxl
        lda ud + 1
        sta glvxh
        asl a
        lda #0
        bcc +
        lda #255
+       sta glvxs
        jmp gl_ahd              ; Y = 0
; gl_on: after a picture's: the frames it took itself; then the interrupt goes on
gl_on   jsr gl_w2
        sei
        lda ticks
        sec
        sbc gclk
        cmp gle
        beq +
        cli
        lda gle
        cmp #16
        bcs +
        jsr gl_add
        inc gle
        bne gl_on               ; always
+       jsr gl_put
        inc glon
        cli
        rts
; gl_m7: ud = - 7 A; gl_5: ud = 5 A, A its high byte (Y = 0)
gl_m7   sta uw
        jsr u_x8                ; Y = 0
        lda uw
        bpl +
        dey
+       sec
        sbc ud
        sta ud
        tya
        sbc ud + 1
        sta ud + 1
        ldy #0
        rts
gl_5    ldy #0
        sta uw
        sta ud
        ora #0
        bpl +
        dey
+       sty ud + 1
        asl ud
        rol ud + 1
        asl ud
        rol ud + 1
        clc
        adc ud
        sta ud
        tya
        adc ud + 1
        sta ud + 1
        ldy #0
        rts
; gl_put: their places into the VIC (X, Y kept)
gl_put  lda glxl
        sta $d000
        lda glyl
        sta $d001
        lda glxl + 1
        sta $d002
        lda glyl + 1
        sta $d003
        lda glxh + 1
        lsr a
        lda glxh
        and #1
        bcc +
        ora #2
+       sta glm
        lda $d010
        and #%11111100
        ora glm
        sta $d010
        rts
UGLIM   = 33
        .endif
        .send gum
        .section gyb
        .if GLIDE
; gl_add: both a frame on; gl_a1: sprite Y (X kept)
gl_add  ldy #1
        jsr gl_a1
        dey
gl_a1   clc
        lda glxf,y
        adc glvxl,y
        sta glxf,y
        lda glxl,y
        adc glvxh,y
        sta glxl,y
        lda glxh,y
        adc glvxs,y
        sta glxh,y
        clc
        lda glyf,y
        adc glvyl,y
        sta glyf,y
        lda glyl,y
        adc glvyh,y
        sta glyl,y
        rts
; gl_8: A:uw = 8 A, X its sign
gl_8    ldx #0
        cmp #$80
        bcc +
        dex
+       stx uw + 1
        asl a
        rol uw + 1
        asl a
        rol uw + 1
        asl a
        rol uw + 1
        sta uw
        lda uw + 1
        rts
        .endif
; u_flat: C = 0: the jet flies straight
u_flat  lda gtx
        jsr u_abs
        cmp #USTEADY
        bcs +
        lda gtz
        jsr u_abs
        cmp #USTEADY
+       rts
        .send gyb
        .section gum
; u_rnd: A = the next random byte (X, Y kept)
u_rnd   inc urnd + 3
        lda urnd
        eor urnd + 2
        eor urnd + 3
        sta urnd
        clc
        adc urnd + 1
        sta urnd + 1
        lsr a
        clc
        adc urnd + 2
        eor urnd
        sta urnd + 2
        rts

; u_abs: |A|
u_abs   ora #0
        bmi u_neg
        rts
; u_sm: A * Y, A signed, over 256, rounded
u_sm    cmp #$80
        bcc +
        eor #$ff
        adc #0
        jsr gmulr
u_neg   eor #$ff
        clc
        adc #1
        rts
+       jmp gmulr

; u_turn: X, A = X to the right, A down, both turned by the roll (usin, ucos)
u_turn  sta uw + 1
        stx uw
        txa
        ldy ucos
        jsr u_sm
        sta uw + 2
        lda uw + 1
        ldy usin
        jsr u_sm
        bit gtx
        bpl +
        jsr u_neg
+       clc
        adc uw + 2
        pha
        lda uw + 1
        ldy ucos
        jsr u_sm
        sta uw + 2
        lda uw
        ldy usin
        jsr u_sm
        bit gtx
        bmi +
        jsr u_neg
+       clc
        adc uw + 2
        sta uw + 2
        pla
        tax
        lda uw + 2
        rts

        .send gum
        .section guc
; gu_step: a picture
gu_step inc ucnt
        ldx #0
        lda joy
        and #$10
        beq +
        ldy ufire
        bne +
        inx
+       sta ufire
        lda ftap                ; or let go and pressed again since the last picture: host.s
        beq +
        ldx #1
+       stx upr
        lda gtx                 ; the UFO's way across: its own less 9 tilts
        jsr u_x8
        ldy #0
        lda gtx
        bpl +
        dey
+       clc
        adc ud
        sta ud
        tya
        adc ud + 1
        sta ud + 1
        ldx #0
        jsr u_move
        lda gtz                 ; and down: less 8
        jsr u_x8
        ldx #2
        jsr u_move
        lda uten                ; how good they are
        cmp #1
        lda #3
        bcs +
        lda uone
        lsr a
        lsr a
+       sta ulev
        lda #0
        sta uaim
        lda utm                 ; the move's next line
        sec
        sbc un
        sta utm
        bpl um_same
        ldy uline
        lda umvt,y
        bne +
        jsr u_rnd               ; the next move, some way round
        sta ud
        and #7
        tax
        lda umvs,x
        sta uline
        ldx ulev
        lda ud
        cmp u_aims,x
        rol uaim                ; 1: it does not shoot
        jsr u_ways
        lda uaim
        eor #1
        sta uaim
        ldy uline
+       lda umvt,y
        clc
        adc utm
        sta utm
        lda umvt + 1,y
        jsr u_fast
        lsr uturn
        php
        bcc +
        jsr u_neg
+       sta uv
        lda umvt + 2,y
        jsr u_fast
        lsr uturn
        php
        bcc +
        jsr u_neg
+       sta uv + 2
        plp                     ; uturn's two bits back
        rol uturn
        plp
        rol uturn
        iny
        iny
        iny
        sty uline
um_same
        ldx #2                  ; not off the glass
-       lda ux + 1,x
        bmi +
        cmp u_rim,x
        bcc ++
        ldy uv,x
        bmi ++
        bpl um_turn
+       cmp u_rim + 1,x
        bcs +
        ldy uv,x
        bpl +
um_turn lda #0
        sec
        sbc uv,x
        sta uv,x
        lda uturn
        eor u_side,x
        sta uturn
+       dex
        dex
        bpl -
        lda udist               ; nearer
        clc
        adc un
        cmp #UDISTM + 1
        bcc +
        lda #UDISTM
+       sta udist
        ldx #0
        cmp #UNEARD
        bcs +
        inx
        cmp #UMIDD
        bcs +
        inx
+       stx unear
        lda gtx                 ; to the glass: turned by the roll
        bpl +
        jsr u_neg
+       tax
        lda gsin,x
        sta usin
        lda gcos,x
        sta ucos
        ldx ux + 1
        lda uy + 1
        jsr u_turn
        stx usx
        sta usy
        ora #0
        bpl +                   ; on it: the longer way and half the shorter
        jsr u_neg
+       sta ud + 1
        lda usx
        bpl +
        jsr u_neg
+       sta ud
        cmp ud + 1
        bcs +
        lsr a
        clc
        adc ud + 1
        bcc ++                  ; always
+       lda ud + 1
        lsr a
        clc
        adc ud
+
        .if GLIDE
        sta gldist              ; how far from the middle
        .endif
        ; within 40 (C = 0), or 44 while it is there: it would come and go when it flies along the
        ; rim
        eor #127
        ldx useen
        beq +
        adc #4
+       cmp #127 - 40
        ldx #0
        txa
        rol a
        sta useen
        beq +                   ; in the sight, and not too far (X)
        lda ublow
        bne +
        lda unear
        lsr a
        bne +
        ldy glook
        lda ud
        cmp ureach,y
        bcs +
        lda ud + 1
        cmp ureacy,y
        bcs +
        inx
+       ldy uon
        stx uon
        txa
        beq um_go
        tya
        bne um_go
        jsr u_rnd               ; caught: it may dart off
        sta ud
        and #7
        cmp ulev
        beq +
        bcs um_go
+       jsr u_dart
um_go   lda uhurt
        sec
        sbc un
        bcs +
        lda #0
+       sta uhurt
        lda ublow
        beq u_there
        clc                     ; after a hit: the next UFO from the left or the right
        adc un
        sta ublow
        cmp #UNEXT
        bcs +
        rts
+       jsr u_rnd
        lsr a
        tay
        lda #URIM
        bcs +
        lda #256 - URIM
+       sta ux + 1
        tya
        and #63
        sec
        sbc #32
        sta uy + 1
        lda #0
        sta ux
        sta uy
        sta udist
        sta ublow
        sta utm
        sta useen
        sta uon
        lda aidle               ; nobody at the stick: with the next weapon
        cmp #AUTOWAIT
        bcc u_out
        jmp gu_next

u_there lda ubolt               ; its bolt: shot down, or there
        beq u_nobolt
        ldx ushot
        beq +
        lda #0
        beq u_bolt
+       clc
        adc un
        cmp #UBOLTM
        bcc u_bolt
        jsr u_flat
        bcs +
        lda #MSGHURT
        jsr gu_say
        lda #UHURTM
        sta uhurt
        lda #0
        sta uhold
        sta uhit
+       lda #0
u_bolt  sta ubolt
        jmp u_arm
u_nobolt
        lda uaim
        and useen
        beq u_arm
        lda unear
        lsr a
        ora ushot
        bne u_arm
        lda #1
        sta ubolt
        lda usx
        sta ubx
        lda usy
        sta uby
u_arm   ldx glook
        beq u_gun
        dex
        beq u_las
        lda ushot               ; the missile: on its way
        beq +
        clc
        adc un
        sta ushot
        cmp #UFLIGHT
        bcs u_kill
u_out   rts
+       lda uhold               ; or its lock: it takes a while on the UFO, and goes as fast
        ldx uon
        beq +
        clc
        adc un
        cmp #ULOCKM + 1
        bcc ++
        lda #ULOCKM
        bne ++
+       sec
        sbc un
        bcs +
        lda #0
+       sta uhold
        cmp #ULOCK
        bcc u_out
        lda upr
        beq u_out
        sta ushot               ; it runs from the missile
        jsr u_rnd
        sta ud
        jmp u_dart
u_gun   ldx #0
        lda ufire
        beq +
        inx
+       stx ushot
        ldx #UHITS
        bne u_hot
u_las   ldx #UHEAT              ; the laser: a press is a beam, or the one that is on as long again
        ldy ushot
        lda upr
        beq +
        lda #UBEAM
        bne ++
+       tya
        sec
        sbc un
        bcs +
        lda #0
+       sta ushot
        cmp #0
        bne +
        sta uhit
+       tya                     ; it heats from the next picture on
        beq u_out
; the shot is on the UFO, X steps do
u_hot   stx ud
        lda ushot
        beq u_out
        lda uon
        beq u_out
        lda uhit
        clc
        adc un
        sta uhit
        cmp ud
        bcc u_out
u_kill  lda #1
        sta ublow
        inc uone
        lda uone
        cmp #10
        bcc +
        lda #0
        sta uone
        ldx uten
        inx
        cpx #10
        bcc ++
        tax
        beq ++
+       ldx uten
+       stx uten
        lda #MSGHIT
        jsr gu_say
        lda #0
        sta ubolt
u_clear lda #0
        sta ushot
        sta uhold
        sta uhit
        rts

; gu_say: text A into the text row, for a while (host.s texts)
gu_say  sta umsg
        lda ticks
        sta umst
        lda #255
        sta tseen
        rts

; u_x8: ud = 8 A, A signed
u_x8    ldy #0
        sta ud
        ora #0
        bpl +
        dey
+       sty ud + 1
        ldy #3
-       asl ud
        rol ud + 1
        dey
        bne -
        rts

; u_move: the UFO's place along X (0 across, 2 down): un times 4 of its own way less ud; not further
; off than UFAR
u_move  ldy #0
        lda uv,x
        bpl +
        dey
+       sty uw
        asl a
        rol uw
        asl a
        rol uw
        sec
        sbc ud
        sta ud
        lda uw
        sbc ud + 1
        sta ud + 1
        ldy un
        beq um_x
-       lda ux,x
        clc
        adc ud
        sta ux,x
        lda ux + 1,x
        adc ud + 1
        sta ux + 1,x
        bmi +
        cmp #UFAR + 1
        bcc um_k
        lda #UFAR
        sta ux + 1,x
        lda #255
        bne um_s
+       cmp #256 - UFAR
        bcs um_k
        lda #256 - UFAR
        sta ux + 1,x
        lda #0
um_s    sta ux,x
um_k    dey
        bne -
um_x
u_ret   rts
u_rim   .byte URIM, 256 - URIM, URIMY, 256 - URIMY
u_side  .byte 1, 0, 2
u_aims  .byte 128, 160, 192, 224

; gu_spr: the two sprites (gyro.s gyspr writes the bits all eight share: uen, uexp, umsb)
us_none lda uhalo               ; the big blast is over: the sight again
        beq u_ret
        jmp gu_sight
gu_spr  lda #%11111100
        sta uen
        .if GLIDE
        jsr gl_way
        .endif
        lda #%01010000          ; the sight's right halves
        sta umsb
        lda #0
        sta uexp
        sta uexpy
        sta ugone
        lda usx
        sta uax
        lda usy
        sta uay
        ldx glook
        lda ublow
        beq us_fly
        lda useen
        beq us_none
        ldy uscr,x              ; the blast: the script's line for these steps
        dey
-       iny
        lda ublow
        cmp usct,y
        bcs -
        ldx usci,y
        bmi us_none
        sty uscl
        lda uscf,y
        sta ugone
        lda uscc,y
        and #15
        sta ucol
        cpx #UBIG
        bne +
        jmp us_big
+       txa
        bne +
        ldx unear               ; SHIP: as big as it was
+       ldy #1
        jsr u_at
us_hrt
        .if GLIDE
        jsr gl_ufo
        .endif
        ldy uscl
        ldx usco,y
        bmi us_none
        lda uscc,y
        lsr a
        lsr a
        lsr a
        lsr a
        sta ucol
        ldy #0
; u_at: picture X into sprite Y at uax, uay
u_at    sty uspr
        lda uax
        sec
        sbc uimx,x
        sta udx
        lda uay
        sec
        sbc uimy,x
        sta udy
        jsr u_pic
        jmp u_reg
us_fly  jsr us_none
        ldx glook
        lda useen
        beq us_shot
        lda ushcol,x
        cpx #1
        bne +
        ldy uhit                ; in the laser's beam it glows
        beq +
        jsr u_blink
        and #7
+       sta ucol
        ldx unear
        ldy #1
        jsr u_at
us_shot lda #0
        sta uspr
        ldx glook
        beq us_gun
        dex
        bne +
        jmp us_las
+       jmp us_mis
us_out  rts
; u_blink: A = 1 or 15, a picture each
u_blink lda ucnt
        lsr a
        lda #15
        bcs +
        lda #1
+       rts

; the UFO's bolt: from where it was to the middle, bigger and bigger
us_bolt lda ubolt
        beq us_out
        .if GLIDE
        jsr gl_bolt
        lda ubolt
        .endif
        asl a                   ; 255 - 14 steps
        sta ud
        asl a
        asl a
        asl a
        sec
        sbc ud
        eor #$ff
        tay
        lda ubx
        jsr u_sm
        sta uax
        lda uby
        jsr u_sm
        clc
        adc ubolt
        sta uay
        lda ucnt
        lsr a
        lda #7
        bcs +
        lda #10
+       sta ucol
        ldx #USPARK
        lda ubolt
        cmp #5
        bcc +
        inc ugone               ; ablaze
        ldx #UBLAST
        cmp #10
        bcc +
        inx
+       ldy #0
        jmp u_at

; the gun: the tracers, two pixels a picture
us_gun  lda ushot
        beq us_bolt
        lda uph
        clc
        adc #2
        cmp #5
        bcc +
        sbc #5
+       sta uph
        tax
        ldy #0
-       .rept 3
        lda #0
        cpx #3
        bcs +
        lda utr,y
+       sta USHB,y
        iny
        .endrept
        dex
        bpl +
        ldx #4
+       cpy #63
        bne -
        inc uexp                ; twice as wide too
        lda #7
        ldx #<-24
        ldy #2
us_high sta ucol                ; twice as high, from the middle down
        stx udx
        sty udy
        inc uexpy
        lda #$80
        sta uwas                ; its block: not one to keep
        jmp u_reg

; the laser: a beam from the nose, its far end on the UFO: drawn as it leans to the right, or that
; mirrored
us_las  lda ushot
        bne +
        jmp us_bolt
+       lda #0
        ldy #2
        ldx uon
        beq +
        lda usy
        clc
        adc #2
        tay
        lda usx
+       sty uw + 2
        sta uw
        ora #0
        bpl +
        jsr u_neg
+       asl a                   ; 12 times as much a line, 256ths
        asl a
        sta ud
        asl a
        adc ud
        sta ud
        lda #128
        sta ud + 1
        ldx #0
        ldy #60
ul_line lda #%11111100          ; six pixels, then four, then two
        cpy #42
        bcs +
        lda #%01111000
        cpy #18
        bcs +
        lda #%00110000
+       sta uax
        lda #0
        sta uay
        stx uw + 1
        cpx #0
        beq +
-       lsr uax
        ror uay
        dex
        bne -
+       bit uw
        bmi +
        sta USHB,y
        lda uax
        sta USHB + 1,y
        lda uay
        sta USHB + 2,y
        jmp ++
+       sta USHB + 2,y
        lda uax
        jsr u_mir
        sta USHB + 1,y
        lda uay
        jsr u_mir
        sta USHB,y
+       ldx uw + 1
        lda ud + 1
        clc
        adc ud
        sta ud + 1
        bcc +
        inx
+       dey
        dey
        dey
        bpl ul_line
        jsr u_blink
        and #3
        eor #2                  ; 3 on the even pictures, 1 on the odd
        ldx #<-11
        bit uw
        bpl +
        ldx #<-13
+       ldy uw + 2
        jmp us_high

; the missile: on its way to the UFO, smaller and smaller, its smoke behind it; or the lock's box
us_mis  lda ushot
        beq us_nomis
        .if GLIDE
        jsr gl_miss
        lda ushot
        .endif
        lsr a
        lsr a
        lsr a
        cmp #2
        bcc +
        lda #2
+       tax
        lda ubody,x
        sta ufst
        txa
        clc
        adc #UMISS
        pha
        lda ushot               ; 10 steps' 256ths of the way
        asl a
        asl a
        adc ushot
        asl a
        tay
        sty uw
        lda usx
        jsr u_sm
        sec
        sbc #12
        sta udx
        lda usy
        sec
        sbc #34
        ldy uw
        jsr u_sm
        clc
        adc #34
        sta udy
        lda #15
        sta ucol
        lda #1
        sta ugone
        pla
        tax
        jsr u_pic
        lda #0
        sta ufst
        jmp u_reg
us_out2 rts
us_nomis
        lda ubolt
        beq +
        jmp us_bolt
+
        lda uhold
        beq us_out2
        ldy useen
        beq us_out2
        .if GLIDE
        jsr gl_ufo
        lda uhold
        .endif
        lsr a
        lsr a
        tax
        clc                     ; in its block already?
        adc #$40
        cmp uwas
        beq ux_there
        sta uwas
        lda #0
        ldy #62
-       sta USHB,y
        dey
        bpl -
        ; a corner's first line, then four of its side; from the top down, from the bottom up
        lda uboxs,x
        sta uw
        jsr u_mir
        sta uw + 1
        lda ubox0,x
        sta ud
        jsr u_mir
        sta ud + 1
        lda uboxh,x             ; the lines: 10 -+ the height
        sta uw + 2
        asl a
        adc uw + 2
        sta uw + 2
        lda ubox1,x
        pha
        lda #30
        sec
        sbc uw + 2
        tay
        lda #30
        clc
        adc uw + 2
        tax
        pla
        sta USHB + 1,y
        sta USHB + 1,x
        lda ud
        sta USHB,y
        sta USHB,x
        lda ud + 1
        sta USHB + 2,y
        sta USHB + 2,x
        lda #4
        sta ud
-       iny
        iny
        iny
        dex
        dex
        dex
        lda uw
        sta USHB,y
        sta USHB,x
        lda uw + 1
        sta USHB + 2,y
        sta USHB + 2,x
        dec ud
        bne -
ux_there
        lda usx
        sec
        sbc #12
        sta udx
        lda usy
        sec
        sbc #10
        sta udy
        ldx #1
        lda uhold
        cmp #ULOCK
        bcc +
        lda ucnt                ; closed: it blinks
        lsr a
        bcc +
        ldx #10
+       stx ucol

; u_reg: sprite uspr at udx, udy from the glass's middle, in ucol
u_reg   lda uspr
        asl a
        tax
        ldy #0
        lda udx
        bpl +
        dey
+       clc
        adc #<(GCX + 24)
        .if GLIDE
        sta ud
        tya
        adc #>(GCX + 24)
        sta ud + 1
        ldy uspr
        cpy #2
        bcs +
        lda ud                  ; the fight's two: and how far they have come since
        clc
        adc glxl,y
        sta glxl,y
        lda ud + 1
        adc glxh,y
        sta glxh,y
        lda udy
        clc
        adc #GCY + 50
        clc
        adc glyl,y
        sta glyl,y
        jsr gl_one
        jmp ++
+       lda ud
        sta $d000,x
        lda ud + 1
        .else
        sta $d000,x
        tya
        adc #>(GCX + 24)
        .endif
+       lsr a
        ldy uspr
        lda u_bit,y
        bcc +
        ora umsb
        sta umsb
        lda u_bit,y
+       ora uen
        sta uen
        .if GLIDE
        cpx #4
        bcc +
        .endif
        lda udy
        clc
        adc #GCY + 50
        sta $d001,x
+       lda ucol
        sta $d027,y
us_ret  rts
u_bit   .byte 1, 2, 4, 8, 16, 32

; u_mir: A's bits the other way round (X, Y kept)
u_mir   sta umir
        lda #1                  ; the bit that comes out last
-       lsr umir
        rol a
        bcc -
        rts

; u_pic: picture X into sprite uspr's block, if it is not there; ugone quarters of the lines from
; ufst on gone. It is made in UBUF (the stack's far end) and copied: the block is on the screen
UBUF    = $0100
u_pic   ldy uspr
        lda ugone
        bne +
        txa
        cmp uwas,y
        beq us_ret
        sta uwas,y
        bpl ++                  ; always
+       lda #255
        sta uwas,y
+       lda u_blk,y
        sta ga
        lda #>USHB
        sta ga + 1
        lda uiml,x
        sta gp
        lda uimh,x
        sta gp + 1
        ldy #62
        lda #0
-       sta UBUF,y
        dey
        bpl -
        sta urow
        sta uw                  ; the picture's byte
        lda uimn,x
        sta uw + 1              ; its lines left
        lda uimc,x
        sta uw + 2              ; the block's byte
        lda uimw,x
        sta ud
-       ldx ud
up_byte ldy uw
        lda (gp),y
        inc uw
        cmp #0
        beq up_put
        ldy ugone
        beq up_put
        ldy urow
        cpy ufst
        bcc up_put
        sta ud + 1
        lda uhole               ; what is left: by a random byte, or by it and the last
        sta umir
        jsr u_rnd
        sta uhole
        ldy ugone
        cpy #2
        beq +
        bcs up_and
        ora umir
        bcc +                   ; always
up_and  and umir
+       and ud + 1
up_put  ldy uw + 2
        sta UBUF,y
        inc uw + 2
        dex
        bne up_byte
        inc urow
        lda uw + 2              ; the next line
        clc
        adc #3
        sec
        sbc ud
        sta uw + 2
        dec uw + 1
        bne -
        ldy #62
-       lda UBUF,y
        sta (ga),y
        dey
        bpl -
        rts
u_blk   .byte <USHB, <(64 * GBLK1)
        .cerror (>USHB) != >USAUC

        .send guc
        .section gum
; us_big: the big blast: its quarters in sprites 1, 3, 4, 5; the sight is off till it is over
; (us_none)
us_big  lda uhalo
        bne +
        ; the first time: one quarter, mirrored for the others, while the beam is not on the glass
        jsr u_low
        ldy #0
        ldx #60
-       .for i := 0, i < 3, i += 1
        lda uq + i,y
        sta USAUC + i,y
        sta USR + i,x
        lda uqm + i,y
        sta USL + i,y
        sta UEL + i,x
        .endfor
        iny
        iny
        iny
        dex
        dex
        dex
        bpl -
        stx uhalo
        stx uwas + 1            ; over 127: no picture of u_pic's
+       lda ugone
        beq +
        ldx #62                 ; a quarter of what is left goes
-       jsr u_rnd
        ora urnd                ; A = urnd + 2
        and USR,x
        sta USR,x
        lda urnd
        ora urnd + 1
        and USAUC,x
        sta USAUC,x
        lda urnd + 1
        ora urnd + 2
        and USL,x
        sta USL,x
        lda urnd + 1
        eor urnd + 2
        ora urnd
        and UEL,x
        sta UEL,x
        dex
        bpl -
+       lda #%10000100
        sta uen
        ldx #0
        stx umsb
        ldx #3
-       stx uw
        lda u_qs,x
        sta uspr
        lda usx
        clc
        adc u_qx,x
        sta udx
        lda usy
        clc
        adc u_qy,x
        sta udy
        jsr u_reg
        ldx uw
        dex
        bpl -
        ; the first time they are on at once, the heart a little later (gyspr)
        bit uhalo
        bpl +
        jsr u_on
+       jmp us_hrt
        .send gum
        .section gyr
; u_on: the big blast's quarters on (X = 255)
u_on    lsr uhalo               ; only once
        inx
        stx $d017
        stx $d01d
        lda $d010
        and #%10000100
        ora umsb
        sta $d010
        lda uen
        sta $d015
        rts
; u_low: waits until the beam has left the glass, then u_off: what is made in the next 50 lines is
; there when it comes back
u_low   lda $d011
        asl a
        bcs u_off
        lda $d012
        cmp #GCY + 50 + 53      ; the glass's last line is GCY + 50 + 51
        bcc u_low
; u_off: the fight's sprites and the sight off while their blocks are made (gyro.s gyspr turns them
; on)
u_off   lda $d015
        and #%10000100
        sta $d015
        rts
        .send gyr
        .section gum
u_qs    .byte 1, 3, 4, 5
u_qx    .byte <-24, 0, <-24, 0
u_qy    .byte <-21, <-21, 0, 0

; gu_sight: the look's sight and its black edge into their four blocks: the left halves, then the
; right ones, mirrored. An edge's byte takes the lines above and below too: the sight's first and
; last are clear, and what lies before and after its block. Their places, their colours
gu_sight
        jsr u_off
        ldx #7
-       lda u_spos,x
        sta $d006,x
        dex
        bpl -
        ldy glook
        lda gsigc,y
        sta $d02a
        sta $d02b
        lda #0
        sta $d02c
        sta $d02d
        sta uhalo
        ldx #2
-       sta USL,x
        sta USL + 60,x
        sta USL + 63,x
        dex
        bpl -
        lda usigl,y
        sta gp
        lda usigh,y
        sta gp + 1
        ldy #0                  ; its first ten lines, and from the last one up
        ldx #57
-       .rept 3
        lda (gp),y
        sta USL + 3,y
        sta USL,x
        iny
        inx
        .endrept
        txa
        sec
        sbc #6
        tax
        cpy #30
        bne -
        ldy #0
-       .for i := 0, i < 3, i += 1
        lda USL - 3 + i,y
        ora USL + i,y
        ora USL + 3 + i,y
        sta uw + i
        .endfor
        lsr a                   ; the right half's first pixel is this one's last
        lda uw + 2              ; a pixel to the left,
        rol a
        sta ud
        lda uw + 1
        rol a
        sta ud + 1
        lda uw
        rol a
        ora uw
        sta UEL,y
        lda uw                  ; and to the right
        lsr a
        ora UEL,y
        sta UEL,y
        lda uw + 1
        ror a
        ora uw + 1
        ora ud + 1
        sta UEL + 1,y
        lda uw + 2
        ror a
        ora uw + 2
        ora ud
        sta UEL + 2,y
        iny
        iny
        iny
        cpy #63
        bne -
        ldy #60
-       .for i := 0, i < 3, i += 1
        lda USL + i,y
        jsr u_mir
        sta USR + 2 - i,y
        lda UEL + i,y
        jsr u_mir
        sta UER + 2 - i,y
        .endfor
        dey
        dey
        dey
        bpl -
        rts
u_spos  .byte GCX, GCY - 10 + 50, GCX + 24 - 256, GCY - 10 + 50
        .byte GCX, GCY - 10 + 50, GCX + 24 - 256, GCY - 10 + 50

        .include "gunpics.inc"
        .send gum
        .section gup
        .include "gunbig.inc"
        .send gup
        .section gus
        .include "gunsigs.inc"
        .if GLIDE
; gl_w: A, a sprite's next first line: waits while the beam is from three lines above it to 15
; below, as the VIC would miss its start (moved up from a line still to come to one gone by) and
; leave it out for a frame. X, Y kept
gl_w2   lda glyl                ; both
        jsr gl_w
        lda glyl + 1
gl_w    sta ud
-       lda $d012
        adc #3                  ; C = 0 after it
        sbc ud
        cmp #18
        bcc -
        lda ud
        rts
        .endif
        .send gus
        .if GLIDE
        .section gyd
; gl_one: sprite Y's place into the VIC (X = 2 Y; the other's is not known yet): A = glyl, then its
; glxh
gl_one  jsr gl_w
        sta $d001,x
        lda glxl,y
        sta $d000,x
        lda glxh,y
        lsr a
        lda $d010
        ora u_bit,y
        bcs +
        eor u_bit,y
+       sta $d010
        lda glxh,y
        rts
        .send gyd
        .endif
        .section guc
        .include "gunsight.inc"
        .send guc
