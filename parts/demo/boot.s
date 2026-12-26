; parts/demo/boot.s - the demo chain's boot (parts/demo/build.py), a stand-in for the parts before:
; the framework's loader (wulf64/src/drive/ldr81.s) on drive 8, the boot receiver
; (wulf64/src/drive/boot81.s) on drives 9-11, then the joystick part from the raw tracks with its
; tune playing.
;
; The uploads, 9-11 first (a drive in its DOS answers ATN on DATA, which the loader's protocol
; cannot have): drives 9-11 get the boot receiver with the DOS's M-W and M-E. Drive 8 gets a small
; receiver (BS_AT) the same way, then the loader's program streamed into it at $0300 (a bit with
; each change of DATA, CLK the bit, ATN released: the parked drives take no notice), about 4 KB a
; second where M-W takes about 1.
; After the film (STASH), wf_park has already installed the drive 8 loader
; and parked 9-11, so only the C64 side needs copying.
;
; Then the joystick part's teaser, its tune, and the part, each unpacked as it comes
; (wulf64/src/c64/ldr.s ld_lunp, at LDR_AT, on the screen: the teaser shows bank 3). The tune starts
; under the teaser, from the exit's interrupt (parts/demo/xmusic.inc), and the part's start goes on
; with it (XM_FREE at XM_ON). All four drives end parked (WF_PARKMARK8).

        .weak
STASH   = 0                     ; 1: BOOTQ, no message, at $0f00: at most 4 KB, which the intro's film
                                ; (its drive 8 loader already installed) keeps in the RAM under the
                                ; I/O area and copies down at its end
LDR_AT  = $0400                 ; the loader's C64 side (LDRPRG built for it)
LDR81BIN = ""                   ; drive 8's program
BOOT81BIN = ""                  ; drives 9-11's (the boot receiver)
LDRPRG  = ""
LDRLEN  = 0
JOYGO   = $080d                 ; the joystick part's entry
TZGO    = $8000                 ; tease.py: the teaser's stage
; its tune's, where it starts (under the teaser: at the part's picture)
TUNE_INIT = $20b8
TUNE_PLAY = $20d3
        .endweak
XTRAMP  = $02a7
; the drives' receiver (clear of $0300 up to the loader's end, $06ff)
BS_AT   = $0700
NMIRTI  = LDR_AT + LDRLEN       ; an rti for the NMI vector: the tune's RAM holds none

zs      = $fb                   ; 2: copy source
zd      = $fd                   ; 2: copy destination

XM_PLAY = TUNE_PLAY
XM_FIRST = 95                   ; match the joystick display split from the first call
XM_CALLS = 2
XM_BANK = $35                   ; the tune ends up under the KERNAL
        .include "xmusic.inc"

        .if STASH
        * = $0f00               ; no BASIC line
        .else
        * = $0801
        .word +, 2026
        .null $9e, format("%d", start)
+       .word 0
        .endif

start   sei
        lda #0
        sta $035e               ; the tests' space hook: none yet
        sta $033b               ; WF_PARKFLAG: every drive is in its DOS
        .if !STASH
        lda #<msg
        ldy #>msg
        jsr $ab1e
        .endif
        ; the loader's C64 side to LDR_AT
        ldx #<ldrc
        ldy #>ldrc
        lda #<LDR_AT
        sta zd
        lda #>LDR_AT
        sta zd + 1
        lda #<LDRLEN
        sta cnt
        lda #>LDRLEN
        sta cnt + 1
        jsr copy
        lda #$40                ; rti
        sta NMIRTI
        cli
        .if !STASH
        ; drives 9-11: the boot receiver (M-W, M-E at $0300: as short as the stream's receiver)
        lda #9
        sta mdev
-       lda #<boot81
        sta zs
        lda #>boot81
        sta zs + 1
        lda #<(boot81_end - boot81)
        sta left
        lda #>(boot81_end - boot81)
        sta left + 1
        lda #>$0300
        jsr mw
        lda #>$0300
        jsr me
        inc mdev
        lda mdev
        cmp #12
        bne -
d8up    lda #8                  ; drive 8: the loader's program
        sta mdev
        lda #<ldr8
        sta zs
        lda #>ldr8
        sta zs + 1
        lda #<(ldr8_end - ldr8)
        sta plen
        lda #>(ldr8_end - ldr8)
        sta plen + 1
        jsr upload
        .endif
        sei
        ; the framework's convention: $DD00 bits 3-5 at 0, the lines with $DD02
        lda $dd00
        and #3
        sta $dd00
        lda #$3f
        sta $dd02
        lda #$35                ; the KERNAL out: the teaser's bitmap goes under it
        sta $01
; the teaser TEASE0 (tease.s, at TZGO), then the joystick part's tune, which starts under it, in the
; place of the part's picture (its own is under the teaser's bitmap), then the part. The teaser stays
; while the part sets the drives up; when it is off, the part moves the tune to its place and unpacks
; its picture (tunehome.s, parts/joystick/host.s st_on). The last steps run from page 2 (XTRAMP: the
; part loads over this)
tz_show lda #<NMIRTI            ; no interrupt comes: the KERNAL's are off below, the VIC's not on
        sta $fffa
        sta $fffe
        lda #>NMIRTI
        sta $fffb
        sta $ffff
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        cli
        ldx #<rq_tz
        ldy #>rq_tz
        jsr LDR_AT + 9
        jsr TZGO                ; it shows: the screen on, bank 3
        ldx #<rq_tune
        ldy #>rq_tune
        jsr LDR_AT + 9
        lda #0
        jsr TUNE_INIT
        sei
        lda #0
        sta XM_MUTE
        #xm_start               ; it plays from here (the interrupt's image to XM_AT)
        cli
tuneon                          ; the tests' mark
        ldx #<rq_joyb           ; the part from behind its picture on
        ldy #>rq_joyb
        jsr LDR_AT + 9
        ldx #<rq_home           ; tunehome.s and the picture, packed: as they are
        ldy #>rq_home
        jsr LDR_AT
        ldx #lt_end - lt_beg - 1
-       lda lt_beg,x
        sta XTRAMP,x
        dex
        bpl -
        jmp XTRAMP
lt_beg
        .logical XTRAMP
        ldx #<lt_rq
        ldy #>lt_rq
        jsr LDR_AT + 9          ; the part up to its picture
        jsr LDR_AT + 3          ; drive 8 parks
        lda #$a6                ; WF_PARKMARK8: all four parked
        sta $033b
        lda #XM_ON              ; the tune plays on into the part's start (CIA 2 is its)
        sta XM_FREE
        lda #$37
        sta $01
        jmp JOYGO
lt_rq   #rq_joya
        .cerror * > $0300, "the trampoline runs past page 2"
        .endlogical
lt_end

        .if !STASH
; upload: drive 8 gets the receiver (M-W, M-E), then plen bytes from (zs)
; into its $0300 on, and runs them
upload
        lda zs                  ; mw takes zs
        pha
        lda zs + 1
        pha
        lda #<bs
        sta zs
        lda #>bs
        sta zs + 1
        lda #<(bs_end - bs)
        sta left
        lda #0
        sta left + 1
        lda #>BS_AT
        jsr mw
        lda #>BS_AT
        jsr me
        pla
        sta zs + 1
        pla
        sta zs
        ldy #8                  ; the DOS's own acknowledge on DATA ends first: about 2 ms
-       dex
        bne -
        dey
        bne -
        sei                     ; the stream: ATN released, the KERNAL's way of driving the lines
        ; ($DD00 bits 3-5: 1 asserts): the receiver runs (DATA asserted, 256 samples in a row)
up_rdy  ldx #0
-       bit $dd00
        bmi up_rdy
        dex
        bne -
        lda $dd00
        ora #$10                ; CLK asserted: seen
        sta $dd00
-       bit $dd00               ; the receiver listens (DATA released)
        bpl -
        lda $dd00
        and #$ef                ; CLK released
        sta $dd00
        ldx #20                 ; it waits for that
-       dex
        bne -
        lda plen
        jsr sbyte
        lda plen + 1
        jsr sbyte
        ldy #0
up_lp   lda (zs),y
        jsr sbyte
        inc zs
        bne +
        inc zs + 1
+       lda plen
        bne +
        dec plen + 1
+       dec plen
        lda plen
        ora plen + 1
        bne up_lp
        lda $dd00               ; all released
        and #$c7
        sta $dd00
        cli
        rts

; sbyte: A to the receiver, LSB first: CLK = the bit (asserted: 1), DATA changes with each.
        ; a bit about 38 cycles: the drive takes one in about 17 us, a byte's end in about 45, the
        ; C64's own steps between bytes take 85
sbyte   sta sbv
        ldx #8
sb_bit  lda sdt                 ; sdt: DATA's state, changed each bit
        eor #$20
        sta sdt
        lda $dd00
        and #$cf
        lsr sbv
        bcc +
        ora #$10
+       eor sdt
        sta $dd00
        dex
        bne sb_bit
        rts

; mw: left bytes from (zs) to page A on drive mdev, 32 a command (M-W)
mw      sta mwa + 1
        lda #0
        sta mwa
mw_lp   lda left + 1
        bne +
        lda left
        beq mw_out
        cmp #32
        bcc ++
+       lda #32
+       sta mwn
        jsr cmdopen
        lda #"M"
        jsr $ffa8
        lda #"-"
        jsr $ffa8
        lda #"W"
        jsr $ffa8
        lda mwa
        jsr $ffa8
        lda mwa + 1
        jsr $ffa8
        lda mwn
        jsr $ffa8
        ldy #0
-       lda (zs),y
        jsr $ffa8
        iny
        cpy mwn
        bne -
        jsr $ffae               ; UNLISTEN: the drive takes it
        lda mwn                 ; on
        clc
        adc zs
        sta zs
        bcc +
        inc zs + 1
+       lda mwn
        clc
        adc mwa
        sta mwa
        bcc +
        inc mwa + 1
+       lda left
        sec
        sbc mwn
        sta left
        bcs mw_lp
        dec left + 1
        jmp mw_lp
mw_out  rts
; me: M-E at page A on drive mdev
me      sta mwa + 1
        jsr cmdopen
        lda #"M"
        jsr $ffa8
        lda #"-"
        jsr $ffa8
        lda #"E"
        jsr $ffa8
        lda #0
        jsr $ffa8
        lda mwa + 1
        jsr $ffa8
        jmp $ffae
cmdopen lda mdev                ; LISTEN, the command channel
        jsr $ffb1
        lda #$6f
        jmp $ff93

        .endif
; copy cnt bytes from X/Y to zd
copy    stx zs
        sty zs + 1
        ldy #0
cp_n    lda cnt
        ora cnt + 1
        beq cp_out
        lda (zs),y
        sta (zd),y
        inc zs
        bne +
        inc zs + 1
+       inc zd
        bne +
        inc zd + 1
+       lda cnt
        bne +
        dec cnt + 1
+       dec cnt
        jmp cp_n
cp_out  rts

        .if !STASH
; the drives' receiver (a drive in its DOS runs it with M-E): DATA asserted (it runs), until CLK
; is asserted, DATA released, until CLK is released; then the length (a word) and the bytes, a
; bit at each change of CLK or DATA (Krill's DRIVEGETBYTE 1581, as ldr81.s getbyte), to $0300 on;
; then into them
bs
        .logical BS_AT
        sei
        lda #$02
        sta $4001
-       lda $4001
        and #$04
        beq -
        lda #0
        sta $4001
-       lda $4001
        and #$04
        bne -
        jsr bs_gb
        sta bs_n
        jsr bs_gb
        sta bs_n + 1
        ldy #0
bs_lp   jsr bs_gb
bs_st   sta $0300,y
        iny
        bne +
        inc bs_st + 2
+       lda bs_n
        bne +
        dec bs_n + 1
+       dec bs_n
        lda bs_n
        ora bs_n + 1
        bne bs_lp
        jmp $0300
; bs_gb: A = the next byte: a bit at each change of DATA, CLK its value, the lowest first
bs_gb   lda #$80
bs_g1   pha
        lda $4001
        and #$05
        sta bs_l
-       lda $4001
        and #$05
        cmp bs_l
        beq -
        and #$04
        cmp #$04
        pla
        ror a
        bcc bs_g1
        rts
bs_n    .word 0
bs_l    .byte 0
        .cerror * > BS_AT + $100, "the receiver runs past its page"
        .endlogical
bs_end
        .cerror BS_AT < $0300 + (ldr8_end - ldr8), "drive 8's program runs into the receiver"

        .endif
        .include RQINC          ; parts/demo/build.py: rq_tz, rq_tune, rq_joyb, rq_home, and rq_joya,
                                ; a segment
cnt     .word 0
left    .word 0
plen    .word 0
mwa     .word 0
mwn     .byte 0
mdev    .byte 0
sbv     .byte 0
sdt     .byte 0
msg     .null 147, "THE PARTS BEFORE WOULD RUN HERE.", 13, 13, "LOADING...", 13
        #xm_image
        .if STASH
ldr8d   .word ldr8, ldr8_end - ldr8
        .else
boot81  .binary BOOT81BIN
boot81_end
        .endif
ldr8    .binary LDR81BIN
ldr8_end
ldrc    .binary LDRPRG, 2
        .if STASH
        .cerror * > $1f00, "BOOT is more than 4 KB"
        .endif
