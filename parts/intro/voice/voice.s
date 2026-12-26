; parts/intro/voice/voice.s - the voice screen: what the C64 shows while the intro's 14-second digi
; plays (the model: voice.py Engine, byte for byte; its data: voice_data.s, from voice.py).
;
; Call voice_init before digi_start and voice_run immediately after. The
; CIA 1 sample interrupt owns the clock. Poll the raster in the main loop.
;   From line 101, voice_a changes the drives on the grid and arms the lower flag. The player's
;   colours start over. From line 211, VGEN draws the meters, calling v_open between columns. After
;   the lower border, voice_c arms the starter and wipes the words. voice_a2 prepares the next
;   heights, voice_t the next colours: the player puts one into $d021 every second line, and the
;   bars and words are cut out of black characters (glow.py). v_glass uses ten idle polls to prepare
;   the next shared reflection.
; Bank 3 holds the screen at $e000, the starter at $e640 and the charset
; at $e800. The meter code, tables and flag live under
; the KERNAL at $f000-$fe3f while the CPU port is $35.

        .cpu "6502i"
VSCR    = $e000
VCOL    = $d800
VCS     = $e800
VGEN    = $f000                 ; voice_b, generated
V_TU    = $f800                 ; 5 x 64: a bar's top cells by height (row k up from the line)
V_TD    = $f940                 ; 5 x 64: the reflection's
V_SCL   = $fa80                 ; 5 x 64: a height by the column's distance class
V_RF    = $fc00                 ; 64: the reflection's height
V_TL8   = $e440                 ; 256: <(VCS + code * 8)
V_TH8   = $e540                 ; 256: >(VCS + code * 8)
V_H2    = $e780                 ; 64: the voice by frame & 31, twice (h & 63)
V_GQ    = $e7c0                 ; 64: the voice's place in the colour ramps by frame & 31, twice
V_PK    = $4a                   ; 20: a bar's peak (pixels)
V_HD    = $5e                   ; 20: the frames it is held on (below 0 it falls)

v_f     = $02                   ; 2: the frame
v_hp    = $04                   ; 2: v_hb + frame
v_st    = $0b                   ; the frames since the word's cue
v_ink   = $0c                   ; the outlines' colour (drives 9-11 off)
v_age   = $0f                   ; the frames since the word's cue or its last glint, below VC_AGAIN
v_scheme = $25                  ; 8 * the colours' kind (glow.py)
v_e     = $2f                   ; gate.s: the row after the last of a disk
v_t     = $0d
v_t2    = $0e
v_vt    = $10                   ; 20: the bars' heights (by distance from the middle)
v_c     = $26
v_r     = $27
v_p     = $28                   ; 2
v_q     = $2a                   ; 2
v_m     = $2c
v_k     = $2d
v_fx    = $49                   ; the next frame & 31: the rings' place

; The unpacker's exit phase varies with the compressed graphics. Lock
; to the same PAL cycle before starting the CIA, without bad lines.
v_sync  jsr v_init
        ; the display on in line 50: too late for bad lines in this frame (line 48 decides on them),
        ; in
-       bit $d011
        ; time for the border to open in line 51. So it is open above the first picture too, where
        bmi -
        lda $d012               ; the lights are
        cmp #50
        bne -
        lda #$7b                ; still black: an illegal mode
        sta $d011
v_lock  ldy #56                 ; no second match at 56+256 on PAL
-       cpy $d012               ; wait for the leading edge even if we
        beq -                   ; entered partway through this line
-       cpy $d012
        bne -
        nop
        ; Each successful comparison comes one cycle earlier in the
        ; next 63-cycle line. The first miss reads the last cycle.
v_seek  iny
        ldx #10
-       dex
        bne -
        nop
        cpy $d012
        beq v_seek
        bit v_f                 ; five cycles to retain the original sample phase
        nop
        rts
        .cerror (>v_lock) != (>*), "sync branch crosses a page"

; Keep the polling cadence of the line-100 wait (4,2,4,2,3). The
; taken branch matters even with displacement zero: on the 6510 it
; defers an IRQ differently from another three-cycle instruction.
; The VIC has already finished fetching the shared rim sprite.
v_facet .macro
        lda v_specular + \1*VC_STEPS,x
        nop
        sta V_BEACONS + VC_FACETS[\1]
        clc
        .endmacro

        ; Start with three writes at v_glass, then branch back for the
        ; other six. All jumps stay on the same page as v_loop.
        .align $100, 0
v_shine
        .for i = 3, i < len(VC_FACETS), i += 1
        #v_facet i
        .if i < len(VC_FACETS)-1
        bcc *+2
        .else
        bcc v_loop
        .endif
        .next
v_glass lda v_rotor
        tax
        lda v_camber,x
        tax
        bpl *+2
        .for i = 0, i < 3, i += 1
        #v_facet i
        .if i < 2
        bcc *+2
        .else
        bcc v_shine
        .endif
        .next
        .cerror (<v_camber) != 0 || (<v_specular) + len(VC_FACETS)*VC_STEPS > 256, "lens index crosses a page"
        .cerror (*-v_shine) != 100, "reflection jobs must fit one page"

; ---- the run. Build the display before starting the sample clock.
voice_run
        ; the digi's end puts $01 back from its IRQ: that could land while voice_b runs under the
        ; KERNAL, so it puts back $35 and the screen's own end the real one
        lda digi_old_mapping
        sta v_map
        lda #$35
        sta digi_old_mapping
v_loop
-       lda $d011               ; line 101: past the drives, just after a sample
        bmi -
        lda $d012
        cmp #VC_TOP - 1
        bcc -
        #digi_top               ; before the next one, on line 102
        jsr voice_a
-       lda $d011               ; line 211: the bars shown (or later)
        bmi +
        lda $d012
        cmp #211
        bcc -
+       jsr VGEN                ; voice_b
-       lda $d011               ; the lower border, or the top one before row 0
        bmi +
        lda $d012
        cmp #100
        bcs -
+       lda #$1b                ; the screen on after the first frame
        sta $d011
        ; The VIC compares the low eight bits of sprite Y on PAL lines
        ; 256..311 too. Let the second match pass before rearming.
-       bit $d011
        bpl +
        lda $d012
        cmp #VC_LIGHT_Y+2
        bcc -
+       jsr voice_c
        jsr voice_a2            ; the next frame's bars
        jsr voice_t             ; and colours
        #digi_look
v_painted                       ; monitor checkpoint, all the jobs complete
        lda digi_active
        beq +
        lda #$21                ; the lights' sprites are done: the colours again
        #digi_ink
        jmp v_glass
+
        ; the screen stays: the drive checks go on on it, voice/gate.s
        lda v_map
        sta $01
        rts
v_map   .byte $37

; ---- the start: the charset, the screen, the colours, the sprites, the generated code and tables
voice_init
        ; its data under the BASIC ROM, its tables under the KERNAL: both out while it builds, the
        ; interrupts with them
        php
        sei
        lda $01
        pha
        lda #$35
        sta $01
        jsr v_sync
        ; The seven-cycle poll keeps the phase because 63 is divisible
        ; by seven. The timer starts with the screen still blank.
        lda #64
-       cmp $d012
        bne -
        pla
        sta $01
        plp
        rts
        ; an illegal mode, black, while it builds: only the sand's drive is on, its sprites at
        ; $0400: sand/sandc.s lift
v_init  lda #$7b
        sta $d011
        lda #0
        sta $d020
        sta $d021
        tax
-       sta VCS,x               ; the charset, the screen, the colours: clear
        sta VCS + $100,x
        sta VCS + $200,x
        sta VCS + $300,x
        sta VCS + $400,x
        sta VCS + $500,x
        sta VCS + $600,x
        sta VCS + $700,x
        sta VSCR,x
        sta VSCR + $100,x
        sta VSCR + $200,x
        sta VSCR + $2e8,x
        sta VCOL,x
        sta VCOL + $100,x
        sta VCOL + $200,x
        sta VCOL + $2e8,x
        inx
        bne -
        ldx #127                ; the bars' cells (codes 1-16)
-       lda v_barch,x
        sta VCS + VC_BU * 8,x
        dex
        bpl -
        ; the grid's: pages, with the final page ending at the last glyph
        ldx #0
-       .for off = 0, off < VC_NGRID, off += 256
        .if off + 256 <= VC_NGRID
        lda v_gridch + off,x
        sta VCS + VC_GRID * 8 + off,x
        .else
        lda v_gridch + VC_NGRID - 256,x
        sta VCS + VC_GRID * 8 + VC_NGRID - 256,x
        .endif
        .next
        inx
        bne -
        .for k, first, n, at in (0, VC_SUB0_C, VC_SUB0_N, VC_SUB0_AT), (1, VC_SUB1_C, VC_SUB1_N, VC_SUB1_AT)
        ; the lines above the names: put together where the drive checks have theirs, then
        ldx #(<v_sub0, <v_sub1)[k]
        lda #(>v_sub0, >v_sub1)[k]  ; to characters of their own
        jsr v_line
-       jsr v_letter
        lda v_left
        bne -
        ldx #n * 8 - 1
-       lda V_TILES + (first - VC_TXT_C) * 8,x
        sta VCS + at * 8,x
        dex
        cpx #$ff
        bne -
        .next
        jsr v_load_art
        lda #VC_OFF_MARK        ; the drives, all off yet, their marks and the start line
        sta v_ink
        ldx #3
v_ig_lp lda #1
        jsr v_box
        ldx v_r
        ldy #0
-       lda v_boxmark,y
        sta VSCR + VC_MARK_R * 40,x
        inx
        iny
        cpy #10
        bne -
        ldx v_c
        dex
        bpl v_ig_lp
        ldx #39
-       lda #VC_STARTLINE
        sta VSCR + VC_LINE_R * 40,x
        lda #VC_OFF_MARK
        sta VCOL + VC_LINE_R * 40,x
        dex
        bpl -
        lda #VC_SOLID           ; the bars' rows and the words': black characters
        ldx #179
-       sta VSCR + 9 * 40,x
        sta VSCR + 9 * 40 + 180,x
        cpx #160
        bcs +
        sta VSCR + VC_TITLE * 40,x
+       dex
        cpx #$ff
        bne -
        ldx #7
        txa
-       lda #$ff
        sta VCS + VC_SOLID * 8,x
        dex
        bpl -
        ; the drive goes, and the screen off: v_lock and the timer want no badlines
        lda #$0b
        sta $d011
        lda #0
        sta $d015
        sta $d010
        sta $d017
        sta $d01d
        sta $d01c
        sta $d01b
        lda $dd02               ; VIC bank 3 ($c000): its bits outputs, the serial lines low
        ora #3
        sta $dd02
        lda #0
        sta $dd00
        lda #$8a                ; the screen at $e000, the charset at $e800
        sta $d018
        lda #VC_CASE
        sta $d022
        lda #VC_SHADE
        sta $d023
        lda #$18                ; only the running drives use multicolour characters
        sta $d016
        jsr v_tables
        jsr v_gen
        jsr v_tgen
        lda #0                  ; the state
        sta v_f
        sta v_f + 1
        lda #<v_hb
        sta v_hp
        lda #>v_hb
        sta v_hp + 1
        sta v_scheme
        lda #VC_AGES
        sta v_age
        jsr v_init2             ; the history, caps and motion clocks
        jsr voice_a2            ; frame 0's bars
        jmp voice_t

; v_tables: TU, TD, SCL, RF (as voice.py tables())
v_tables
        ldx #0                  ; TL8, TH8
-       txa
        asl a
        asl a
        asl a
        sta V_TL8,x
        txa
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        clc
        adc #>VCS
        sta V_TH8,x
        inx
        bne -
        ldx #0
-       txa                     ; RF is three quarters height, at least 1 for a lit bar.
        asl a
        sta v_t
        txa
        clc
        adc v_t
        lsr a
        lsr a
        bne +
        cpx #0
        beq +
        lda #1
+       sta V_RF,x
        inx
        cpx #64
        bne -
        lda #0                  ; TU, TD: k = 0-4, v = 0-63: a = v - 8k (1-8, else blank)
        sta v_k
        sta v_k8
v_tk_lp ldx #0
-       txa
        sec
        sbc v_k8
        beq v_tz
        bmi v_tz
        cmp #8
        bcc +
        lda #8
+       sta v_t2                ; a
        clc
        adc #VC_BU - 1
        sta v_t
        lda v_t2
        clc
        adc #VC_BD - 1
        jmp +
v_tz    lda #VC_SOLID
        sta v_t
+       ldy v_k
        jsr v_ktab
        inx
        cpx #64
        bne -
        lda v_k8
        clc
        adc #8
        sta v_k8
        inc v_k
        lda v_k
        cmp #5
        bne v_tk_lp
        lda #0                  ; SCL: class c = 0-4: min(HMAX, v * (64 - 9c) / 64)
        sta v_k
        sta v_k9
        lda #<V_SCL
        sta v_q
        lda #>V_SCL
        sta v_q + 1
v_sc_lp lda #64
        sec
        sbc v_k9
        sta v_m
        lda #0
        sta v_p
        sta v_p + 1
        ldy #0
-       lda v_p + 1             ; acc / 64: its high byte * 4 + its low byte / 64
        asl a
        asl a
        sta v_t
        lda v_p
        rol a
        rol a
        rol a
        and #3
        ora v_t
        bne +
        lda #1                  ; the shared hairline in a pause
+       cmp #VC_HMAX
        bcc +
        lda #VC_HMAX
+       sta (v_q),y
        lda v_p
        clc
        adc v_m
        sta v_p
        bcc +
        inc v_p + 1
+       iny
        cpy #64
        bne -
        lda v_q
        clc
        adc #64
        sta v_q
        bcc +
        inc v_q + 1
+       lda v_k9
        clc
        adc #9
        sta v_k9
        inc v_k
        lda v_k
        cmp #5
        bne v_sc_lp
        rts
; TU/TD k's entry v = X: A the TD code, v_t the TU code; Y = k
v_ktab  pha
        lda v_ktl,y
        sta v_p
        lda v_kth,y
        sta v_p + 1
        txa
        tay
        lda v_t
        sta (v_p),y
        lda v_p
        clc
        adc #<(V_TD - V_TU)
        sta v_p
        lda v_p + 1
        adc #>(V_TD - V_TU)
        sta v_p + 1
        pla
        sta (v_p),y
        rts
v_k8    .byte 0
v_k9    .byte 0
v_ktl   .byte <(V_TU + range(5) * 64)
v_kth   .byte >(V_TU + range(5) * 64)

; Generate the mirrored bars at VGEN. For each column, voice.py bounds
; the number of stores by the loudest sample that can reach it. Include
; the peak cap's clearance so that a falling cap never leaves a stray dot.
v_gen
        lda #<VGEN
        sta v_q
        lda #>VGEN
        sta v_q + 1
        lda #0
        sta v_c                 ; i
v_gn_lp lda #$a4                ; ldy zp
        jsr v_emit
        lda v_c
        clc
        adc #v_vt
        jsr v_emit
        lda #0
        sta v_k
-       lda #$b9                ; lda TU+k*64,y
        jsr v_emit
        ldy v_k
        lda v_ktl,y
        jsr v_emit
        lda v_kth,y
        jsr v_emit
        lda #VC_MID - 1         ; up: row MID-1-k
        sec
        sbc v_k
        jsr v_rowsta
        inc v_k
        lda v_k
        ldy v_c                 ; the cap and bar cannot reach the rows above this
        cmp v_upper,y
        bne -
        lda #$be                ; ldx RF,y
        jsr v_emit
        lda #<V_RF
        jsr v_emit
        lda #>V_RF
        jsr v_emit
        lda #0
        sta v_k
-       lda #$bd                ; lda TD+k*64,x
        jsr v_emit
        ldy v_k
        lda v_ktl,y
        clc
        adc #<(V_TD - V_TU)
        php
        jsr v_emit
        plp
        lda v_kth,y
        adc #>(V_TD - V_TU)
        jsr v_emit
        lda #VC_MID             ; down: row MID+k
        clc
        adc v_k
        jsr v_rowsta
        inc v_k
        lda v_k
        ldy v_c                 ; the reflection is three quarters as high
        cmp v_lower,y
        bne -
        inc v_c
        lda v_c
        cmp #6
        bne +
        lda #$20
        jsr v_emit
        lda #<v_open
        jsr v_emit
        lda #>v_open
        jsr v_emit
        lda v_c
+       cmp #20
        beq +
        jmp v_gn_lp
+       lda #$60                ; rts
        jmp v_emit
; A = the row: sta row*40 + 19 - i, sta row*40 + 20 + i, on the screen
v_rowsta
        tax
        lda #0
        sta v_m
        sta v_r
        cpx #0
        beq +
-       lda v_m                 ; row * 40
        clc
        adc #40
        sta v_m
        bcc *+4
        inc v_r
        dex
        bne -
+       lda #$8d                ; sta row*40 + 19 - i
        jsr v_emit
        lda #19
        sec
        sbc v_c
        clc
        adc v_m
        php
        jsr v_emit
        plp
        lda v_r
        adc #>VSCR
        jsr v_emit
        lda #$8d                ; sta row*40 + 20 + i
        jsr v_emit
        lda #20
        clc
        adc v_c
        clc
        adc v_m
        php
        jsr v_emit
        plp
        lda v_r
        adc #>VSCR
        jmp v_emit
; v_emit: A as the next byte of the generated code (v_q); Y kept
v_emit  sty v_emy
        ldy #0
        sta (v_q),y
        ldy v_emy
        inc v_q
        bne +
        inc v_q + 1
+       rts
v_emy   .byte 0

; ---- voice_a: the drives on the grid, once their rows are past
voice_a
        lda v_f
        and #31
        tax
        lda V_H2 + 32,x         ; the clock of the lenses' reflection: faster with the voice
        clc
        adc V_H2 + 31,x
        adc V_H2 + 30,x
        adc V_H2 + 29,x
        .rept 6
        lsr a
        .next
        sec
        adc v_rotor
        sta v_rotor
        lda v_f + 1             ; drive 8 starts: a flash, then it runs
        bne v_a_run
        lda v_f
        cmp #VC_WAKE
        beq v_a_box
        cmp #VC_WOKEN
        bcc v_a_rev
        bne v_a_run
        lda #0
        .byte $2c
v_a_box lda #2
        ldx #0
        jsr v_box
        jmp v_flag              ; long before the others' turn
v_a_run lda V_H2 + 32,x         ; its activity light: the voice
        cmp #VC_TALK
        lda #VC_NODISK
        bcc +
        lda #VC_GREEN
+       sta VCOL + VC_BUSY
v_a_rev lda v_signal            ; from GENTLEMEN on the others rev up with it
        cmp #VC_REV_FROM
        bcc v_a_f
        lda V_H2 + 32,x
        lsr a
        lsr a
        lsr a
        tax
        lda v_rev,x
        cmp v_ink
        beq v_a_f
        jsr v_outline
v_a_f   jmp v_flag

        .section vhigh
; drives 9-11's boxes in colour A (off: outlines)
v_outline
        sta v_ink
        ldx #9
-       .for r = 0, r < 4, r += 1
        .for d = 1, d < 4, d += 1
        sta VCOL + (VC_BOX_R + r) * 40 + d * 10,x
        .next
        .next
        dex
        bpl -
        rts
        .send vhigh

; v_box: drive X's box (0-3) in state A: 0 running, 1 off (its outline in v_ink), 2 the flash as it
; starts; the marks before it with it (voice.py drive)
v_box   sta v_k
        stx v_c
        tay
        lda v_boxof,y           ; its codes: v_boxon, v_boxoff or v_boxfl
        tay
        lda v_boxat,x           ; its columns
        sta v_r
        tax
        clc
        adc #10
        sta v_m
-       .for r = 0, r < 4, r += 1
        lda v_boxon + 10 * r,y
        sta VSCR + (VC_BOX_R + r) * 40,x
        .next
        iny
        inx
        cpx v_m
        bne -
        ldx v_r
        ldy v_k
        beq v_bx_on
        lda v_ink
        dey
        beq +
        lda #1
+       jsr v_bx_in
        beq v_bx_mk             ; always
v_bx_on
-       .for r = 0, r < 4, r += 1
        lda v_boxink + 10 * r,y
        sta VCOL + (VC_BOX_R + r) * 40,x
        .next
        iny
        inx
        cpx v_m
        bne -
        lda v_c                 ; drive 8 has disk 1 in it: the intro came from it
        bne v_bx_mk
        ldy #VC_NSLOT - 1
        lda #VC_DISKIN
-       sta VCOL + VC_SLOT,y
        dey
        bpl -
v_bx_mk ldx v_r
        lda #VC_ON_MARK
        ldy v_k
        dey
        bne +
        lda #VC_OFF_MARK
+
-       sta VCOL + VC_MARK_R * 40,x
        inx
        cpx v_m
        bne -
        dey                     ; the flash has no number
        beq +
        lda v_c
        asl a
        asl a
        adc #VC_GRID            ; C = 0
        ldx v_r
        .for at in VC_PLATE_AT, VC_PLATE_AT + 1, VC_PLATE_AT + 40, VC_PLATE_AT + 41
        sta VSCR + at,x
        adc #1
        .next
+       rts
; drive X's box in colour A, its characters as they are
v_boxcol
        pha
        lda v_boxat,x
        tax
        clc
        adc #10
        sta v_m
        pla
v_bx_in
-       .for r = 0, r < 4, r += 1
        sta VCOL + (VC_BOX_R + r) * 40,x
        .next
        inx
        cpx v_m
        bne -
        rts
v_boxof .byte 0, 40, 80
v_boxat .byte 0, 10, 20, 30

; ---- voice_a2: the frame's voice into the history, its bars' heights (for voice_b)
voice_a2
        lda v_f                 ; the next frame in the voice history
        and #31
        sta v_fx
        tax
        ldy #0
        lda (v_hp),y
        sta V_H2,x
        sta V_H2 + 32,x
        jsr v_peaks             ; finish this frame before reusing v_vt
        ldx v_fx
        .for i = 0, i < 20, i += 1
        ldy V_H2 + 32 - i,x
        lda V_SCL + (i >> 2) * 64,y
        sta v_vt + i
        .next

        ; Only the first and last 20 frames need clipping. Enter the
        ; unrolled clear at the first bar outside the centre line.
        lda v_f + 1
        bne v_at_end
        lda v_f
        cmp #VC_GROW - 1
        bcs v_full
        adc #1                  ; CMP left carry clear
        bne v_clip
v_at_end
        lda #<VC_NF
        sec
        sbc v_f
        tax
        lda #>VC_NF
        sbc v_f + 1
        bcc v_none
        bne v_full
        txa
        cmp #VC_END
        bcs v_full
        .byte $2c               ; BIT abs skips the zero load, keeping A
v_none  lda #0
v_clip  asl a
        asl a
        clc
        adc #<v_clear
        sta v_clear_pc + 1
        lda #>v_clear
        adc #0
        sta v_clear_pc + 2
        lda #0
v_clear_pc
        jmp v_clear
v_clear
        .for i = 0, i < 20, i += 1
        sta v_vt + i
        sta V_PK + i
        .next
        .cerror * - v_clear != 80, "meter clip needs four bytes per column"
v_full  rts

v_rowl  .byte <(VSCR + range(25) * 40)
v_rowh  .byte >(VSCR + range(25) * 40)


; All eight sprites do double duty above and below the visible
; picture. No extra interrupt competes with the 126-cycle sample player.
V_BEACONS = $e640
V_FLAGS = $fc40
v_card = $06
v_index = $08
v_edge = $09
v_signal = $0a
v_load_art
        ldx #0
-       lda v_type,x            ; the words' characters, cut out of black
        eor #$ff
        sta VCS + VC_TYPE*8,x
        lda v_type+256,x
        eor #$ff
        sta VCS + VC_TYPE*8+256,x
        inx
        bne -
        ldx #63                 ; the flag: sections 0, 2, 4, 6, and 0 again as 8
-       .for t = 0, t < 4, t += 1
        lda v_cloth + 64*t,x
        sta V_FLAGS + 128*t,x
        .next
        lda v_cloth,x
        sta V_FLAGS + 512,x     ; over the player's colours, not in use yet
        dex
        bpl -
        ; the ones between: 12 pixels on, a line from the one before and the one after
        ldx #0
v_la_ln .for h = 0, h < 512, h += 256
        lda V_FLAGS + h + 1,x
        sta V_FLAGS + h + 64,x
        lda V_FLAGS + h + 2,x
        sta V_FLAGS + h + 65,x
        lda V_FLAGS + h + 128,x
        sta V_FLAGS + h + 66,x
        lda V_FLAGS + h + 129,x
        ldy #4
-       asl a
        rol V_FLAGS + h + 66,x
        rol V_FLAGS + h + 65,x
        rol V_FLAGS + h + 64,x
        dey
        bne -
        .next
        inx
        inx
        inx
        cpx #63
        bne +
        ldx #128
+       cpx #128 + 63
        bne v_la_ln
        ldx #127
-       lda v_beacon,x
        sta V_BEACONS,x
        dex
        bpl -
        lda #$ff
        sta v_index
        lda #0
        sta v_signal
        rts

; RSEL is high at the 24-row comparison, low at the 25-row comparison.
; Only the first block of the meter draw runs before this window.
v_open
-       bit $d011
        bmi +
        lda $d012
        cmp #248
        bcc -
        lda #$13
v_border
        sta $d011
        lda digi_active         ; its zero page is the KERNAL's again after the end
        beq +
        lda #$3f                ; no colours in the open borders: the last one is black
        #digi_ink
+       rts

        .section vhigh
; Below the drives, link eight unexpanded sprites into a 192-pixel flag.
; The two halves sample the same wave, four sprites per wavelength.
v_flag  lda #$80
        sta $d010
        lda #VC_FLAG_Y
        .for i = 0, i < 8, i += 1
        sta $d001+2*i
        .next
        ldx v_scheme            ; in the lights' colours
        .for i = 0, i < 8, i += 1
        lda #<(88+24*i)
        sta $d000+2*i
        lda v_flagink+i,x
        sta $d027+i
        .next
        lda v_f
        ldx v_index
        cpx #4
        bcs +
        lsr a
+       and #7
        tax
        .for i = 0, i < 4, i += 1
        lda v_flagptr+2*i,x
        sta VSCR+$3f8+i
        sta VSCR+$3fc+i
        .next
        rts
v_flagptr .byte (V_FLAGS-$c000)/64 + (range(14) & 7)

; Two hires sprites per lens. The smaller sprite number wins overlaps.
v_lenses
        lda #$88                ; the last pair is past 255
        sta $d010
        lda #$ff
        sta $d015
        lda #VC_LIGHT_Y
        .for i = 0, i < 8, i += 1
        sta $d001+2*i
        .next
        .for i = 0, i < 4, i += 1
        lda #<(VC_LIGHTS_X[i])  ; one over each drive
        sta $d000+2*i
        sta $d008+2*i
        .next
        .for j = 0, j < 2, j += 1
        lda #((V_BEACONS-$c000)/64+j)
        .for i = 0, i < 4, i += 1
        sta VSCR+$3f8+i+4*j
        .next
        .next
        rts
; v_lights: the lenses' sprites in the four starter's lights, in the colours that belong to this
; frame (v_times: when they change)
v_lights
        jsr v_lenses
        ldx v_signal
        lda v_times_lo,x
        cmp v_f
        bne +
        lda v_times_hi,x
        cmp v_f+1
        bne +
        inc v_signal
+       lda v_signal
        asl a
        asl a
        tax
        .for i = 0, i < 4, i += 1
        lda v_starters+i,x
        sta $d02b+i
        lda v_chrome+i,x
        sta $d027+i
        .next
        rts

        .send vhigh

; Wipe each word in four columns at a time, black between its letters; the old one goes just before.
v_poster
        ldx v_index
        inx
        lda v_f
        cmp v_cue_lo,x
        bne +
        lda v_f+1
        cmp v_cue_hi,x
        bne +
        stx v_index
        lda v_strip_lo,x
        sta v_card
        lda v_strip_hi,x
        sta v_card+1
        lda #0
        sta v_edge
        sta v_st
        sta v_age
+       ldx v_edge
        cpx #40
        bcc +
        jmp v_erase
+       txa
        adc #4
        sta v_edge
        txa
        asl a
        asl a
        tay
-       .for r = 0, r < 4, r += 1
        lda (v_card),y
        bne +
        lda #VC_SOLID
+       sta VSCR+(VC_TITLE+r)*40,x
        iny
        .next
        inx
        cpx v_edge
        bne -
        rts

        .section vhigh
; Clear the old word in five strokes so two never read as one.
v_erase ldx v_index
        lda v_cue_lo+1,x
        sec
        sbc v_f
        tay
        lda v_cue_hi+1,x
        sbc v_f+1
        bne +
        cpy #6
        bcs +
        tya
        asl a
        asl a
        asl a
        eor #$ff
        clc
        adc #41
        tax
        ldy #8
-       lda #VC_SOLID
        .for r = 0, r < 4, r += 1
        sta VSCR + (VC_TITLE+r)*40,x
        .next
        lda #0
        sta VSCR + VC_SUB_R*40,x  ; the line above a name with it
        inx
        dey
        bne -
+       rts
        .send vhigh
; voice_c: the frame's last part: the lights, the word, the small line; the frame counted
voice_c
        jsr v_lights
        jsr v_poster
        jsr v_subline
v_next  inc v_f                 ; the next frame
        bne +
        inc v_f + 1
+       inc v_hp
        bne +
        inc v_hp + 1
+       rts

        .section vhigh
; the line above a name (voice.py subtitle): SUB_LAG frames after the name's cue its codes, the
; frame before its row dark, then a column a frame lights up from the left: blue, purple, cyan
v_subline
        ldx v_index
        lda v_subx,x
        beq v_su_x
        lda v_st
        inc v_st
        sec
        sbc #VC_SUB_LAG
        beq v_su_cd
        bcs v_su_lt
        cmp #$ff
        bne v_su_x
        ldx #39
        lda #0
-       sta VCOL + VC_SUB_R * 40,x
        dex
        bpl -
v_su_x  rts
v_su_cd lda v_subend,x          ; its characters stand in a row
        sta v_t
        ldy v_subx,x
        lda v_subat,x
        tax
-       txa
        sta VSCR + VC_SUB_R * 40,y
        inx
        iny
        cpy v_t
        bne -
        rts
v_su_lt clc                     ; the front's column + 1
        adc v_subx,x
        tay
        .for ink in 6, 4, 3
        dey
        tya
        cmp v_subx,x
        bcc v_su_x
        cmp v_subend,x
        bcs +
        lda #ink
        sta VCOL + VC_SUB_R * 40,y
+
        .next
        rts
        .send vhigh

; v_init2: history, peaks, the caps' glyphs and the motion clocks.
v_init2 ldx #63
        lda #0
-       sta V_H2,x
        dex
        bpl -
        ldx #19
-       sta v_vt,x              ; the first peak pass precedes the first height calculation
        sta V_PK,x
        sta V_HD,x
        dex
        bpl -
        lda v_heat              ; silence, in the cool colours
        ldx #63
-       sta V_GQ,x
        dex
        bpl -
        lda #0                  ; the caps: BU a's glyph (none for a = 0), BAR at row y
        sta v_k
v_pg_lp ldx v_k
        lda v_pkga,x
        and #7
        sta v_t                 ; y
        lda v_pkga,x
        lsr a
        lsr a
        lsr a
        sta v_t2                ; a
        txa
        clc
        adc #VC_PK_MA
        tay
        lda V_TL8,y
        sta v_q
        lda V_TH8,y
        sta v_q + 1
        ldy v_t2
        beq +
        lda V_TL8 + VC_BU - 1,y
        sta v_p
        lda V_TH8 + VC_BU - 1,y
        sta v_p + 1
+       ldy #7
v_pg_y  lda #$ff
        ldx v_t2
        beq +
        lda (v_p),y
+       cpy v_t
        bne +
        lda #$3c ^ $ff          ; BAR
+       sta (v_q),y
        dey
        bpl v_pg_y
        inc v_k
        lda v_k
        cmp #VC_NPK
        bne v_pg_lp
        lda #0
        sta v_rotor
        rts
v_rotor .byte 0

; Peak caps above the bars drawn by VGEN. All peak state is in zero page.
; Peak p selects the row and the number of pixels above its baseline. If
; the bar reaches the same cell, one glyph draws both the bar and its cap.
        .section vglow
v_peaks
        .for i = 0, i < 20, i += 1
        lax v_vt + i
        cmp V_PK + i
        bcc +
        sta V_PK + i
        ldy #VC_PK_HOLD
        sty V_HD + i
        bne ++
+       dec V_HD + i            ; held to 0, then it falls
        bpl +
        dec V_PK + i
+       ldy V_PK + i
        txa
        sec
        sbc v_plim,y
        bcs +
        lda #0
+       clc
        adc v_pbase,y
        tax
        lda v_pcode,x
        ldx v_prow,y
        sta VSCR + 9 * 40 + 19 - i,x
        sta VSCR + 9 * 40 + 20 + i,x
        .next
        rts
        .send vglow

; ---- voice_t: the next frame's colours, for the player (voice.py Engine.colours): each voice
; height glows outwards from the bars' centre line, two lines a frame; the word's chrome, with its
; glint passing
        .section vglow
voice_t
        ldy v_signal
        lda v_flagof,y
        sta v_scheme
        lda v_rampof,y          ; the newest voice's place in the ramps
        ldx v_fx
        ldy V_H2,x
        clc
        adc v_heat,y
        sta V_GQ,x
        sta V_GQ + 32,x
        jsr V_BARS
        ldy v_age
        tya
        clc
        adc #1
        cmp #VC_AGAIN
        bcc +
        lda #0
+       sta v_age
        cpy #VC_AGES
        bcc +
        rts
+
        lda v_scheme
        asl a
        tax
        jsr V_WORD
        lda #1
        .for i = 0, i < VC_SHINE, i += 1
        ldx v_glint + i,y
        sta DIGI_BG,x
        .next
        rts

; Its unrolled halves, written at the start. V_BARS, for each distance d from the centre line (this
; frame's bars show the voice before the newest):
;       ldy V_GQ + 31 - d,x
;       lda v_ramps + UP[d],y           ; (glow.py UP, DOWN)
;       sta DIGI_BG + (its place above the line)
;       lda v_ramps + DOWN[d],y         ; (d = 1 to 16)
;       sta DIGI_BG + (below it)
; V_WORD: lda v_words + k,x, sta for the 16 of a word.
V_BARS  = $bc00
V_WORD  = V_BARS + 20 * 9 + 16 * 6 + 1
v_tgen  lda #<V_BARS
        sta v_q
        lda #>V_BARS
        sta v_q + 1
        ldy #0                  ; d
v_tg_d  lda #$bc                ; ldy abs,x
        jsr v_emit
        tya
        eor #$ff
        sec
        adc #<(V_GQ + 31)
        jsr v_emit
        lda #>V_GQ
        jsr v_emit
        tya
        cpy #10                 ; d, from 10 on d + 1
        adc #0
        jsr v_tg_l
        tya
        eor #$ff
        sec
        adc #VC_MIDDLE          ; its sample: glow.py place
        jsr v_tg_s
        tya
        beq +
        cpy #17
        bcs +
        asl a                   ; (3 d + 1) / 2
        sec
        adc v_tgy
        lsr a
        jsr v_tg_l
        tya
        clc
        adc #VC_MIDDLE
        jsr v_tg_s
+       iny
        sty v_tgy
        cpy #20
        bne v_tg_d
        lda #$60
        jsr v_emit
        ldy #0
-       lda #$bd                ; lda abs,x
        jsr v_emit
        tya
        clc
        adc #<v_words
        jsr v_emit
        lda #>v_words
        adc #0
        jsr v_emit
        tya
        clc
        adc #VC_WORDS
        jsr v_tg_s
        iny
        cpy #16
        bne -
        lda #$60
        jmp v_emit
v_tg_l  pha                     ; lda v_ramps + A,y
        lda #$b9
        jsr v_emit
        pla
        clc
        adc #<v_ramps
        jsr v_emit
        lda #>v_ramps
        adc #0
        jmp v_emit
v_tg_s  pha                     ; sta DIGI_BG + sample A's place: 40 (A & 3) + A / 4
        lda #$8d
        jsr v_emit
        pla
        pha
        and #3
        tax
        pla
        lsr a
        lsr a
        clc
        adc v_tg40,x
        jsr v_emit
        lda #>DIGI_BG
        jmp v_emit
v_tg40  .byte <DIGI_BG + range(4) * 40
v_tgy   .byte 0

        .send vglow

; ---- a line of text, in letters each as wide as it needs (voice/letters.py)
        ; the drive checks need it when the picture lies over the voice code
        .section vlate
V_TILES = VCS + VC_TXT * 8      ; its characters
; v_line: the line at A (high), X next: its first pixel, the number of its letters, their codes
v_line  stx v_from + 1
        sta v_from + 2
v_line2 jsr v_from
        sta v_pen
        and #$f8
        tax
        ldy #8                  ; its first character empty
        lda #0
-       sta V_TILES,x
        inx
        dey
        bne -
        jsr v_from
        sta v_left
        rts
v_from  lda $ffff               ; the line's next byte
        inc v_from + 1
        bne +
        inc v_from + 2
+       rts
; v_letter: the line's next letter, if there is one, over the character that the pen is in and into
; the next
v_letter
        lda v_left
        beq v_let9
        dec v_left
        jsr v_from
        tay
        ldx v_pen
        txa
        and #7
        sta v_t                 ; so many pixels to the right
        txa
        clc
        adc v_fontw,y
        sta v_pen
        tya
        asl a
        asl a
        asl a
        tay
        txa
        and #$f8
        tax
v_let1  lda #0
        sta v_t2
        lda v_font,y
        iny
        sty v_c
        ldy v_t
        beq +
-       lsr a
        ror v_t2
        dey
        bne -
+       ora V_TILES,x
        sta V_TILES,x
        lda v_t2
        sta V_TILES + 8,x
        ldy v_c
        inx
        txa
        and #7
        bne v_let1
v_let9  rts
        ; where its next letter goes, a pixel from column VC_TXT_C on
v_pen   .byte 0
v_left  .byte 0                 ; how many are left
        .send vlate
