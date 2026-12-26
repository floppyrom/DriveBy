; parts/intro/leave.s - the drives leave the starting grid upwards, then the grid goes dark: the
; last of the voice screen (voice/gate.s vl_launch). sides.s brings it from disk 1, which keeps room
; in the boot file.

; as in voice/voice.s: the screen, its characters, both under the KERNAL
VSCR    = $e000
VCS     = $e800
VCOL    = $d800
LV_STREAK = 170                 ; two free characters: the trails
LV_STEPS = 12
LV_TRAILS = 6                   ; the steps that leave trails

; lv_go: the grid shakes, then the drives go up, a row at a time, faster and faster, trails below
; them ($01 = $35, no interrupts)
lv_go
        ldx #7
-       lda #$22
        sta VCS + LV_STREAK * 8,x
        lda #$88
        sta VCS + (LV_STREAK + 1) * 8,x
        dex
        bpl -
        ldy #lv_shake_end - lv_shake - 1
-       jsr lv_vbl
        lda lv_shake,y
        sta $d016
        dey
        bpl -
        lda #0
        sta lv_f2
lv_l_lp ldy lv_f2
        lda lv_wait,y
        tay
-       jsr lv_vbl
        dey
        bne -
        ldx #39                 ; rows 1-5 one up, a row of trails or nothing below them
-       .for r = 0, r < 5, r += 1
        lda VSCR + (r + 1) * 40,x
        sta VSCR + r * 40,x
        lda VCOL + (r + 1) * 40,x
        sta VCOL + r * 40,x
        .next
        lda #0
        ldy lv_f2
        cpy #LV_TRAILS
        bcs +
        lda lv_trail,x
+       sta VSCR + 5 * 40,x
        lda lv_ink,x
        sta VCOL + 5 * 40,x
        dex
        bpl -
        inc lv_f2
        lda lv_f2
        cmp #LV_STEPS
        bne lv_l_lp
        rts
lv_f2   .byte 0
lv_shake .byte $18              ; $d016, the last first
        .byte $1a, $18, $1b, $19, $1a, $18, $19, $1a, $18, $1a, $19, $18, $19, $1a, $18, $19, $18, $19
        .byte $18, $18, $19, $18, $19, $18, $18, $19, $18, $18, $18, $19, $18, $18
lv_shake_end
lv_wait .byte 6, 5, 4, 3, 2, 2, 1, 1, 1, 1, 1, 1
        .cerror * - lv_wait != LV_STEPS, "a wait a step"
lv_trail .for i = 0, i < 4, i += 1
        .byte 0, [LV_STREAK, LV_STREAK + 1] x 4, 0
        .next
lv_ink  .for i = 0, i < 4, i += 1
        .byte 6, 6, 3, 1, 3, 3, 1, 3, 6, 6
        .next

; lv_dark: the lights, then the rows to black from the top, two a frame
lv_dark jsr lv_vbl
        lda #0
        sta $d015
        sta $d010
        lda #<VCOL
        sta $fb
        lda #>VCOL
        sta $fc
        ldx #0
-       jsr lv_vbl
        jsr lv_black
        jsr lv_black
        cpx #25
        bcc -
        jsr lv_vbl
        lda #$0b
        sta $d011
        lda #$08
        sta $d016
        rts
lv_black                        ; row X's colours black, the next row's; X + 1
        cpx #25
        bcs lv_bk9
        lda #0
        ldy #39
-       sta ($fb),y
        dey
        bpl -
        lda $fb
        clc
        adc #40
        sta $fb
        bcc +
        inc $fc
+       inx
lv_bk9  rts
lv_vbl  bit $d011               ; a frame: the lower border's start
        bmi lv_vbl
-       bit $d011
        bpl -
        rts
