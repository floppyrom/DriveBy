; parts/demo/xmusic.inc - the tune goes on while the demo's next part loads. A part's exit (with
; SPACEX) runs wf_park with its own interrupt still playing the tune, then xm_switch: at line
; XM_MID it turns its own interrupts off and this one on, in the same instant, so no call is
; missed (or at XM_MID2 in the lower border, if the part's interrupts keep it from seeing
; XM_MID). Then xm_io and xm_restor where it called IOINIT and RESTOR (they stop CIA 2's timers,
; mute the SID and take the vector), and xm_stop in its trampoline after the loader's uninstall,
; before the next part's unpacker (which overwrites the tune). xm_image puts the interrupt's
; code (104 bytes, copied by xm_start) where the part has room.
;
; The interrupt is VIC raster lines, XM_CALLS a PAL frame (1, 2 or 4, evenly spaced), code in
; the tape buffer (XM_AT .. $03fb), variables in the BASIC input buffer (XM_VARS): the next part
; loads over the part. Not CIA 1's timer: the KERNAL's serial code reads $dc0d,
; which clears its flag. Serial code may hold the interrupts off for longer than a call's period
; at times, so the calls are counted by time: CIA 2's timer A runs one call's period (out
; of step with the raster lines), timer B counts its underflows, and each interrupt
; plays the calls due, at most two at once: after a stall the tune catches up at twice its speed,
; and no call is lost. It works with the KERNAL in (through $0314) or out (through $fffe in RAM),
; and calls XM_PLAY with $01 at XM_BANK. XM_COUNT (a word) counts the calls for the tests.
;
; A trampoline that jumps to the next part with this interrupt on (a part loaded by loadcompd: no
; unpacker) sets XM_FREE to XM_ON first: that part's start uses CIA 2's timers. Then one call
; each interrupt, until the part sets up its own. The part sees it with xm_on, and keeps the
; interrupts on until then (the KERNAL out: $fffe leads here too).
;
; The tune plays on under the teaser. When the next part is loaded, parts/demo/fade.inc puts its
; own routine in place of the tune's call (XM_OP): that one fades the tune out, clears the SID and
; sets XM_MUTE, and from then on the calls fall away. The next part's tune starts from the part's
; own interrupt.
;
; In: XM_PLAY, XM_CALLS, XM_BANK ($35: a tune under the KERNAL; $37 otherwise). Uses A and X
; (xm_switch: and Y).

        .weak
; after $035e and $035f: the tests' space hook, WF_PARKFLAG's old place
XM_AT   = $0360
XM_VARS = $0200
XM_FIRST = 60                   ; two calls per frame, first raster line
XM_LOW  = 1                     ; 0: xm_switch at XM_MID only (a part with no room for more)
        .endweak
XM_COUNT = XM_VARS              ; word: the calls
xm_n    = XM_VARS + 2           ; the next raster line's index
xm_last = XM_VARS + 3           ; timer B's low byte at the last interrupt
xm_due  = XM_VARS + 4           ; calls due, not played yet (stalls stay below 256 periods)
xm_max  = XM_VARS + 5           ; calls left in this interrupt
XM_FREE = XM_VARS + 6           ; XM_ON: one call an interrupt, CIA 2 not read
XM_MUTE = XM_VARS + 7           ; not 0: the calls fall away, not counted (fade.inc sets it, and the
                                ; teaser after the film, till boot.s starts a tune; xm_switch
                                ; clears it, xm_start keeps it)
XM_ON   = $a5
XM_CARDT = $ba00                ; tunehome.s waits here for the joystick part (st_tune, st_on)
XM_CARDN = 9                    ; pages, at most
        .cerror XM_MUTE != $0207, "fade.inc and tease.s have XM_MUTE at $0207"
XM_PERIOD = 63 * 312 / XM_CALLS
; the first raster line; the others 312 / XM_CALLS apart
XM_L0   = XM_CALLS == 4 ? 20 : XM_FIRST
; At 4x leave room for the image copy, badlines and up to 19 lines of entry jitter.
XM_MID  = XM_L0 + (XM_CALLS == 4 ? 16 : 156 / XM_CALLS)
XM_MID2 = XM_LOW ? XM_MID + 312 - 312 / XM_CALLS : XM_MID  ; the frame's last such line

; the picture and the sprites off from the lower border on, so no frame shows half of what follows;
; before xm_switch, where the part's interrupts leave $d011 alone (A = 0 after it)
xm_black .macro
-       bit $d011
        bpl -
        ; no display from the next frame on, and black till then: an illegal mode. $0b would show
        ; the rest of this one as text
        lda #$6b
        sta $d011
        lda #0
        sta $d015
        .endm

xm_switch .macro
        .if XM_MID2 >= 256
        ; line XM_MID (or up to 20 after, if an interrupt of the part's ran over it), the part's
        ; interrupt still on; or XM_MID2 in the lower
-       ldy #0
        lda $d011
        bmi +                   ; border (up to 18 after), where no sprite interrupt runs: a part
        ; whose interrupts cover XM_MID's lines every frame (the soft bodies' sprites in the middle
        ; of the screen) gets there
        lda $d012
        sec
        sbc #XM_MID
        cmp #20
        bcs -
        bcc ++
+       iny                     ; Y = 1: the next line is the first
        lda $d012
        sec
        sbc #XM_MID2 - 256
        cmp #18
        bcs -
+
        .else
        ; line XM_MID (or up to 20 after, if an interrupt of the part's ran over it), the part's
        ; interrupt still on
-       lda $d012
        sec
        sbc #XM_MID
        cmp #20
        bcs -
        lda $d011
        bmi -
        .endif
        sei
        lda #0                  ; the part's interrupts off
        sta $d01a
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #$ff
        sta $d019
        lda #0                  ; the tune plays on: no teaser yet
        sta XM_MUTE
        #xm_start
        inc xm_last             ; first raster comes before the first timer underflow. Count that
                                ; first call once on handoff.
        .if XM_MID2 >= 256
        dey
        bne +
        sty xm_n                ; the lower border: the next line is the first
        lda xm_lines
        sta $d012
+
        .endif
        cli
        .endm

xm_start .macro                 ; xm_copy, then xm_setup
        #xm_copy
        #xm_setup
        .endm

; xm_copy: the interrupt's image to XM_AT (where no part loads: it may come long before xm_setup)
xm_copy .macro
        ldx #0
-       lda xm_beg,x
        sta XM_AT,x
        inx
        cpx #xm_end - xm_beg
        bne -
        .endm

; xm_setup: the interrupt on (its image at XM_AT already: xm_copy), the tune from its next call
xm_setup .macro
        lda #0
        sta XM_COUNT
        sta XM_COUNT + 1
        sta xm_due
        sta XM_FREE
        lda #1 % XM_CALLS       ; the next line (XM_MID is just past)
        sta xm_n
        lda #$ff
        sta xm_last
        lda #<xm_k
        sta $0314
        lda #>xm_k
        sta $0315
        lda #<xm_h
        sta $fffe
        lda #>xm_h
        sta $ffff
        lda xm_lines + 1 % XM_CALLS  ; all the lines are below 256
        sta $d012
        lda $d011
        and #$7f
        sta $d011
        lda #0                  ; CIA 2: timer B counts timer A's underflows from $ffff, timer A
        sta $dd0e               ; one call's period, from now, offset from the lines
        sta $dd0f
        lda #<(XM_PERIOD - 1)
        sta $dd04
        lda #>(XM_PERIOD - 1)
        sta $dd05
        lda #$ff
        sta $dd06
        sta $dd07
        lda #$51                ; timer B: count timer A's underflows, load, start
        sta $dd0f
        lda #$11                ; timer A: continuous, load, start
        sta $dd0e
        lda #$ff
        sta $d019
        lda #1
        sta $d01a
        .endm

; xm_io: what IOINIT does for the KERNAL's serial code, but not CIA 2's timers (the tune's clock)
; nor the SID's volume. In: \1 = $dd00 (the VIC bank, the bus lines' bits 3-5 at 0)
xm_io   .macro
        lda #$7f
        sta $dc0d
        lda #$08                ; CIA 1's timers stopped, one-shot (the serial code's timeouts)
        sta $dc0e
        sta $dc0f
        ldx #0
        stx $dc03
        stx $dd03
        dex
        stx $dc02
        lda #\1
        sta $dd00
        lda #$3f
        sta $dd02
        lda $dc0d
        .endm

; xm_restor: RESTOR (the KERNAL's vectors), the tune's interrupt kept
xm_restor .macro
        sei
        jsr $fd15
        lda #<xm_k
        sta $0314
        lda #>xm_k
        sta $0315
        cli
        .endm

xm_stop .macro
        ; the next part's unpacker: silent, and the raster interrupt off before its cli
        sei
        lda #0
        sta $d01a
        sta $d418
        sta $dd0e               ; CIA 2's timers stopped
        sta $dd0f
        lda #$ff
        sta $d019
        ; the KERNAL's interrupt again (a plain next part: the screen output's cli)
        lda #$31
        sta $0314
        lda #$ea
        sta $0315
        .endm

; the interrupt's image (xm_start copies it to XM_AT): the part puts it where it has room
xm_image .segment               ; a segment: its labels are global
xm_beg
        .logical XM_AT
xm_h    pha                     ; from $fffe: the KERNAL out
        txa
        pha
        tya
        pha
xm_k    lda #$ff                ; from $0314: the KERNAL pushed A, X, Y
        sta $d019
        ldx xm_n                ; the next line
        inx
        cpx #XM_CALLS
        bcc +
        ldx #0
+       stx xm_n
        lda xm_lines,x
        sta $d012
        lda XM_FREE
        bne xm_fr
        ldx $dd06               ; timer B: the periods since the last interrupt (its low byte)
        txa
        eor #$ff                ; due += last - now: last + ~now + 1
        sec
        adc xm_last
        stx xm_last
        clc
        adc xm_due
        .byte $2c               ; bit: over the next store
xm_fr   lda #1                  ; one call
        sta xm_due
        lda #2                  ; at most two calls now
        sta xm_max
xm_call lda xm_due
        beq xm_out
        dec xm_due
        lda XM_MUTE
        bne xm_nx
        inc XM_COUNT
        bne +
        inc XM_COUNT + 1
+       lda $01
        pha
        lda #XM_BANK
        sta $01
xm_jsr  jsr XM_PLAY
        .cerror xm_jsr + 1 != $03bb, "fade.inc has XM_OP at $03bb"
        pla
        sta $01
xm_nx   dec xm_max
        bne xm_call
xm_out  pla
        tay
        pla
        tax
        pla
        rti
        .if XM_CALLS == 1
xm_lines .byte 60
        .elsif XM_CALLS == 2
xm_lines .byte XM_FIRST, XM_FIRST + 156
        .else
xm_lines .byte 20, 98, 176, 254
        .endif
        .cerror * > $03fc, "the exit's interrupt runs past the tape buffer"
        .endlogical
xm_end
        .endsegment
