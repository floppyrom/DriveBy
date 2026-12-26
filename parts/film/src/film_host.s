; Phoenix Rising, the film, for four parked 1581s. Wulf64 fills three rings while
; CIA 2 plays alternate pages of the two sound streams, one byte per 126 cycles.
; Drives 9 and 10 put the song's $D418 values through a map as they read them (Wulf64's
; diskmap, tools/digimap.py): louder, and for the SID in this C64.
        .cpu "6502"
WF_RESIDENT = $b200
WF_SETUP = $1800
        .include "wulf64.inc"
SCENES = 8
FILM_RETURN = $0340
RING = 24
RA = $80
RB = RA + RING
RP = $04
SHOW = TOP - 2                  ; the black above the picture ends on this line,
LAST = TOP + 158                ; and that below it is made from this one on, two before its first
        .cerror TOP != 67, "irq_down's YSCROLLs are for a picture from line 67 on"
PHASE = 3449 + 63 * (TOP - 51)  ; from line 259 to the first sample, on line 10 of the next frame,
                                ; cycles: it puts the samples where the ripples' $d016 comes right
                                ; after the picture's last column
; the title card stays on at least this long once the drives read (1/15 s)
CARDT = 35
; the first picture's screen, until the title card has gone (then the watch's: fx.AWAY)
SCREEN0 = $cc00
PRING = 5                       ; the page after the ring: a copy of its first page's head
RX = $1800
        .weak
STEP = 5
        .endweak
        .cerror (RB + RING) * 256 > WF_RESIDENT, "sound rings overlap Wulf64"
        .cerror RX + WF_DK_RXLENX > $3b00, "Wulf64 receiver overlaps unpacker"

        * = $1000
entry
        sei
        cld
        ldx #$ff
        txs
        lda #$35
        sta $01
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #0
        sta $dc0e
        sta $dd0e
        sta $dd0f
        ; the title card, launch/launch.s, stays on until the sound rings are full
        sta $d01a
        lda #2
        sta $dd00
        lda #$3f
        sta $dd02
        lda #WF_PARKMARK8
        sta WF_PARKFLAG
        wf_adopt
        jsr wf_install
        bcs setup_error
        lda #WF_D8_ALONE
        jsr wf_wake
        jsr sid_is_8580         ; an 8580: its map into the drives' package, over the 6581's
        bcc +
        ldx #0
-       lda map8580,x
        sta package + MAP_IN_PACKAGE,x
        inx
        bne -
+
        ldx #<job
        ldy #>job
        jsr wf_job
        bcs setup_error
        ldx #<frame_block
        ldy #>frame_block
        jsr wf_frame
        bcs setup_error
        ldx #nmi_end - nmi - 1
-       lda irq_image,x
        sta nmi,x
        dex
        bpl -
        ; the title card's time from here on, by CIA 1: timer A 65,536 cycles, B counts them
        ldx #3
        lda #$ff
-       sta $dc04,x
        dex
        bpl -
        lda #$51
        sta $dc0f
        lda #$11
        sta $dc0e
prime
        jsr dc_service
        lda even + WF_DK_WRITE
        cmp #RING - 1
        bne prime
        lda odd + WF_DK_WRITE
        cmp #RING - 1
        bne prime
        ; CARDT of them; the film's unpacking and wf_install took 2.5 s before
        lda $dc06
        cmp #256 - CARDT
        bcs prime
        lda #0
        sta $dc0e
        sta $dc0f
-       bit $d011               ; the card off in the lower border, black for a frame
        bmi -
-       bit $d011
        bpl -
        lda #$6b
        sta $d011
        ldx #0
        stx $d015
        ; the first picture's screen to its place, where the card had its own
-       lda SCREEN0,x
        sta $5c00,x
        lda SCREEN0 + $100,x
        sta $5d00,x
        lda SCREEN0 + $200,x
        sta $5e00,x
        lda SCREEN0 + $300,x
        sta $5f00,x
        inx
        bne -
        jsr film_init
        lda #0
        ldx #$18
-       sta $d400,x
        dex
        bpl -
        lda #$0f
        sta $d405
        sta $d40c
        sta $d413
        lda #$ff
        sta $d406
        sta $d40d
        sta $d414
        lda #$49
        sta $d404
        sta $d40b
        sta $d412
        lda #$ff
        sta $d415
        sta $d416
        lda #3
        sta $d417
        lda #<nmi
        sta $fffa
        lda #0
        sta $fffb
        lda #$40                ; rti, for the sound's interrupts to end on
        sta $dd0c
        lda #$81
        sta $dd0d
        lda $dd0d
        lda #225                ; in this black frame its sprites do not show: they are above
-       cmp $d012
        bne -
        ; the first frame's effects before the sound: what the lower border's interrupt works out
        ; shows in the next frame, so the pictures run one frame ahead of the samples and each shows
        ; with its own
        jsr film_frame
        jsr start_timer
        inc playing
        lda #<irq_down
        sta $fffe
        lda #>irq_down
        sta $ffff
        lda #53
        sta $d012
        lda #1
        sta $d019
        sta $d01a
        cli
main
        jsr dc_service
        jsr fs_pump
        lda finished
        beq main
        ; No further service calls are needed. Arm the short last page once both
        ; drives' last data have arrived, and wait for the NMI to stop itself.
drain
        lda odd + WF_DK_READ
        cmp odd + WF_DK_WRITE
        bne drain
        ; the page has just begun: its beq does not branch meanwhile
        lda #tail_test - (nmi_test + 2)
        sta nmi_test + 1
        lda #$d0                ; bne
        sta nmi_test
-       lda playing
        bne -
        jmp film_exit

; Return the disks even on a failed read. A failed stream can never fill its
; ring, so never block waiting for it, even while priming or unpacking.
stream_error
        lda #WF_DK_ERROR
setup_error
        sta error
film_exit
-       bit $d011               ; the last picture whole; the sound has stopped
        bpl -
film_off
        sei
        lda #$7f
        sta $dd0d
        sta $dc0d
        lda #0
        sta $dd0e
        sta $d01a
        sta $d418
        sta $d020
        sta $d015
        ; the screen off counts from the next frame: till then the VIC's illegal mode, black. $0b
        ; would show the rest of this one as text
        lda #$6b
        sta $d011
        lda error
        bne fail_stop
        jmp FILM_RETURN

playing .byte 0
error   .byte 0
finished .byte 0
qmin    .byte 2 * RING
qmax    .byte 0
        .cerror * > $1200, "main overlaps controller"
        * = $0f00
; ---- the raster interrupts, each naming the next (all start in one page): line LAST the black
; below the picture and the frame's work (the cut or the effects); lines 53, 59 and 63 the picture's
; place on the screen (irq_down, irq_down2, irq_down3; black above it, whatever the flash); line
; SHOW the picture, the shake, the flash, all worked out before (film_top); then, if the scene has
; them, its own (a scene with a split: film_split) and the ripples' lines. The effects are
; interrupted by the others, whose registers go into their own code. The odd lines have no sound
; interrupt of their own, and those here are no bad lines ----
raster_irq
        pha
        ; YSCROLL 7: no more bad lines, so nothing of the character row below the picture, whose
        ; place the sprites' pictures have
        lda top_11 + 1
        ora #4
        sta $d011
        txa
        pha
        tya
        pha
        jmp lower_border        ; its work is further up: here only the entries must be in one page
; the picture's first bad line comes on line 67, two character rows late, and with it all of the
; picture: YSCROLL is 7 till line 53, then 4, from line 59 on 2 and from line 63 on 3, and matches
; none of the lines 51 to 66. No sample comes right before these lines whose page changes: they are
; never more than a line late
irq_down
        sta id_a + 1
        lda #$7c
        sta $d011
        lda #59
        sta $d012
        lda #<irq_down2
        bne id_out
irq_down2
        sta id_a + 1
        lda #$7a
        sta $d011
        lda #63
        sta $d012
        lda #<irq_down3
id_out
        sta $fffe
        lda #1
        sta $d019
id_a
        lda #0
        rti
irq_down3
        sta it_a + 1
        stx it_x + 1
        lda #$7b
        sta $d011
        ; the next sample, on line 64, the last of its page? Then the interrupt on line SHOW would
        ; be late: now
        ldx sample + 1
        inx
        beq now_top
        lda #SHOW
        sta $d012
        lda #<irq_top
        sta $fffe
        lda #1
        sta $d019
        bne it_x
irq_top
        sta it_a + 1
        stx it_x + 1
now_top
        lda #1
        sta $d019
next_line
        ldx #LAST               ; the next interrupt: its line, its place
next_irq
        lda #<raster_irq
        stx $d012
        sta $fffe
top_16
        lda #$18
        sta $d016
        nop
        nop
        nop
        nop
top_11
        lda #$7b
top_21
        ldx #0
        sta $d011               ; in the border, after line SHOW
        ; no flash: it is black, and no store, for on the C64C's VIC a store shows a grey dot
        beq +
        ; a flash: from the picture's first line on, so a line later, with a sample in between
        jsr lb_rts
        jsr lb_rts
        nop
        stx $d021
+
        lda cooldown
        bne it_x
        inc graphics_frames
        bne it_x
        inc graphics_frames+1
it_x
        ldx #0
it_a
        lda #0
        rti
; the ripples' first line (odd): from the next sample on each writes $d016 too, from the scene's
; waves
rip_on
        sta ro_a + 1
        lda #1
        sta $d019
        lda z_at
        sta rip_wave + 1
        lda #>rip_tail
        sta nmi_out + 2
        lda z_off
        sta $d012
        lda #<rip_off
        sta $fffe
ro_a
        lda #0
        rti
; and their last (odd): the sound's interrupt as it was, $d016 back in the border
rip_off
        sta rf_a + 1
        lda #1
        sta $d019
        lda #$dd
        sta nmi_out + 2
        lda #LAST
        sta $d012
        lda #<raster_irq
        sta $fffe
        nop
        nop
        nop
rip_16
        lda #$18
        sta $d016
rf_a
        lda #0
        rti
film_split
        jmp $ffff               ; the scene's own interrupt: fx_scene
        .cerror (>raster_irq) != (>film_split), "the interrupts in two pages"
in_frame .byte 0
graphics_frames .word 0

        .cerror * > $1000, "IRQ reaches entry"
; The picture ring is below the program. The framework generates its receiver
; over setup and the uploaded package once neither image is needed.
        * = $1500
job
        .byte 0,0,0,WF_DISK,STEP
        .word streams
        .fill 4,0
        .byte WF_JF_IDLE,0
        .word package,RX
frame_block .word 0
streams .byte 3
even
        .byte 9,(1 + START_A / 40) | WF_DK_MAP,START_A % 40
        .word SOUND_PAGES + RESERVED
        .byte RA,RING
        .fill 5,0
odd
        .byte 10,(1 + START_B / 40) | WF_DK_MAP,START_B % 40
        .word SOUND_PAGES + RESERVED - 1
        .byte RB,RING
        .fill 5,0
picture
        .byte 8,1,0
        .word PIC_PAGES
        .byte RP,PRING
        .fill 5,0
        .cerror * - even != 3 * WF_DK_LEN, "stream table layout"
; The next page is set before the finished one is released: should VIC stalls ever stretch
; this past 126 cycles, the NMI that comes inside it plays the right byte, not a released page's.
; That one needs this one acknowledged, and takes over back + 1: so A goes on the stack here.
advance_page
        bit $dd0d
        lda back + 1
        pha
        inc rip_wave + 1        ; the ripples keep their place: these two lines stay as the last
        stx save_x
        ldx sample + 2
        cpx #RB
        bcs from_odd
        lda odd + WF_DK_READ
        adc #RB                 ; carry clear
        sta sample + 2
        lda advance - RA,x
        sta even + WF_DK_READ
        ldx save_x
        pla
        rti
from_odd
        lda even + WF_DK_READ
        adc #RA - 1             ; carry set
        sta sample + 2
        lda advance - RA,x
        sta odd + WF_DK_READ
        ldx save_x
        pla
        rti
save_x  .byte 0
        .include "../../demo/sidmodel.s"
advance
        .byte (range(2 * RING) + 1) % RING

; Keep the header, BAM and DEL art on track 40. They pass through the rings
; but never reach the SID. Change one successor for just the turn crossing
; the directory. Use pages still to play, independent of drive rotation.
directory_jump .macro
        gap := DIRECTORY - \2
        after := SOUND_PAGES + RESERVED - gap - \4
        slot := (gap - 1) % RING + \3
        lda \1 + WF_DK_LEFT
        clc
        adc queued
        tax
        lda \1 + WF_DK_LEFT + 1
        adc #0
        cmp #>after
        bcc _plain
        bne _check
        cpx #<after
        bcc _plain
        beq _plain
_check
        cmp #>(after + 14)
        bcc _skip
        bne _plain
        cpx #<(after + 14)
        bcs _plain
_skip
        ; At a prolonged read retry the queue can include some or all of the
        ; directory. Discount all five before the low-water check in this turn.
        lda queued
        sec
        sbc #RESERVED
        bcs +
        lda #0
+       sta queued
        lda #(gap + RESERVED) % RING
        jmp _set
_plain
        lda #gap % RING
_set
        sta advance + slot
        .endm
room    .macro
        lda \1 + WF_DK_WRITE
        sec
        sbc \1 + WF_DK_READ
        bcs +
        adc #RING
+       sta queued
        .endm

; dc_service: the streams served (wf_service), a finished or failed one noted; then how full the
; sound rings are
dc_service
        jsr wf_service
        bcc +
        inc finished
+       lda even + WF_DK_STAT
        ora odd + WF_DK_STAT
        ora picture + WF_DK_STAT
        and #WF_DK_ERROR
        bne stream_error
        #room even
        #directory_jump even, START_A, 0, 0
        lda queued
        sta sum
        #room odd
        #directory_jump odd, START_B, RING, 1
        lda queued
        clc
        adc sum
        sta sum
        lda playing
        beq dc_out
        jsr guard
        lda even + WF_DK_STAT
        ora odd + WF_DK_STAT
        bne dc_out
        lda sum
        cmp qmax
        bcc +
        sta qmax
+       cmp qmin
        bcs dc_out
        sta qmin
dc_out
        rts
queued  .byte 0
sum     .byte 0
; A prolonged retry can exceed the buffered audio. Hold the song and
; effects together before a ring runs dry. At EOF let the last pages drain.
guard
        lda cooldown
        beq +
        lda even + WF_DK_STAT
        bne resume_odd
        lda sum
        sec
        sbc queued
        cmp #12
        bcc guard_out
resume_odd
        lda odd + WF_DK_STAT
        bne resume_audio
        lda queued
        cmp #12
        bcc guard_out
resume_audio
        lda #0
        sta cooldown
        jmp start_timer         ; as at the start: the samples keep their place on the frame
+       lda even + WF_DK_STAT
        bne guard_odd
        lda sum
        sec
        sbc queued
        cmp #6
        bcc hold
guard_odd
        lda odd + WF_DK_STAT
        bne guard_out
        lda queued
        cmp #6
        bcs guard_out
hold
        lda #0
        sta $dd0e
        inc cooldown
        inc holds
guard_out
        rts
cooldown .byte 0
holds   .byte 0

; An unrecoverable error must not feed stale bytes to the SID or dispatch
; unverified picture code. Show the failing device and keep its status.
fail_stop
        lda #2
        sta $d020
        lda #0
        sta $d021
        lda #3
        sta $dd00
        lda #$14
        sta $d018
        lda #$08
        sta $d016
        ldx #0
        lda #32
-       sta $0400,x
        sta $0500,x
        sta $0600,x
        sta $0700,x
        inx
        bne -
        ldx #msg_end - msg - 1
-       lda msg,x
        sta $05e5,x
        lda #1
        sta $d9e5,x
        dex
        bpl -
        ldx #0
-       lda even + WF_DK_STAT,x
        cmp #WF_DK_ERROR
        beq found
        txa
        clc
        adc #WF_DK_LEN
        tax
        cpx #3 * WF_DK_LEN
        bcc -
        bcs setup_msg
found
        lda even,x
        cmp #10
        bcc +
        lda #49
        sta $05e5 + 6
        lda #0
+       ora #48
        sta $05e5 + 7
        jmp show_error
setup_msg                       ; no stream failed: wf_install, wf_job or wf_frame did
        ldx #msg_end - msg - 1
-       lda msg2,x
        sta $05e5,x
        dex
        bpl -
show_error
        lda #$1b
        sta $d011
        ; Allow an in-flight side read to finish before EXIT.
        ldx #100
-       bit $d011
        bpl -
-       bit $d011
        bmi -
        dex
        bne --
        jsr wf_uninstall
halt
        jmp halt
        .enc "screen"
msg     .text "drive  ?  read error - reset"
msg_end
msg2    .text "  drive setup error - reset "
        .cerror * - msg2 != msg_end - msg, "the two messages' lengths"
        .enc "none"
        .cerror * > WF_SETUP, "stream code overlaps setup"

        * = WF_SETUP
        .binary "wf/wfsetup-c64.prg",2
package
        .binary "wf/wfdisk.bin"
map8580
        .binary "wf/map8580.bin"
        .cerror * > $3b00, "setup runs past the receiver"
        * = WF_RESIDENT
        .binary "wf/wulf64-c64.prg",2
        .cerror * > TABLES_AT, "Wulf64's resident runs into the watch's searchlight tables"
        .cerror * > $c400, "resident overlaps colour staging"

        * = $1200
film_init
        ldx #0
-       lda $c400,x
        sta $d800,x
        lda $c500,x
        sta $d900,x
        lda $c600,x
        sta $da00,x
        lda $c700,x
        sta $db00,x
        inx
        bne -
        lda #0
        sta $d020
        sta $d021
        sta film_scene
        sta blank
        sta scrsel
        lda film_cols
        sta $d016
        lda #$70
        sta $d018
        lda #$7f                ; black till the first frame
        sta $d011
        lda #<$e000
        ldx #>$e000
        jmp fx_scene

; film_frame: from the lower border. A cut: 200 bytes of the staged colour a frame (4 frames, the
; screen black), then the other buffer on and its effects set up, black for this frame too; the next
; one shows it with the effects' first. Else the effects' frame; the next cut starts 4 frames before
; its time, when its blob is in
film_frame
        jsr ff_work
; film_top: what the next picture's interrupts write (irq_top, rip_off)
film_top
        lda shake
        beq +
        lda graphics_frames
        and #1
        beq +
        lda shake
+       ldx film_scene
        ora film_cols,x
        sta top_16 + 1
        sta rip_16 + 1
        lda #$3b
        ldx blank
        beq +
        lda #$7b
+       sta top_11 + 1
        lda #0
        ldx flash
        bmi +
        jsr fx_flash
+       sta top_21 + 1
        lda #<film_split
        ldx split_line
        bne +
        lda #<rip_on
        ldx z_on
        bne +
        lda #<raster_irq
        ldx #LAST
+       stx next_line + 1
        sta next_irq + 1
        jmp (to_late)           ; a scene's long work, if any: what the interrupts need is done
ff_work
        lda blank
        beq ff_fx
        ; the new scene's first frame of effects: its picture comes up with it, so its sprites are
        ; there
        cmp #5
        beq ff_new
        ; blank 1-4: copy a quarter; then the publish
        sec
        sbc #1
        tax
        lda cut_src_lo,x
        sta ff_l + 1
        lda cut_dst_lo,x
        sta ff_s + 1
        lda cut_page,x
        clc
        adc #$d8
        sta ff_s + 2
        lda cut_page,x
        ldy scrsel              ; the buffer being cut to: the other one
        bne +
        clc
        adc #4                  ; buffer 1's colour at $c800
+       clc
        adc #$c4
        sta ff_l + 2
        ldx #199
ff_l    lda $c400,x
ff_s    sta $d800,x
        dex
        cpx #$ff
        bne ff_l
colour_done
        inc blank
        lda blank
        cmp #5
        bne ff_out
        ; publish: the other buffer, its effects
        lda scrsel
        eor #1
        sta scrsel
        tax
        lda film_d018,x
        sta $d018
        inc film_scene
        lda fx_hi,x
        tax
        lda #0
        jsr fx_scene
        lda #0
        sta fs_ready
ff_out  rts
ff_new
        lda #0
        sta blank
ff_fx
        jsr fx_frame
        ldx film_scene          ; the next cut due (4 frames early: the copy)?
        cpx #SCENES - 1
        bcs ff_out
        lda graphics_frames+1
        cmp cut_hi,x
        bcc ff_out
        bne +
        lda graphics_frames
        cmp cut_lo,x
        bcc ff_out
+       lda fs_ready
        beq ff_late
        lda #1
        sta blank
        lda #0
        sta $d015
        rts
ff_late inc late_frames
        rts
late_frames .byte 0
film_d018 .byte $70, $f8
fx_hi   .byte $e0, $f0
; the cuts: the copy's start, 4 frames before each scene's first frame (../scenes.py CUTS)
cut_lo  .byte <(CUT1 - 4), <(CUT2 - 4), <(CUT3 - 4), <(CUT4 - 4)
        .byte <(CUT5 - 4), <(CUT6 - 4), <(CUT7 - 4)
cut_hi  .byte >(CUT1 - 4), >(CUT2 - 4), >(CUT3 - 4), >(CUT4 - 4)
        .byte >(CUT5 - 4), >(CUT6 - 4), >(CUT7 - 4)
cut_src_lo .byte 0, 200, 144, 88
cut_dst_lo .byte 0, 200, 144, 88
cut_page .byte 0, 0, 1, 2
film_scene .byte 0
blank   .byte 0
film_cols .byte COLS            ; each scene's $d016 (build.py): 38 columns, or 40

; The picture stream: each scene's picture as three parts or more, packed in place (build.py blob),
; one after the other, the last page padded (and after the last scene's its own pictures of the
; ship's end, for the other buffer). Once the cut has freed the hidden bank, the next picture is
; unpacked straight from the ring as its pages come (tsinc waits for them, serving the sound); each
; page is released as soon as the unpacker has left it. The unpacker reads up to 32 bytes past its
; page, so the next page must be in too, and after the ring's last page comes a copy of the head of
; its first (RING_HEAD bytes).
RING_HEAD = 34
fs_pump
        lda fs_ready
        bne fs_out
        jsr fs_avail            ; two pages in: the first and the one after it
        cmp #2
        bcc fs_out
        ldx film_scene
        lda blob_pages,x
        sta fs_left
        dec fs_left
        lda picture + WF_DK_READ
        clc
        adc #RP
        sta tsget + 1
        lda #0
        sta tsget
        jsr fs_need
        ldx film_scene
        lda blob_parts,x
        sta fs_parts
fs_part
        ldx tsget
        ldy tsget + 1
        jsr ts_unpack
        dec fs_parts
        beq fs_last
        inc tsget               ; past the end mark: the next part
        bne fs_part
        jsr tsinc
        jmp fs_part
fs_last
        ldx picture + WF_DK_READ  ; the picture's last page released
        inx
        cpx #PRING
        bcc +
        ldx #0
+       stx picture + WF_DK_READ
fs_all
        lda #1
        sta fs_ready
fs_out
        rts
; fs_avail: A = the pages in the ring not yet released
fs_avail
        lda picture + WF_DK_WRITE
        sec
        sbc picture + WF_DK_READ
        bcs +
        adc #PRING
+       rts
; fs_need: serve the sound until the unpacker's page is in and, unless it is the picture's last,
; the next; the head of the ring's first page after its last
fs_need
        jsr dc_service
        jsr fs_avail
        ldx fs_left
        bne +
        cmp #1
        bcc fs_need
        rts
+       cmp #2
        bcc fs_need
        lda picture + WF_DK_READ
        cmp #PRING - 1
        bne +
        ldx #RING_HEAD - 1
-       lda RP * 256,x
        sta (RP + PRING) * 256,x
        dex
        bpl -
+       rts
fs_left .byte 0
fs_parts .byte 0
fs_ready .byte 0
blob_pages
        .include "blob_pages.inc"
blob_parts
        .include "blob_parts.inc"

; The normal path takes 36 cycles, with A kept in the handler itself. It ends on an RTI in
; CIA 2's serial register: the RTI's second cycle reads the byte after it, $dd0d, and that
; acknowledges the interrupt. It never borrows a framework register or changes the bank.
; Each page boundary releases exactly one page, then selects the other ring.
irq_image
        .logical $a1
nmi
        sta back + 1
sample
        lda $8000
sid_write
        sta $d418
        inc sample + 1
nmi_test
        beq page                ; the last page: bne tail_test, set by main
back
        lda #0
nmi_out
        jmp $dd0c               ; while the picture ripples: jmp rip_tail, the same low byte
page
        jmp advance_page
tail_test
        lda sample + 1
        cmp #TAIL
        bne back
        lda #0
        sta $dd0e
        sta playing
        beq back
nmi_end
        .endlogical
        .cerror nmi_end > $d0, "NMI reaches unpacker pointers"

; raster_irq's work, on line LAST
lower_border
        lda #1
        sta $d019
        lda #53
        sta $d012
        lda #<irq_down
        sta $fffe
        jsr lb_rts              ; the next sample comes here somewhere, on line 226
        jsr lb_rts
        nop
        nop
        nop
        nop
        ; black (an illegal mode), between the last pixel of line 226 and the first of 227: a
        lda #$7f
        ; flash ends here. (The next frame's first bad line not on 51: irq_down)
        sta $d011
        lda top_21 + 1
        beq +
        lda #0                  ; and does not show above the next picture: irq_top
        sta $d021
+
        lda sample + 1          ; where the song is, for the control room's scope
        sta now
        lda sample + 2
        sta now + 1
        lda cooldown
        ora in_frame            ; the last frame's work still running: not again on top of it
        bne irq_done
        inc in_frame
        cli                     ; the effects take a while: the top interrupt is far away
        jsr film_frame
        dec in_frame
irq_done
        pla
        tay
        pla
        tax
        pla
        rti
lb_rts
        rts

; start_timer: the sound's timer, to the cycle in the same place on the frame each time, whatever
; came before: a wait for line 256 is up to six cycles late; each of the next three lines, looked at
; as it begins, halves that. A frame is 156 samples, so every one keeps its line and its cycles
start_timer
-       bit $d011
        bmi -
-       bit $d011
        bpl -
        ldy #10
-       dey
        bne -
        nop
        lda $d012
        cmp #1
        beq +
        bit $00
        nop
+       ldy #9
-       dey
        bne -
        nop
        nop
        nop
        lda $d012
        cmp #2
        beq +
        bit $00
+       ldy #10
-       dey
        bne -
        nop
        lda $d012
        cmp #3
        beq +
        nop
+       lda #<PHASE
        sta $dd04
        lda #>PHASE
        sta $dd05
        ldx #$11
        stx $dd0e
        lda #<125               ; then a sample every 126 cycles
        sta $dd04
        lda #>125
        sta $dd05
        rts
        .cerror (start_timer >> 8) != ((* - 1) >> 8), "start_timer's branches cross a page"

        .cerror * > $1500, "the scenes' code runs into the streams at $1500-$17ff"

        * = $3b00

        .include "tsunpack.inc"
; tsinc: the packed data's next page in the ring (the sound served while it comes), the registers
; and flags kept
tsinc   php
        pha
        txa
        pha
        tya
        pha
        ldx picture + WF_DK_READ  ; the page left: released
        inx
        cpx #PRING
        bcc +
        ldx #0
+       stx picture + WF_DK_READ
        txa
        clc
        adc #RP
        sta tsget + 1
        dec fs_left
        jsr fs_need
        pla
        tay
        pla
        tax
        pla
        plp
        rts
        .cerror * > $3c0c, "the unpacker runs into the ripples' code"
        * = $3c0c               ; the low byte of $dd0c: one byte switches the two
; the sound's interrupt while the picture ripples: from the end of the usual one, $d016 for the next
; two lines, written in the border, 26 cycles more. It acknowledges first: a bad line after it could
; hold it up to the timer's next turn, which would be lost with an acknowledge in the same cycle;
; and A is on the stack, for the next one may then come inside it
rip_tail
        bit $dd0d
        pha
rip_wave
        lda $ffff
        sta $d016
        inc rip_wave + 1
        pla
        rti
        .cerror (rip_tail & 255) != $0c, "rip_tail and $dd0c have different low bytes"
        .cerror * > $3c6e, "the ripples' code runs into their variables at $3c6e"
        * = to_rip
        .byte <rip_on


        * = $0a00
        .include "fx.s"
        .cerror * > $0f00, "the effects engine runs into BOOT's place at the end"
        * = SPCODE
        .include "fxspr.s"
        .cerror * > $4000, "the sprites' code runs into the picture"

        * = $4000
        .binary "scene0_bitmap.bin"
        * = $5900
        .binary "scene0_sprites.bin"
        * = $c400
        .binary "scene0_color.bin"
        * = SCREEN0
        .binary "scene0_screen.bin"
        * = $e000
        .binary "scene0_fx.bin"
; the others are streamed: the odd ones to buffer 1, the bitmap at $6000, the sprites $7900, the
; screen $7c00, the colour staged at $c800, the script behind it, the effects $f000
        ; the watch's searchlight tables: ../searchlights.py, build.py passes the address
        * = TABLES_AT
        .binary "scene1_lights.bin"
        .cerror * > $c400, "the watch's tables and code run into the colour staging"
; the watch's sprite pictures, drawn into their places as they are needed (fx.s, the command $4f):
; in the page after each sound ring's end and in other gaps (build.py)
        .include "store.inc"
