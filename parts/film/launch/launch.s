; Start the Wulf64 film after the NUFLIX fade. Drive 8 joins the parked
; followers after loading the packed image. The title card goes on first, then
; the film unpacks around it and adopts all four nodes; it takes the card off
; when its sound rings are full (src/film_host.s, prime).
; The return code lives below the film. BOOT waits under I/O until playback ends.

        .cpu "6502"

        .weak
LDR_AT  = $8100                 ; the framework's loader, small build (the intro put it there)
NUFLIX_HUM = $80a0              ; the LED hook's last bytes: hum.s's numbers for the filter
NUFLIX_LEDOFF = $80fd           ; set at the fade
NUFLIX_FRAMES = $80fe           ; the picture's frames (a word: the intro's LED hook counts them)
MINPIC  = 400                   ; the picture's least time on the screen (8 s)
; PHXA's, PHXB's and PHXC's requests: track, sector, length, destination
RQA     = (41, 0, 1, $8400)
RQB     = (41, 0, 1, $e000)
RQC     = (41, 0, 1, $c000)     ; build.py: disk 1's raw pieces
LDR_DCMD = $0000                ; the loader's ld_dos command byte ('D'; build.py)
HEAD    = $8400                 ; what loads under the picture: PHXA and PHXC ($8400-$c3ff) with the
                                ; rest of this program and the film's pieces, PHXB ($e000 on) with
                                ; the title card and one more
PIECES  = [$e000]               ; the pieces, packed (tscrunch -i): the card, then the film in the
                                ; order in which none unpacks over another (build.py)
BOOTGO  = $0f00                 ; BOOT (parts/demo/boot.s, STASH): its start, its place,
BOOTAT  = $0f00                 ; where the film keeps it and its length
BOOTRAM = $d000
BOOTLEN = $0e00
FADET   = $c400                 ; the fade's data (fade_scan.py: nuflix_fade.bin, in PHXC)
        .endweak
FADEGO  = FADET + $a40          ; fade.s, after the fade's data

GOAT    = $0334                 ; the go and the end in the C64 (the film: $0400 and up)

        * = $8200
        jmp frame               ; PHX1 still loads at $8200
        jmp frame               ; NUFLIX enters at $8203
        ; its raster interrupt's LED hook ends here (parts/intro/driveby_start.s)
        jmp hum

; ---- frame: NUFLIX's main loop, once a frame ----
; The load starts at the picture's first frame: the LEDs wake and blink in the picture's interrupt
; all through it (the load takes several seconds under the picture, more than the wake)
frame   lda state
        beq fr_load
        cmp #1
        beq fr_hold
        cmp #2
        beq fr_fade
        jmp start
fr_load ldx #0                  ; the packed film: its first 15 KB ($8400-$bfff)
        jsr load
        ldx #rq_b - rq_a        ; its tail ($e000 on: the picture's unpacking used that RAM)
        jsr load
        ldx #rq_c - rq_a        ; its next 1 KB and the fade's data ($c000-$cfff)
        jsr load
        ; 'P', ldr81.s's park: drive 8 into the boot receiver, no reset into its DOS
        lda #$50
        sta LDR_DCMD
        jsr LDR_AT + 3
        inc state
        bne fr_x
fr_hold lda NUFLIX_FRAMES + 1   ; the picture on for MINPIC frames at least (the LED hook counts)
        cmp #>MINPIC
        bcc fr_x
        bne +
        lda NUFLIX_FRAMES
        cmp #<MINPIC
        bcc fr_x
+       lda #0
        sta count
        inc state
        bne fr_x
fr_fade jsr FADEGO              ; fade.s: the next steps; C = 1 when the picture is black
        bcc fr_x
        inc state               ; the next frame: start, the screen off
fr_x    jmp $40f0               ; NUFLIX's main loop; the LED hook runs in its interrupt

; load: the request at rq_a + X to the loader (LDR_AT + 6), then ld_load, from raster line 256
; on: the request's time without the interrupt (some 1,500 cycles) ends before NUFLIX's (line 41)
load    bit $d011
        bpl load
        ldy #0
-       lda rq_a,x
        sta LDR_AT + 6,y
        inx
        iny
        cpy #6
        bne -
        jmp LDR_AT

; The player reuses $033b for wf_adopt.
goimg
        .logical GOAT
go      sei
        jmp $1000
        .fill $0340 - *, 0
fin     sei
        ldx #$ff
        txs
        ldx #>(BOOTLEN + 255)
        ; BOOT from the RAM under the I/O area (build.py put it into the film's image) to its place
        lda #$34
        sta $01
        ldy #0
fin_c   lda BOOTRAM,y
        sta BOOTAT,y
        iny
        bne fin_c
        inc fin_c + 2
        inc fin_c + 5
        dex
        bne fin_c
        lda #$35                ; the streaming resident under BASIC is still live
        sta $01
        ldx #<BOOT_LDR
        ldy #>BOOT_LDR
        jsr PARK                ; drive 8 gets the loader, 9-11 the boot receiver
        lda #$37                ; the film ran with the KERNAL out
        sta $01
        ; the screen's page: the RAM test would set it, NUFLIX's set-up wrote over it
        lda #$04
        sta $0288
        ; the KERNAL's I/O, vectors and screen again (not its RAM test: it clears this page)
        jsr $fda3
        jsr $fd15
        lda #0                  ; its screen set-up ($ff5b) without the VIC's registers: that turns
        ; the screen on, with the film's bytes in it as text until it is clear
        sta $99
        lda #3
        sta $9a
        jsr $e51b               ; the editor's variables, the screen cleared
        ldx #$2f                ; the VIC's as the KERNAL has them, but the screen off and black
-       lda $ecb8,x
        cpx #$12                ; $d011
        bne +
        lda #$0b
+       cpx #$21                ; $d020, $d021
        beq +
        cpx #$22
        bne fin_v
+       lda #0
fin_v   sta $cfff,x
        dex
        bne -
        inx
        stx $02a6               ; PAL
        jsr $fddd               ; its interrupt's timer
        ; all lines released (the KERNAL's set-up leaves CLK asserted; the drives' receivers wait
        ; for the bus at rest)
        lda $dd00
        and #$c7
        sta $dd00
        jmp BOOTGO
        .cerror * > $0400, "the go and the end run past $03ff"
        .endlogical
goend

state   .byte 0
count   .byte 0
rq_a    .byte RQA[0], RQA[1]
        .word RQA[2], RQA[3]
rq_b    .byte RQB[0], RQB[1]
        .word RQB[2], RQB[3]
rq_c    .byte RQC[0], RQC[1]
        .word RQC[2], RQC[3]
        .include "hum.s"
        .cerror * > HEAD, "launcher overlaps its second half"
        .fill HEAD - *, 0

; ---- start: the picture stops, the title card goes on, the film unpacks and enters at go ----
; (with the packed film: build.py puts this at PHXA's head)
CARD    = $5800                 ; the card's colours, then its screen ($5c00), bitmap ($6000) and
                                ; sprites ($7f40): the film's free picture buffer, and the end of
                                ; the other one, the film's first piece
start   sei
        lda #0
        sta $d01a
        sta $d015
        sta $d011               ; the screen off: the fade ended in black
        sta $d020
        sta $d021
        ; the KERNAL's RS232 flags: NUFLIX's set-up overwrote $0280-$02a7, reset before restoring
        ; the KERNAL after the film
        sta $02a1
        lda #$ff
        sta $d019
        lda #$7f
        sta $dc0d
        lda $dc0d
        ldx #0
-       lda goimg,x
        sta GOAT,x
        inx
        cpx #goend - goimg
        bne -
        lda #$34                ; the RAM under the I/O area
        sta $01
        jsr piece               ; the card
        inc $01                 ; its colours, then the VIC: bank 1, multicolour bitmap
        ldx #0
-
        .for k in range(4)
        lda CARD + k * 250,x
        sta $d800 + k * 250,x
        .next
        inx
        cpx #250
        bne -
        lda #2                  ; a plain store: the lines are $dd02's
        sta $dd00
        ldx #0
-       ldy regs,x              ; (register, value), $ff ends; $d011 last, in the lower border
        bmi wait_b
        lda regs + 1,x
        sta $d000,y
        inx
        inx
        bne -
wait_b  bit $d011
        bpl wait_b
        lda #$3b
        sta $d011
        dec $01
        ldx #len(PIECES) - 1    ; the film
-       txa
        pha
        jsr piece
        pla
        tax
        dex
        bne -
        lda #$37
        sta $01
        jmp GOAT

; piece: the next one unpacked
piece   ldx at
        ldy at + 1
        inc piece + 1
        inc piece + 1
        inc piece + 4
        inc piece + 4
        .page
        jmp ts_unpack
at      .word PIECES
        .endp
        .include "../src/tsunpack.inc"
tsinc   inc tsget + 1
        rts
        .include "card.inc"     ; regs (build.py)
