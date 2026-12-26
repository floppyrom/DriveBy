; parts/end/host.s - the end part: the Wulf64 scroller with the glass jelly (parts/end: model.py
; the reference, kernel.s the drives' code, art.py the sprites, text.py the words, build.py).
;
; The screen (VIC bank 1): the text in hires characters, a text line every 16 pixels, each line
; drawn in proportional letters into 80 characters of its own (40 columns, 2 rows: a column's 16
; bytes are its 16 pixel rows). Five charsets of three line slots each, switched as the text
; scrolls (a $d018 write in the blank rows between two lines); every slot's characters sit in the
; same screen places, so the screen rows repeat every 6 (a slot's two rows); two screens, one shown,
; the other made for the next whole row of scroll. The colour RAM: a colour a row. The text shows
; on lines 55-246 only (above and below, the invalid mode, ECM and BMM, paints black); the top and
; bottom borders are open: the WULF64 logo above, the four drives below.
;
; The jelly: eight sprites, its face (0, 1: multicolour), its lens (2, 3: hires, expanded, the
; drives' quarters; from the jelly's middle line they show the bottom quarters), its body (4-7:
; multicolour, expanded, a picture per squash level). The C64 steps its physics every PAL frame (the
; beat of the tune and the stick), LAG frames ahead of what it shows. Each picture the four drives
; render a quarter of the lens each, of its sprite the bytes the lens can reach (a lockstep job: 4
; units, variable-length blocks, model.py unit), in the waits (WF_JF_IDLE): frame f brings picture
; f's parameters (the jelly and the scroll of the frame it will show in, text bytes for the drives'
; ring of lines, model.py Feeder) and gathers picture f - 1, through unrolled loops that put every
; byte into its sprite (wulf64/include/wfxloop.inc, XL_MAP), one set of loops for each of the two
; buffers. A picture goes up every PACE PAL frames, 25 a second.
;
; Saturday Night by Dane (Booze Design) plays from CIA 1's timer, 4 calls a PAL frame; the raster
; interrupts cut into it.
;
; RES: +0 $aa done (TESTF) or $ee failed, +1 the error, +2 pictures (word), +4 PAL frames (word).
; TESTF: +6 the least slack of a line drawn (frames, signed word), +8 the lines gathering (3
; bytes), +11 the lines waiting for a frame (3), +14 the idle count (word), +16 the PAL frame of
; the first picture (word), +18 idle bg calls (word), +22, +24, +26 bg calls to colrows, fillrow
; and draw (words), +28 lines drawn (word), +30 idle bg calls waiting for the switch (word), +44
; wf_service calls with bg idle (word), +46 S at the stop (word).

        .include "wulf64.inc"
        .include "kconst.inc"

        .weak
; 1: a program from $0801 (the tests): the tune's image goes to $e000
STANDALONE = 1
TESTF   = 0                     ; tests: stop after TESTF pictures; the parameters logged at LOG
MUSIC   = 1
; tests: 1 counts the interrupted PC every PROFP cycles (CIA 1 timer B) in 32-byte buckets at $d000
; (low) and $d800 (high), not LOG
PROF    = 0
PROFP   = 1499
        .endweak

RES     = $0340
TUNECNT = $0338                 ; 2: the tune's calls since its start (tplay)
LOG     = $d000                 ; TESTF: the frame blocks, a ring of 256 under the I/O: frame f at
                                ; LOG + 16 (f & 255); the test reads it while the part runs
TIMG1   = $0810                 ; STANDALONE: the tune's image, two pieces: the rest at TIMG2, after
                                ; the resident, where xl_make writes later
TIMG1N  = $2400 - TIMG1
DESTA   = $0360                 ; the job's places (4 units of UNITB): only the length bytes go
DESTB   = DESTA + 1             ; there, XL_MAP puts the rest into the sprites; buffer 1's places
UNITB   = NLB + 1               ; one on from buffer 0's
CSET    = $4000                 ; five charsets
SCRA    = $6800
SCRB    = $6c00
OVL     = $7000                 ; the lens: two buffers of four blocks
OVLB    = (OVL - $4000) / 64
BODYB   = ($7200 - $4000) / 64  ; + 4 level + quarter
FACEB   = ($7a00 - $4000) / 64  ; + 2 face (left, right)
LOGOB   = ($7d00 - $4000) / 64  ; + letter; the sparkles + 6, 7
DRVB    = ($7f00 - $4000) / 64  ; hires faceplate + drive
DCASE   = $67c0                 ; last eight unused glyphs in the fifth charset
        .cerror CSET + 4 * $800 + 8 + 3 * 640 > DCASE, "text overlaps drive case"
SHRT     = $b000                ; the shift tables (build.py shift.bin): SHRT + 256 s: g >> s
SHLT     = SHRT + $800          ; (g << 8 - s) & 255
TPL     = $c000                 ; the screen rows: 6 of 40
COLW    = $d800

E1L     = 1                     ; the frame's start: the logo, the scroll
E1BL    = 20                    ; the jelly's Y (the logo's sprites have started)
E2L     = 50                    ; the jelly's other registers, then the text from line TOP
E2PL    = LOGO_Y + 41           ; the logo's last line (Y expanded): then the jelly's pointers
; the tune's timer starts just before this line (its calls 78 lines apart)
TUNEL   = 278
; the timer's low byte: e2 at the earliest end of its wait on line TOP - 1,
E2T     = 72
E2N     = 3                     ; nops then to the store
E7T     = 76                    ; e7 at cycle 50 of line 246
E7L     = 245                   ; the text ends after line 246, the border opens, the drives

AUTOJ   = 250                   ; PAL frames without the stick before the jelly goes by itself
AUTOE   = 40 * 16               ; auto turns this near a wall: 1/16 pixels

; zero page (the tune has $fb, $fc, $ff; the framework WF_ZP .. + 7)
zS      = $02                   ; 2: the content row on line TOP this frame
zfc     = $04                   ; 2: PAL frames
zys     = $06                   ; YSCROLL
zfront  = $07                   ; the screen shown: 0 A, 1 B
zd18s   = $08                   ; its $d018 bits
zcph    = $09                   ; the template of its top row (0-5)
zlt3    = $0a                   ; the top line (the one of content row S + 2) mod 3, its band
zltb    = $0b
zevi    = $0c                   ; the next event
zpend   = $0f                   ; a picture waits for its frame
zswS    = $10                   ; 2: S when the last picture went up
zbeat   = $12                   ; the beat (IN_BEAT) for the next parameters
zenv    = $13                   ; the last envelope of voice 3
zcoarse = $14                   ; the main loop: the next back screen's chunk + 1 (0: none)
zcolw   = $15                   ; the main loop: the colour rows may change for the next screen
zsp     = $16                   ; 2: the shown screen's sprite pointers
zcl     = $18                   ; the screen's top row: its line (index in the text) and half
zch     = $19
zt      = $1a                   ; 2: interrupt temporaries
zt2     = $1c
; the main loop
zlsend  = $22                   ; 2: the line being sent to the drives (times 16)
zltx    = $24                   ; its index in the text
zlk     = $25                   ; its next byte (an offset in its record: 0 x0, 1.. the characters)
zlp     = $26                   ; 2: its record
zpS     = $28                   ; 2: the parameters' S
zlr16   = $2a                   ; 2: the line being drawn (times 16)
zlrx    = $2c                   ; its index in the text
zlrb    = $2d                   ; its band and slot
zlrs    = $2e
zrst    = $2f                   ; the drawing's step: 0 waiting, 1-5 clearing, 6 letters
zrp     = $30                   ; 2: a column's row 2 (the letters' row 0)
zrp2    = $32                   ; 2: the next column's
zgp     = $34                   ; 2: the glyph's rows
zbase   = $36                   ; 2: the slot's first column
zrx     = $38                   ; 2: the next letter's x
zrc     = $3a                   ; 2: the next letter
zm      = $3c                   ; 4: temporaries
zq      = $44                   ; 2: main loop pointers
zq2     = $46
; the physics (the interrupts': E7)
px      = $48                   ; 2: x, y (1/16 pixel), vx (signed byte), vy, s, vs (signed words)
py      = $4a
pvx     = $4c
pvy     = $4d
ps      = $4f
pvs     = $51
pblink  = $53
prnd    = $54
pface   = $55
pinp    = $56
pt0     = $57                   ; 2
pt1     = $59                   ; 2
zring   = $5b                   ; the state ring's oldest (shown next)
zpbuf   = $5c                   ; the picture waiting: its buffer, its level
zplev   = $5d
zsbuf   = $5e                   ; the picture shown
zslev   = $5f
lead_x  = $60                   ; 2: the lead state's feet and level (for the parameters)
lead_y  = $62
lead_l  = $63
zjy     = $64                   ; jimage: the shown state
zjf     = $65
zjx     = $66                   ; 2
zlevp   = $68                   ; the level of the last frame's parameters (its picture's)
zbgw    = $69                   ; bg: 1 it had work, 0 none
zpp     = $6a                   ; 2: PROF's pointer (interrupt)
zclr    = $6c                   ; 3: draw: the next column to clear, the end, the window patched
zrx0    = $6f                   ; draw: the line's x0
zledt   = $70                   ; 4: the drives' LEDs: frames left lit (its block came in)
zledq   = $75                   ; blocks started in this gather
PZV     = $b1                   ; 63: the tune's (player.s ZV; build.py)
PZF     = $0e                   ; the tune's (player.s tkf)
zrxi    = $b0                   ; the gather: 8 x the next block (4 on in buffer 1) + the level
zshow   = $76                   ; the frames the shown picture is on, this one too
; 9: the frame's events after E1: line, evj's place (low byte), $d018 (bands)
evl     = $77
evt     = $80                   ; 9
evd     = $89                   ; 9
jim     = $92                   ; 30: the jelly's image
LAG     = 4                     ; frames from the lead state to the screen (the ring: LAG entries)
PACE    = 2                     ; a picture's PAL frames (25 a second)
SPEED   = 1                     ; the scroll: a pixel every 2 ** SPEED PAL frames (model.py SPEED)
RINGM   = LAG - 1

        .if STANDALONE
        * = $0801
        .word +, 2026
        .null $9e, format("%d", start)
+       .word 0
        ; the demo's chain: parts/demo/endgo.s. The title card is on, the flock's exit's interrupt
        ; plays its tune on, which fades out; the loader's C64 side is there, its ld_unpack at + 6,
        ; and this part's tune, packed to unpack at TUNETMP
        .else
LDR_AT  = $0400
TUNEAT  = $9fb0                 ; two pieces, and the shift tables' first pages (the part before's
TUNEAT2 = $0900                 ; tune plays on where those go)
SHRAT   = $0c40
XM_MUTE = $0207                 ; not 0: that tune has faded (parts/demo/fade.inc)
TUNETMP = $4000
        .endif

        * = $2400
; ---- the start ----
start   sei
        lda #$36                ; BASIC out: the resident under it; the KERNAL for the setup
        sta $01
        lda #0
        ; the chain: not $035e, the tests' hook, nor the exit's interrupt from $0360; its title card
        ; stays on: st_card
        ldx #STANDALONE ? 47 : 29
-       sta RES,x
        dex
        bpl -
        .if STANDALONE
        lda #$0b                ; the screen off
        sta $d011
        lda #0
        sta $d015
        sta $d020
        sta $d021
        ; the tune's image to $e000 (RAM under the KERNAL: writes go there), in pages: what
        ldx #0
-                               ; comes after its end does not matter ($fffa on: written later)
        .for i := 0, i < (TIMG1N + 255) / 256, i += 1
        lda TIMG1 + 256 * i,x
        sta TUNE_LOAD + 256 * i,x
        .endfor
        inx
        beq +
        jmp -
+
-       .for i := 0, i < (TUNE_LEN - TIMG1N + 255) / 256, i += 1
        lda TIMG2 + 256 * i,x
        sta TUNE_LOAD + TIMG1N + 256 * i,x
        .endfor
        inx
        bne -
        .endif
        cli
        jsr wf_detect
        wf_adopt                ; the part before may have parked drives 9-11
        jsr wf_install
        bcc +
        ldx #1
        jmp fail
+       lda #WF_T_EOR
        sta wf_timing
        lda #WF_D8_ALONE
        jsr wf_wake
        .if STANDALONE          ; the chain: the exit's interrupt runs on, through $fffe too
        sei
        .endif
        lda #$7f                ; the KERNAL's interrupt off: none until irqinit
        sta $dc0d
        lda $dc0d
        lda #$35                ; KERNAL and BASIC out from here: the interrupt through $fffe
        sta $01
        lda #<nmi
        sta $fffa
        lda #>nmi
        sta $fffb
        .if STANDALONE
        lda #<nmi
        sta $fffe
        lda #>nmi
        sta $ffff
        .endif
        .if TESTF && !PROF
        lda #$34                ; tests: the log's ring, $ff: no frame there yet
        sta $01
        lda #$ff
        ldy #0
        ldx #>LOG
-       stx lg_s + 2
lg_s    sta LOG,y
        iny
        bne lg_s
        inx
        cpx #>(LOG + $1000)
        bne -
        lda #$35
        sta $01
        .endif
        .if PROF
        lda #$34                ; tests: the buckets at $d000-$dfff from 0
        sta $01
        lda #0
        tay
        ldx #$d0
-       stx pc_s + 2
pc_s    sta $d000,y
        iny
        bne pc_s
        inx
        cpx #$e0
        bne -
        lda #$35
        sta $01
        .endif
        ldx #<kset
        ldy #>kset
        jsr wf_kernel
        bcc +
        ldx #2
        jmp fail
+       .if TESTF
        lda #$ff                ; tests: the least slack so far
        sta RES + 6
        lda #$7f
        sta RES + 7
        .endif
        .if STANDALONE
        lda #$02                ; the VIC bank (1) before wf_job: its bus constant is the key's
        sta $dd00
        jsr st_job
        bcs st_bad
        jsr xl_make             ; the gather's loops (the bank's constant xor the key: none)
        ldx #7
        bcs st_bad
        jsr rx_tab
        .else
        jsr st_card             ; the same under the title card, and more; then the card off
        .endif
        bcc +
st_bad  jmp fail
+       lda #<rx_ent
        sta wf_xloop
        lda #>rx_ent
        sta wf_xloop + 1
        lda #0                  ; receive the four ready quarters in one pass
        sta wf_rxlimit
        lda #<xgate             ; and a block starts clear of the raster's tight places
        sta wf_gate
        lda #>xgate
        sta wf_gate + 1
        sei
        .if STANDALONE
        jsr scrinit
        .endif
        jsr scrcol
        jsr state0              ; finish the sprite state before arming the first raster IRQ
        jsr charcl
        jsr irqinit
        cli
        ; the first frame black (its upper border is closed still: there would be no logo); the
        ; sprites
-       lda zfc
        beq -                   ; on in the lower border (off since tsync)
-       bit $d011
        bpl -
-       lda $d012
        cmp #290 - 256
        bcc -
        lda #$ff
        sta $d015
        .if TESTF
        lda zfc                 ; tests: the main loop's cycles over 16 frames, 17 a count
        clc
        adc #2
        sta zm
-       lda zfc
        cmp zm
        bne -
        lda #0
        sta zq
        sta zq + 1
        sta zq2
        lda zfc
        clc
        adc #16
        sta zm
-       inc zq                  ; 5
        bne +                   ; 3: 2 + 1
        inc zq + 1
        bne +
        inc zq2
+       lda zfc                 ; 3
        cmp zm                  ; 3
        bne -                   ; 3: 17 a count, 16 + 1 near enough
        lda zq
        sta RES + 14
        lda zq + 1
        sta RES + 15
        .endif
        ; the frames: picture 0 into buffer 0, then each gathered while the drives start the next
        .if TESTF
        lda zfc                 ; tests: the frames from here, RES + 16
        sta RES + 16
        lda zfc + 1
        sta RES + 17
        jsr tmark
        .endif
; ---- the loop, PACE PAL frames a picture: frame f goes out as picture f - 2 goes up (e1): picture
; f's parameters, for LAG frames on; picture f - 1 back (the drives drew it since frame f - 1, in
; their waits; frame 0's is empty) in one pass into buffer (f - 1) & 1; then the screen and the
; letters till that one goes up ----
ml      jsr mkpar
        lda blk
        and #1                  ; buffer 1: the blocks from 4 on
        eor #1
        sta zpbuf
        lsr a
        ror a
        lsr a
        lsr a
        ora zlevp               ; the level picture f - 1 was made for
        sta zrxi
        ldx #<blk
        ldy #>blk
        jsr wf_frame
        bcc +
        ldx #6
        jmp fail
+       lda #0
        sta zledq
-       jsr wf_service
        bcs +
        lda zrst                ; the drives still take the frame in: time for a letter
        cmp #6
        bne -
        jsr draw
        jmp -
+       lda #1                  ; the last block has no following gate
        sta zledt + 3
        .if TESTF
        jsr tmark
        ldx #8
        jsr tadd
        .endif
        jsr trim                ; the bytes the last picture in this buffer had and this one not
        lda zlevp
        sta zplev
        lda #1                  ; zpbuf, zplev first
        sta zpend
        inc RES + 2
        bne +
        inc RES + 3
+       lda zfc
        sta RES + 4
        lda zfc + 1
        sta RES + 5
        .if TESTF
        lda RES + 2
        cmp #<TESTF
        bne +
        lda RES + 3
        cmp #>TESTF
        bne +
-       lda zpend               ; the last one up, then stop
        bne -
        sei                     ; S now, RES + 46: the lines on the screen are drawn
        lda zS
        sta RES + 46
        lda zS + 1
        sta RES + 47
        cli
        lda #$aa
        sta RES
-       jmp -
+
        .endif
        lda zcolw               ; the colour rows for the next screen: the longest work, first
        beq +
        .if TESTF
        ldx #0                  ; tests: calls counted at RES + 22: colrows, fillrow, draw
        jsr tcount
        .endif
        jsr colrows
+
-       jsr bg
        .if TESTF
        lda zbgw                ; tests: idle calls waiting for the switch, RES + 30
        bne +
        inc RES + 30
        bne +
        inc RES + 31
+
        .endif
        lda zpend
        bne -
        .if TESTF
        jsr tmark
        ldx #11
        jsr tadd
        .endif
        jmp ml

; rx_ent (wf_xloop): the resident's call for a block (A: its first byte's first pair, edge 1 given):
; into its loop, by the level, at the first byte that comes (rx_tab's places)
rx_ent  tay
        ldx zrxi
        lda rxl,x
        sta rx_j + 1
        lda rxh,x
        sta rx_j + 2
        txa
        clc
        adc #8
        sta zrxi
        tya
        ldx #$3f
        ldy #$37
rx_j    jmp $ffff

        .if TESTF
; tmark: the lines since the last mark (frame count x 312 + raster line) into zm..zm + 2
tmark   sei
        lda $d012
        sta zq
        lda $d011
        and #$80
        sta zq + 1
        lda zfc
        sta zq2
        cli
        lda zq2                 ; lines = 312 frames + line: low bits; frames mod 256
        sec
        sbc tm_f
        sta zm + 2              ; frames
        lda zq2
        sta tm_f
        lda zq                  ; line (9 bits)
        sta zm
        lda zq + 1
        asl a
        rol a
        and #1
        sta zm + 1
        lda zm
        sec
        sbc tm_l
        sta zm + 3
        lda zm + 1
        sbc tm_l + 1
        tay                     ; Y: high of the line difference, signed
        lda zm
        sta tm_l
        lda zm + 1
        sta tm_l + 1
        lda zm + 3              ; lines = 312 frames + difference
        sta zm
        sty zm + 1
        ldx zm + 2
        beq +
-       clc
        lda zm
        adc #<312
        sta zm
        lda zm + 1
        adc #>312
        sta zm + 1
        dex
        bne -
+       rts
tm_f    .byte 0
tm_l    .word 0
; tadd: zm (lines) added to RES + X (3 bytes)
        ; zm signed: a mark just before E1 counts its frame late, the next one early
tadd    clc
        lda RES,x
        adc zm
        sta RES,x
        lda RES + 1,x
        adc zm + 1
        sta RES + 1,x
        lda zm + 1
        and #$80
        beq +
        lda #$ff
+       adc RES + 2,x
        sta RES + 2,x
        rts
        .endif

fail    stx RES + 1
        lda #$ee
        sta RES
-       jmp -

nmi     rti

; ---- mkpar: the frame block for the next picture: the frame number, S and the jelly LAG frames
; on (the lead state: where it will be when the picture shows), the text bytes ----
mkpar   lda blk + 5             ; the last frame's level: its picture comes in this frame
        sta zlevp
        inc blk
        bne +
        inc blk + 1
+       sei                     ; S then: (frames + LAG) >> SPEED
        lda zfc
        clc
        adc #LAG
        sta zpS
        lda zfc + 1
        cli
        adc #0
        .rept SPEED
        lsr a
        ror zpS
        .endrept
        sta zpS + 1
        lda zpS
        sta blk + 2             ; S's low byte: the drives carry it on
        sei
        lda lead_x              ; jx - XMIN / 16 (52-268: a byte)
        sec
        sbc #<(XMIN / 16)
        sta blk + 3
        lda lead_y
        sta blk + 4
        lda lead_l
        sta blk + 5
        cli
        ldx #0                  ; the text bytes
mp_t    sec                     ; line L - NS still reachable: 16 L - S > 240 + YLO
        lda zlsend
        sbc zpS
        sta zm
        lda zlsend + 1
        sbc zpS + 1
        bmi mp_b                ; negative: send
        bne mp_pad
        lda zm
        cmp #240 + YLO + 1
        bcs mp_pad
        ; S is fixed until the next picture. Test the overwrite boundary only when the line changes.
mp_b    ldy zlk
mp_copy lda (zlp),y
        sta blk + 6,x
        inx
        iny
        cpy #2
        bcc mp_more             ; x0 can be zero
        cmp #0
        bne mp_more
        lda zlsend              ; the line's end: the next line
        clc
        adc #16
        sta zlsend
        bcc +
        inc zlsend + 1
+       inc zltx
        lda zltx
        cmp #NL
        bcc +
        lda #0
        sta zltx
+       jsr lineptr
        lda #0
        sta zlk
        cpx #NTX
        bcc mp_t
        bcs mp_end
mp_more cpx #NTX
        bcc mp_copy
        sty zlk
        bcs mp_end
mp_pad  lda #PAD                ; no later byte can fit until S advances
-       sta blk + 6,x
        inx
        cpx #NTX
        bcc -
mp_end
        .if TESTF && !PROF
        jsr logpar              ; the log: the frame block of every frame
        .endif
        rts

; lineptr: zlp = text line zltx's record
lineptr ldy zltx
        lda tll,y
        sta zlp
        lda tlh,y
        sta zlp + 1
        rts

        .if TESTF
logpar  lda blk                 ; LOG + 16 (frame & 255), under the I/O
        asl a
        asl a
        asl a
        asl a
        sta zm
        lda blk
        lsr a
        lsr a
        lsr a
        lsr a
        ora #>LOG
        sta zm + 1
        ldy #NPAR + 1
        sei
        lda #$34
        sta $01
-       lda blk,y
        sta (zm),y
        dey
        bpl -
        lda #$35
        sta $01
        cli
        rts
        .endif

; ---- the jelly's image: its sprites' registers (Y 8, X 8, $d010, pointers 8, the middle's two
; lines and values) for the next frame ----
IY      = 0                     ; + 0 the face's, + 2 the top half's, + 6 the bottom half's
IX      = 8                     ; + 0 jx, + 1 jx + 24, + 2 jx - 24
IMSB    = 16
IPTR    = 17
IM1L    = 25                    ; the line of the bottom lens quarters' Y, and that Y
IM1Y    = 26
IM2L    = 27                    ; the line of their pointers, and those
IM2P    = 28

; ---- the background work while the drives compute: the next back screen, the letters (the colour
; rows: ml) ----
bg      lda #1                  ; dr_wait clears it: nothing to do
        sta zbgw
        lda zcoarse
        beq +
        .if TESTF
        ldx #2
        jsr tcount
        .endif
        jmp fillrow
+
        .if TESTF
        ldx #4
        jsr tcount
        .endif
        jmp draw
        .if TESTF
tcount  inc RES + 22,x
        bne +
        inc RES + 23,x
+       rts
        .endif

; colrows: the colour RAM for the next screen (its top row one on), the rows whose colour changes
; (a row of an empty line keeps its colour): into the pending list (cprow, cpcol, cpn; the neon
; line's rows into neonp), which e7 writes in the borders just before the screens switch (capply)
colrows lda #$ff
        sta neonp
        sta neonp + 1
        lda #0
        sta cpn
        lda zcl                 ; the next screen's top row: one row on
        sta zm
        lda zch
        sta zm + 1
        jsr rownext
        lda zm
        sta cpl
        lda zm + 1
        sta cph
        ldx #0
cr_r    ldy zm                  ; the row's colour (its line's)
        cpy #NEONL
        bne +
        ldy zm + 1              ; the neon line: its rows
        txa
        sta neonp,y
        ldy zm
+       lda tcol,y
        cmp #$ff
        beq cr_n                ; an empty line: any
        cmp colnow,x
        beq cr_n
        ldy cpn                 ; at most CPMAX rows a step; more: those rows wait for the next
        cpy #CPMAX
        bcs cr_n
        sta colnow,x
        sta cpcol,y
        txa
        sta cprow,y
        inc cpn
cr_n    ldy zm                  ; a neon row: written again when the next line comes to it
        cpy #NEONL
        bne +
        lda #$fe
        sta colnow,x
+       jsr rownext
        inx
        cpx #25
        bne cr_r
        lda #1
        sta cpready
        lda #0                  ; only now: e7 asks again only once this list is written
        sta zcolw
        rts


; nput: the glow's two colours (A, Y) to neon row X's two cells (self-modified: a copy each for
; the main loop and the interrupt)
nput    .macro
        pha
        lda nrl,x
        sta _w0 + 1
        clc
        adc #1
        sta _w1 + 1
        lda nrh,x
        sta _w0 + 2
        adc #0
        sta _w1 + 2
        pla
_w0     sta $ffff
        tya
_w1     sta $ffff
        .endm
crput   jmp (zq)
; the colour rows in four groups of up to 7 (an X offset below 256 from the group's base)
crgrp   .macro base
        .for crk := 0, crk < 40, crk += 1
        sta \base + crk,x
        .endfor
        rts
        .endm
cr0     #crgrp COLW
cr1     #crgrp COLW + 280
cr2     #crgrp COLW + 560
cr3     #crgrp COLW + 840
crgl    .byte <cr0, <cr1, <cr2, <cr3
crgh    .byte >cr0, >cr1, >cr2, >cr3
crg     .byte [0] x 7, [1] x 7, [2] x 7, [3] x 4
crgx    .byte (40 * range(7)) .. (40 * range(7)) .. (40 * range(7)) .. (40 * range(4))

; cpchk (capply): Z = 1 when the pending rows were worked out for this top row (zcl, zch); else
; they were for the last (colrows ran across the switch): every row's colour unknown, Z = 0
cpchk   lda zcl
        cmp cpl
        bne +
        lda zch
        cmp cph
        beq ++
+       ldx #24
        lda #$fe
-       sta colnow,x
        dex
        bpl -
+       rts

; rownext: zm (line), zm + 1 (half): the next row
rownext lda zm + 1
        eor #1
        sta zm + 1
        bne +
        inc zm
        lda zm
        cmp #NL
        bcc +
        lda #0
        sta zm
+       rts

; fillrow: 8 columns of the back screen, chunk zcoarse - 1 of 5 (its row r takes template
; (zcph + 1 + r) mod 6: the next screen's top row is one on). Per column 6 loads and 25 stores
; (fca, fcb: 156 cycles), the loads patched for the phase at chunk 0
fillrow lda zcoarse
        sec
        sbc #1
        bne +
        jsr fcpatch
        lda #0
+       asl a
        asl a
        asl a                   ; the first column: 8 chunk
        tax
        clc
        adc #8
        sta fca_e + 1
        sta fcb_e + 1
        lda zfront              ; the back screen: the one not shown
        bne +
        jsr fcb
        jmp ++
+       jsr fca
+       inc zcoarse
        lda zcoarse
        cmp #6
        bcc +
        lda #0
        sta zcoarse
+       rts

; fcpatch: the loads of fca and fcb: load k takes template (zcph + 1 + k) mod 6
fcpatch ldx zcph
        ldy #0
-       inx
        cpx #6
        bcc +
        ldx #0
+       lda fcop,y
        sta zq
        lda fcop + 6,y
        sta zq + 1
        lda fcoq,y
        sta zq2
        lda fcoq + 6,y
        sta zq2 + 1
        sty zm + 3
        ldy #0
        lda tplo,x
        sta (zq),y
        sta (zq2),y
        iny
        lda tphi,x
        sta (zq),y
        sta (zq2),y
        ldy zm + 3
        iny
        cpy #6
        bne -
        rts

; fca, fcb: columns X .. the end (patched) of screen A, B from the six templates
fcfill  .macro scr
        .for fck := 0, fck < 6, fck += 1
        lda TPL,x               ; patched: template (zcph + 1 + fck) mod 6
        .for fcr := fck, fcr < 25, fcr += 6
        sta \scr + 40 * fcr,x
        .endfor
        .endfor
        .endm
FCOFS   = [1, 19, 34, 49, 64, 79]  ; the loads' operands in a column's code
fca     #fcfill SCRA
        inx
fca_e   cpx #0
        bne fca
        rts
fcb     #fcfill SCRB
        inx
fcb_e   cpx #0
        bne fcb
        rts
        .cerror fca_e - fca != 3 * 31 + 1, "fca: a column's code is not 93 bytes"
fcop    .byte <(fca + FCOFS), >(fca + FCOFS)
fcoq    .byte <(fcb + FCOFS), >(fcb + FCOFS)

; ---- the letters: a text line into its slot (model.py's layout: x0, then the letters, a pixel
; apart) before it comes into the window, after the line before it in the slot has gone ----
draw    lda zrst
        bne dr_go
        sec                     ; may it start: S > 16 L - 228 (the slot's line before it is gone)
        lda zS
        sbc zlr16
        sta zm
        lda zS + 1
        sbc zlr16 + 1
        bpl dr_start            ; S >= 16 L
        cmp #$ff
        bne dr_wait
        lda zm
        cmp #256 - 227
        bcs dr_start
dr_wait lda #0
        sta zbgw
        .if TESTF
        inc RES + 18            ; tests: idle calls
        bne +
        inc RES + 19
+
        .endif
        rts
dr_start lda #1
        sta zrst
        ldx zlrb                ; the slot's address: CSET + $800 band + 8 + 640 slot
        lda #<(CSET + 8)
        sta zbase
        lda bandhi,x
        sta zbase + 1
        ldx zlrs
        lda zbase
        clc
        adc slotlo,x
        sta zbase
        lda zbase + 1
        adc slothi,x
        sta zbase + 1
        jsr slotix              ; the columns its last line used: to clear
        lda slotc0,x
        sta zclr
        lda slotc1,x
        sta zclr + 1
        lda #$ff
        sta zclr + 2            ; no window patched yet
        rts
; slotix: X = the slot being drawn (3 band + slot)
slotix  lda zlrb
        asl a
        adc zlrb
        adc zlrs
        tax
        rts
dr_go   cmp #6
        bcc +
        jmp dr_letter
+       ldx #8                  ; clearing: up to 8 of the old line's columns a step, rows 2-12
        stx zm
dr_cl   lda zclr
        cmp zclr + 1
        bcs dr_cld
        lsr a                   ; its window of 16 columns (the stores' base: zbase + 256 w)
        lsr a
        lsr a
        lsr a
        cmp zclr + 2
        beq +
        sta zclr + 2
        jsr clpatch
+       lda zclr
        asl a
        asl a
        asl a
        asl a
        tax                     ; 16 (column & 15)
        lda #0
dr_cs
        .for clr := 2, clr < 13, clr += 1
        sta $ffff,x             ; patched: zbase + 256 window + row
        .endfor
        inc zclr
        dec zm
        bne dr_cl
        rts
dr_cld  lda #6                  ; cleared: the letters, from the line's x0
        sta zrst
        ldy zlrx
        lda tll,y
        sta zrc
        lda tlh,y
        sta zrc + 1
        ldy #0
        lda (zrc),y
        sta zrx
        sta zrx0
        sty zrx + 1
        lda zrc                 ; the letters after x0
        clc
        adc #1
        sta zrc
        bcc +
        inc zrc + 1
+       rts
; clpatch: A = a window: the clear's stores at zbase + 256 A + row
clpatch clc
        adc zbase + 1
        tay
        .for clr := 2, clr < 13, clr += 1
        lda zbase
        clc
        adc #clr
        sta dr_cs + 3 * (clr - 2) + 1
        tya
        adc #0
        sta dr_cs + 3 * (clr - 2) + 2
        .endfor
        rts
dr_letter
        ldy #0
        lda (zrc),y
        bne +
        jmp dr_done
+       sec
        sbc #32
        tax
        lda cgw,x
        sta zm                  ; its width
        cpx #0
        beq dr_next             ; a space
        lda cgfl,x              ; its rows
        sta zgp
        lda cgfh,x
        sta zgp + 1
        lda zrx                 ; its column and shift
        and #7
        tay
        ora #>SHRT
        sta dr_r + 2
        tya
        ora #>SHLT
        sta dr_l + 2
        lda zrx + 1             ; column: x >> 3 (x < 320)
        lsr a
        lda zrx
        ror a
        lsr a
        lsr a
        tay                     ; the column: zbase + 16 column + 2
        lsr a
        lsr a
        lsr a
        lsr a
        sta zm + 1              ; 16 column: the high byte first, then the low byte's carry
        tya
        asl a
        asl a
        asl a
        asl a
        ora #2                  ; 16 column + 2: no carry into bit 4
        clc
        adc zbase
        sta zrp
        lda zm + 1
        adc zbase + 1
        sta zrp + 1
        clc
        lda zrp
        adc #16
        sta zrp2
        lda zrp + 1
        adc #0
        sta zrp2 + 1
        ldy #10
dr_row  lda (zgp),y
        beq dr_rn
        tax
dr_r    lda SHRT,x              ; g >> s
        ora (zrp),y
        sta (zrp),y
dr_l    lda SHLT,x              ; the right part
        beq dr_rn
        ora (zrp2),y
        sta (zrp2),y
dr_rn   dey
        bpl dr_row
dr_next lda zrx                 ; x += width + 1
        sec
        adc zm
        sta zrx
        bcc +
        inc zrx + 1
+       inc zrc
        bne +
        inc zrc + 1
+       rts
dr_done
        .if TESTF
        lda zlr16 + 1           ; tests: the least slack, 16 L - 191 - S, of lines 16 on at RES + 6
        beq dr_ts
        sec
        lda zlr16
        sbc #191
        sta zm
        lda zlr16 + 1
        sbc #0
        sta zm + 1
        sec
        lda zm
        sbc zS
        sta zm
        lda zm + 1
        sbc zS + 1
        sta zm + 1
        lda zm                  ; signed compare with RES + 6
        cmp RES + 6
        lda zm + 1
        sbc RES + 7
        bvc +
        eor #$80
+       bpl dr_ts
        lda zm
        sta RES + 6
        lda zm + 1
        sta RES + 7
dr_ts
        inc RES + 28            ; lines drawn
        bne +
        inc RES + 29
+
        .endif
        ; the line's columns, for the slot's next clear: x0 / 8 .. (x + 6) / 8
        jsr slotix
        lda zrx0
        lsr a
        lsr a
        lsr a
        sta slotc0,x
        lda zrx
        clc
        adc #6
        sta zm
        lda zrx + 1
        adc #0
        lsr a
        lda zm
        ror a
        lsr a
        lsr a
        sta slotc1,x
        lda #0                  ; the line is drawn: the next one
        sta zrst
        lda zlr16
        clc
        adc #16
        sta zlr16
        bcc +
        inc zlr16 + 1
+       inc zlrx
        lda zlrx
        cmp #NL
        bcc +
        lda #0
        sta zlrx
+       inc zlrs
        lda zlrs
        cmp #3
        bcc +
        lda #0
        sta zlrs
        inc zlrb
        lda zlrb
        cmp #5
        bcc +
        lda #0
        sta zlrb
+       rts

; ---- the screen at the start: charsets, screens, colours, the lens empty ----
        ; the charsets clear, last of all: what runs once lies there (the section once)
charcl  lda #0
        tax
-       .for i := 0, i < (>DCASE) - $40, i += 1
        sta $4000 + 256 * i,x
        .endfor
        inx
        beq +
        jmp -
+       ldx #<(DCASE - 1)       ; the case sprite behind them stays
-       sta DCASE & $ff00,x
        dex
        cpx #$ff
        bne -
        rts

        .section once
; st_job: the job; C = 1, X the error. wf_job takes the VIC bank's bus constant for the key
st_job  lda #1                  ; the kernels xor the bus key into every byte
        sta wf_bkey
        ldx #<job
        ldy #>job
        jsr wf_job
        ldx #3
        rts

; rx_tab: the loops' entries by block and level (xl_make's tables are read here only)
rx_tab  ldx #XL_N - 1
rt_b    stx xll_u
        lda #7
        sta zm
-       ldx xll_u
        ldy zm
        txa
        and #2                  ; blocks 0, 1 the top quarters, 2, 3 the bottom ones
        beq +
        lda trb,y
        jmp ++
+       lda trt,y
+       tay                     ; its first byte
        jsr xll_pl
        clc
        adc xll_eo
        pha
        lda xll_e1
        adc #0
        pha
        lda xll_u
        asl a
        asl a
        asl a
        ora zm
        tay
        pla
        sta rxh,y
        pla
        sta rxl,y
        dec zm
        bpl -
        ldx xll_u
        dex
        bpl rt_b
        clc
        rts

; state0: the frame state at the start (S = 0: the lead's first line on line TOP)
state0  lda #0
        sta cpready
        sta cpn
        sta cpdo
        sta zS
        sta zS + 1
        sta zfc
        sta zfc + 1
        sta zfront
        sta zcph
        sta zlt3
        sta zltb
        sta zpend
        sta zbeat
        sta zenv
        sta zcoarse
        sta zcolw
        sta zcl
        sta zch
        sta zlrx
        sta zlrb
        sta zlrs
        sta zrst
        sta zlr16
        sta zlr16 + 1
        sta zlk
        sta zledt
        sta zledt + 1
        sta zledt + 2
        sta zledt + 3
        lda #7
        sta zys
        lda #$a0
        sta zd18s
        lda #<(SCRA + $3f8)
        sta zsp
        lda #>(SCRA + $3f8)
        sta zsp + 1
        lda #<(LEAD * 16)       ; the drives' ring starts with the lead's lines
        sta zlsend
        lda #>(LEAD * 16)
        sta zlsend + 1
        lda #LEAD
        sta zltx
        jsr lineptr
        lda #0                  ; the jelly: at rest on the floor in the middle
        ldx #pinp - px
-       sta px,x
        dex
        bpl -
        sta zsbuf
        sta zring
        lda #<(160 * 16)
        sta px
        lda #>(160 * 16)
        sta px + 1
        lda #<FLOOR
        sta py
        lda #>FLOOR
        sta py + 1
        lda #$5a
        sta prnd
        lda #ROUND
        sta zslev
        lda #RINGM              ; the ring: that state LAG times
        sta zm
-       lda zm
        sta zring
        jsr leadst
        dec zm
        bpl -
        lda #0
        sta zring
        lda #$ff                ; the keyboard's columns off: port A is the stick
        sta $dc00
        lda #1                  ; the empty picture: buffer 1, its level
        sta zpbuf
        lda #ROUND
        sta zplev
        jsr pswitch
        jmp jimage

        .if !STANDALONE
; st_card: all that can be done while the title card is on (VIC bank 3: its bitmap at $e000, colour
; RAM), then the card off and what is left. C = 1: X the error
; the bytes from TUNETMP to TUNE_LOAD; those from TUNE_TAIL on (player.s) lie at tailat
TCN     = TUNE_TAIL
TLN     = TUNE_LEN - TUNE_TAIL
        .cerror (<TUNETMP) != (<TUNE_LOAD) || TUNETMP + TCN > once_at, "the tune's place under the title card"
sd_out  rts
        ; the tune unpacked, over the kernel set (the drives have it); its packed bytes and
st_card ldx #<TUNEAT
        ldy #>TUNEAT            ; the unpacker lie where the gather's loops go
        jsr LDR_AT + 6
        ldx #<TUNEAT2
        ldy #>TUNEAT2
        jsr LDR_AT + 6
        ; for this bank: the loops have no constant to take off, as later in bank 1
        jsr st_job
        bcs sd_out
-       lda XM_MUTE             ; the tune before has faded: the shift tables go where its voices were
        beq -
        ldx #<SHRAT
        ldy #>SHRAT
        jsr LDR_AT + 6
        jsr xl_make             ; the gather's loops
        ldx #7
        bcs sd_out
        jsr rx_tab
        jsr scrinit             ; nothing of bank 1 shows
-       bit $d011               ; the card off, below its picture
        bpl -
        lda #$0b
        sta $d011
cardoff                         ; the tests' mark
        lda #0
        sta $d015
        sta $d020
        sta $d021
        tax                     ; the tune to its place
-       .for i := 0, i < >TCN, i += 1
        lda TUNETMP + 256 * i,x
        sta TUNE_LOAD + 256 * i,x
        .endfor
        inx
        beq +
        jmp -
+       ldx #(<TCN) - 1
-       lda TUNETMP + (TCN & $ff00),x
        sta TUNE_LOAD + (TCN & $ff00),x
        dex
        cpx #$ff
        bne -
        inx
-       .for i := 0, i < >TLN, i += 1
        lda tailat + 256 * i,x
        sta TUNE_LOAD + TUNE_TAIL + 256 * i,x
        .endfor
        inx
        bne -
        ldx #(<TLN) - 1
-       lda tailat + (TLN & $ff00),x
        sta TUNE_LOAD + TUNE_TAIL + (TLN & $ff00),x
        dex
        cpx #$ff
        bne -
        lda #$02                ; VIC bank 1, and the key for it
        sta $dd00
        jmp st_job
        .endif

; scrinit: the screens, the lens' buffers ($6800-$71ff)
scrinit lda #0
        tay
        ldx #>SCRA
-       stx sc_s + 2
sc_s    sta SCRA,y
        iny
        bne sc_s
        inx
        cpx #$72
        bne -
        lda #$ff                ; the frame number: picture 0 is frame 0 after mkpar's inc
        sta blk
        sta blk + 1
        lda #ROUND              ; the empty picture's level, at rest
        sta blk + 5
        lda #0                  ; the screens: screen A at the top row's template 0, B one on
        sta zm
-       ldx zm                  ; row zm
        txa
        jsr mod6
        tay
        lda tplo,y
        sta si_l + 1
        lda tphi,y
        sta si_l + 2
        lda rowlo,x
        clc
        adc #<SCRA
        sta si_a + 1
        lda rowhi,x
        adc #>SCRA
        sta si_a + 2
        txa
        clc
        adc #1
        jsr mod6
        tay
        lda tplo,y
        sta si_m + 1
        lda tphi,y
        sta si_m + 2
        lda rowlo,x
        clc
        adc #<SCRB
        sta si_b + 1
        lda rowhi,x
        adc #>SCRB
        sta si_b + 2
        ldy #39
si_l    lda TPL,y
si_a    sta SCRA,y
si_m    lda TPL,y
si_b    sta SCRB,y
        dey
        bpl si_l
        inc zm
        lda zm
        cmp #25
        bne -
        ldx #0                  ; the screen templates: slot s, half h: 1 + 80 s + h + 2 column
-       txa
        asl a
        sta zt                  ; 2 column
        clc
        adc #1
        sta TPL,x
        adc #1
        sta TPL + 40,x
        lda zt
        clc
        adc #81
        sta TPL + 80,x
        adc #1
        sta TPL + 120,x
        lda zt
        clc
        adc #161
        sta TPL + 160,x
        adc #1
        sta TPL + 200,x
        inx
        cpx #40
        bne -
        rts

; scrcol: the colours, the VIC
scrcol  lda #1                  ; the colours: white (the lead's empty lines first)
        ldx #0
-       sta COLW,x
        sta COLW + $100,x
        sta COLW + $200,x
        sta COLW + $2e8,x
        inx
        bne -
        ldx #24
-       sta colnow,x
        dex
        bpl -
        lda #$02                ; VIC bank 1 (a plain store: Krill's convention)
        sta $dd00
        lda #$08                ; hires, 40 columns
        sta $d016
        lda #0                  ; the sprites off till irqinit's timer has started: its cycle
        sta $d015
        rts
        .send

; mod6: A mod 6 (A < 48)
mod6
-       cmp #6
        bcc +
        sbc #6
        bne -
+       rts

; ---- the jelly's physics: one step a PAL frame (model.py Jelly.step), pinp the input; the lead
; state, shown LAG frames later (so the drives know where it will be) ----
step    clc                     ; vy += G
        lda pvy
        adc #G
        sta pvy
        bcc +
        inc pvy + 1
+       lda pinp                ; the stick
        and #IN_LEFT
        beq +
        dec pvx
        dec pvx
+       lda pinp
        and #IN_RIGHT
        beq +
        inc pvx
        inc pvx
+       lda pvx                 ; vx: -VXMAX .. VXMAX
        bmi +
        cmp #VXMAX + 1
        bcc st_vxok
        lda #VXMAX
        bne st_vx
+       cmp #256 - VXMAX
        bcs st_vxok
        lda #256 - VXMAX
st_vx   sta pvx
st_vxok lda pvx                 ; x += vx
        ldy #0
        cmp #$80
        bcc +
        dey
+       clc
        adc px
        sta px
        tya
        adc px + 1
        sta px + 1
        clc                     ; y += vy
        lda py
        adc pvy
        sta py
        lda py + 1
        adc pvy + 1
        sta py + 1
        lda px                  ; the walls
        cmp #<XMIN
        lda px + 1
        sbc #>XMIN
        bcs +
        lda #<XMIN
        sta px
        lda #>XMIN
        sta px + 1
        jsr wallv
+       lda #<XMAX
        cmp px
        lda #>XMAX
        sbc px + 1
        bcs +
        lda #<XMAX
        sta px
        lda #>XMAX
        sta px + 1
        jsr wallv
+       lda py                  ; the floor
        cmp #<FLOOR
        lda py + 1
        sbc #>FLOOR
        bcs +
        jmp st_air
+       lda #<FLOOR
        sta py
        lda #>FLOOR
        sta py + 1
        lda pvy + 1             ; landing (vy > 0): vs += vy, then a bounce or rest
        bmi st_v0
        ora pvy
        beq st_v0
        clc
        lda pvs
        adc pvy
        sta pvs
        lda pvs + 1
        adc pvy + 1
        sta pvs + 1
        lda pvy + 1
        bne +
        lda pvy
        cmp #49
        bcs +
        lda #0
        sta pvy
        sta pvy + 1
        beq st_v0
+       lda pvy + 1             ; vy = -(vy - vy / 4)
        lsr a
        sta pt0 + 1
        lda pvy
        ror a
        lsr pt0 + 1
        ror a
        sta pt0
        sec
        lda pvy
        sbc pt0
        sta pt0
        lda pvy + 1
        sbc pt0 + 1
        sta pt0 + 1
        sec
        lda #0
        sbc pt0
        sta pvy
        lda #0
        sbc pt0 + 1
        sta pvy + 1
st_v0   lda pvy                 ; at rest on the floor: a hop, or slowing down
        ora pvy + 1
        bne st_air
        lda pinp
        and #IN_BEAT | IN_HOP
        beq st_slow
        lda #<-HOP
        sta pvy
        lda #>-HOP
        sta pvy + 1
        lda pinp
        and #IN_LEFT | IN_RIGHT
        bne +
        jsr rand                ; a random step, towards the middle
        and #31
        sec
        sbc #16
        sta pt1
        sec
        lda #<(160 * 16)
        sbc px
        sta pt0
        lda #>(160 * 16)
        sbc px + 1
        sta pt0 + 1
        asl pt0                 ; (160 * 16 - x) >> 7: the high byte of twice it
        rol pt0 + 1
        lda pt1
        clc
        adc pt0 + 1
        sta pvx
+       sec                     ; vs -= 40
        lda pvs
        sbc #40
        sta pvs
        lda pvs + 1
        sbc #0
        sta pvs + 1
        jmp st_air
st_slow lda pvx                 ; vx to 0: less 1 + |vx| / 8
        beq st_air
        bmi +
        lsr a
        lsr a
        lsr a
        sta pt0
        lda pvx
        clc                     ; vx - t - 1
        sbc pt0
        sta pvx
        jmp st_air
+       eor #$ff
        clc
        adc #1
        lsr a
        lsr a
        lsr a
        sec                     ; vx + t + 1
        adc pvx
        sta pvx
st_air  lda py                  ; the ceiling
        cmp #<CEIL
        lda py + 1
        sbc #>CEIL
        bcs +
        lda #<CEIL
        sta py
        lda #>CEIL
        sta py + 1
        lda #0
        sta pvy
        sta pvy + 1
        ; the squash: vs += -(s >> 3) - (vs >> 3), both a signed byte (|s| < 256, |vs| < 1024)
+       lda ps
        lsr a
        lsr a
        lsr a
        ldx ps + 1
        beq +
        ora #$e0
+       sta pt0
        lda pvs + 1
        asl a
        asl a
        asl a
        asl a
        asl a
        sta pt1
        lda pvs
        lsr a
        lsr a
        lsr a
        ora pt1
        sta pt1
        ldx #0                  ; vs less the first, sign extended
        lda pt0
        bpl +
        dex
+       stx pt0 + 1
        ldx #0
        lda pt1
        bpl +
        dex
+       stx pt1 + 1
        sec
        lda pvs
        sbc pt0
        tay
        lda pvs + 1
        sbc pt0 + 1
        tax
        sec
        tya
        sbc pt1
        sta pvs
        txa
        sbc pt1 + 1
        sta pvs + 1
        clc                     ; s = s + vs, -255 .. 255
        lda ps
        adc pvs
        sta ps
        lda ps + 1
        adc pvs + 1
        sta ps + 1
        bmi st_sneg
        beq st_sok              ; 0 .. 255
        lda #255                ; past 255
        sta ps
        lda #0
        sta ps + 1
        beq st_sok
st_sneg cmp #$ff
        bne +                   ; below -256
        lda ps
        bne st_sok              ; -255 .. -1
+       lda #<-255
        sta ps
        lda #>-255
        sta ps + 1
st_sok  inc pblink              ; the face
        lda pblink
        cmp #8
        bcs +
        lda #F_BLINK
        bne st_face
+       lda ps + 1
        bne +                   ; negative: not happy
        lda ps
        cmp #81
        bcc +
        lda #F_HAPPY
        bne st_face
+       clc                     ; vy < -40
        lda pvy
        adc #40
        lda pvy + 1
        adc #0
        bpl +
        lda #F_UP
        bne st_face
+       lda pvx
        bpl +
        cmp #256 - 8            ; vx < -8
        bcs st_ahd
        lda #F_LEFT
        bne st_face
+       cmp #9                  ; vx > 8
        bcc st_ahd
        lda #F_RIGHT
        bne st_face
st_ahd  lda #F_AHEAD
st_face sta pface
        rts

; wallv: vx = -vx, then vx -= vx >> 2
wallv   sec
        lda #0
        sbc pvx
        sta pvx
        cmp #$80
        ror a
        cmp #$80
        ror a
        sta pt0
        sec
        lda pvx
        sbc pt0
        sta pvx
        rts

; auto: the stick's byte for the jelly by itself: it hops on its own (or on the tune's beat, as
; with no stick) and leans towards adir in the air every other frame, so each hop carries it on
; across the text; adir turns within AUTOE of a wall
auto    lda px + 1
        cmp #>(XMAX - AUTOE)
        bcc +
        lda #IN_LEFT
        sta adir
+       lda px + 1
        cmp #>(XMIN + AUTOE)
        bcs +
        lda #IN_RIGHT
        sta adir
+       lda pvy                 ; on the floor: a hop (up) once zfc & 15 is 0, so it waits at most
        ora pvy + 1             ; 16 frames (the beat may hop it sooner); it does not slide
        bne +
        lda zfc
        and #15
        bne au_0
        lda #1                  ; up: a hop
        rts
+       lda zfc                 ; in the air: towards adir every other frame
        and #1
        beq au_0
        lda adir
        rts
au_0    lda #0
        rts
aidle   .byte 0                 ; frames without the stick (to AUTOJ)
adir    .byte IN_RIGHT          ; auto's way: IN_LEFT or IN_RIGHT

; rand: prnd = prnd * 5 + 1
rand    lda prnd
        asl a
        asl a
        clc
        adc prnd
        clc
        adc #1
        sta prnd
        rts

; leadst: the lead state's feet and level (model.py Jelly.feet, level) into the ring at zring and
; into lead_* (the main loop's parameters read those)
leadst  ldx zring
        ldy px + 1              ; px >> 4 (px: below 20 * 256)
        lda px
        lsr a
        lsr a
        lsr a
        lsr a
        ora hi4,y
        sta rjx,x
        sta lead_x
        lda #0
        cpy #16
        rol a
        sta rjxh,x
        sta lead_x + 1
        ldy py + 1
        lda py
        lsr a
        lsr a
        lsr a
        lsr a
        ora hi4,y
        sta rjy,x
        sta lead_y
        lda pface
        sta rjf,x
        lda ps                  ; level: ROUND + (s >> 5), 0-7
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        ldy ps + 1
        beq +
        ora #$f8
+       clc
        adc #ROUND
        bpl +
        lda #0
+       cmp #8
        bcc +
        lda #7
+       sta lead_l
        inx                     ; the ring's next: the oldest, shown next frame
        txa
        and #RINGM
        sta zring
        rts

hi4     .byte (range(20) * 16) & 255  ; a high byte's low nibble, for >> 4

; tsync: in step with the beam to the cycle, some lines on (no sprite, no bad line; PAL's 63
; cycles): each line the compare comes a little nearer to the line's change, till it always falls on
; the same cycle
tsync   ldx $d012
        inx
-       cpx $d012
        bne -
        ldy #10
-       dey
        bne -
        inx
        cpx $d012
        nop
        beq +
        nop
        bit $24
+       ldy #9
-       dey
        bne -
        nop
        nop
        inx
        cpx $d012
        nop
        beq +
        bit $24
+       ldy #10
-       dey
        bne -
        inx
        cpx $d012
        bne +
+       rts

; ---- interrupts ----
irqinit lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #<irq
        sta $fffe
        lda #>irq
        sta $ffff
        .if MUSIC
        lda #0
        sta TUNECNT
        sta TUNECNT + 1
        jsr TUNE_INIT
        .endif
-       lda $d011               ; start in the lower border. The fourth call can finish
        bmi -                   ; before e1 changes the scroll colours in the next frame.
-       lda $d011
        bpl -
-       lda $d012
        cmp #<(TUNEL - 6)
        bne -
        jsr tsync               ; from here on the timer is in step with the beam: e2, e7
        lda #<($1331)           ; 4 calls a frame (63 x 312 / 4 - 1)
        sta $dc04
        lda #>($1331)
        sta $dc05
        lda #$11                ; continuous, started
        sta $dc0e
        .if MUSIC
        lda $dc0d               ; discard any old timer flag before enabling the new cadence
        lda #$81
        sta $dc0d
        .endif
        .if PROF
        lda #<PROFP             ; tests: the sampler, CIA 1 timer B
        sta $dc06
        lda #>PROFP
        sta $dc07
        lda #$11
        sta $dc0f
        lda #$82
        sta $dc0d
        .endif
        lda #E1L
        sta $d012
        lda #$7b                ; the curtain, 25 rows (bit 7: the compare's high bit 0)
        sta $d011
        lda #1
        sta $d01a
        sta $d019
        lda #<ev_e1             ; the events: E1 first; E2 is always the first of the list
        sta irq_j + 1
        lda #E2L
        sta evl
        lda #<ev_e2
        sta evt
        lda #PACE               ; picture 0 may go up at once
        sta zshow
        lda #0                  ; no sprite behind the text
        sta $d01b
        rts

irq     pha
        txa
        pha
        tya
        pha
        asl $d019               ; the raster's (bit 7; acknowledged), or the tune's
        bcc irq_m
irq_j   jmp ev_e1               ; the event due: evj's low byte
        ; an event's end: the next one in the list, now if its line is a line on at most
irq_nx  ldx zevi
        inx
        stx zevi
        lda evt,x
        sta irq_j + 1
        lda evl,x
        tay
        sec
        sbc $d012
        bcc irq_j
        cmp #2
        bcc irq_j
        sty $d012
irq_x   pla
        tay
        pla
        tax
        pla
        rti
        .align 32
evj
ev_e1   jmp e1
ev_e2   jmp e2
ev_band jmp eband
ev_mux1 jmp emux1
ev_mux2 jmp emux2
ev_e7   jmp e7
        .cerror (>evj) != (>*), "evj crosses a page"
irq_m   lda $dc0d               ; the tune (CIA 1); the raster interrupts may cut in
        .if PROF
        lsr a                   ; timer A: the tune, in C
        php
        lsr a                   ; timer B: a sample
        bcc +
        jsr psample
+       plp
        bcs +
        jmp irq_x
+
        .endif
        .if MUSIC
        lda #1                  ; mask only timer A while the player uses its private state.
        sta $dc0d               ; The VIC can still interrupt. A pending tick stays latched.
        cli
        jsr tplay
tp_done sei
        lda #$81
        sta $dc0d
        .endif
        jmp irq_x

        .if MUSIC
; tplay: the tune's call; at the song's end (TUNE_LOOP calls since its start: TUNECNT, from
; the start, or xmusic.inc's count in the demo's chain) it starts again as at the first start:
; Saturday Night's last note ends at 40,924 calls (204.6 s) but rings on (releases of 2.4 and 3 s),
; so TUNE_LOOP (build.py) is 41,728, 4 s on. The player changes its own code and data and its init
; does not set all of it again, so call TUNE_LOOP - 1 puts back the image's bytes it writes, as
; loaded (trestore, build.py). TUNE_LOOP runs the original init. Both ticks are silent.
; A long raster interrupt can push the restore into the next period. Timer A stays
; masked until it returns, so init always sees the complete image.
        .cerror (TUNE_LOOP & 255) != 0, "tplay: TUNE_LOOP a multiple of 256"
tplay   inc TUNECNT
        bne +
        inc TUNECNT + 1
+       lda TUNECNT + 1
        cmp #>(TUNE_LOOP - 1)
        bcc tp_play
        bne tp_new              ; TUNE_LOOP
        lda TUNECNT
        cmp #<(TUNE_LOOP - 1)
        bne tp_play
        jmp trestore            ; TUNE_LOOP - 1
tp_new  lda #0
        sta TUNECNT
        sta TUNECNT + 1
        tax                     ; Saturday Night clears $d400-$d416 itself. Leave the filter routing
                                ; and volume alone to avoid a click on the 6581.
        tay
        jmp TUNE_INIT
tp_play jmp TUNE_PLAY

        .include "trest.inc"
        .endif

        .if PROF
; psample: the interrupted PC's bucket (PC >> 5) + 1, under the I/O
psample tsx
        lda $0108,x             ; ret 2, irq_m's P, Y, X, A, P, then the PC
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        sta zpp
        lda $0109,x
        asl a
        asl a
        asl a
        ora zpp
        tay                     ; the bucket's low byte
        lda $0109,x
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        ora #$d0
        sta zpp + 1
        lda #0
        sta zpp
        lda #$34
        sta $01
        lda (zpp),y
        clc
        adc #1
        sta (zpp),y
        bcc +
        lda zpp + 1
        ora #$08
        sta zpp + 1
        lda (zpp),y
        adc #0                  ; C = 1
        sta (zpp),y
+       lda #$35
        sta $01
        rts
        .endif

; emband: a band's event at line A, the next one's line into A (C = 1: below the screen)
emband  .macro
        sta evl,x
        lda bdt,y
        sta evd,x
        lda #<ev_band
        sta evt,x
        inx
        iny
        lda evl - 1,x
        clc
        adc #48
        .endm

; e1 (line 1): the frame's scroll, the screen, the logo, the picture, the events
e1      .include "hlogo.inc"
        inc zshow
        inc zfc
        bne +
        inc zfc + 1
+       lda zfc                 ; S = frames >> SPEED: a pixel every 2 ** SPEED frames
        and #(1 << SPEED) - 1
        beq +
        jmp e1_set
+       inc zS
        bne +
        inc zS + 1
+       lda zS
        and #7
        eor #7
        sta zys
        cmp #7                  ; S & 7 = 0: content row S starts the first character row
        bne e1_nc
        ; a whole row on: the other screen, its top row the next template
        lda #1
        sta cpdo
        lda zfront
        eor #1
        sta zfront
        tax
        lda zd18s
        eor #$10
        sta zd18s
        lda sptl,x
        sta zsp
        lda spth,x
        sta zsp + 1
        inc zcph
        lda zcph
        cmp #6
        bcc +
        lda #0
        sta zcph
+       lda zch                 ; the top row's line and half
        eor #1
        sta zch
        bne +
        inc zcl
        lda zcl
        cmp #NL
        bcc +
        lda #0
        sta zcl
+       lda #1                  ; the main loop: the next back screen
        sta zcoarse
e1_nc   lda zS                  ; the top line (of content row S + 2): its band
        clc
        adc #2
        and #15
        bne +
        inc zlt3
        lda zlt3
        cmp #3
        bcc +
        lda #0
        sta zlt3
        inc zltb
        lda zltb
        cmp #5
        bcc +
        lda #0
        sta zltb
+
e1_set  lda zys
        ora #$78
        sta $d011
        lda zltb
        asl a
        ora zd18s
        sta $d018
        ; the screens switched: the colour rows, top down, ahead of the beam
        lda cpdo
        beq +
        jsr capply
+       jsr neon
; this frame's events after E2: the band switches and the jelly's middle (its two lines) by line (a
; band first), E7. The bands: the first switch where content row 48 k - 3 is (k: the next multiple
; of 3 lines below the top line): line TOP - 1 - f + 16 (3 - lt3), f = (S + 2) & 15, then every 48
; lines
        ldy zltb                ; the band after this one, by the screen: bdt
        lda zfront
        beq +
        tya
        clc
        adc #9
        tay
+       ldx zlt3
        lda zS
        clc
        adc #2
        and #15
        eor #$ff
        sec
        adc evt0,x
        ldx #1
em_a    cmp jim + IM1L
        beq +
        bcs em_1
+       #emband
        bcc em_a                ; always
em_1    sta zt
        lda jim + IM1L
        sta evl,x
        lda #<ev_mux1
        sta evt,x
        inx
        lda zt
        cmp jim + IM2L          ; 40 lines on: one band at most between
        beq +
        bcs em_2
+       #emband
em_2    sta zt
        lda jim + IM2L
        sta evl,x
        lda #<ev_mux2
        sta evt,x
        inx
        lda zt
em_b    cmp #245
        bcs em_e
        #emband
        bcc em_b
em_e    lda #E7L
        sta evl,x
        lda #<ev_e7
        sta evt,x
-       lda $d012               ; the logo's sprites have started: their Y no longer counts
        cmp #E1BL
        bcc -
        ; a picture waiting: up from this frame, once the last one was on for PACE frames
        lda zpend
        beq +
        lda zshow
        cmp #PACE + 1
        bcc +
        beq em_up
late    inc nlate               ; tests: a picture that comes late
em_up   jsr pswitch
+       lda jim + IY            ; the jelly's Y
        sta $d001
        sta $d003
        lda jim + IY + 2
        sta $d005
        sta $d007
        sta $d009
        sta $d00b
        lda jim + IY + 6
        sta $d00d
        sta $d00f
        lda #$ff
        sta zevi
        jmp irq_nx
evt0    .byte TOP - 1 + 48, TOP - 1 + 32, TOP - 1 + 16
        ; $d018 of the band after band y, on each screen
bdt     .byte $a2, $a4, $a6, $a8, $a0, $a2, $a4, $a6, $a8
        .byte $b2, $b4, $b6, $b8, $b0, $b2, $b4, $b6, $b8

; neon: the last two letters of the neon line glow like a neon sign (text.py 'n'): a cycle of 64
; frames each (build.py: lit, the tube out, weak, a white strike), the two letters out of step
neon    lda zfc
        and #63
        tax
        lda nfl0,x
        ldy nfl1,x
+       sta nc0
        sty nc1
        ldx neona
        bmi +
        #nput
+       ldx neona + 1
        bmi +
        lda nc0
        ldy nc1
        #nput
+       rts

sptl    .byte <(SCRA + $3f8), <(SCRB + $3f8)
spth    .byte >(SCRA + $3f8), >(SCRB + $3f8)

sparkx  .byte 50, 90, 140, 200, 250, 30, 120, 180
        .byte 70, 160, 230, 40, 110, 210, 100, 240

; e2 (line 50): the jelly's X, pointers, colours, modes; then the text from line TOP (normal mode)
e2
        .for k := 0, k < 8, k += 1
        lda jim + [IX, IX + 1, IX + 2, IX + 1, IX + 2, IX + 1, IX + 2, IX + 1][k]
        sta $d000 + 2 * k
        .endfor
        lda jim + IMSB
        sta $d010
        lda zys
        ora #$18
        tax
        lda #TOP - 2
        ; line TOP - 1 a bad line itself: the VIC holds the CPU up from its cycle 12 on to cycle 10
        cpx #$18 | 6
        bne e2_w                ; of line TOP: the store then
-       cmp $d012
        bcs -
        bcc e2_s
e2_w
        ; the line above: its last text pixel is out at cycle 54, the sprites' fetches hold the
-       lda $d012
        ; CPU up from cycle 55 on, and a bad line from cycle 12 of the next: the store at 55
        cmp #TOP - 1
        bcc -
        bne e2_s                ; late: at once
        ; how far the beam is past the wait's earliest end, by the tune's timer
        lda #E2T
        sec
        sbc $dc04
        and #15
        sta e2_b + 1
e2_b    bcs e2_b                ; that many cycles less of the slide (C = 1)
        .byte $c9, $c9, $c9, $c9, $c9, $c9, $c9, $c9, $c9, $c9, $c9, $c9, $c5, $ea
        .rept E2N
        nop
        .endrept
        bit $ea                 ; 3: a cycle of the zero page, no more
        .cerror (>e2_b) != (>*), "e2's slide crosses a page"
e2_s    stx $d011
        ; a band switch due before line E2PL + 1: here, on its line (its interrupt would only come
        ; after the wait below, the text's first lines in the band before)
        lda evt + 1
        cmp #<ev_band
        bne e2_p
        lda evl + 1
        cmp #E2PL + 1
        bcs e2_p
-       cmp $d012
        bcc +
        bne -
+       lda evd + 1
        sta $d018               ; its own event comes later and writes the same
e2_p
        lda #JFACE
        sta $d027
        sta $d028
        lda #JLENS
        sta $d029
        sta $d02a
        lda #JBODY
        sta $d02b
        sta $d02c
        sta $d02d
        sta $d02e
        lda #%11110011          ; multicolour: the face, the body
        sta $d01c
        lda #%11111100          ; X expanded: the lens, the body
        sta $d01d
-       lda $d012               ; the pointers once the logo's sprites have fetched their last rows
        ; to line E2PL: their rows 17-20, blank, wherever the X registers put them; the jelly's from
        ; line 62 at the earliest, model.py CEIL
        cmp #E2PL
        bcc -
        lda zfront
        bne +
        #jptrs SCRA
        jmp ++
+       #jptrs SCRB
        ; Y expanded: the lens, the body (after the logo's rows: a change while they still came
        ; would crunch them)
+       lda #%11111100
        sta $d017
        jmp irq_nx
jptrs   .macro
        .for k := 0, k < 8, k += 1
        lda jim + IPTR + k
        sta \1 + $3f8 + k
        .endfor
        .endm

; eband: $d018 for the next band
eband   ldx zevi
        lda evd,x
        sta $d018
        jmp irq_nx

; emux1 (the jelly's top + 2): the bottom lens quarters' Y on sprites 2, 3
emux1   lda jim + IM1Y
        sta $d005
        sta $d007
        jmp irq_nx

; emux2 (the jelly's middle): their pointers (the top quarters' last line has fetched its own)
emux2   ldy #2
        lda jim + IM2P
        sta (zsp),y
        lda jim + IM2P + 1
        iny
        sta (zsp),y
        jmp irq_nx

; The two quarters of a half always have the same length. Each stores the
; last n entries of its own map, so clear the expired prefix in both sprites
; with one index. Keep separate first-live indices for each buffer.
trim    ldx zpbuf
        .for half := 0, half < 2, half += 1
        .block
        ldy zlevp
        lda [trt, trb][half],y
        ldy trfirst + 2 * half,x
        sta trfirst + 2 * half,x
        sta limit + 1
        cpy limit + 1
        bcs done
        txa
        ora #>OVL               ; both halves are in the same page
        sta left + 2
        sta right + 2
        lda #0
loop    ldx [xmap0, xmap2][half],y
left    sta OVL + half * 128,x
        ldx [xmap1, xmap3][half],y
right   sta OVL + half * 128 + 64,x
        iny
limit   cpy #0
        bcc loop
        .if half == 0
        ldx zpbuf
        .endif
done
        .bend
        .endfor
        rts

trfirst .byte NLT, NLT, NLB, NLB

; xgate (wf_gate): a block's start (about 130 cycles without interrupts: x_pggo) not within 3
; lines before an interrupt with little slack: E2's line TOP switch, E7's curtain and border, the
; lens' middle (emux2: the bottom quarters' pointers)
; One linear pass, quarters 0..3. Only count a gate once, even if its
; raster check retries. The previous block has arrived by the next gate.
xgate   ldx zledq
        beq +
        lda #1
        sta zledt - 1,x
+       inc zledq
xg_read lda $d012               ; the line (low byte; high: none of these is past 255)
        ldx $d011
        cmp $d012
        bne xg_read
        cpx #$80
        bcs xg_ok
        cmp #E2L - 3
        bcc +
        cmp #E2L + 2
        bcc xg_read
+       cmp #E7L - 3
        bcc +
        cmp #E7L + 2
        bcc xg_read
+       sec
        sbc jim + IM2L
        cmp #253                ; line - IM2L in -3 .. 1: wait
        bcs xg_read
        cmp #2
        bcc xg_read
xg_ok   rts

; pswitch: the picture waiting goes up (its buffer and level; its old buffer is free): its pointers,
; the face's place
pswitch lda #1
        sta zshow
        lda zplev
        sta zslev
        asl a
        asl a
        adc #BODYB
        sta jim + IPTR + 4
        adc #1
        sta jim + IPTR + 5
        adc #1
        sta jim + IPTR + 6
        adc #1
        sta jim + IPTR + 7
        lda zpbuf
        asl a
        asl a
        adc #OVLB
        sta jim + IPTR + 2
        adc #1
        sta jim + IPTR + 3
        adc #1
        sta jim + IM2P
        adc #1
        sta jim + IM2P + 1
        lda #0
        sta zpend
jfacey  ldy zslev               ; Y: the face's top less 1
        lda zjy
        clc
        sbc facey,y
        sta jim + IY
        rts

; e7 (line 245): the text's end after line 246 (the curtain), the border open (24 rows from line
; 248: no border at 251), the cases on 4-7, hires details on 0-3
e7      lda zys
        ora #$78
        tax
        lda #E7T                ; line 246's text is out: before line 247, a bad line or not
-       cmp $dc04
        bcc -
        stx $d011
        txa
        and #$f7
        tax
-       lda $d012
        cmp #248
        bcc -
        stx $d011
        .include "hdrives.inc"  ; their places, colours and pointers
        .for k := 0, k < 4, k += 1  ; the LEDs: lit while their drive's block is new
        lda #LEDOFF
        ldy zledt + k
        beq +
        dec zledt + k
        lda #LEDON
+       sta $d02b + k
        .endfor
        lda #0
        sta $d017
        lda #DC1
        sta $d025
        lda #DC3
        sta $d026
        ; the colour rows for the next screen: worked out (the main loop's colrows) once fillrow has
        ; made the back screen (they share the zero page) and while S & 7 is below 5 (done well
        ; before the switch, for its top row); written when the screens switch (e1)
        lda zS
        and #7
        cmp #5
        bcs +
        lda zcoarse
        ora cpready
        ora zcolw
        bne +
        lda #1
        sta zcolw
        ; the input: the stick (fire or up: a hop), the tune's beat (voice 3's envelope rising past
        ; a level); without the stick for AUTOJ frames
+       lda $dc00
        eor #$ff
        and #$1f                ; the jelly goes by itself (auto)
        beq in_none
        ldy #0
        sty aidle
in_st   tax
        and #IN_LEFT | IN_RIGHT
        sta pinp
        txa
        and #$11
        beq +
        lda #IN_HOP
        ora pinp
        sta pinp
        jmp in_bt
in_none lda aidle
        cmp #AUTOJ
        bcs in_auto
        inc aidle
        lda #0
        beq in_st
in_auto jsr auto
        jmp in_st
in_bt   lda $d41c
        tax
        cmp #$a0
        bcc +
        lda zenv
        cmp #$60
        bcs +
        lda #IN_BEAT
        ora pinp
        sta pinp
+       stx zenv
        jsr step                ; the lead state one frame on
        jsr leadst
        jsr jimage
        lda #E1L                ; E1 of the next frame
        sta $d012
        lda #<ev_e1
        sta irq_j + 1
        jmp irq_x

; jimage: the jelly's places for the next frame: the shown state (the ring's oldest); the shown
; picture's level: the face's (its pointers, the lens' buffer and the body's squash: pswitch)
jimage  ldx zring
        lda rjf,x
        asl a
        clc
        adc #FACEB
        sta jim + IPTR
        adc #1
        sta jim + IPTR + 1
        lda rjy,x
        sta zjy
        sec                     ; Y: the block's top less 1, its middle less 1 (jy: 146-244)
        sbc #85
        sta jim + IY + 2
        adc #2                  ; (C = 1) jy - 82
        sta jim + IM1L
        adc #39                 ; jy - 43
        sta jim + IY + 6
        sta jim + IM1Y
        adc #1                  ; jy - 42
        sta jim + IM2L
        ; X: the face jx, jx + 24; the lens and the body jx - 24, jx + 24 (jx: 52-268)
        lda rjx,x
        sta jim + IX
        sec
        sbc #24
        sta jim + IX + 2
        clc
        adc #48
        sta jim + IX + 1
        lda #0                  ; the ninth bits: jx + 24's (C), jx's
        bcc +
        lda #%10101010
+       ora rjxh,x
        sta jim + IMSB
        jmp jfacey
        .cerror XMAX / 16 - 24 > 255 || CEIL / 16 - 85 < 0, "jimage: the places' ranges"

; ---- tables ----
bandhi  .byte >(CSET + 8 + $800 * range(5))
slotlo  .byte <(640 * range(3))
slothi  .byte >(640 * range(3))
tplo    .byte <(TPL + 40 * range(6))
tphi    .byte >(TPL + 40 * range(6))
rowlo   .byte <(40 * range(25))
rowhi   .byte >(40 * range(25))
scrlo   .byte <SCRA, <SCRB
scrhi   .byte >SCRA, >SCRB
colrl   .byte <(COLW + 40 * range(25))
colrh   .byte >(COLW + 40 * range(25))

blk     .fill 2 + NPAR          ; the frame block
        .cerror TESTF && NPAR + 2 > 16, "logpar: frame blocks of 16 bytes"
colnow  .fill 25                ; the colour RAM's rows as they are
slotc0  .fill 15                ; by slot: its line's first column and its end (0, 0: none)
slotc1  .fill 15
nlate   .byte 0
rxl     .fill 64                ; rx_ent: the entries
rxh     .fill 64
rjx     .fill LAG               ; the state ring: feet, face
rjxh    .fill LAG
rjy     .fill LAG
rjf     .fill LAG

job     .byte 4, UNITB, NPAR, WF_LOCKSTEP, WF_LINEAR
        .word DESTA
        .byte 0, 0, WF_RANGES, 0, WF_JF_Q1 | WF_JF_IDLE | WF_JF_VARLEN
        .byte 0
        .word 0
        .word 0


        .include "hconst.inc"

; ---- the gather's loops (wulf64/include/wfxloop.inc): a routine per block and buffer, every byte
; to its place in the lens' sprites (XL_MAP: the maps xmap0-3 by quarter, build.py) ----
XL_N    = 8
XL_DEST = (DESTA + UNITB * range(4)) .. (DESTB + UNITB * range(4))
XL_MAX  = [NLT, NLT, NLB, NLB] x 2
XL_VARLEN = 1
; a unit is the last n bytes of its order: the routine from byte XL_MAX - n
XL_RIGHT = 1
XL_MAP  = 1
XL_MAPT = [xmap0, xmap1, xmap2, xmap3] x 2
XL_MAPB = (OVL + 64 * range(4)) .. (OVL + 256 + 64 * range(4))
XL_TW   = NLB + 1
XL_ZP   = zq                    ; xl_make only
XL_NOP  = 1                     ; needed: interrupts come inside blocks, wfxloop.inc
XL_FAST = 0                     ; 1581s: the eor kind
XL_REG  = [$0400, WFRES_END]    ; free once the tune is at $e000; not the program's end to $4000:
                                ; with only a few bytes left there the part hung
; TESTF: xl_make at XLMK, the region's end, so the test's code fits below $4000; the loops then end
; there instead of at SHRT
XL_MAKESEC = TESTF != 0
XLMK    = SHRT - $200
XL_REGE = [TIMG1 + TIMG1N, XL_MAKESEC ? XLMK : SHRT]
XL_TAB  = SCRA                  ; 2 XL_TW bytes a block; read by rx_tab, then the screens go there
        .cerror XL_TAB + 2 * XL_TW * XL_N > OVL + 512, "XL_TAB runs into the sprites"
TUNE2N  = (TUNE_LEN - TIMG1N + 255) & $ff00
        .cerror TUNE_LOAD + TUNE_LEN > $fffa, "the tune runs into the vectors"
        .cerror STANDALONE && TUNE_LOAD + TIMG1N + TUNE2N > $fffa, "the tune runs into the vectors"
        .include "wfxloop.inc"
nrl     .byte <(COLW + 40 * range(25) + NEONC)  ; neon: where the rows' neon letters are
nrh     .byte >(COLW + 40 * range(25) + NEONC)
; capply (e1, when the screens switch, after the logo): the pending rows top down (ahead of the
; beam), then the neon line's rows
capply  ldx #0
        stx cpdo
        lda cpready
        stx cpready
        beq cpa_x
        jsr cpchk               ; Z = 0: for an older top row: dropped
        bne cpa_x
        ldy #0
        cpy cpn
        beq cpa_n
-       ldx cprow,y
        lda crg,x               ; the row's group: its 40 stores, X the row's offset in it
        tax
        lda crgl,x
        sta cpjmp + 1
        lda crgh,x
        sta cpjmp + 2
        ldx cprow,y
        lda crgx,x
        tax
        tya
        pha
        lda cpcol,y
        jsr cpjmp
        pla
        tay
        iny
        cpy cpn
        bne -
cpa_n   lda neonp
        sta neona
        lda neonp + 1
        sta neona + 1
cpa_x   rts
cpjmp   jmp $ffff               ; self-modified: the row's group
xlend                           ; the program's end: parts/demo/build.py loads to here
        .cerror * > $4000, format("the program runs into the VIC bank: $%04x", *)
        .if XL_MAKESEC
        * = XLMK                ; free until xl_make has run: nothing loads there
        .dsection xl_makesec
        .cerror * > SHRT, "xl_make runs into the shift tables"
        .endif

        * = KIMG
        .include "kset.inc"
        .cerror * > WF_SETUP, "the kernel set runs into the setup part"

        * = WF_SETUP
        .binary SETUPPRG, 2
once_at
        .dsection once          ; what runs once, after the setup part; then the charsets: charcl
        .if !STANDALONE
        ; the tune's last piece: its packed file would run into the program with it
tailat  .binary TUNEBIN, TUNE_TAIL
        .endif
        .cerror * > DCASE, "setup, or what runs once, runs into drive case"
        * = DCASE
        .binary "case.bin"
        .cerror * != SCRA, "drive case must occupy one sprite"

        * = $7200
        .binary "sprites.bin"

        * = WF_RESIDENT
        .binary RESPRG, 2
        .if STANDALONE
        * = WFRES_END           ; the resident's variables end there
TIMG2   .binary TUNEBIN, TIMG1N
        .cerror * > SHRT, "the tune's image runs into the shift tables"
        .endif

        * = SHRT
        .binary "shift.bin"
        .cerror * > TPL, "the shift tables run into the templates"
        .if STANDALONE
        * = TIMG1
        .binary TUNEBIN, 0, TIMG1N
        .endif
        * = TPL + 6 * 40
        .include "htext.inc"    ; the text and the font
neonp   .byte $ff, $ff          ; the neon line's rows by half ($ff: off the screen): colrows's
neona   .byte $ff, $ff          ; e1's
nc0     .byte NEONON            ; the glow's colours now (neon)
nc1     .byte NEONON
        .include "hneon.inc"    ; nfl0, nfl1: the flicker
; colrows's pending list and capply's (after the text, below the I/O: room the gather's loops do not
; take)
CPMAX   = 7
cpn     .byte 0
cpready .byte 0
cprow   .fill CPMAX
cpcol   .fill CPMAX
cpdo    .byte 0                 ; e1: the screens switched
cpl     .byte 0                 ; the top row colrows worked for: line, half
cph     .byte 0
htend                           ; the demo's chain: its last piece ends here
        .cerror * > $d000, format("the text runs into the I/O: $%04x", *)
