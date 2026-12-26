; DRIVE BY's intro, one C64 program. 64tass, PAL only.
;
; Started with LOAD"DRIVE BY",8,1 and RUN from disk 1.
; KabutoCrunch SFX first expands this complete image into RAM.
; Playback does not load or decrunch any additional sound file.
; The 14.2 s digi plays with parts/intro/digi_player.s, after Wil's 8-bit player.
; After playback the drive checks on the voice screen: drives 8-11 must each
; report 1581, with disks 2 and 3 (the film's sound) in drives 9 and 10. Then
; drives 9-11 park in the boot receiver (wulf64/src/drive/boot81.s, with M-W and
; M-E: off the bus), the framework's loader (PHXL, in this file: wulf64/src/c64/ldr.s's
; small build at $8100, wulf64/src/drive/ldr81.s in drive 8) loads the Phoenix
; film's launcher and NUFLIX from disk 1. The launcher loads the film while
; the picture shows. The film then adopts all four parked drives.
;
; Licenses: LICENSE (DRIVE BY), wulf64/LICENSE (Wulf64); the digi player's
; and the other third-party credits: CREDITS.md.
        .cpu "6502"

        .weak
LOGO_SFX_ENTRY = $080d
WF_FOLLOWERS = $6060
; PHXL: drive 8's loader program (wulf64/src/drive/ldr81.s) here, its C64
LDRAT = $0b00
LDR81LEN = 0                    ; side (wulf64/src/c64/ldr.s, LDR_MINI = 1, LDR_AT = $8100) at $0f00
RQA = (41, 0, 1, $8400)         ; PHXA's, DBLOGO's and PHX1's requests: track, sector,
RQL = (41, 0, 1, $0801)         ; length, destination (parts/film/launch/build.py: the raw pieces)
RQ1 = (41, 0, 1, $8200)
PHXLPRG = "phxl.prg"            ; PHXL (build/phoenix: the loader's two sides) and the boot
BOOT81BIN = "boot81.bin"        ; receiver (build/demo, wulf64/src/drive/boot81.s)
SIG9 = (0,) * 20                ; disks 2 and 3: their header's bytes 4-23, name and ID
SIG10 = (0,) * 20               ; parts/film/launch/build.py SIG
        .endweak
LDR_AT = $8100
; digi_player.s: NOPs before the timer starts, for the place in the raster line
DIGI_DELAY = 8
VOICE_DATA = $9700              ; voice/check.py runs the voice screen with its data here too

SETNAM = $ffbd
SETLFS = $ffba
LOAD = $ffd5
OPEN = $ffc0
CLOSE = $ffc3
CHKIN = $ffc6
CLRCHN = $ffcc
CHRIN = $ffcf
READST = $ffb7
CHROUT = $ffd2
GETIN = $ffe4

WF_DETECT = $6000
WF_DEVICES = $600c
FA = $ba
PTR = $fb

        * = $0801
        .word basic_next
        .word 2026
        .byte $9e
        .text "2064"
        .byte 0
basic_next
        .word 0

        * = $0810
intro_boot
        lda #$11
        sta intro_stage
        lda #$36                ; sid_fix lies under the BASIC ROM
        sta $01
        jsr sid_fix             ; an 8580: the digi's codebook through its map
        lda #$37
        sta $01

        ; The 14.2 s digi plays at once, with the voice screen (voice/voice.s:
        ; the starting grid, meters, starter lights, words and flag, screen dark
        ; while it builds). No DOS or Wulf64 scanning during it: both could
        ; interrupt its sample timing. The setup screen follows it.

        jsr voice_init
        jsr digi_start
        jsr voice_run
intro_audio_wait
        lda digi_active
        bne intro_audio_wait
        ; Restore the KERNAL keyboard IRQ's CIA1 timer settings after playback.
        sei
        lda #$25
        sta $dc04
        lda #$40
        sta $dc05
        lda #$81
        sta $dc0d
        lda #$11
        sta $dc0e
        cli
        jmp intro_gate

; ld_boot (wulf64/src/c64/ldboot.s): here until NUFLIX loads over it, with the boot receiver for
; drives 9-11 and PHXL (the framework's loader's two sides) after it
        .include "ldboot.s"
intro_ldr81_desc
        .word LDRAT, LDR81LEN
intro_boot81
        .binary BOOT81BIN
        .cerror * - intro_boot81 != 160, "the boot receiver is not 160 bytes"
        .cerror * > LDRAT, "ld_boot runs into PHXL"
        * = LDRAT
        .binary PHXLPRG, 2
        .cerror * > $1000, "PHXL runs past $0fff"

        * = $1000
        .include "digi_player.s"
        .include "voice/voice.s"
        .cerror * > $2000, "digi player and the voice screen overlap sample data"

        * = $2000
        ; The converter's file: 4 (a vector's samples), their number (one more than it has), then
        ; the codebook and the stream. The stream ends with a page (digi_player.s).
digi_book
        .binary "voice.digidata2", 3, 4*256
        .fill (-* - VOICE_VECTORS) & 255
digi_stream
        .binary "voice.digidata2", 3+4*256
digi_end
        .cerror <digi_end || digi_end - digi_stream != VOICE_VECTORS, "the digi's stream must end with a page"
        ; Wulf64's detector waits after it (copied to $6000 at the gate). The builder removes the
        ; PRG header.
embedded_setup
        .binary "embedded_wfsetup.bin"
embedded_setup_end
        ; voice/gate.s: what runs while the picture loads and after; not under a ROM
        .dsection vlate
        .cerror * > VOICE_DATA, "the gate's end runs into the voice screen's data"
        * = VOICE_DATA
        .include "voice_data.s" ; the voice screen's data: build/driveby/, from voice/voice.py

; Once, before the digi: on an 8580, every $D418 value of the codebook (made for the 6581) through
; the map to the 8580's (tools/digimap.py). The player and its timing stay as they are.
; It lies under the BASIC ROM: call it with $01 = $36.
sid_fix
        jsr sid_is_8580
        bcc _done
        ldx #0
_get
        ldy digi_book,x         ; both high bytes step a page at a time: the codebook's 4
        lda digi_map8580,y
_put
        sta digi_book,x
        inx
        bne _get
        inc _get + 2
        inc _put + 2
        lda _put + 2
        cmp #>(digi_book + 4 * 256)
        bne _get
        ldx #5                  ; and the picture's sound: the 8580's filter
_hum
        lda hum_8580,x
        sta nuflix_led_source + nuflix_hum - nuflix_led_hook,x
        dex
        bpl _hum
_done
        rts
hum_8580 .byte $00, $05, $13, 9, 50, $01
        .include "../demo/sidmodel.s"
digi_map8580
        .include "digimap.s"
        ; voice/gate.s: the drives and disks of the checks; the interrupt maps the ROM out
        .dsection vslots
        .cerror * > $b400, "the disks' drawing runs into the speech's colours"
        * = $b400
        .dsection vglow         ; voice/voice.s: the speech's colours
        .cerror * > $c000, "voice data overlaps the drive checks at $c000"

        * = $c000
intro_gate
        lda #$22
        sta intro_stage
        ; The digi has finished: the checks on the voice screen (voice/gate.s), then the four links.
        jsr vs_start

        ; Wulf64's detector to $6000 (digi bytes before).
        jsr intro_install_embedded
        lda #$23
        sta intro_stage
        lda $6000
        cmp #$4c
        beq detector_present
        lda #$e1
        sta intro_stage
        jmp intro_io_error
detector_present
        lda #$25
        sta intro_stage

; Drive 8 first: a live 1581 (the other three may still be switched off).
intro_wait_for_drive8
        lda #$0f                ; the drives talked to: their lights, their outlines
        sta vs_busy
        jsr bus_wait            ; one may still be starting up
        jsr WF_DETECT
        pha
        jsr intro_link_lights
        pla
        lda WF_DEVICES+0
        cmp #8
        bne intro_wait_for_drive8
        lda WF_DEVICES+1
        cmp #4
        bne intro_wait_for_drive8
        lda WF_DEVICES+2
        and #1
        beq intro_wait_for_drive8

        ; Drives 9-11 and disks 2 and 3 (all in their DOS): the grid shows what answers, the line of
        ; text what is missing; it waits here, looking again, until all are there.
        lda #$24
        sta intro_stage
intro_gate_look
        jsr intro_check
        php
        jsr vs_say
        plp
        bcs intro_gate_look
        lda #VST_GO             ; shown once the last disk is in its drive on the screen too
        sta vs_want

        ; Drives 9-11 into the boot receiver (M-W, M-E in their DOS): off the bus, waiting for their
        ; image. Then the framework's loader can run on drive 8 (a DOS would answer its ATN).
        lda #$30
        sta intro_stage
        lda #$0e
        sta vs_busy
        jsr intro_park
        bcs intro_load_error
        ; the flag to its end: ld_boot holds the interrupts for several frames
-       lda vs_wave
        cmp #VS_WAVES
        bcc -
        ; Load the launcher. Devices 9-11 stay in the standard boot receiver.
        lda #$31
        sta intro_stage
        lda #1
        sta vs_busy
        jsr intro_ldr
        ldx #18                 ; do the drives run side by side? (sides.s: it returns if they do)
        jsr intro_load
        ldx #<vs_want
        ldy #>vs_want
        jsr RQS[3]
        ldx #12
        jsr intro_load
        lda #$36
        sta intro_stage
        ; The packed NUFLIX picture now (over the voice code: vl_irq keeps the drives' lights
        ; going); the film's packed program comes under the picture (parts/film/launch/launch.s:
        ; PHXA at $8400-$bfff, which the picture and its unpacking leave alone).
        jsr vs_freeze
        ldx #6
        jsr intro_load
        lda #$33
        sta intro_stage
        ; the drives leave the grid, and it goes dark: leave.s
        jsr vl_launch
        jsr RQS[3] + 6
        ; Copy the picture's lamp hook out of high-memory staging
        ; into spent digi RAM before KabutoCrunch reuses the staging area.
        ; The hook touches only the four POWER lamps, never the logo.
        jsr intro_copy_led_hook
        lda #$55
        sta intro_stage
        jsr intro_sid_on
        jmp LOGO_SFX_ENTRY
intro_load_error
        jmp intro_io_error

; intro_park: drives 9-11 into the boot receiver (M-W of its 160 bytes to $0300, M-E). C = 1: a
; drive did not answer
intro_park
        lda #9
        sta lb_dev
-       lda #<intro_boot81
        sta lb_src
        lda #>intro_boot81
        sta lb_src + 1
        lda #160
        sta lb_left
        lda #0
        sta lb_left + 1
        sta $90
        lda #>$0300
        jsr ld_mw
        lda #>$0300
        jsr ld_me
        lda $90
        bmi +
        inc lb_dev
        lda lb_dev
        cmp #12
        bne -
        clc
        rts
+       sec
        rts

; intro_ldr: the framework's loader on drive 8 (its C64 side from PHXL's $0f00 to LDR_AT)
intro_ldr
        ldx #0
-       lda $0f00,x
        sta LDR_AT,x
        inx
        bne -
        ldx #<intro_ldr81_desc
        ldy #>intro_ldr81_desc
        jmp ld_boot

; intro_check: drives 9-11 and disks 2 and 3, each on its own, the grid following. While a drive is
; missing (the missing ones pulse): who is there, and Wulf64's follower scan when that changes. A
; disk's header is read as soon as its drive answers, whatever the others do, and not again once it
; is right (a drive gone: its disk read again when it is back). C = 0: all there.
intro_check
        lda intro_drv_ok
        cmp #$0e
        beq intro_chk_dsk
        eor #$0e                ; the drives not found yet
        sta vs_busy
        ; who is there; the framework's scan only when that changes: it is the KERNAL's, and a drive
        ; switched on during it would stop the screen
        lda #11
        sta intro_expected_dev
        lda #0
        sta intro_there
-       lda intro_expected_dev
        jsr bus_there
        rol intro_there
        dec intro_expected_dev
        lda intro_expected_dev
        cmp #9
        bcs -
        asl intro_there         ; bits 1-3, as vs_lit
        lda vs_live
        and #$0e
intro_answers                   ; tests/intro/disks.py
        cmp intro_there
        beq +
        jsr WF_FOLLOWERS
+       jsr intro_link_lights   ; drives 8-11: a live 1581 each
        lda vs_live
        and #$0e
        sta intro_drv_ok
        lda vs_lit
        and #$0e
        lsr a                   ; a disk with no drive: not in
        and intro_disk_ok
        sta intro_disk_ok
intro_chk_dsk
        lda intro_drv_ok        ; disk 2: drive 9 there, the disk not checked yet
        and #2
        beq +
        lda intro_disk_ok
        and #1
        bne +
        lda #9
        ldx #0
        jsr intro_disk
+       lda intro_drv_ok        ; disk 3: drive 10
        and #4
        beq +
        lda intro_disk_ok
        and #2
        bne +
        lda #10
        ldx #20
        jsr intro_disk
+       jsr vs_indisk
        lda intro_drv_ok
        cmp #$0e
        bne intro_check_miss
        lda intro_disk_ok
        cmp #3
        bne intro_check_miss
        clc
        rts
intro_check_miss
        sec
        rts

; Store hook source at $C900 while the logo SFX is loaded. $8000
; is old digi data and remains safe while the NuFLIX image is displayed.
intro_copy_led_hook
        ldx #0
intro_copy_led_next
        lda nuflix_led_source,x
        sta nuflix_led_hook,x
        inx
        cpx #nuflix_led_hook_bytes
        bne intro_copy_led_next
        lda #0
        sta NUFLIX_FRAMES
        sta NUFLIX_FRAMES + 1
        sta NUFLIX_LEDOFF
        rts

; Wulf64's detector to its place, over the digi's spent bytes.
intro_install_embedded
        ldx #0
-       .for p = 0, p < (embedded_setup_end - embedded_setup + 255) / 256, p += 1
        lda embedded_setup + 256 * p,x
        sta $6000 + 256 * p,x
        .next
        inx
        bne -
        rts

intro_io_error
        lda #VST_ERR
        sta vs_want
intro_error_loop
        jmp intro_error_loop

intro_expected_dev .byte 0
intro_stage .byte 0             ; $11 audio, $22 the checks, $23 the detector in, $25 drive 8, $24
                                ; drives 9-11 and the disks, $30 drives 9-11 parked, $31 the
                                ; launcher, $36 NUFLIX, $33 loaded, $55 logo
; intro_load: the request at intro_rqs + X to the loader (LDR_AT + 6), then ld_load
intro_load
        ldy #0
-       lda intro_rqs,x
        sta LDR_AT+6,y
        inx
        iny
        cpy #6
        bne -
        jmp LDR_AT
intro_rqs
        .byte RQA[0], RQA[1]
        .word RQA[2], RQA[3]
        .byte RQL[0], RQL[1]
        .word RQL[2], RQL[3]
        .byte RQ1[0], RQ1[1]
        .word RQ1[2], RQ1[3]
        .byte RQS[0], RQS[1]
        .word RQS[2], RQS[3]
        ; The speech runs these effects between SID stores. Moving a branch
        ; across a page changes the timing. Keep the same origin as voice/check.py.
        .cerror * > $c24c, "drive checks overlap the speech effects"
        * = $c24c
        .dsection vhigh         ; voice/voice.s: the words and the reveals
        .cerror * > $c820, "DRIVE BY's intro gate runs into the lamps' helpers at $C820"

        * = $c820
intro_link_lights = vs_links    ; voice/gate.s

; The SID on for the picture's sound (parts/film/launch/hum.s), without the click a 6581 makes when
; its volume jumps: from 0 to 15 in 90 ms, between two steps by switching from one to the other
; every 23 cycles, for longer and longer on the higher one. Voice 1 goes onto the low-pass filter
; before it.
intro_sid_on
        lda #$41
        sta $d417
        ldx #$10
        ldy #0
_on     tya
        clc
_ac     adc #0
        sta _ac + 1
        txa
        adc #0
        sta $d418
        iny
        bne _on
        inx
        cpx #$1f
        bne _on
        stx $d418
        rts

        .cerror * > $c900, "DRIVE BY's setup effects collide with NUFLIX frame hook"

; The NUFLIX picture's lamp hook: it lights the four drawn drives' green
; activity lamps (their red power lamps stay lit). The displayer's two
; raster interrupt handlers end in JMP $EA81 below the picture; both are
; replaced with JMP $8000, so this runs once per PAL frame, also while the
; main loop is busy loading (its $4104 JMP $40F0 goes to the Phoenix
; launcher). It ends in the picture's sound (parts/film/launch/hum.s, at $8206).
; The four lamp masks light one after the other, 8 frames apart; once all
; are lit, they blink together every 12 frames. All other bitmap bytes
; remain untouched.
        * = $c900
nuflix_led_source
        .logical $8000
nuflix_led_hook
        php
        pha
        txa
        pha
        tya
        pha
        lda $fb
        pha
        lda $fc
        pha

        inc NUFLIX_FRAMES       ; the picture's frames: parts/film/launch/launch.s holds it
        bne +
        inc NUFLIX_FRAMES + 1
+       dec nuflix_led_timer
        beq nuflix_led_update
        jmp nuflix_led_restore
nuflix_led_update
        ; parts/film/launch/fade.s: the lamps stay as they are while the fade darkens their lines
        lda NUFLIX_LEDOFF
        bne nuflix_led_restore
        ldx nuflix_led_phase
        inx
        cpx #7
        bne +
        ldx #5                  ; 5=all off, 6=all red
+       stx nuflix_led_phase
        lda nuflix_led_states,x
        sta nuflix_led_mask
        lda #8                  ; quick stagger on power-up
        cpx #5
        bcc +
        lda #12                 ; steady 2.08-Hz synchronized blinking
+       sta nuflix_led_timer

nuflix_led_paint                ; the new mask chosen, the lamps not yet painted: tests/intro/run.py
        ldx #0
        ldy #0
nuflix_led_next
        lda nuflix_led_lo,x
        sta $fb
        lda nuflix_led_hi,x
        sta $fc
        lda nuflix_led_groups,x
        and nuflix_led_mask
        beq nuflix_led_off
        lda nuflix_led_original,x
        jmp nuflix_led_write
nuflix_led_off
        lda nuflix_led_dim,x
nuflix_led_write
        sta ($fb),y
        inx
        cpx #nuflix_led_count
        bne nuflix_led_next

nuflix_led_restore
        pla
        sta $fc
        pla
        sta $fb
        pla
        tay
        pla
        tax
        pla
        plp
        ; parts/film/launch/hum.s: the sound; it ends NUFLIX's raster interrupt
        jmp $8206

; Phase 0 starts all OFF, then 1/3/7/15 light one extra drive each
; step. Phases 5 and 6 alternate ALL OFF / ALL ON indefinitely.
nuflix_led_phase .byte $ff
nuflix_led_timer .byte 1
nuflix_led_mask .byte 0
nuflix_led_states .byte 0,1,3,7,15,0,15
nuflix_led_lo
        .binary "led_lo.bin"
nuflix_led_lo_end
nuflix_led_hi
        .binary "led_hi.bin"
nuflix_led_original
        .binary "led_on.bin"
nuflix_led_dim
        .binary "led_off.bin"
nuflix_led_groups
        .binary "led_group.bin"
        .cerror * > $80a0, "the LED hook runs into the sound's numbers"
        .fill $80a0 - *, 0
        ; parts/film/launch/hum.s: the filter's start, stop, steps up and down, end
nuflix_hum
        .byte $00, $30, $70, 41, 200, $18
nuflix_led_hook_end
        .here
nuflix_led_count = nuflix_led_lo_end - nuflix_led_lo
nuflix_led_hook_bytes = nuflix_led_hook_end - nuflix_led_hook
NUFLIX_FRAMES = $80fe           ; a word after the hook; parts/film/launch/launch.s reads it
; not 0: the hook writes no lamps; parts/film/launch/fade.s sets it
NUFLIX_LEDOFF = $80fd
        .cerror nuflix_led_hook + nuflix_led_hook_bytes > NUFLIX_LEDOFF, "the LED hook runs into its flags"
        .cerror nuflix_led_hook_bytes > 255, "the NUFLIX lamp hook exceeds one copy page"
        .cerror * > $cb00, "the NUFLIX lamp hook's copy overlaps the strings at $CB00"

; The gate's disk checks, then the voice screen's drive checks (voice/gate.s) and its words.
        * = $cb00
; intro_disk: drive A (9 or 10) holds disk 2 or 3 (X: its signature's offset, 0 or 20): its
; header (track 40, sector 0, U1 into a buffer channel), bytes 4-23 (the name and the ID) against
; SIG9 or SIG10. Right: its bit in intro_disk_ok (bit 0 drive 9's, bit 1 drive 10's)
intro_disk                      ; A = the device, X = its signature's offset
        sta intro_disk_dev
        ldy #2                  ; its activity light
        cmp #9
        beq +
        ldy #4
+       sty vs_busy
        stx intro_disk_sig
        lda #0
        sta intro_disk_bad
        jsr bus_wait            ; here and below: the drive can be busy with its disk, for a second
                                ; if it has none, and the screen goes on
        lda #1                  ; OPEN 2,dev,2,"#"
        ldx #<intro_hash
        ldy #>intro_hash
        jsr SETNAM
        lda #2
        ldx intro_disk_dev
        ldy #2
        jsr SETLFS
        jsr OPEN
        bcs intro_disk_err
        jsr bus_wait
        lda #intro_u1_end - intro_u1  ; OPEN 15,dev,15,"U1:2 0 40 0"
        ldx #<intro_u1
        ldy #>intro_u1
        jsr SETNAM
        lda #15
        ldx intro_disk_dev
        ldy #15
        jsr SETLFS
        jsr OPEN
        bcs intro_disk_err
        jsr bus_wait
        ldx #2
        jsr CHKIN
        bcs intro_disk_err
        lda #0
        sta intro_disk_i
-       jsr CHRIN               ; the KERNAL keeps no register here
        ldy intro_disk_i
        cpy #4
        bcc +
        ldx intro_disk_sig
        cmp intro_sigs,x
        beq intro_disk_same
        inc intro_disk_bad
intro_disk_same
        inc intro_disk_sig
+       inc intro_disk_i
        lda intro_disk_i
        cmp #24
        bne -
        beq intro_disk_close
intro_disk_err
        inc intro_disk_bad
intro_disk_close
        jsr CLRCHN
        jsr bus_wait
        lda #15
        jsr CLOSE
        lda #2
        jsr CLOSE
        lda #0
        sta vs_busy
        lda intro_disk_bad
        bne +
        lda intro_disk_dev      ; 9: bit 0, 10: bit 1
        sec
        sbc #8
        ora intro_disk_ok
        sta intro_disk_ok
+       rts

; The bus without the KERNAL's waits. A drive that is starting up, or busy with its disk, takes no
; byte for a while, seconds even, and the KERNAL waits for it with the interrupts off: the screen
; would stand still. These send what the KERNAL would, with the interrupts on in that wait. Call
; them between two KERNAL calls, with nobody talking or listening. (No jumps into the KERNAL's own
; routines: JiffyDOS's differ.)

; bus_wait: until every drive takes a byte (an UNLISTEN)
bus_wait
        jsr bus_atn
bus_unlisten
        lda #$3f
        jsr bus_byte
        jsr bus_free            ; ATN free, then CLK and DATA
        lda $dd00
        and #$cf
        sta $dd00
        cli
        rts

; bus_there: is there a drive with the number A? C = 1: yes. (LISTEN and its command channel, then
; UNLISTEN: with ATN free only the one that listens holds DATA)
bus_there
        ora #$20
        pha
        jsr bus_atn
        pla
        jsr bus_byte
        lda #$6f
        jsr bus_byte
        jsr bus_free
        lda $dd00
        eor #$80
        asl a
        php
        jsr bus_atn
        jsr bus_unlisten
        plp
        cli
        rts

bus_atn                         ; ATN and CLK low, DATA free; 1 ms: whoever is there holds DATA low
        sei
        lda $dd00
        and #$df
        ora #$18
        sta $dd00
        ldx #200
-       dex
        bne -
        rts

bus_free                        ; ATN free, CLK low
        lda $dd00
        and #$f7
        sta $dd00
        ldx #20
-       dex
        bne -
        rts

bus_byte                        ; the byte A, with ATN low
        sta bus_out
        ldx vs_ph
        lda $dd00
        and #$ef                ; CLK free: ready to send
        sta $dd00
bus_look
        bit $dd00               ; DATA free: all of them ready too
        bmi bus_ready
        lda vs_wake             ; the interrupt counts on: vs_drives
        bne bus_wake
        inc vs_wake
bus_wake
        cli
        nop
        sei
        cpx vs_ph
        beq bus_look
bus_late                        ; an interrupt came between
        ldx #2
        bne bus_look            ; always
bus_ready
        ; A drive that is ready and gets nothing for 0.25 ms takes the byte for the last one and
        ; says so:
        cpx vs_ph
        ; DATA low for a moment. The bits would get lost in that, so after an interrupt DATA has to
        ; be
        beq +
        ldx #40                 ; free for 0.4 ms first
-       bit $dd00
        bpl bus_late
        dex
        bne -
+       lda #0
        sta vs_wake
        lda $dd00
        ora #$10
        sta $dd00
        ldx #8
bus_bit                         ; bit 0 first
        lda $dd00
        lsr bus_out
        bcs +
        ora #$20
+       sta $dd00
        jsr bus_short
        lda $dd00               ; CLK free: the bit is there
        and #$ef
        sta $dd00
        jsr bus_short
        lda $dd00
        and #$df
        ora #$10
        sta $dd00
        dex
        bne bus_bit
-       bit $dd00               ; they have it: DATA low within 1 ms (2, then never mind)
        bpl +
        dex
        bne -
+       rts
bus_short                       ; 28 cycles with its jsr
        ldy #3
-       dey
        bne -
        rts
bus_out .byte 0

intro_disk_ok .byte 0
intro_there .byte 0             ; who answers on the bus (bits 1-3)
intro_drv_ok .byte 0            ; drives 9-11 found (bits 1-3, as vs_lit)
intro_disk_dev .byte 0
intro_disk_sig .byte 0
intro_disk_bad .byte 0
intro_disk_i .byte 0
intro_hash .byte $23            ; "#"
intro_u1 .byte $55, $31, $3a    ; "U1:" (bytes: the same with 64tass -a)
        .text "2 0 40 0"
intro_u1_end
intro_sigs
        .byte SIG9
        .byte SIG10
        .include "voice/gate.s"

        .cerror * > $d000, "the gate and the voice screen's checks overlap I/O at $D000"

