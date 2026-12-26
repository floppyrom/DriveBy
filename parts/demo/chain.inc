; chain.inc - the flock's place in the demo's chain (CHAIN = 1, parts/demo/build.py).
;
; The start: the part before parked the drives (wf_adopt) and its exit's interrupt plays its tune
; on, which fades out (parts/demo/xmusic.inc, fade.inc). xx_xmon says so (Z = 1): the interrupts
; stay on.
;
; The exit: space (or 3 at $035e, the tests' hook). Drives 9-11 go to the boot receiver, drive 8
; into the framework's loader (ldr8, its C64 side ldrc: both in the BASIC area, see host.s), the
; tune on from the exit's interrupt, the screen and the sprites off. The trampoline at XTRAMP
; loads the next part's script, which loads its pieces; then drive 8 parks as the others and the
; trampoline jumps to NEXTGO.

XTRAMP = $0780                  ; after the loader's C64 side at LDR_AT
        .weak
; spacex calls with the stick still, then the next part (0: never; the flock sets it:
; parts/flock/host.s IDLEN)
CHIDLE = 0
        .endweak
        .include "../demo/idle.inc"
sx_idlc .word 0

spacex  lda $035e               ; the tests' space (3)
cmp     #3
beq     sx_go
        .if CHIDLE
#idle CHIDLE, sx_idlc           ; nobody at the stick for IDLEN steps: the next part
bcs     sx_go
        .endif
lda     #$7f                    ; space: column 7 (PA7 is an output: $dc02), row 4
sta     $dc00
lda     $dc01
ldx     #$ff
stx     $dc00
and     #$10
beq     sx_go
rts
sx_go   ldx #<ldr8d
ldy     #>ldr8d
jsr     wf_park                 ; this part's interrupts play on meanwhile
        ; the next frame black from its top on (host.s itop), as xm_switch cuts the one it comes in
lda     #$7b
sta     itop_m + 1
-       bit itop_m + 1
bvs     -
lda     #0                      ; and none of its sprites: itop has just turned them on
sta     $d015
#xm_switch
lda     #0                      ; the sprites off, the screen off: the script shows a teaser
sta     $d015
lda     #$0b
sta     $d011
ldx     #0                      ; the C64 side to LDR_AT, the last steps to XTRAMP
-
        .for i := 0, i < LDRLEN, i += 256
lda     ldrc + i,x
sta     LDR_AT + i,x
        .endfor
inx
bne     -
ldx     #lt_end - lt_beg - 1
-       lda lt_beg,x
sta     XTRAMP,x
dex
bpl     -
jmp     XTRAMP
ldr8d   .word ldr8, ldr8_end - ldr8
lt_beg
        .logical XTRAMP
ldx     #<lt_rq
ldy     #>lt_rq
jsr     LDR_AT                  ; the script
jsr     NEXTSCRIPT              ; $01 at $35: the unpacker reads back what it wrote
jsr     LDR_AT + 3              ; drive 8 parks
lda     #WF_PARKMARK8
sta     WF_PARKFLAG
lda     #$37
sta     $01
        ; the exit's interrupt runs on into the next part's start, which uses CIA 2
lda     #XM_ON
sta     XM_FREE
jmp     NEXTGO
lt_rq   .byte LDSCRIPT_T, LDSCRIPT_S
        .word LDSCRIPT_N, NEXTSCRIPT
        .cerror * > $0800, "the trampoline runs into the next part"
        .endlogical
lt_end
; the start with the exit's interrupt of the part before running on: Z = 1
xx_xmon lda XM_FREE
cmp     #XM_ON
bne     +
lda     XM_AT                   ; pha: its image is there
cmp     #$48
+       rts
XM_PLAY = $0fcb                 ; Hyperclass, two calls a PAL frame
XM_FIRST = 98                   ; closest pair to 121/277 within 8-bit raster range
XM_LOW = 0
XM_CALLS = 2
; BASIC out: a part of the player lies there, parts/flock/player.s PLX
XM_BANK = $36
        .include "../demo/xmusic.inc"
#xm_image
