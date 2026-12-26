; parts/demo/fade.inc - the tune of the part before plays on under the title card; here it fades
; out, while the next part sets up its drives. #fade_on puts fplay into the exit's interrupt
; (parts/demo/xmusic.inc) in place of the tune's call; #fade_code is fplay, where nothing loads.
; After FD_WAIT calls, a step down every FD_STEP; at the end XM_MUTE is set and the SID cleared: the
; next part may have the tune's memory (it waits for XM_MUTE).
;
; FD_PLAY   the tune's call
; FD_VOL    the byte its player has the volume in (0-15)
; FD_STILL  (address, byte) for each byte of its player to change, so that the song's own changes of
;           the volume no longer count: they would undo a step
; FD_KERNAL 1: its zero page has bytes that the KERNAL's serial code uses (wf_detect): the tune's
;           own are there only while it plays

        .weak
FD_KERNAL = 0
FD_WAIT = 1
FD_STEP = 10
FD_STILL = []
        .endweak
XM_MUTE = $0207                 ; parts/demo/xmusic.inc has these two
XM_OP   = $03bb                 ; the interrupt's jsr XM_PLAY: its address
FD_KZ   = $90
FD_KZN  = $16

fade_on .macro
        sei
        .for at, value in FD_STILL
        lda #value
        sta at
        .endfor
        .if FD_KERNAL
        ldx #FD_KZN - 1
-       lda FD_KZ,x
        sta fd_own,x
        dex
        bpl -
        .endif
        lda #<fplay
        sta XM_OP
        lda #>fplay
        sta XM_OP + 1
        cli
        .endm

fade_code .segment               ; a segment: its labels are global
fplay
        .if FD_KERNAL
        jsr fd_swap
        .endif
        dec fd_n
        bne +
        lda #FD_STEP
        sta fd_n
        dec fd_lev
        bmi fd_end
+       lda fd_lev
        cmp FD_VOL
        bcs +
        sta FD_VOL
+
        .if FD_KERNAL
        jsr FD_PLAY
        jmp fd_swap
        .else
        jmp FD_PLAY
        .endif
fd_end  inc XM_MUTE
        lda #0
        ldx #$18
-       sta $d400,x
        dex
        bpl -
        .if FD_KERNAL
fd_swap ldx #FD_KZN - 1
-       lda FD_KZ,x
        ldy fd_own,x
        sty FD_KZ,x
        sta fd_own,x
        dex
        bpl -
        rts
fd_own   .fill FD_KZN
        .else
        rts
        .endif
fd_n    .byte FD_WAIT
fd_lev  .byte 15
        .endsegment
