; parts/intro/voice/gate.s - the drive checks on the voice screen, once the digi has ended
; (driveby_start.s: the gate). The starting grid stays. A drive that answers as a 1581 flashes white
; and runs, the next one VS_GAP frames later; one that is off stays an outline, which pulses while
; it is looked for. Disks 2 and 3 wait under their drives and rise into their slots once their
; headers are right. One line of text says what to do next. When everything is there the starter's
; lights come on, red, then go green, the flag waves, and all four drives rev while the picture
; loads (vl_irq); then they leave the grid upwards (vl_launch) and the picture comes.
;
; The main thread (the gate) only sets vs_lit (what is there), vs_busy (what is talked to), vs_known
; and vs_want (the line); the interrupts draw. No sprites on the screen's own lines: sprite DMA on
; top of the badlines could hold the CPU past a bit of the 1581's serial transfer while the KERNAL
; reads it (x64sc: a disk's header read hung that way). The starter's lights and the flag are in the
; borders, and only once the headers are read: until then the KERNAL holds the interrupts off for
; each byte, and the borders would shut now and then. The long waits, for a drive that starts up or
; looks for its disk, are driveby_start.s's own (bus_wait, bus_there), with the interrupts on.
;
; Line 100 drives the text and the flag. The second interrupt, on line 252 (190 for the start, so it
; can also open the border), does the rest while the beam is away: the lights, the drives, the
; disks. It counts jiffies and NUFLIX_FRAMES too. The KERNAL serial calls, loads and uploads leave
; the voice screen's $02-$71 alone. The IRQ runs with the KERNAL in ($0314) or out ($FFFE in RAM),
; and sets $01 to $35 itself (the voice data lies under the BASIC ROM) and back.
;
; Before the picture loads over $0801-$4907 (the voice code), vs_freeze hands over to vl_irq, which
; lies past it.

VS_RUN  = 7                     ; a drive's frames from its flash to running
VS_GAP  = 6                     ; from one drive's start to the next one's
VS_DWELL = 16                   ; a disk waits at least this long
; disk 3 follows disk 2 by this many frames (both at once would take too long)
VS_NEXT = 16
VS_TEXT_R = VC_SUB_R            ; the line of text
VS_CRANK = 4                    ; a wait on the bus this long: a drive starts up
VS_WAVES = 56                   ; the flag's frames

; ---- the start: the interrupt, the screen below the grid clear
vs_start
        sei
        lda #$7f                ; CIA 1: no interrupts, the raster's only
        sta $dc0d
        lda $dc0d
        lda $01
        pha
        lda #$35
        sta $01
        lda #<vs_irq_raw
        sta $fffe
        lda #>vs_irq_raw
        sta $ffff
        ; the outlines stay as the voice left them till they pulse, from the next frame on
        pla
        sta $01
        lda #<vs_irq_k
        sta $0314
        lda #>vs_irq_k
        sta $0315
        lda #100
        sta $d012
        lda #$1b
        sta $d011
        lda #1
        sta $d01a
        lda #$ff
        sta $d019
        ; the bars' rows 9-18 blank (the digi's last frame left its middle columns)
        ldx #199
        lda #VC_BLANK
-       sta VSCR + 9 * 40,x
        sta VSCR + 9 * 40 + 200,x
        dex
        cpx #$ff
        bne -
        cli
        rts

; ---- vs_say (main thread): the line of text for what is missing: vs_lit (bits 1-3: drives 9-11),
; then intro_disk_ok (bits 0-1: disks 2 and 3)
vs_say  lda vs_lit
        and #$0e
        eor #$0e
        lsr a
        bne +
        lda intro_disk_ok
        eor #3
        beq ++
        clc
        adc #VST_DISK2 - 1
+       sta vs_want
+       lda #1                  ; the first look is over
        sta vs_known
        rts

; ---- the interrupt
vs_irq_raw
        pha                     ; by $FFFE: the KERNAL out
        txa
        pha
        tya
        pha
vs_irq_k                        ; by $0314: the KERNAL's handler pushed them
        lda $01
        pha
        lda #$35
        sta $01
        cld
        lda #$ff
        sta $d019
        lda vs_ph
        bne vs_ib
        inc vs_ph               ; line 100
        lda #$1b                ; restore 25 rows for the next pair of border checks
        sta $d011
        lda #252
        sta $d012
        jsr vs_text
        jsr vs_finish
vs_painted                      ; monitor checkpoint, before the clock advances
        jmp vs_ix
vs_ib   jsr vs_open
        lda #0
        sta vs_ph
        lda #100
        sta $d012
        jsr vs_lights
        jsr vs_drives
        jsr vs_disks
        jsr v_next              ; both clocks, also during the flag
        inc $a2
        bne +
        inc $a1
        bne +
        inc $a0
+       inc NUFLIX_FRAMES
        bne vs_ix
        inc NUFLIX_FRAMES + 1
vs_ix   pla
        sta $01
        pla
        tay
        pla
        tax
        pla
        rti

; ---- the text: the line wanted, two more letters a frame (voice.s v_letter), coloured in from the
; left a column a frame behind them. GENTLEMEN waits until the drives run and the disks are in
vs_text lda vs_want
        cmp vs_cur
        beq vs_more
        cmp #VST_GO
        bne vs_new
        ldx vs_dst + 1
        cpx #VS_RUN
        bne vs_more
        ldx vs_dst + 2
        cpx #VS_RUN
        bne vs_more
        ldx vs_dst + 3
        cpx #VS_RUN
        bne vs_more
        ldx vs_step
        cpx #VC_DISK_STEPS
        bne vs_more
        ldx vs_step + 1
        cpx #VC_DISK_STEPS
        bne vs_more
vs_new  jsr vs_line
vs_more jsr v_letter
        jsr v_letter
vs_rv   lda vs_rv1              ; the reveal: its front and three columns behind it
        beq +
        inc vs_rvf
        .for k = 0, k < 4, k += 1
        lda vs_rvf
        sec
        sbc #k
        tay
        .if k < 3
        lda #(VC_RAMP0, VC_RAMP1, VC_RAMP2)[k]
        .else
        lda vs_rvc
        .endif
        jsr vs_rvcol
        .next
        lda vs_rv1              ; over once the last has its colour
        clc
        adc #2
        cmp vs_rvf
        bcs +
        lda #0
        sta vs_rv1
+       rts
vs_rvcol
        cpy vs_rv0
        bcc +
        cpy vs_rv1
        bcs +
        sta VCOL + VS_TEXT_R * 40,y
+       rts

        .section vlate
; vs_line: line A next: its row dark, a character of the line in every column
vs_line sta vs_cur
        tay
        lda vs_linel,y
        sta v_from + 1
        lda vs_lineh,y
        sta v_from + 2
        ldx #39
        clc
-       txa
        adc #VC_TXT - VC_TXT_C
        sta VSCR + VS_TEXT_R * 40,x
        lda #0
        sta VCOL + VS_TEXT_R * 40,x
        dex
        bpl -
        jsr v_from
        sta vs_rvc
        jsr v_line2
        lda v_pen
        lsr a
        lsr a
        lsr a
        clc
        adc #VC_TXT_C
        sta vs_rv0
        sta vs_rvf
        dec vs_rvf
        eor #$ff                ; it stands in the middle: 40 - vs_rv0
        adc #41
        sta vs_rv1
        rts
        .send vlate

; ---- the start: once all is there (vs_want), the borders open: the starter's lights come on in
; turn, red. Once the drives run and the disks are in, its line is up: the lights go green and the
; flag waves once (armed here, for the lower border)
vs_finish
        lda #0
        sta vs_sky
        sta $d015
        lda vs_want
        cmp #VST_GO
        bne +
        lda vs_wave
        cmp #VS_WAVES
        bcs +
        inc vs_sky
        inc vs_rdy
        bne *+5
        dec vs_rdy
        ; M-W can delay an IRQ across a whole IEC byte. Latch it early
        ; enough to miss neither RSEL comparison.
        lda #190
        sta $d012
        lda vs_cur
        cmp #VST_GO
        bne +
        lda #1
        sta vs_go
        jsr v_flag
        lda vs_wave
        inc vs_wave
        lsr a
        lsr a
        tax
        .for i = 0, i < 4, i += 1
        lda vs_ink+i,x
        sta $d027+i
        sta $d02e-i
        .next
        lda vs_unroll,x
        sta $d015
+       rts
vs_ink  .byte 0,0,0,1,13,5,13,3,1,3,13,5,13,1,0,0,0
vs_unroll .byte $18,$3c,$7e
        .fill 8,$ff
        .byte $e7,$c3,$81

        .section vhigh
; The borders open, then on to line 282: the flag has been shown, and the sprites' lines in the
; upper border, which the VIC compares by their low 8 bits, have passed down here too. During a
; serial byte the KERNAL can delay an IRQ. Never wait through the next frame or write RSEL after
; both comparisons have passed.
vs_open
        lda vs_sky
        beq vs_op_x
        bit $d011
        bmi vs_op_w
-       lda $d012
        cmp #180
        bcc vs_op_x
        cmp #248
        bcc -
        cmp #251
        bcs vs_op_w
        lda #$13
vs_border
        sta $d011
        ; the line's low byte first: the other way round line 256 looks like 0
vs_op_w lda $d012
        bit $d011
        bmi +
        cmp #240                ; before line 256; or in the next frame, late
        bcs vs_op_w
        rts
+       lda $d012
        cmp #282 - 256
        bcc vs_op_w
vs_op_x rts

; ---- the starter's lights, each over its drive: dark, red in turn, green for the start
vs_lights
        lda vs_sky
        beq vs_op_x
        jsr v_lenses
        ldx #3
-       ldy #5
        lda vs_go
        bne +
        lda vs_rdy
        cmp vs_red,x
        bcc vs_lt_o
        ldy #2
+       tya
        sta $d02b,x
        lda #1
        bne vs_lt_r
vs_lt_o lda #11
        sta $d02b,x
        lda #14
vs_lt_r sta $d027,x
        dex
        bpl -
        rts
vs_red  .byte 8, 16, 24, 32     ; the frame each comes on

; ---- the drives
vs_drives
        lda vs_hold
        beq +
        dec vs_hold
+       lda vs_wake             ; the frames bus_byte waits
        beq +
        cmp #VS_CRANK
        beq +
        inc vs_wake
+       ldx #0
-       stx vs_x
        jsr vs_drive
        ldx vs_x
        inx
        cpx #4
        bne -
        rts
; vs_drive: drive X on the grid by its state (vs_dst: 0 off, up to VS_RUN starting, then running)
vs_drive
        lda vs_bit,x
        and vs_lit
        beq vs_d_off
        lda vs_dst,x
        bne +
        lda vs_hold             ; it starts, one at a time: the flash
        bne vs_d_ink
        lda #VS_GAP
        sta vs_hold
        inc vs_dst,x
        lda #2
        jmp v_box
+       cmp #VS_RUN
        beq vs_d_run
        inc vs_dst,x
        cmp #VS_RUN - 1
        bne vs_d_x
        lda #0                  ; it runs
        jsr v_box
        ldx vs_x
        dex
        bmi vs_d_x
        cpx #2
        bcs vs_d_x
        jmp vs_slot             ; drives 9 and 10: the disk in it
vs_d_x  rts
vs_d_run                        ; its activity light: talked to, or revving for the start
        lda vs_go
        beq +
        lda v_f
        lsr a
        lsr a
        and #7
        tay
        lda vs_rev,y
        and vs_bit,x
        jmp ++
+       lda vs_bit,x
        and vs_busy
        beq +
        lda v_f
        and #4
+       cmp #1
        lda #VC_NODISK
        bcc +
        lda #VC_GREEN
+       sta vs_led,x
        ldy v_boxat,x
        sta VCOL + VC_BUSY,y
        rts
vs_d_off
        lda vs_dst,x            ; off: an outline (again)
        beq vs_d_ink
        lda #0
        sta vs_dst,x
        lda #VC_OFF_MARK
        sta v_ink
        sta vs_oink,x
        lda #1
        jmp v_box
vs_d_ink                        ; it pulses, twice as fast while a drive starts up
        lda vs_bit,x
        and vs_busy             ; not while another one is busy with its disk
        beq +
        lda vs_wake
        cmp #VS_CRANK
        bne +
        lda v_f
        jmp ++
+       lda v_f
        lsr a
+       lsr a
        and #7
        tay
        lda vs_pulse,y
        cmp vs_oink,x
        beq vs_d_x
        sta vs_oink,x
        jmp v_boxcol
vs_pulse .byte 3, 4, 6, 6, 6, 4, 3, 3  ; blue in the first frame after the speech, as its last one
vs_rev  .byte 9, 6, 15, 5, 10, 15, 3, 12  ; the four lights by turns

; disk X's slot (0: in drive 9, 1: in drive 10): a disk in it or not
vs_slot ldy v_boxat + 1,x
        lda vs_dst + 1,x
        cmp #VS_RUN
        bne vs_sl_x             ; its drive is not drawn running
        lda vs_step,x
        eor #VC_DISK_STEPS
        beq +
        lda #VC_NODISK ^ VC_DISKIN
+       eor #VC_DISKIN
        .for i = 0, i < VC_NSLOT, i += 1
        sta VCOL + VC_SLOT + i,y
        .next
        ldx #0                  ; its own face again where the disk was
-       .for r = 1, r < 4, r += 1
        lda v_boxon + 10 * r + VC_FACE_C,x
        sta VSCR + (VC_BOX_R + r) * 40 + VC_FACE_C,y
        .next
        .for r = 2, r < 4, r += 1
        lda v_boxink + 10 * r + VC_FACE_C,x
        sta VCOL + (VC_BOX_R + r) * 40 + VC_FACE_C,y
        .next
        iny
        inx
        cpx #4
        bne -
vs_sl_x rts
        .send vhigh

; ---- the disks: disk X (0: disk 2 for drive 9, 1: disk 3 for drive 10) waits under its drive, an
; arrow above it while the drive runs; right and in, it rises into the drive, clipped at the grid's
; marks
        .section vslots
vs_disks
        lda vs_known
        beq vs_sl_y
        ldx #1                  ; what each disk does
-       stx vs_x
        lda #0
        sta vs_moved,x
        jsr vs_disk
        ldx vs_x
        dex
        bpl -
        ldx #1                  ; then the drives' faces, as the raster comes to them first,
-       stx vs_x
        lda vs_moved,x
        beq +
        jsr vs_over
+       ldx vs_x
        dex
        bpl -
        inx                     ; then what is below, the higher disk first
-       stx vs_x
        lda vs_moved,x
        beq +
        jsr vs_below
+       ldx vs_x
        inx
        cpx #2
        bne -
vs_sl_y rts
vs_moved .byte 0, 0
vs_disk lda vs_step,x
        bpl +
vs_dk_0 lda #0                  ; shown the first time
        sta vs_step,x
        inc vs_moved,x
        rts
+       tay
        inc vs_show,x
        bne +
        dec vs_show,x
+       lda vs_bit + 4,x
        and vs_lit
        beq vs_dk_o
        cpy #VC_DISK_STEPS
        beq vs_sl_y
        tya
        bne vs_dk_g             ; on its way
        lda vs_dst + 1,x
        cmp #VS_RUN
        bne vs_arrow
        lda vs_show,x
        cmp #VS_DWELL
        bcc vs_arrow
        cpx #0
        beq vs_dk_g
        lda vs_lit              ; disk 3 after disk 2, when both are there
        and #$10
        beq vs_dk_g
        lda vs_step
        cmp #VS_NEXT
        bcc vs_sl_y
vs_dk_g inc vs_step,x
        inc vs_moved,x
        rts
vs_dk_o tya                     ; not there (any more)
        bne vs_dk_0
vs_arrow
        ldy vs_dkat,x
        lda vs_dst + 1,x
        cmp #VS_RUN
        lda #0
        bcc +
        lda v_f
        and #16
+       cmp #1                  ; C = 1: shown
        lda #VC_BLANK
        bcc +
        lda #1
        sta VCOL + VC_ARROW_R * 40 + 1,y
        sta VCOL + VC_ARROW_R * 40 + 2,y
        lda #VC_ARROW
        sta VSCR + VC_ARROW_R * 40 + 1,y
        lda #VC_ARROW + 1
        sta VSCR + VC_ARROW_R * 40 + 2,y
        rts
+       sta VSCR + VC_ARROW_R * 40 + 1,y
        sta VSCR + VC_ARROW_R * 40 + 2,y
        rts

; vs_top: v_t = the line of disk X's top (from the screen's first, signed)
vs_top  lda vs_step,x
        sta v_t
        asl a
        adc v_t                 ; 3 pixels a step; C = 0
        eor #$ff
        sec
        adc #VC_DISK_R * 8
        sta v_t
        rts

; vs_over: disk X in front of its drive (voice/grid.py over): 24 lines of 4 columns, each line the
; disk's, from the slot down, or the face's. Only what changes: the disk's lines, and the 3 it has
; left
        .cerror v_disk3 != v_disk2 + 192 || VC_DISK_CODE[1] != VC_DISK_CODE[0] + 22
        .cerror VC_FACE_CODE[1] != VC_FACE_CODE[0] + 12
vs_ov_s jmp vs_slot
vs_over lda vs_step,x
        beq vs_ov_s             ; its own face, the slot empty or with the disk in it
        cmp #VC_DISK_STEPS
        beq vs_ov_s
        cmp #VC_FACE_FROM
        bcs *+3
        rts
        bne vs_ov_d
        jsr vs_ov_c             ; its cells, all face
        ldy v_ofy,x
        sty v_m
        dec v_m
        tya
        ora #23
        tay
        lda #0
        sta v_c
        beq vs_ov_l
vs_ov_d jsr vs_top
        ldy #VC_SLOT_LINE - 1   ; up to this line
        sec
        sbc #VC_FACE_R * 8 + VC_SLOT_LINE
        bmi +
        clc
        adc #VC_SLOT_LINE - 1
        tay
+       tya
        clc
        adc v_ofy,x
        sta v_m
        lda v_t                 ; from the third after it
        clc
        adc #32 + 2 - VC_FACE_R * 8
        cmp #24
        bcc +
        lda #23
+       pha
        clc
        adc v_ofy,x
        tay
        pla
        sec
        sbc v_t
        clc
        adc #VC_FACE_R * 8 + 8
        clc
        adc v_ofx,x
        pha
        lda #40
        adc v_ofx,x             ; C = 0; the disk's end in its columns
        sta v_c
        pla
        tax
vs_ov_l cpx v_c
        bcs vs_ov_f
        .for c = 0, c < 4, c += 1
        lda v_disk2 + 48 * c,x
        sta VCS + 8 * VC_FACE_CODE[0] + 24 * c,y
        .next
        bcc +                   ; always
vs_ov_f lda v_face,y
        sta VCS + 8 * VC_FACE_CODE[0],y
        sta VCS + 8 * VC_FACE_CODE[0] + 72,y
        lda v_face + 24,y
        sta VCS + 8 * VC_FACE_CODE[0] + 24,y
        sta VCS + 8 * VC_FACE_CODE[0] + 48,y
+       dex
        dey
        cpy v_m
        bne vs_ov_l
vs_ov_9 rts
vs_ov_c ldy vs_dkat,x           ; the cells
        lda vs_fccode,x
        ldx #4
-       .for r = 0, r < 3, r += 1
        sta VSCR + (VC_FACE_R + r) * 40,y
        clc
        adc #1
        .next
        pha
        lda #VC_DISKIN
        .for r = 0, r < 3, r += 1
        sta VCOL + (VC_FACE_R + r) * 40,y
        .next
        pla
        iny
        dex
        bne -
        ldx vs_x
        rts
        ; disk 3's bitmap after disk 2's, its cells' characters
v_ofx   .byte 0, 192
v_ofy   .byte 0, 96

; vs_below: disk X below the drives (voice/grid.py disk_place): its characters, five rows of four
; columns from the padded bitmap, the lines past row CLIP; then its rows and the one it has left:
; its cells, or the grid's again
vs_below
        jsr vs_top
        .rept 3
        cmp #$80
        ror a
        .next
        sta v_t2                ; the window's first row
        clc
        adc #VC_DISK_W + 1
        cmp #VC_DISK_R + 4
        bcc +
        lda #VC_DISK_R + 4
+       sta v_e                 ; past the last row to draw: the one it has left
        lda v_t
        and #7
        eor #$ff
        sec
        adc #8 + 39             ; its last line in the padded columns
        clc
        adc v_ofx,x
        tax
        ; the first row: the window's, but not above CLIP (all of them at rest)
        ldy #VC_CLIP_R
        lda v_t2
        bmi +
        cmp #VC_DISK_R
        bcs +
        cmp #VC_CLIP_R
        bcc +
        tay
+       sty v_k
        eor #$ff                ; the lines above CLIP (8 a row): not drawn
        sec
        adc #VC_CLIP_R
        bpl +
        lda #0
+       asl a
        asl a
        asl a
        eor #$ff
        clc
        adc #40
        bpl *+5                 ; none left
        jmp vs_be_r
        sta v_c
        ldy #39
        cpx #192
        bcc +
        ldy #39 + 176
+
-       .for c = 0, c < 4, c += 1
        lda v_disk2 + 48 * c,x
        sta VCS + 8 * VC_DISK_CODE[0] + 40 * c,y
        .next
        dex
        dey
        dec v_c
        bpl -
vs_be_r ldx vs_x
        lda vs_dkcode,x         ; the first code, less the rows above the window
        sec
        sbc v_t2
        sta v_m
        ldx v_k
        cpx v_e
        bcc vs_dw_r
        rts
vs_dw_r lda v_rowl,x
        sta v_p
        sta v_q
        lda v_rowh,x
        sta v_p + 1
        eor #>(VSCR ^ VCOL)
        sta v_q + 1
        ldy vs_x
        lda vs_dkat,y
        tay
        txa                     ; row X in the window?
        sec
        sbc v_t2
        cmp #VC_DISK_W
        bcs vs_dw_b
        txa
        adc v_m                 ; C = 0
        .for c = 0, c < 4, c += 1
        sta (v_p),y
        pha
        lda #3
        sta (v_q),y
        pla
        .if c < 3
        adc #VC_DISK_W          ; C = 0
        iny
        .endif
        .next
        bcc vs_dw_n             ; always
vs_dw_b stx v_k                 ; the grid: its marks, the start line, nothing
        lda #VC_OFF_MARK
        cpx #VC_MARK_R
        bne +
        ldx vs_x
        lda vs_dst + 1,x
        beq vs_dw_o
        lda #VC_ON_MARK
        .byte $2c
vs_dw_o lda #VC_OFF_MARK
        ldx v_k
+       sta v_c
        lda #VC_BLANK
        cpx #VC_LINE_R
        bne +
        lda #VC_STARTLINE
+       cpx #VC_MARK_R
        bne +
        lda v_boxmark + 4
+       ldx #3
-       sta (v_p),y
        pha
        lda v_c
        sta (v_q),y
        pla
        iny
        dex
        bpl -
        ldx v_k
vs_dw_n inx
        cpx v_e
        bcs *+5
        jmp vs_dw_r
        rts
vs_fccode .byte VC_FACE_CODE
vs_dkat .byte VC_DISK_COL
vs_dkcode .byte VC_DISK_CODE
        .send vslots

; vs_links: drives 8-11 from Wulf64's detector (a live 1581: type 4, bit 0 of its flags) into
; vs_live and vs_lit; the scan over (no drive talked to). A drive that runs goes out after two scans
; without an answer: another one switched on can disturb the bus for one
vs_links
        lda #0
        sta vs_busy
        ldy #3
        ldx #12
-       lda WF_DEVICES + 1,x
        cmp #4
        bne +
        lda WF_DEVICES + 2,x
        and #1
        beq +
        sec
        .byte $24               ; skips the clc
+       clc
        rol vs_t
        txa
        sec
        sbc #4
        tax
        dey
        bpl -
        lda vs_t
        and #$0f
        sta vs_t
        lda vs_live             ; the scan before
        ora #$30                ; the disks stay
        and vs_lit
        ora vs_t
        sta vs_lit
        lda vs_t
        sta vs_live
        rts

; vs_indisk: the disks from intro_disk_ok (bit 0 disk 2, bit 1 disk 3) into vs_lit, both at once
vs_indisk
        lda intro_disk_ok
        asl a
        asl a
        asl a
        asl a
        sta vs_t
        lda vs_lit
        and #$0f
        ora vs_t
        sta vs_lit
        rts

vs_ph   .byte 0                         ; the next interrupt: 0 line 100, 1 line 252
vs_lit  .byte 1                         ; what is there: bits 0-3 drives 8-11, 4-5 disks 2-3
vs_live .byte 0                         ; the drives that answered the last scan (bits 0-3)
vs_busy .byte 0                         ; the drives talked to (bits 0-3; the gate's main thread)
        ; the frames bus_byte has waited for a drive, to VS_CRANK: one starts up
vs_wake .byte 0
vs_known .byte 0                        ; 1: the first look at the drives and disks is over
vs_want .byte $ff                       ; the line of text wanted,
vs_cur  .byte $ff                       ; and shown
vs_t    .byte 0                         ; main thread
vs_x    .byte 0                         ; the interrupt: the drive or disk at work
        ; the drives: 0 off, then the frames since the flash, to VS_RUN: running
vs_dst  .byte VS_RUN, 0, 0, 0
vs_hold .byte 0                         ; frames until another drive may start
vs_oink .fill 4, VC_OFF_MARK            ; an outline's colour
vs_led  .fill 4, VC_NODISK              ; an activity light's
        ; the disks: not shown yet, 0 waiting, then the frames of their rise
vs_step .byte $ff, $ff
vs_show .byte 0, 0                      ; the frames shown
vs_sky  .byte 0                         ; 1: the borders open in this frame
vs_rdy  .byte 0                         ; the frames since all is there
vs_wave .byte 0                         ; the flag's frames
vs_go   .byte 0                         ; 1: the start, all green
        ; the text's reveal: its front, first column, end (0: over), colour
vs_rvf  .byte 0
vs_rv0  .byte 0
vs_rv1  .byte 0
vs_rvc  .byte 0
vs_bit  .byte 1, 2, 4, 8, 16, 32

; ---- the lines (voice.py LINES: colour, first pixel, the number of letters, their codes)
        .include "voice_lines.s"
        .section vhigh                  ; by the drives missing: 9 bit 0, 10 bit 1, 11 bit 2
vs_l1   #vs_ln1                         ; switch on drive 9.
vs_l2   #vs_ln2                         ; switch on drive 10.
vs_l3   #vs_ln3                         ; switch on drives 9 and 10.
vs_l4   #vs_ln4                         ; switch on drive 11.
vs_l5   #vs_ln5                         ; switch on drives 9 and 11.
vs_l6   #vs_ln6                         ; switch on drives 10 and 11.
vs_l7   #vs_ln7                         ; switch on drives 9, 10 and 11.
vs_l8   #vs_ln8                         ; disk 2 in drive 9.
vs_l9   #vs_ln9                         ; disk 3 in drive 10.
vs_l10  #vs_ln10                        ; disk 2 in drive 9, disk 3 in drive 10.
        .send vhigh
vs_l11  #vs_ln11                        ; gentlemen, your drives are started.
vs_l12  #vs_ln12                        ; disk or loader error. restart.
vs_l13  #vs_ln13                        ; legacy floppies rise again.
; the last two: sides.s
vs_lines = [vs_l1, vs_l1, vs_l2, vs_l3, vs_l4, vs_l5, vs_l6, vs_l7] .. vs_lines2
vs_lines2 = [vs_l8, vs_l9, vs_l10, vs_l11, vs_l12, vs_l13, RQS[3] + 9, RQS[3] + 52]
vs_linel .byte <vs_lines
vs_lineh .byte >vs_lines
VST_DISK2 = 8
VST_GO  = 11
VST_ERR = 12
VST_RISE = 13

; ---- past the picture's load (the section vlate, $9321 on): vs_freeze before it loads over the
; voice code, then vl_irq; vl_launch before the picture shows (the main thread)
        .section vlate
vs_freeze
        sei
        lda #252
        sta $d012
        lda #$1b
        sta $d011
        lda #$ff
        sta $d019
        lda #<vl_irq_raw
        sta $fffe
        lda #>vl_irq_raw
        sta $ffff
        lda #<vl_irq
        sta $0314
        lda #>vl_irq
        sta $0315
        cli
        rts
vl_irq_raw                      ; the KERNAL out
        pha
        txa
        pha
        tya
        pha
vl_irq                          ; the picture loads: the four activity lights rev on
        lda #$ff
        sta $d019
        lda $01
        pha
        ora #1                  ; the I/O
        sta $01
        inc vl_f
        lda vl_f
        lsr a
        lsr a
        and #7
        tax
        lda vl_rev,x
        ldx #0
-       ldy #VC_NODISK
        lsr a
        bcc +
        ldy #VC_GREEN
+       pha
        tya
        sta VCOL + VC_BUSY,x
        txa
        clc
        adc #10
        tax
        pla
        cpx #40
        bne -
        pla
        sta $01
        pla
        tay
        pla
        tax
        pla
        rti
vl_f    .byte 0
vl_rev  .byte 9, 6, 15, 5, 10, 15, 3, 12

; vl_launch: the KERNAL's own interrupt again (as before the gate) and the last line; then the
; drives leave the grid (../leave.s, which came from the disk with sides.s: that keeps room in the
; boot file)
vl_launch
        sei
        lda #0
        sta $d01a
        lda #$ff
        sta $d019
        lda #<$ea31
        sta $0314
        lda #>$ea31
        sta $0315
        lda #$81
        sta $dc0d
        lda $01
        pha
        lda #$35                ; the screen lies under the KERNAL
        sta $01
        lda #VST_RISE           ; legacy floppies rise again.
        jsr vs_line
-       jsr v_letter
        lda v_left
        bne -
        ldx vs_rv0
        lda vs_rvc
-       sta VCOL + VS_TEXT_R * 40,x
        inx
        cpx vs_rv1
        bne -
        jsr RQS[3] + 3          ; leave.s lv_go
        pla
        sta $01
        cli
        rts
        .send vlate
