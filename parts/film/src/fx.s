; parts/film/src/fx.s - the film's effect engine (the model: ../fx.py Engine, byte for byte): once a
; PAL frame, from the lower border's interrupt, fx_frame runs the scene's commands due, then the
; scene's own generated code (its levels, and the cells that change with them: ../fx.py
; Scene.compile), then the sprites, which write the VIC as they move, and the shake.
;
; A scene's effect buffer (FXA or FXB, streamed with its picture): +0 the generated code's address,
; +2 the command stream's, +4 the scene's frames, +6 $d025, +7 $d026, +8 the sprites' first pointer,
; +9 the sprites its overlay shows (their bits of $d015), +10 the overlay's address, +12 the first
; sprite the bursts take, +13 the page of its waves (the ripples), +14 its patches, +16 the raster
; line of its own interrupt (0: none), +17 that one's address.

        .cpu "6502i"            ; lax
lev     = $10                   ; 16: the levels' high bytes
levl    = $20                   ; 16: their low bytes
slol    = $30                   ; 16: the slopes (8.8, signed)
sloh    = $40
left    = $50                   ; 16: the frames a slope still applies; a level set gets 1, slope 0:
                                ; its code runs once and sees the change
cp      = $60                   ; 2: the command stream, from the next batch
cwait   = $62                   ; the frames before the next batch
shake   = $63
shk     = $64
flash   = $65                   ; $ff: none
rnd     = $66
bslot   = $67
zt      = $68
zt2     = $69
fxb     = $6a                   ; 2: the scene's effect buffer
sptr0   = $6c                   ; the sprites' first pointer (the scene's)
vmask   = $6d                   ; the sprites on
; the sprite objects, 8 each
sxl     = $70                   ; x: 8.8, in fat pixels
sxh     = $78
syl     = $80
syh     = $88
svxl    = $90
svxh    = $98
svyl    = $d8
svyh    = $e0
sg      = $e8                   ; gravity (signed)
stick   = $f0                   ; the frames to the animation's next step
slife   = $02                   ; the frames to live, 0: off
fixed   = $0a                   ; the overlay's own sprites, on all the time (0: no overlay)
fxmsb   = $0b                   ; and their bits of $d010
; 2: the next of the scene's patches (a bitmap address less 2, 8 bytes)
patch   = $0c
pdst    = $0e                   ; 2
sbase   = $3c80                 ; the first picture's pointer
scnt    = $3c88                 ; the animation's count
srate   = $3c90                 ; its rate
sstep   = $3c98                 ; its step
; the ripples: from the line after z_on to z_off (both odd), the waves from z_at on, a step every
; z_hold frames, z_n times; then again (z_again times), or over (0)
now     = $3c6e                 ; 2: the song's place at the last lower border
z_on    = $3c70
z_off   = $3c71
z_at    = $3c72
z_step  = $3c73
z_hold  = $3c74
z_n     = $3c75
z_again = $3c76
z_first = $3c77
z_h     = $3c78
split_line = $3c79              ; the raster line of the scene's own interrupt (0: none)
to_rip  = $3c7a                 ; film_host.s: rip_on's low byte, for that one's end
; 2: work to do after all that the next picture's interrupts need (none: late_x)
to_late = $3c7b
; the pictures the watch copies: address, first byte, last byte's number
PICDIR  = $b000
psrc    = $cd                   ; 2
SPCODE  = $3ca0                 ; the sprites' own code: fxspr.s

; fx_scene: A/X the effect buffer: its state reset, its stream from the start
fx_scene
        sta fxb
        stx fxb + 1
        ldy #0
        lda (fxb),y
        sta fx_gen_ + 1
        iny
        lda (fxb),y
        sta fx_gen_ + 2
        iny
        lda (fxb),y
        sta cp
        iny
        lda (fxb),y
        sta cp + 1
        ldy #6
        lda (fxb),y
        sta $d025
        iny
        lda (fxb),y
        sta $d026
        iny
        lda (fxb),y
        sta sptr0
        iny
        lda (fxb),y
        sta fixed
        iny
        lda (fxb),y
        sta fx_ov + 1
        iny
        lda (fxb),y
        sta fx_ov + 2
        iny
        lda (fxb),y
        sta bfirst
        sta bslot
        iny
        lda (fxb),y
        sta rip_wave + 2
        iny
        lda (fxb),y
        sta patch
        iny
        lda (fxb),y
        sta patch + 1
        iny
        lda (fxb),y
        sta split_line
        iny
        lda (fxb),y
        sta film_split + 1
        iny
        lda (fxb),y
        sta film_split + 2
        ldx #$5f                ; the shown screen's sprite pointers
        lda scrsel
        beq +
        ldx #$7f
+       stx fv_ps1 + 2
        stx fv_ps2 + 2
        stx fv_ps3 + 2
        lda #$5a                ; the burst's generator: as the model's
        sta rnd
        lda #$ff
        sta flash
        ldx #$5f - $10          ; the levels, their slopes and frames
        lda #0
-       sta lev,x
        dex
        bpl -
        sta shake
        sta shk
        sta z_on
        sta vmask
        sta fxmsb
        sta $d015
        sta $d01b               ; a scene starts with plain sprites
        sta $d01c
        sta $d01d
        sta $d017
        ldx #7
-       sta slife,x
        dex
        bpl -
        ldx #<late_x
        stx to_late
        ldx #>late_x
        stx to_late + 1
        tay                     ; the first wait
        lax (cp),y
        inx
        beq +                   ; no commands: cp stays on the two $ff
        inc cp
        bne +
        inc cp + 1
+       stx cwait
        rts

; fx_frame: one frame (the model's Engine.step, on the VIC)
fx_frame
        .weak
FXOFF = 0
        .endweak
        .if FXOFF
        rts                     ; a test build: no effects
        .endif
        lda z_on                ; the ripples: the waves' next place
        beq +
        dec z_h
        bne +
        lda z_hold
        sta z_h
        lda z_at
        clc
        adc z_step
        sta z_at
        dec z_n
        bne +
        lda z_first
        sta z_at
        lda z_again
        sta z_n
        bne +
        sta z_on
+       dec cwait
        bne fx_gen_
        jsr fx_cmds
fx_gen_ jsr $ffff               ; the scene's generated code
        lda vmask
        beq +
        jsr fx_sprites
+       lda shake               ; the shake: down by 1 every 3 frames
        beq +
        inc shk
        lda shk
        cmp #3
        bne +
        lda #0
        sta shk
        dec shake
+
fx_ov   jmp $ffff               ; the scene's own work, after the sprites: the watch's lamps
late_x  rts
bitv    .byte 1, 2, 4, 8, 16, 32, 64, 128
scrsel  .byte 0                 ; 0: $5c00 shown, 1: $7c00

; fx_flash: the background colour by frame (the model's Engine.bg): A, from X, the flash's place
fx_flash
        lda flash_t,x
        bmi +
        inc flash
        rts
+       lda #$ff
        sta flash
        lda #0
        rts
flash_t .byte 1, 1, 15, 15, 12, 12, 11, 11, 0, $ff
        .byte 7, 7, 8, 8, 2, 2, 0, $ff
        .byte 15, 12, 11, 0, $ff
        .byte 2, 2, 9, 0, $ff   ; 23: a red alarm light

; fx_rand: the 8-bit Galois LFSR (taps $b8), A
fx_rand lda rnd
        lsr a
        bcc +
        eor #$b8
+       sta rnd
        rts

; ---- the commands (the model's Engine.run_cmds): the batch due, Y along it. A command's byte stays
; in X (LAX) and its own $10, $20, $30 comes off in the address: the zero page wraps round ----
fx_cmds ldy #0
fc_batch
        lax (cp),y
        iny
        cmp #$10
        bcs +
        lda (cp),y              ; level n = v
        iny
        sta lev,x
        lda #0
        sta levl,x
        sta slol,x
        sta sloh,x
        lda #1
        sta left,x
        bne fc_batch
+       cmp #$20
        bcs +
        lda (cp),y              ; level n: slope, frames
        iny
        sta slol - $10,x
        lda (cp),y
        iny
        sta sloh - $10,x
        lda (cp),y
        iny
        sta left - $10,x
        jmp fc_batch
+       cmp #$28
        bcs fc_o2
        lda (cp),y              ; sprite n on
        iny
        sta sxh - $20,x
        lda (cp),y
        iny
        sta syh - $20,x
        lda (cp),y
        iny
        sta svxl - $20,x
        lda (cp),y
        iny
        sta svxh - $20,x
        lda (cp),y
        iny
        sta svyl - $20,x
        lda (cp),y
        iny
        sta svyh - $20,x
        lda (cp),y
        iny
        sta sg - $20,x
        lda (cp),y
        iny
        clc
        adc sptr0
        sta sbase - $20,x
fv_ps1  sta $5ff8 - $20,x
        lda (cp),y
        iny
        sta scnt - $20,x
        lda (cp),y
        iny
        sta srate - $20,x
        sta stick - $20,x
        lda (cp),y
        iny
        sta (slife - $20) & $ff,x
        lda (cp),y
        iny
        sta $d027 - $20,x
        lda (cp),y              ; the flags: X, Y expanded, multicolour, behind
        iny
        sta zt
        lda $d01d
        ora bitv - $20,x
        lsr zt
        bcs +
        eor bitv - $20,x
+       sta $d01d
        lda $d017
        ora bitv - $20,x
        lsr zt
        bcs +
        eor bitv - $20,x
+       sta $d017
        lda $d01c
        ora bitv - $20,x
        lsr zt
        bcs +
        eor bitv - $20,x
+       sta $d01c
        lda $d01b
        ora bitv - $20,x
        lsr zt
        bcs +
        eor bitv - $20,x
+       sta $d01b
        lda #0
        sta sxl - $20,x
        sta syl - $20,x
        sta sstep - $20,x
        lda bitv - $20,x
        ora vmask
        sta vmask
        ora fixed
        sta $d015
        jmp fc_batch
fc_o2   cmp #$38
        bcs +
        lda (cp),y              ; sprite n's velocity
        iny
        sta svxl - $30,x
        lda (cp),y
        iny
        sta svxh - $30,x
        lda (cp),y
        iny
        sta svyl - $30,x
        lda (cp),y
        iny
        sta svyh - $30,x
        jmp fc_batch
+       cmp #$40
        bcs +
        lda #0                  ; sprite n off
        sta (slife - $38) & $ff,x
        lda bitv - $38,x
        jsr sp_off
        jmp fc_batch
+       cmp #$50
        bcs fc_ramp
        cmp #$41
        bcs +
        lda (cp),y              ; the shake
        iny
        sta shake
        lda #0
        sta shk
        jmp fc_batch
+       cmp #$42
        bcs +
        lda (cp),y              ; the flash
        iny
        sta flash
        jmp fc_batch
+       bne fc_more
        lda (cp),y              ; $d025, $d026
        iny
        sta $d025
        lda (cp),y
        iny
        sta $d026
        jmp fc_batch
fc_more cmp #$44
        bcc fc_burst
        cmp #$4c
        bcs +
        lda (cp),y              ; sprite n's colour
        iny
        sta $d027 - $44,x
        jmp fc_batch
+       bne fc_patch
        ldx #$100 - 7           ; the ripples: their lines, the waves' places
-       lda (cp),y
        iny
        sta z_on - ($100 - 7),x
        inx
        bne -
        lda z_at
        sta z_first
        lda z_hold
        sta z_h
        jmp fc_batch
fc_patch
        cmp #$4e
        bcs fc_poke
        lda (cp),y              ; the next n patches of the picture
        iny
        sty fp_ret + 1
        sta fb_n
fp_lp   ldy #0
        lda (patch),y
        sta pdst
        iny
        lda (patch),y
        sta pdst + 1
        iny
-       lda (patch),y
        sta (pdst),y
        iny
        cpy #10
        bne -
        tya
        clc
        adc patch
        sta patch
        bcc +
        inc patch + 1
+       dec fb_n
        bne fp_lp
fp_ret  ldy #0
        jmp fc_batch
fc_poke bne fc_copy
        lda (cp),y              ; a byte anywhere
        iny
        sta fk + 1
        lda (cp),y
        iny
        sta fk + 2
        lda (cp),y
        iny
fk      sta $ffff
        jmp fc_batch
fc_copy lda (cp),y              ; a sprite picture into a place (its pointer)
        iny
        asl a
        asl a
        tax
        lda (cp),y
        iny
        sty fy_ret + 1
        sta zt
        lda #0
        lsr zt
        ror a
        lsr zt
        ror a
        sta pdst
        lda zt
        ora #$40
        sta pdst + 1
        ldy #62
        lda #0
-       sta (pdst),y
        dey
        bpl -
        lda PICDIR,x
        sta psrc
        lda PICDIR + 1,x
        sta psrc + 1
        lda pdst
        ora PICDIR + 2,x
        sta pdst
        lda PICDIR + 3,x
        tay
-       lda (psrc),y
        sta (pdst),y
        dey
        bpl -
fy_ret  ldy #0
        jmp fc_batch
fc_ramp inx
        beq fc_wait
        lda (cp),y              ; level n = v, and its slope, frames
        iny
        sta (lev - $51) & $ff,x
        lda #0
        sta (levl - $51) & $ff,x
        lda (cp),y
        iny
        sta (slol - $51) & $ff,x
        lda (cp),y
        iny
        sta (sloh - $51) & $ff,x
        lda (cp),y
        iny
        sta (left - $51) & $ff,x
        jmp fc_batch
fc_wait lda (cp),y              ; the batch's end: the next wait
        cmp #$ff
        beq fc_end
        sta cwait
        iny
        tya
        clc
        adc cp
        sta cp
        bcc +
        inc cp + 1
+       rts
fc_end  dey                     ; no more: cp stays on the two $ff, looked at again every 256 frames
        tya
        clc
        adc cp
        sta cp
        bcc +
        inc cp + 1
+       lda #0
        sta cwait
        rts
fc_burst
        lda (cp),y              ; $43: a burst: x, y, n, pointer
        iny
        sta fb_x + 1
        lda (cp),y
        iny
        sta fb_y + 1
        lda (cp),y
        iny
        sta fb_n
        lda (cp),y
        iny
        sty fb_ret + 1
        clc
        adc sptr0
        sta fb_p + 1
fb_lp   ldx bslot
        lda #0
        sta sxl,x
        sta syl,x
        sta sstep,x
fb_x    lda #0
        sta sxh,x
fb_y    lda #0
        sta syh,x
        jsr fx_rand             ; vx = ((r1 & $7f) - $40) * 2
        asl a
        cmp #$80
        eor #$80
        sta svxl,x
        lda #$ff
        adc #0
        sta svxh,x
        jsr fx_rand             ; vy = -$100 - r2 (r2 is never 0)
        eor #$ff
        clc
        adc #1
        sta svyl,x
        lda #$fe
        sta svyh,x
        jsr fx_rand
        tay
        and #7
        clc
        adc #24
        sta slife,x
        tya
        asl a
        rol a
        rol a
        and #3
        tay
        lda bcols,y
        sta $d027,x
        lda #$20
        sta sg,x
fb_p    lda #0
        sta sbase,x
fv_ps2  sta $5ff8,x
        lda #3
        sta scnt,x
        lda #6
        sta srate,x
        sta stick,x
        lda bitv,x
        ora $d01c               ; multicolour, not expanded, in front
        sta $d01c
        lda bitv,x
        ora vmask
        sta vmask
        ora fixed
        sta $d015
        lda bitv,x
        eor #$ff
        tay
        and $d01d
        sta $d01d
        tya
        and $d017
        sta $d017
        tya
        and $d01b
        sta $d01b
        inx
        cpx #8
        bcc +
        ldx bfirst
+       stx bslot
        dec fb_n
        bne fb_lp
fb_ret  ldy #0
        jmp fc_batch
fb_n    .byte 0
bfirst  .byte 0                 ; the first sprite the bursts take
bcols   .byte 7, 1, 8, 7

; sp_die: sprite X's time is over; sp_off: A its bit
sp_die  lda bitv,x
sp_off  eor #$ff
        and vmask
        sta vmask
        ora fixed
        sta $d015
        rts
; sp_step: sprite X's next picture
sp_step lda srate,x
        sta stick,x
        inc sstep,x
        lda sstep,x
        cmp scnt,x
        bcc +
        lda #0
        sta sstep,x
        clc
+       adc sbase,x
fv_ps3  sta $5ff8,x
        rts
        .cpu "6502"
