; parts/flock/host.s - the flock: 192 birds that fly together in 2.5D (parts/flock/flock.py), 48 on
; each of four 1581s, and a hawk you fly with the stick in port 2 (fire: twice as fast). The
; drives step the flock (kernel.s), the C64 shows each step over NPH = 5 PAL frames: 50 frames and
; 10 steps a second with the tune (README.md).
;
; Birds are dots: every bird has its own unrolled code (at PLOT, made at the start from one
; template) that erases its dot and draws it again by XOR. A short move is made at once, a long one
; (build.py FAR) in two halves, two or three PAL frames apart, as far as there is time (dots, how).
; The picture is a multicolour sunset (backdrop.py); a dot is one or two multicolour pixels, by
; turns each step (the birds flap: mp0, mp1), XOR %10: black over either of a cell's two sky colours
; (%00 and %11 are black).
;
; Each drive also gives its 4 nearest birds, projected from the centre by their depth. The drives
; put the 16 in line order and leave out those off the screen and those piled up, so what comes is a
; list ready to place: sprite x, top line, image base (size and bank) and a row for the projected
; move. It is multiplexed on sprites 0-6 in turn, a sprite reused from 6 lines after its last use
; ends (else the bird stays a dot); the IRQ sets each from its event line. Each PAL frame build
; places them from the step's start and a part of the projected move (QS), with three sizes, five
; banks, four flaps; their dots' code jumps over itself meanwhile. The hawk is sprite 7 (hires:
; banks, flaps, glides, stoops); the aliens in the picture look at it (gaze). The top and bottom
; borders are open (the sky's colour above the picture); the caption (5 pages in turn, and one that
; comes with the heart) is hires text in the picture's black ground.
;
; The cluster: lockstep frames of 4 units of 64 bytes (a bird's move a byte, 4 entries of the list),
; WF_JF_IDLE, WF_JF_Q1, the eor gather, the 2-bit exchange between the drives (WF_KV_X2). The frame
; parameters are the hawk's place and depth (the roost's), the roost's place, the mode, two points
; of the formation. The gate (wf_gate) does each PAL frame's work when its tick comes.
;
; Two steps are under way at once: the drives fly one while the C64 gathers and prepares the one
; before and shows the one before that. The gathers go to two pages by turns (RAW, RAW2: wf_dest),
; so a gather can start as soon as the drives are ready, whether or not the last one has been shown;
; a step that takes the drives longer than 5 PAL frames is made up by the shorter ones, and the
; picture keeps its pace. A gathered step's sprite birds are made ready in stages between the PAL
; frames (prep), and it becomes the shown one once the step before has had its 5 PAL frames
; (commit). While the drives think the C64 would wait: it makes the next frame's dots ahead then
; (loop).
;
; Memory: VIC bank 3, so the birds' code gets $4000 on. The screen is at $cc00, the bitmap at $e000,
; the birds' sprites at $d000 (under the I/O), the hawk's at $c800. The interrupts go through a jmp
; in zero page (irqv), so that $ffff, the byte the VIC shows in the open borders, is 0. The pictures
; load over the birds' code to come and the formations' shapes at SHPAT; setup2 copies them. The
; sprite birds' entries go over the framework's setup part.
;
; RES: +0 PAL frames shown (word), +2 steps (word), +4 PAL frames that waited for a step (word),
; +6 ticks (word), +8 $ee on a failure, +9 its code, +10 blocks let go (word).
;
; CHAIN = 1: in the demo's chain (parts/demo/build.py, parts/demo/flockgo.s): the drives adopted
; from the part before (parked), space (or 3 at $035e) parks them and loads the next part
; (parts/demo/chain.inc); the loader's copies at $0810 on.

        .include "wulf64.inc"
        .include "hosttab.inc"
        .include "tune.inc"     ; build.py tune: the tune

        .weak
TIMING  = WF_T_EOR
MUSIC   = 1
IDLEJ   = 250                   ; PAL frames without the stick before the hawk flies by itself
LIGHT   = 0                     ; test: 1 leaves out the PAL frame's work, 3 the sprite birds'
NOSPR   = 0                     ; test: 1 shows no sprite birds
CHAIN   = 0                     ; 1: in the demo's chain (see above)
; CHAIN: the stick still this many steps (85 s: past the heart, the third formation): the next part
IDLEN   = 85 * 10
WASTE   = 0                     ; test: cycles / 5 burnt each PAL frame
HAWKPIN = 0                     ; test: 1 holds the hawk at HPX, HPY
HPX     = 128
HPY     = 100
        .endweak

        .cpu "6502i"            ; lax in the sprite birds' prep
RES     = $0340
SCREEN  = $cc00                 ; VIC bank 3
BITMAP  = $e000
; under the I/O: 60 bird images (size * 20 + bank * 4 + flap), the hawk's catch
SPRITES = $d000
SPRP    = (SPRITES - $c000) / 64
HAWKS   = $c800                 ; the hawk's 14 hires images (build.py hawk)
HAWKP   = (HAWKS - $c000) / 64
BLANK   = HAWKP + 14            ; an empty sprite image
DUMMY   = $c600                 ; dots outside the picture are drawn here (320 bytes)
PLOT    = $4000                 ; the birds' code (mkplot), over the pictures as loaded:
; the sprites (16 pages with the next one's start), the hawk, the bitmap
L_SPR   = $4000
L_HAWK  = L_SPR + 63 * 64
L_BMP   = L_HAWK + 14 * 64
TEXT    = $79c0                 ; the caption's pages: picture row 24 each (320 bytes)
KERNAT  = $a200                 ; the drives' kernel as loaded; then the formations' shapes (SHP)
SHPAT   = $f500                 ; the shapes as loaded (under the KERNAL)
; the second visit's moves (mkmv2), over the drives' kernel as loaded
MV2Y    = $ac00
MV2X    = MV2Y + $100
MV0Y    = $b000                 ; the whole moves (mkmv2)
MV0X    = MV0Y + $100
; more of the program, there too (loaded behind the bitmap); the tune's voices after it (SID_VOICES)
XCODE   = MV2X + $100
L_VOICE = $c900                 ; these as loaded, behind the framework's setup part
; the dusk's code, two pages, over the framework's setup part too (dusk.s)
DUSK    = $c300
EBUF    = $c000                 ; the sprite birds' entries, over the framework's setup part
NPH     = 5                     ; PAL frames a step
SKY     = 6                     ; the top border: the sky's first colour
CPAGE   = 250                   ; PAL frames a caption page
TROW    = BITMAP + 24 * 320     ; the caption's row (black ground)
; the caption is hires (icapt): its colour in screen RAM's high nibble
TCOL    = SCREEN + 24 * 40

; the PAL frame's fixed events (raster lines); the multiplexer's come between them
FLASHW  = 3 * NPH               ; PAL frames from a strike's parameters to its flash (3 steps)
L_WRAP  = 26                    ; sprites' y 30-55 (yfix): written now, not at L_TOP
L_SKY   = 52                    ; $d021 black (the picture's %00)
L_TICK  = 110                   ; the frame's work starts (the gate); the tune
L_CAPT  = 240                   ; the caption's row (243-250) hires: $d016 in line 243 (blank)
; no sprite bird's event from here on (place): none can delay icapt, iopen
ELMAX   = 228
L_OPEN  = 248                   ; 24 rows: no border at line 251 (nor at the top)
L_TUNE2 = 275
L_TOP   = 288                   ; the next frame's sprites, 25 rows again, $d021 the sky

; zero page ($02-$0f and $f0-$f7; Hyperclass has $f8-$f9, the cluster $10 on)
bz      = $02                   ; the dot's byte (the birds' code)
; the dots' masks: the birds by turns, one and two pixels wide (they flap: changed every step)
mp0     = $04
mp1     = $06
p0      = $08
p1      = $0a
t0      = $0c
t1      = $0d
t2      = $0e
t3      = $0f
; the interrupt: jmp its handler (here so that $ffff, the idle byte of the open borders in bank 3,
; is 0); the next sprite bird's entry
irqv    = $18
mi      = $1b
fnl     = $1c                   ; the next fixed event's line, its handler (low byte: IRQPG)
fnv     = $1d
tunef   = $1e                   ; the tune's call is due
lv      = $1f                   ; word
pub     = $21                   ; the half of the entries the next frame shows
front   = $22
held    = $23                   ; itop: yfix held a y back (iwrap at L_WRAP)
pl      = $f2
ph      = $f3
cb      = $f4                   ; the bird
mvy     = $24                   ; the visit's moves (MV1Y, MV1X or MV2Y, MV2X)
mvx     = $26
ZVARS   = $28                   ; the variables (zvars; the tune has $80-$cf: player.s)

        * = $0801
        .word +, 2026
        .null $9e, format("%d", start)
+       .word 0

start   lda #$36                ; BASIC out: the resident runs past $a000
        sta $01
        ; CHAIN: the title card stays on until the drives have their kernels: setup2
        lda #0
        ldx #17
-       sta RES,x
        dex
        bpl -
        jsr wf_detect
        .if CHAIN
        ; the part before parked the drives; its exit's interrupt runs on, one call each
        ; time: CIA 2's timers stopped
        #wf_adopt
        lda #0
        sta $dd0e
        sta $dd0f
        .endif
        jsr wf_install
        bcc +
        ldx #1
        jmp fail
+       lda #TIMING
        sta wf_timing
        lda #WF_D8_ALONE
        jsr wf_wake
        sei
        lda #$35
        sta $01
        .if CHAIN               ; through $fffe: the tune of the part before plays on
        cli
        .endif
        ldx #<kset
        ldy #>kset
        jsr wf_kernel
        bcc +
        ldx #2
        jmp fail
+
        .if !CHAIN
        lda #$0b                ; the screen off, VIC bank 3 now (scrinit): the gather's constant is
        sta $d011               ; the bank's
        .endif
        lda #0
        sta $dd00
        ; the bus key: the drives' kernels take that constant out of every byte
        lda #1
        sta wf_bkey             ; kernel.s; a key the part before left in them would stay otherwise
        ldx #<job
        ldy #>job
        jsr wf_job
        bcc +
        ldx #3
        jmp fail
+       lda #<gate              ; each PAL frame's work between the gather's blocks
        sta wf_gate
        lda #>gate
        sta wf_gate + 1
        jmp setup2
fail    stx RES + 9
        lda #$ee
        sta RES + 8
        lda #2
-       sta $d020
        jmp -
        ; the framework's loader (drive 8's program, the C64 side) for the exit
        ; (parts/demo/chain.inc)
        .if CHAIN
ldr8    .binary LDR81BIN
ldr8_end
ldrc    .binary LDRPRG, 2
; the formations' shapes, under the I/O beside the card's screen and sprites (flockgo.s)
SHPTMP  = $d200
; in the picture's place, as the tune of the part before is still in this one's: the picture and what
; goes to TUNELO-$23ff, packed (flockgo.s, build.py)
V1AT    = $5400                 ; a page of that tune's player, then the fade
BMPAT   = $5540
TUNEAT  = $5890
        .cerror V1AT < L_BMP + 16, "no room in the picture's place"
        .cerror SHPTMP + SHPN * 256 > $dc00, "the shapes run into the title card's screen"
; card: the first half of the setup (setup2), what can be done under the title card; then the card
; off
        ; the pictures to their places: the shapes first (over the drives' kernel: it is in the
        ; drives now), the sprites under the I/O
card    ldx #0
        jsr pcopy
        jsr mkcpm
        ; the birds' code (over the pictures' places): what fits before the bitmap as loaded
        ldx #0
        lda #(L_BMP - PLOT) / B_SIZE
        jsr mkplot
        ; the card off, below its picture; the screen comes on with the birds in it
-       bit $d011
        bpl -
        lda #$0b
        sta $d011
cardoff                         ; the tests' mark
        ldx #<BMPAT
        ldy #>BMPAT
        jsr LDR_AT + 6          ; the picture
        ldx #cpoff - cptab      ; the rest
        jsr pcopy
        ldx #(L_BMP - PLOT) / B_SIZE
        rts
        .endif
; the pictures' copies (pcopy)
SHPN    = 7                     ; the shapes' pages from, to (its page), pages, $01
        .if CHAIN
; behind the shapes: the kernel's image, no longer needed
SPARE   = $ac00
cptab   .byte 0, >SHPTMP, >KERNAT, SHPN, $34            ; under the title card
        ; the sprites but for those under its own ($d000) and its screen
        .byte 0, (>L_SPR) + 2, (>SPRITES) + 2, 10, $34
        .byte 0, >L_SPR, >SPARE, 2, $35                 ; ($dc00): these aside,
        .byte 0, (>L_SPR) + 12, (>SPARE) + 2, 4, $35
        .byte <L_VOICE, >L_VOICE, >SID_VOICES, 3, $35
        .byte <L_HAWK, >L_HAWK, >HAWKS, 4, $35
        .byte 0, 0, 0, 0
cpoff   .byte 0, >SPARE, >SPRITES, 2, $34  ; and to their place when it is off
        .byte 0, (>SPARE) + 2, (>SPRITES) + 12, 4, $34
        .cerror (<L_SPR) != 0
        .else
cptab   .byte 0, >SHPAT, >KERNAT, SHPN, $35
        .byte <L_SPR, >L_SPR, >SPRITES, 16, $34
        .byte <L_VOICE, >L_VOICE, >SID_VOICES, 3, $35
        .byte <L_HAWK, >L_HAWK, >HAWKS, 4, $35
        .endif
        .if !CHAIN
        .byte <L_BMP, >L_BMP, >BITMAP, 32, $35
        .endif
        .byte <XLOAD, >XLOAD, >XCODE, (>(XCODE_END - XCODE + 255)), $35
        .byte <L_DUSK, >L_DUSK, >DUSK, 2, $35
        .byte 0, 0, 0, 0        ; the end
        .cerror (<KERNAT) != 0 || (<SHPAT) != 0 || (<SPRITES) != 0, "cptab"
        .cerror * > $0fc0, format("the loader's copies run into the tune ($%04x)", *)

        * = $0fc0               ; Hyperclass: $0fc0-$23e1
        .if MUSIC
        .binary TUNE
        .endif
        * = $2400

; ---- the interrupt: the fixed events and the multiplexer's, in line order. Each sets the next one:
; its line and its handler (irqv, the low byte: the entries are in this page) ----
IRQPG   = *
        .cerror (<IRQPG) != 0, "the interrupt's entries need a page"
ent     .macro                  ; 5 bytes: a late event goes on after them
        pha
        txa
        pha
        tya
        pha
        .endm
imux    #ent                    ; a sprite bird's entry: its sprite's registers
        ldy mi
        ldx E_S2,y
        lda E_Y,y
        sta $d001,x
        lda E_X,y
        sta $d000,x
        ldx E_SPR,y
        lda E_PTR,y
        sta SCREEN + $3f8,x
        lda E_COL,y
        sta $d027,x
        lda $d010
        and NBIT,x
        ora E_MSB,y
        sta $d010
        lda E_D17,y             ; y and x expansion alike for every sprite
        sta $d017
        sta $d01d
        inc mi
nextev  ldy mi                  ; the next event: a sprite bird's or the fixed one
        lda E_LINE,y
        cmp fnl
        bcc +
        lda fnl
        ldx fnv
        bcs ++                  ; always
+       ldx #<imux
+       stx irqv + 1
        sta $d012
        asl $d019
        sec                     ; its line now, the next or past: at once
        sbc $d012
        bcc late
        cmp #2
        bcc late
irq_x   lda tunef
        bne irq_t
irq_o   pla
        tay
        pla
        tax
        pla
        rti
irq_t   lda #0                  ; the tune: the multiplexer's events may come meanwhile
        sta tunef
        cli
        jsr tplay
        jmp irq_o
late    lda irqv + 1
        clc
        adc #5
        sta lv
        jmp (lv)
isky    #ent                    ; L_SKY: $d021 black (the picture's %00)
        lda #0
        sta $d021
        lda #L_TICK
        ldx #<itick
        bne nextf
itick   #ent                    ; L_TICK: the frame's work starts, the tune
        jsr tick
        inc tunef
        lda #L_CAPT
        ldx #<icapt
nextf   sta fnl                 ; the next fixed event
        stx fnv
        jmp nextev
; icapt: the sprites off (none starts past the picture, or in the open bottom border, where a high
; bird's or the hawk's y would show again at line 256 + y; itop turns them on); a low one goes on to
; its last line, but black and behind the text (capsp): the birds fly behind the ground. Then hires
; from the caption's row on (multicolour again at itop): the write in line 243, row 24's
; first line (blank: build.py glyph), or in line 244, the text's top line, before its first letter's
; cycle (tests/flock/irq.py). No sprite bird's event comes after ELMAX: none delays this one.
icapt   #ent
        jsr capsp
        lda #L_OPEN
        ldx #<iopen
        bne nextf
iopen   #ent                    ; L_OPEN: 24 rows from line 248: no border at 251, none at the top
        ; come a line early, after another event: in line 247 the 24 rows' border would close
-       lda $d012
        cmp #L_OPEN - 1
        beq -
        lda #L_TUNE2 - 256      ; the next: L_TUNE2 (lines 256 on: $d011 bit 7)
        sta $d012
        lda #$b3
        sta $d011
        ldx #<itun
-       stx irqv + 1
        asl $d019
        jmp irq_x
itun    #ent
        inc tunef
        lda #L_TOP - 256
        sta $d012
        ldx #<itop
        bne -
iwrap   #ent
        jmp iwrap1
itop    #ent
        jmp itop1
        .cerror (>*) != (>IRQPG), "the interrupt's entries run out of their page"

capsp   lda #0
        sta $d015
        ; those on their way down go on to their last line: black, and behind the
        sta $d025
        .for k := 0, k < 7, k += 1  ; text
        sta $d027 + k
        .endfor
        lda #$ff
        sta $d01b
        ldy #$08                ; until line 243 (late: at once). When the bad line and the sprites'
        ; fetches hold up the last read, only the sty is left to come after it:
        ldx #242
-       cpx $d012               ; by cycle 17 of line 244
        bcs -
        sty $d016
        rts
; tick: a PAL frame counted, then what moves every frame: the hawk, a strike's flash, the caption
tick    inc RES + 6
        bne +
        inc RES + 7
+       jsr hawk
        jsr flsh
        jmp capt

; itop1 (L_TOP): the next frame's sprites, the newest half of the entries (the last frame's events
; changed the sprites: all again; the first uses, entries 0-6, are sprites 0-6), the hawk, 25 rows
; again (before line 247), the sky above the picture
itop1   lda #$18                ; multicolour again (icapt)
        sta $d016
        lda #11                 ; the birds' soft edge (icapt)
        sta $d025
        lda #0                  ; yfix: none held back yet
        sta held
        sta $d01b               ; the sprites over the picture (icapt)
        ldy pub
        sty front
        lda E_EN,y
        .if NOSPR
        lda #$80
        .endif
        sta $d015
        lda E_D17,y
        sta $d017
        sta $d01d
        .for k := 0, k < 7, k += 1
        lda E_COL + k,y
        sta $d027 + k
        lda E_X + k,y
        sta $d000 + 2 * k
        lda E_PTR + k,y
        sta SCREEN + $3f8 + k
        lda E_Y + k,y
        cmp #30                 ; yfix
        bcc +
        cmp #56
        bcs +
        lda #255
        sta held
+       sta $d001 + 2 * k
        .endfor
        lda hsxh                ; $d010
        .for k := 0, k < 7, k += 1
        ora E_MSB + k,y
        .endfor
        sta $d010
        lda hsxl                ; the hawk
        sta $d00e
        lda hsy
        jsr yfix
        sta $d00f
        lda hptr
        sta SCREEN + $3ff
        tya                     ; the first event's entry: past the first uses
        clc
        adc E_NI,y
        sta mi
        ; lines 0-255 too; the first time an illegal mode, black: the sky above the picture comes a
        ; frame later, once iopen has run
itop_m  lda #$7b
        sta $d011
        and #$3f
        sta itop_m + 1
        lda skyc
        sta $d021
        lda brdc
        sta $d020
        lda #L_SKY              ; the next fixed event: L_SKY, or L_WRAP if yfix held a y back
        ldx #<isky
        ldy held
        beq +
        lda #L_WRAP
        ldx #<iwrap
+       sta fnl
        stx fnv
        ldy mi                  ; as nextev: the next frame's, never late
        cmp E_LINE,y
        bcc +
        lda E_LINE,y
        ldx #<imux
+       sta $d012
        stx irqv + 1
        asl $d019
        jmp irq_x
; iwrap1 (L_WRAP): the y's that yfix held back
iwrap1  lda hsy
        sta $d00f
        ldy front
        .for k := 0, k < 7, k += 1
        lda E_Y + k,y
        sta $d001 + 2 * k
        .endfor
        lda #L_SKY
        ldx #<isky
        jmp nextf
; yfix: a sprite's y 30-55 would also match line 256 + y, still to come in this frame (the VIC
; compares the line's low 8 bits; the open bottom border shows it): the sprite would start there and
; run on into the next frame's top border, a second copy. Such a y is 255 until iwrap writes it
yfix    cmp #30
        bcc +
        cmp #56
        bcs +
        lda #255
        sta held
+       rts

; ---- setup ----
setup2  ldx #ZVARS_END - ZVARS - 1
-       lda zvars,x
        sta ZVARS,x
        dex
        bpl -
        .if CHAIN
-       lda XM_MUTE             ; the tune of the part before has faded (parts/demo/fade.inc)
        beq -
        sei
        ldx #<TUNEAT            ; to its place the rest of this part, its own tune with it
        ldy #>TUNEAT
        jsr LDR_AT + 6
        jsr card
        .else
        ; the pictures to their places: the shapes first (over the drives' kernel: it is in the
        ; drives now), the sprites under the I/O
        ldx #0
        jsr pcopy
        jsr mkcpm
        ldx #0                  ; the birds' code (over the pictures' places)
        .endif
        jsr mkmask
        lda #F_N
        jsr mkplot
        jsr mkmv2
        jsr scrinit
        jsr birds
        lda #$7f                ; this part's interrupts
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #$4c                ; jmp the next event's handler
        sta irqv
        lda #<itop
        sta irqv + 1
        lda #>IRQPG
        sta irqv + 2
        sta lv + 1
        lda #<irqv
        sta $fffe
        lda #>irqv
        sta $ffff
        .if MUSIC
        jsr SID_INIT
        .endif
        lda #0
        sta phase
        sta tunecnt
        sta tunecnt + 1
        sta tunef
        lda #L_TOP - 256
        sta $d012
        lda #$bb                ; bitmap, 25 rows; the first event: L_TOP
        sta $d011
        lda #1
        sta $d01a
        asl $d019
        lda #1                  ; BUF holds a step to show (none yet: no moves)
        sta ready
        cli
        lda RES + 6
        sta lastt

; ---- the main loop. A step's gather goes into one of two pages (RAW, RAW2) by turns, as soon as
; the drives have it, while the step before is still shown: once that has had its NPH PAL frames,
; the next one is shown (commit), the gathered one is prepared, and the drives get the next command.
; So a step that takes the drives longer than the NPH frames is made up by the ones that do not. The
; gate (before each block) shows the PAL frames meanwhile ----
        lda #>RAW               ; the first step's page
        sta gpg
        jsr command
loop    jsr work
        lda pend
        bne lp_in
        jsr wf_service
        bcs lp_got
        ; nothing to do (no block since the last time): the next frame's dots, an eighth
lp_id   lda gated
        bne lp_ng
        lda RES + 6             ; the next one is due already: not this first
        cmp lastt
        bne loop
        ldx phase
        lda qi
        cmp DUE,x
        bcc lp_do
        jsr dusk                ; no dots either: a bit of the dusk, and time left over
        clc
        adc slack
        bcc +
        lda #255
+       sta slack
        jmp loop
lp_do   adc #1
        jsr dots
        jmp loop
lp_got  inc pend                ; a step is in
lp_in   lda gdone               ; the one before not shown yet: it waits (the drives too)
        bne lp_id
        lda phase               ; a frame of the shown step is due: before the command
        ora ready
        beq +
        lda RES + 6
        cmp lastt
        bne loop
+       lda #0
        sta pend
        lda gpg                 ; prepared from now on: where it is
        jsr rawpg
        .if CHAIN
        jsr spacex              ; here: a frame is in, none launched yet, as wf_park wants
        .endif
        lda gpg                 ; the next one to the other page
        eor #(>RAW) ^ >RAW2
        sta gpg
        tay
        ldx #<RAW
        jsr wf_dest
        jsr command
        lda #0
        sta pstage
        inc gdone
lp_ng   lda #0
        sta gated
        jmp loop

gate    inc gated
        inc RES + 10
        bne work
        inc RES + 11
; work: the PAL frame when it is due, a stage of the next step's prep, that step shown once the last
; one has had its frames (it goes first then: the frame waits for it)
work    lda phase
        ora ready
        bne wk_f
        lda gdone
        bne wk_g
wk_f    jsr pframe
        ldx phase               ; that one was late and the next one is due already: before the prep
        beq +
        lda RES + 6
        cmp lastt
        bne wk_f
+       lda gdone
        beq wk_o
        ; not while the interrupts still show the half it writes: until L_TOP of the shown step's
        ; first PAL frame
wk_g    lda front
        cmp lst
        bne wk_o
        jsr prep
        lda ready
        bne wk_o
        jsr commit
        inc ready
        inc RES + 2
        bne wk_o
        inc RES + 3
wk_o    rts
; rawpg: page A holds the step to prepare: the sites that read it
rawpg   sta rw0 + 2
        sta rw1 + 2
        sta rw2 + 2
        sta rw3 + 2
        sta rw4 + 2
        sta rw5 + 2
        sec                     ; and commit's code for it
        sbc #>RAW
        tax
        lda CPML,x
        sta cm_j + 1
        lda CPMH,x
        sta cm_j + 2
        rts
        .cerror (>RAW2) != (>RAW) + 1, "rawpg"
CPML    .byte <CPM, <(CPM + CPMN)
CPMH    .byte >CPM, >(CPM + CPMN)

; pcopy: cptab's copies from X on, up to an end
pcopy   lda cptab + 3,x
        beq pc_out
        lda cptab + 4,x
        sta $01
        lda cptab,x
        sta p0
        lda cptab + 1,x
        sta p0 + 1
        lda cptab + 2,x
        sta p1 + 1
        lda #0
        sta p1
        ldy #0
-       lda (p0),y
        sta (p1),y
        iny
        bne -
        inc p0 + 1
        inc p1 + 1
        dec cptab + 3,x
        bne -
        txa
        clc
        adc #5
        tax
        bne pcopy               ; always
pc_out  lda #$35
        sta $01
        rts

; pframe: on a new tick, the PAL frame: phase p of the shown step (the sprite birds, then the dots
; due by now); the NPH phases done, the next step must be there
; (ready) before phase 0, else the frame waits (late)
pframe  lda RES + 6
        cmp lastt
        beq pf_out
        sta lastt
        ldx phase
        bne +
        lda ready
        bne +
        inc RES + 4             ; late: the next step is not in yet
        bne pf_out
        inc RES + 5
pf_out  rts
+       .if WASTE
        ldy #>WASTE + 1
        ldx #<WASTE
-       dex
        bne -
        dey
        bne -
        .endif
        jsr build
        ldx phase               ; the dots due by now
        lda DUE,x
        jsr dots
        ldx phase
        cpx #4
        bcs pf_nd
        jsr gaze                ; an alien's eyes
pf_nd   inc RES
        bne +
        inc RES + 1
+       jsr txt
        ldx phase
        inx
        cpx #NPH
        bcc +
        ldx #0                  ; the step shown in full
        stx ready
+       stx phase
        rts

; txt: the caption (picture row 24, the black ground): a new page in 8 parts of 40 bytes while
; the caption is black (the old page's last 8 PAL frames, the new one's first 9), its colour
; (colour RAM: the text is %11) when the fade changes it
txt     lda capc                ; the page to show: the next one once this one has faded out
        cmp #CPAGE - 8
        lda cpage
        bcc +
        adc #0                  ; C set: + 1
        cmp npg
        bcc +
        lda #0
+       cmp tpage
        beq tx_col
        sta t0
        ; a new page to copy (a catch can change it meanwhile): from its start
        cmp tcpy
        beq +
        sta tcpy
        lda #0
        sta tchunk
+       lda tcol                ; black while it goes in
        beq +
        lda #0
        sta tcol
        ldx #39
-       sta TCOL,x
        dex
        bpl -
+       ldx t0
        ldy tchunk
        lda TCO,y
        clc
        adc TPL,x
        sta p0
        lda TPH,x
        adc TCOH,y
        sta p0 + 1
        lda TCO,y
        clc
        adc #<TROW
        sta p1
        lda #>TROW
        adc TCOH,y
        sta p1 + 1
        ldy #39
-       lda (p0),y
        sta (p1),y
        dey
        bpl -
        inc tchunk
        lda tchunk
        cmp #8
        bcc tx_out
        lda #0
        sta tchunk
        lda t0
        sta tpage
tx_col  lda ccol
        cmp tcol
        beq tx_out
        sta tcol
        ldx #39
-       sta TCOL,x
        dex
        bpl -
tx_out  rts

; command: the next frame, with its parameters (params)
command jsr params
        inc ridx
        inc fnum
        bne +
        inc fnum + 1
+       ldx #<fblock
        ldy #>fblock
        jsr wf_frame
        bcc +
        ldx #4
        jmp fail
+       rts

; ---- the next step, ready in parts so that no PAL frame waits on it. Once its gather is in
; (gdone): prep, a stage at a call between the frames: the drives' list of sprite birds (in line
; order, none piled up: kernel.s merge) unpacked and placed on sprites 0-6 in turn, from 6 lines
; after a sprite's last use ends: the entries, in the half not shown. At the step's end commit: the
; moves go to BUF, the sprite birds' dots: a bird with a sprite skips its dot's code (a jmp over it,
; its dot erased), one without one draws it again ----
prep    lda pstage
        cmp #NSTAGE
        bcs pr_out
        inc pstage
        tax
        bne ps_b
        ldx #6                  ; the first half of the list: the sprites' state for the placing
        lda #0
-       sta LF,x
        dex
        bpl -
        sta lk
        sta lr
        sta npl
        sta prevl
        lda lst
        eor #EHALF
        sta ei
        lda #NCAND / 2
        bne ps_l
ps_b    lda #NCAND
ps_l    sta lend
-       ldx lk
        cpx lend
        bcs +
        ldy CANO,x              ; no entry: the list's end
rw0     lda RAW + 3,y
        cmp #235
        bcs ps_e
        jsr pc1
        jsr place
        inc lk
        bne -                   ; always
+       cpx #NCAND
        bcc pr_out
        jmp nl_done
pr_out  rts
ps_e    lda #NSTAGE
        sta pstage
        jmp nl_done
NSTAGE  = 2

; pc1: the list's entry at RAW + Y into entry ei (X): its bird, 15 row + 5 size + bank, (x + 64) /
; 2, top line (flock.py); its projected move (PMX, PMY by the row and the move), its lines over the
; step (ylo, yhi), EDG
pc1     ldx ei
        sta E_P0YL,x            ; A: its line
rw1     lda RAW + 2,y           ; sprite x: 2 v - 64
        asl a
        sta t0
        lda #0
        sta E_EDG,x
        rol a
        sta t1
        lda t0
        sec
        sbc #64
        sta E_P0XL,x
        lda t1
        sbc #0
        sta E_P0XH,x
rw2     lda RAW,y
        sta E_SB,x
        sta cb
rw3     lda RAW + 1,y
        and #127                ; bit 7: the catches
        tay
        lda C_PB,y
        sta E_PB,x
        lda C_ROW,y
        sta t2
        lda C_SZ,y
        sta csz
        tay
        lda HGT,y               ; the last top line: 255 - height
        eor #$ff
        sta E_YMX,x
        ldy cb                  ; the move, projected
        lda RAWOF,y
        tay
rw4     lda RAW,y
        sta t3
        and #15
        ora t2
        tay
        lda PMX,y
        sta cpmx
        and #63
        sta E_PMXI,x
        lda t3
        lsr a
        lsr a
        lsr a
        lsr a
        ora t2
        tay
        lda PMY,y
        sta cpmy
        and #63
        sta E_PMYI,x
        lda E_P0YL,x            ; the lines over the step: P0Y .. P0Y + PMY; well inside 6 .. YMX
        cmp #6 + 16             ; the quick way
        bcc pc_ys
        adc #16 - 1             ; C set
        bcs pc_ys
        cmp E_YMX,x
        bcs pc_ys
        lda cpmy
        bmi +
        lda E_P0YL,x
        sta ylo
        adc cpmy                ; C clear
        sta yhi
        jmp pc_x
+       lda E_P0YL,x
        sta yhi
        clc
        adc cpmy
        sta ylo
        jmp pc_x
pc_ys   lda E_P0YL,x            ; the slow way: clamped, EDG bit 0
        sta pl
        lda #0
        sta ph
        lda cpmy
        bmi +
        jsr clampy              ; moving down: from P0Y
        sta ylo
        lda cpmy
        jsr add16s
        jsr clampy
        sta yhi
        jmp pc_x
+       jsr add16s              ; moving up: from P0Y + PMY
        jsr clampy
        sta ylo
        lda E_P0YL,x
        sta pl
        lda #0
        sta ph
        jsr clampy
        sta yhi
pc_x    lda E_P0XH,x            ; x: 16 .. 327 the quick way, else EDG bit 1 when it leaves 0 .. 343
        beq +
        cmp #1
        bne pc_xs
        lda E_P0XL,x
        cmp #344 - 256 - 16
        bcc pc_nx
        bcs pc_xs
+       lda E_P0XL,x
        cmp #16
        bcs pc_nx
pc_xs   lda E_P0XL,x
        sta pl
        lda E_P0XH,x
        sta ph
        jsr xout
        lda cpmx
        jsr add16s
        jsr xout
pc_nx   rts

; place: entry X (ei) on sprite lr if it is free from 6 lines before ylo and its event (in line
; order) comes 3 lines before ylo at the latest; then the next entry, the next sprite
place   ldy lr
        lda ylo                 ; its event: 6 lines before, not before the last one's
        sec
        sbc #6
        bcs +
        lda #0
+       cmp prevl
        bcs +
        lda prevl
+       sta el
        cmp #ELMAX              ; its top on the caption's row: it stays a dot
        bcs pl_n1
        lda LF,y
        beq pl_ok               ; the sprite's first use: set at L_TOP
        clc
        adc #6
        bcs pl_n1
        cmp ylo
        beq +
        bcs pl_n1
+       lda ylo
        sec
        sbc #3
        bcc pl_n1
        cmp el
        bcc pl_n1
pl_ok   lda el
        sta E_LINE,x
        sta prevl
        lda ylo
        sta E_Y,x
        ldy csz
        lda HGT,y
        sec                     ; + 1: LF is never 0 after a use
        adc yhi
        ldy lr
        sta LF,y
        lda #BLANK              ; build gives the image
        sta E_PTR,x
        ldy csz
        lda OWNC,y
        sta E_COL,x
        lda EXPB,y              ; size 0: expanded
        ldy lr
        and BIT,y
        sta E_EXP,x
        lda LANE2,y
        sta E_S2,x
        tya
        sta E_SPR,x
        lda BIT,y
        sta E_BIT,x
        iny                     ; the next sprite
        cpy #7
        bcc +
        ldy #0
+       sty lr
        lda cb                  ; its bird: placed (its dot's code skipped from the commit)
        ldy npl
        sta NPL,y
        inc npl
        inc ei
pl_n1   rts

nl_done ldx ei
        lda #255                ; the end
        sta E_LINE,x
        lda lst
        eor #EHALF
        sta t0
        txa
        sec
        sbc t0
        sta nnent
        cmp #8                  ; the first uses: the first 7 entries
        bcc +
        lda #7
+       ldx t0
        sta E_NI,x
        tay
        lda ENM,y               ; their sprites and the hawk
        sta E_EN,x
        lda #$80                ; $d017, $d01d from the top: theirs and the hawk
        cpy #0
        beq +
-       ora E_EXP,x
        inx
        dey
        bne -
+       ldy t0
        sta E_D17,y
        ldy nnent               ; and at each later use
        cpy #8
        bcc +
        sta t1
-       ldy E_SPR,x             ; X: entry 7 on
        lda t1
        and NBIT,y
        ora E_EXP,x
        sta t1
        sta E_D17,x
        inx
        cpx ei
        bne -
+       rts

; commit: the step's end: the rest of the prep, the moves, the sprite birds' dots, the halves
commit
-       jsr prep
        lda pstage
        cmp #NSTAGE
        bcc -
        ; the skipped birds' places moved by the last step's moves (BUF has them still)
        ldx ncpl
        beq +
-       dex
        ldy CPL,x
        jsr integ
        txa
        bne -
+       ldx #0                  ; the new ones to BUF, laid out as RAW: a node at a time
        ; mkcpm: lda RAW + i,x, sta BUF + i,x for its birds, one for each page
cm_j    jsr CPM
        txa
        clc
        adc #F_BLK
        tax
        bne cm_j
        ldy ncpl                ; the last placed: marked (2)
        beq +
-       dey
        ldx CPL,y
        lda #2
        sta DOT,x
        tya
        bne -
+       ldx npl                 ; the newly placed: skipped (or still)
        beq ++
-       dex
        ldy NPL,x
        lda DOT,y
        cmp #2
        bne +
        lda #0
        sta DOT,y
        beq cm_nn
+       jsr skip
cm_nn   txa
        bne -
+       ldx ncpl                ; the last placed without a sprite now: dots again
        beq ++
-       dex
        ldy CPL,x
        lda DOT,y
        cmp #2
        bne +
        jsr unskip
+       txa
        bne -
+       jsr catches
        ldx npl
        stx ncpl
        beq +
-       dex
        lda NPL,x
        sta CPL,x
        txa
        bne -
+       lda lst                 ; the next half is the current one
        eor #EHALF
        sta lst
        lda nnent
        sta nent
        lda mp0 + 1             ; the dots flap
        ldx mp1 + 1
        stx mp0 + 1
        sta mp1 + 1
        lda dk_s                ; the dusk: a star may twinkle, a tick may be due
        sta dk_tw
        dec dk_w
        bne +
        lda #DK_TICK
        sta dk_w
        inc dk_due
+       lda #0
        sta gdone
        jmp how

; skip: bird Y becomes a sprite: its dot erased, its code a jmp to the next bird's (X kept)
skip    lda #0
        sta DOT,y
        lda CL,y
        sta p1
        lda CH,y
        sta p1 + 1
        ldy #B_BT + 6           ; the dot: its byte (the erase's store) ^= its mask
        lda (p1),y
        sta p0
        iny
        lda (p1),y
        sta p0 + 1
        ldy #B_BT + 4
        lda (p1),y
        ldy #0
        eor (p0),y
        sta (p0),y
        lda #$4c                ; jmp
        sta (p1),y
        lda p1
        clc
        adc #B_SIZE
        iny
        sta (p1),y
        lda p1 + 1
        adc #0
        iny
        sta (p1),y
        rts
; integ: a skipped bird Y's place moved by the step's move (BUF), as its code would (X, Y kept)
integ   sty t2
        lda CL,y
        sta p1
        lda CH,y
        sta p1 + 1
        lda RAWOF,y
        tay
        lda BUF,y
        sta t1
        lsr a
        lsr a
        lsr a
        lsr a
        ldy #B_Y
        clc
        adc (p1),y              ; y + 8 + dy < 256
        sbc #7                  ; C = 0
        sta (p1),y
        lda t1
        and #15
        ldy #B_X
        clc
        adc (p1),y
        sec
        sbc #8
        sta (p1),y
        ldy t2
        rts
; unskip: bird Y is a dot again: its erase restored (the old byte, no mask: nothing to erase)
; (X kept)
unskip  lda #1
        sta DOT,y
        sty t2u
        lda CL,y
        sta p1
        lda CH,y
        sta p1 + 1
        ldy #B_BT + 6
        lda (p1),y
        ldy #B_BT + 1
        sta (p1),y
        ldy #B_BT + 7
        lda (p1),y
        ldy #B_BT + 2
        sta (p1),y
        lda #0
        ldy #B_BT + 4
        sta (p1),y
        lda #$ac                ; ldy BUF + RAWOF b
        ldy #0
        sta (p1),y
        ldy t2u
        lda RAWOF,y
        ldy #1
        sta (p1),y
        lda #>BUF
        iny
        sta (p1),y
        rts

; clampy: A = the line ph:pl clamped to 6 .. E_YMX,x; E_EDG,x bit 0 set when clamped (X kept)
clampy  lda ph
        bmi cy_lo
        bne cy_hi
        lda pl
        cmp #6
        bcc cy_lo
        cmp E_YMX,x
        beq +
        bcs cy_hi
+       rts
cy_lo   lda #1
        ora E_EDG,x
        sta E_EDG,x
        lda #6
        rts
cy_hi   lda #1
        ora E_EDG,x
        sta E_EDG,x
        lda E_YMX,x
        rts
; xout: E_EDG,x bit 1 set when ph:pl is outside 0 .. 343
xout    lda ph
        bmi +
        beq xo_ok
        cmp #2
        bcs +
        lda pl
        cmp #344 - 256
        bcc xo_ok
+       lda #2
        ora E_EDG,x
        sta E_EDG,x
xo_ok   rts
; add16s: ph:pl += A (signed)
add16s  ldy #0
        ora #0
        bpl +
        dey
+       clc
        adc pl
        sta pl
        tya
        adc ph
        sta ph
        rts

; ---- build: the sprite birds' registers for this PAL frame (phase): the step's start
; (projected) and the projected move's part (QS), the image with its flap. In the entries
; themselves: the IRQ may take one before or after (a frame's move apart). EDG: the slow way,
; checking the screen (off it: an empty image) ----
build   ldx phase
        lda QSL,x
        sta bq1 + 1
        sta bq2 + 1
        sta bq3 + 1
        sta bq4 + 1
        lda QSH,x
        sta bq1 + 2
        sta bq2 + 2
        sta bq3 + 2
        sta bq4 + 2
        ldy #1                  ; the images only when the flap moves, or for a new step
        lda RES + 6
        lsr a
        lsr a
        sta t3                  ; the flap's tick
        txa
        beq +
        lda RES + 6
        and #3
        beq +
        dey
+       sty fl
        lda nent                ; the entries: one index
        beq bd_out
        sta bcnt
        clc
        adc lst
        tax
bd_e    dex
        lda E_EDG,x
        bne bd_slow
        ldy E_PMYI,x
bq1     lda QS,y
        clc
        adc E_P0YL,x
        sta E_Y,x
        ldy E_PMXI,x
bq2     lda QS,y
        bmi +
        clc
        adc E_P0XL,x
        sta E_X,x
        lda E_P0XH,x
        adc #0
        jmp ++
+       clc
        adc E_P0XL,x
        sta E_X,x
        lda E_P0XH,x
        adc #$ff
+       beq +
        lda E_BIT,x
+       sta E_MSB,x
        lda fl
        beq bd_nx
bd_img  lda E_SB,x              ; the image: its base and the flap (the tick and the bird)
        clc
        adc t3
        and #3
        ora E_PB,x
bd_ptr  sta E_PTR,x
bd_nx   dec bcnt
        bne bd_e
bd_out  lda lst
        sta pub
        rts
bd_slow ldy E_PMYI,x            ; the line: 6 .. YMX, else no image
bq3     lda QS,y
        sta t0
        ldy E_PMXI,x
bq4     lda QS,y
        sta t1
        lda E_P0YL,x
        sta pl
        lda #0
        sta ph
        lda t0
        jsr add16s
        lda ph
        bne bd_off
        lda pl
        cmp #6
        bcc bd_off
        cmp E_YMX,x
        beq +
        bcs bd_off
+       sta E_Y,x
        lda E_P0XL,x            ; x: 0 .. 343, else no image
        sta pl
        lda E_P0XH,x
        sta ph
        lda t1
        jsr add16s
        lda #0
        sta t2
        jsr xo_t
        lda t2
        bne bd_off
        lda pl
        sta E_X,x
        lda ph
        beq +
        lda E_BIT,x
+       sta E_MSB,x
        jmp bd_img
bd_off  lda #BLANK
        jmp bd_ptr
xo_t    lda ph                  ; t2 = 1 when ph:pl is outside 0 .. 343
        bmi +
        beq ++
        cmp #2
        bcs +
        lda pl
        cmp #344 - 256
        bcc ++
+       inc t2
+       rts

QSL     .byte <(QS + 64 * range(NPH))
QSH     .byte >(QS + 64 * range(NPH))

; Hyperclass first reaches zero volume on call 20,313. Restart after that write.
tplay
        .if MUSIC
        inc tunecnt
        bne +
        inc tunecnt + 1
+       lda tunecnt
        cmp #<(TUNE_LOOP + 1)
        bne tp_intro
        lda tunecnt + 1
        cmp #>(TUNE_LOOP + 1)
        bne tp_intro
        lda #1
        sta tunecnt
        lda #0
        sta tunecnt + 1
        jsr SID_INIT
tp_intro
        lda tunecnt + 1
        bne +
        ldx tunecnt
        cpx #len(INTROVOL) + 1
        bcs +
        lda introvol - 1,x      ; silent setup calls, before the gates open on tick 9
        sta SID_VOL             ; Hyperclass mixer volume, its filter bits stay separate
+       jmp SID_PLAY
introvol .byte INTROVOL
        .else
        rts
        .endif

; hawk: the stick moves it 2 pixels a frame, 4 with fire; without the stick for IDLEJ frames it
; flies its own loop (t_hx, t_hy). Its place goes with the next frame; its sprite (7, expanded)
; is set at L_TOP
hawk    .if HAWKPIN             ; test: the hawk held at HPX, HPY
        lda #HPX
        sta hawkx
        lda #HPY
        sta hawky
        jmp hk_set
        .endif
        lda $dc00
        and #$1f
        eor #$1f
        beq hk_auto
        sta jb
        ldx #0
        stx idlec
        stx idleh
        ldx #2
        cmp #$10
        bcc +
        ldx #4
+       stx t3i
        lsr jb                  ; up
        bcc hk_d
        lda hawky
        sec
        sbc t3i
        cmp #8
        bcs +
        lda #8
+       sta hawky
hk_d    lsr jb                  ; down
        bcc hk_l
        lda hawky
        clc
        adc t3i
        cmp #218
        bcc +
        lda #218
+       sta hawky
hk_l    lsr jb                  ; left
        bcc hk_r
        lda hawkx
        sec
        sbc t3i
        bcs +
        lda #0
+       sta hawkx
hk_r    lsr jb                  ; right
        bcc hk_set
        lda hawkx
        clc
        adc t3i
        bcc +
        lda #255
+       sta hawkx
        jmp hk_set
hk_auto ldx #2                  ; no fire
        stx t3i
        lda idleh
        bne +
        inc idlec
        lda idlec
        cmp #IDLEJ
        bcc hk_set
        inc idleh
        ; a 9-bit count, a table entry every 2 frames: all 256 of the loop's, not the first 128 and
        ; back, from one side to the other
+       inc hidx
        bne +
        inc hidh
+       lda hidh
        lsr a
        lda hidx
        ror a
        tax
        lda t_hx,x
        sta hawkx
        lda t_hy,x
        sta hawky
        jsr dive                ; a strike by itself: its dive
hk_set  lda hawkx               ; the sprite: x * 5 / 4 (its centre at 24 + x * 5 / 4), y + 15 - 21
        lsr a
        lsr a
        clc
        adc hawkx
        sta hsxl
        lda #0
        rol a
        beq +
        lda #$80
+       sta hsxh
        lda hawky
        sec
        sbc #6
        sta hsy
; its pose (hires images HAWKP + bank * 4 + flap, the stoop HAWKP + 12, 13): it banks into
; its moves (hbv: + 3 a frame towards the move's side, 1 back), flaps faster climbing or with
; fire, beats steadily level and going down, and folds into a stoop going down with fire
        lda hawky
        sec
        sbc hoy
        sta t2i                 ; dy
        lda hawky
        sta hoy
        ldy hbv
        lda hawkx
        cmp hox
        beq hk_dk
        bcc hk_lt
        iny                     ; right
        iny
        iny
        bcs hk_dk
hk_lt   dey                     ; left
        dey
        dey
hk_dk   sta hox
        tya                     ; then 1 back to level
        beq hk_bc
        bmi +
        dey
        dey
+       iny
hk_bc   cpy #$f4                ; within -12..12
        bcs +
        cpy #13
        bcc +
        tya
        bmi hk_ng
        ldy #12
        bne +
hk_ng   ldy #$f4
+       sty hbv
        tya
        bpl +
        eor #$ff
        clc
        adc #1
        ; banked from 5 on, and till it is below 2 again: no wavering between two images
+       cmp hbk
        ldx #4                  ; the level images
        lda #5
        bcc hk_fl
        ldx #8                  ; right
        cpy #0
        bpl +
        ldx #0                  ; left
+       lda #2
hk_fl   sta hbk
        stx t1i
        lda hfeath              ; a catch: the stoop in feathers (images 60-62, 12 PAL frames)
        beq +
        dec hfeath
        lda hfeath
        lsr a
        lsr a
        eor #$ff
        sec
        adc #SPRP + 62
        sta hptr
        rts
+       lda idleh               ; by itself: the stoop while its dive goes down
        beq hk_sg
        lda dvf
        beq hk_nf
        cmp #DIVED
        bcc hk_stp
        bcs hk_nf
hk_sg   lda sage                ; a strike's first 3 steps: the stoop
        beq +
        cmp #4
        bcc hk_stp
+       lda t3i
        cmp #4
        bne hk_nf
        lda t2i                 ; fire going down: the stoop, and a strike when the last is over
        beq hk_nf
        bmi hk_ff
        lda #1
        sta swant
hk_stp  inc hfl
        lda hfl
        lsr a
        lsr a
        lsr a
        and #1
        ora #HAWKP + 12
        sta hptr
        rts
hk_ff   lda #6                  ; fire climbing
        bne hk_ad
hk_nf   lda t2i
        bmi hk_up               ; climbing: 4
hk_n    lda #2                  ; level and going down: 2
        bne hk_ad
hk_up   lda #4
hk_ad   clc
        adc hfl
        sta hfl
hk_pt   lda hfl
        lsr a
        lsr a
        lsr a
        lsr a
        and #3
        ora t1i
        clc
        adc #HAWKP
        sta hptr
        rts

hbk     .byte 5                 ; from where on it banks

; capt: the caption's page and its fade. The heart's page (NPAGES) stays while the heart does (npg)
capt    lda cpage
        cmp #NPAGES
        bcc +
        cmp npg
        bcs +                   ; the heart is over
        lda capc
        cmp #CPAGE - 17         ; the last one before the fade
        bcs ++
+       inc capc
+       lda capc
        cmp #CPAGE
        bcc ++
        lda #0
        sta capc
        lda cpage
        clc
        adc #1
        cmp npg
        bcc +
        lda #0
+       sta cpage
        lda capc
+       cmp #16
        bcc +
        eor #$ff
        adc #CPAGE - 1          ; (C set): CPAGE - 1 - capc
        cmp #16
        bcc +
        lda #15
+       tax
        lda ramp,x
        sta ccol
        rts

; ---- setup's parts ----
; mkplot: the birds' code from the template: bird b at CL/CH b, its own addresses moved there, its
; move in BUF, its mask pointer (mp0, mp1 by turns)
mkplot  sta mk_n + 1            ; birds X to A - 1
mk_b    lda CL,x
        sta p0
        lda CH,x
        sta p0 + 1
        ldy #B_SIZE - 1
-       lda tmpl,y
        sta (p0),y
        dey
        bpl -
        lda RAWOF,x             ; its move
        ldy #B_BUF
        sta (p0),y
        txa
        lsr a
        bcc +
        ldy #B_MP
        lda #mp1
        sta (p0),y
+
        .for k := 0, k < len(B_REL), k += 1
        ldy #B_REL[k]
        lda (p0),y
        clc
        adc p0
        sta (p0),y
        iny
        lda (p0),y
        adc p0 + 1
        sta (p0),y
        .endfor
        inx
mk_n    cpx #F_N
        beq +
        jmp mk_b
+       rts

; mkcpm: commit's unrolled copies of the moves, from page RAW and from RAW2
mkcpm   lda #<CPM
        sta p0
        lda #>CPM
        sta p0 + 1
        ldx #>RAW
mm_p    lda #0                  ; bird i
        sta t0
mm_b    ldy #5
-       lda mm_t,y
        sta (p0),y
        dey
        bpl -
        ldy #1
        lda t0
        sta (p0),y
        iny
        txa
        sta (p0),y
        ldy #4
        lda t0
        sta (p0),y
        lda p0
        clc
        adc #6
        sta p0
        bcc +
        inc p0 + 1
+       inc t0
        lda t0
        cmp #F_BPN
        bne mm_b
        ldy #0
        lda #$60                ; rts
        sta (p0),y
        inc p0
        bne +
        inc p0 + 1
+       inx
        cpx #(>RAW2) + 1
        bne mm_p
        rts
mm_t    lda RAW,x
        sta BUF,x
CPMN    = 6 * F_BPN + 1

; scrinit: VIC bank 3, multicolour bitmap, colours, sprites, the variables
scrvic  lda #0                  ; the VIC, the colours
        sta $d020
        sta $d015
        ; bank 3 ($c000-$ffff); bits 2-7 of $dd00 stay 0 (the bus: the framework clocks it through
        ; $dd02). The screen at $cc00, the bitmap at $e000
        sta $dd00
        lda #$38
        sta $d018
        lda #$18                ; multicolour
        sta $d016
        lda #0                  ; the caption's ink (screen RAM, row 24): black until capt
        ldx #39
-       sta TCOL,x
        dex
        bpl -
        ldx #15                 ; no sprite shown: its pointers at the empty image
        lda #BLANK
-       sta SCREEN + $3f0,x
        dex
        bpl -
        ; %00 black (the first frame begins past the sky's line: itop1), %11 black
        lda #0
        sta $d021
        ldx #0
-       sta $d800,x
        sta $d900,x
        sta $da00,x
        sta $dae8,x
        inx
        bne -
        rts
scrinit jsr scrvic
        lda #0
        sta $d01b
        sta $d026
        sta $d02e               ; the hawk: black, hires, expanded
        lda #$7f
        sta $d01c
        lda #$80
        sta $d017
        sta $d01d
        lda #11                 ; the birds' soft edge, the far birds
        sta $d025
        lda t_hx                ; the hawk: at its loop's start, no strike in the first STCOOL steps
        sta hawkx
        sta phx
        lda t_hy
        sta hawky
        sta phy
        sta hoy
        lda #STCOOL
        sta scool
        lda #1
        sta idleh
        ldx #2 * EHALF - 1      ; the entries: none (no events: every E_LINE the end)
-       lda #0
        sta E_Y,x
        sta E_X,x
        sta E_COL,x
        sta E_MSB,x
        lda #BLANK
        sta E_PTR,x
        lda #255
        sta E_LINE,x
        dex
        bpl -
        lda #0
        sta nent
        sta lst
        sta front
        sta pub
        sta mi
        sta capc
        sta cpage
        sta ccol
        sta tcol
        sta tchunk
        sta E_NI
        sta E_NI + EHALF
        lda #$ff                ; page 0 goes in first
        sta tpage
        lda #$80
        sta E_EN
        sta E_EN + EHALF
        sta E_D17
        sta E_D17 + EHALF
        ldx #F_N
-       lda #1
        sta DOT - 1,x
        dex
        bne -
        lda #NOMOVE             ; no moves yet
-       sta BUF,x
        inx
        bne -
        ldx #63                 ; the empty sprite image
        lda #0
-       sta BLANK * 64 + $c000,x
        dex
        bpl -
        sta mp0
        sta mp1
        lda #>MASK1
        sta mp0 + 1
        lda #>MASK2
        sta mp1 + 1
        jmp hk_set
NOMOVE  = $88                   ; dx + 8, dy + 8

; birds: every bird's start (flock.World: the drives' generator) into its code's x and y
birds   lda #<$1234
        sta rs
        lda #>$1234
        sta rs + 1
        ldx #0
bi_b    lda CL,x
        sta p0
        lda CH,x
        sta p0 + 1
        jsr rnd                 ; x = 64 + r / 2
        lsr a
        clc
        adc #64
        ldy #B_X
        sta (p0),y
        jsr rnd                 ; y = 70 + r * 100 / 256
        jsr m100
        clc
        adc #70
        ldy #B_Y
        sta (p0),y
        jsr rnd                 ; z: the drives'
        jsr rnd                 ; the heading: the drives'
        inx
        cpx #F_N
        bne bi_b
        rts
; rnd, m100: as kernel.s (X kept)
rnd     lda rs + 1
        lsr a
        lda rs
        ror a
        eor rs + 1
        sta rs + 1
        lda #0
        ror a
        eor rs
        sta rs
        lda rs + 1
        lsr a
        eor rs
        sta rs
        eor rs + 1
        sta rs + 1
        lda rs
        rts
; m100: A = A * 100 / 256
m100    sta zm
        ldy #8
        lda #0
-       lsr zm
        bcc +
        clc
        adc #100
+       ror a
        ror zm + 1
        dey
        bne -
        rts

; ---- the birds' code (template, at 0): its erase (the old place, the old mask), its next place
; (the step's whole move), then its draw by XOR; the erase is patched with the new byte and mask.
; The carry is clear between birds (the address's high add never carries) ----
tmpl    .logical 0
d_bb    ldy BUF                 ; BUF + RAWOF b: its move
        lda (mvy),y             ; dy + 8; bit 7: none at this visit
        bmi d_bn
d_by    adc #0                  ; y (+ 8, C = 0)
        tax
        axs #8                  ; C = 1
d_r2    stx @w d_by + 1
d_bt    lda BITMAP              ; erase: the old byte, the old mask
d_bm    eor #0
        sta BITMAP
        lda (mvx),y             ; dx - 1
d_bx    adc #0                  ; x
d_r1    sta @w d_bx + 1
        tay
        lda ROWLO,x
        clc
        adc COLLO,y
d_r3    sta @w d_bt + 1
d_r4    sta @w d_bt + 6
        sta bz
        lda ROWHI,x
        adc COLHI,y
d_r5    sta @w d_bt + 2
d_r6    sta @w d_bt + 7
        sta bz + 1
d_mp    lda (mp0),y             ; draw
d_r7    sta @w d_bm + 1
        ldy #0
        eor (bz),y
        sta (bz),y
d_bn
        .endlogical
        .cerror * - tmpl != B_SIZE, "B_SIZE"
B_BUF   = d_bb + 1
B_X     = d_bx + 1
B_Y     = d_by + 1
B_BT    = d_bt
B_MP    = d_mp + 1
; its own addresses (low bytes)
B_REL   = [d_r1 + 1, d_r2 + 1, d_r3 + 1, d_r4 + 1, d_r5 + 1, d_r6 + 1, d_r7 + 1]

; ---- data ----
fblock                          ; what command sends: the step's number, then its parameters
fnum    .word 0
fpar    .fill F_PARAMS          ; flock.py PARAMS
        .cerror fpar != fblock + 2, "the drives' frame"
kset    .byte 1
        .byte 1 << WF_1581 | WF_KV_X2  ; the 2-bit exchange: wf_kernel sets wf_xdeb
        .word kern81, kern81_end - kern81
job     .byte 4, F_BLK, F_PARAMS, WF_LOCKSTEP, WF_LINEAR
        .word RAW
        .byte 0, 0, WF_RANGES, 0, WF_JF_IDLE | WF_JF_Q1
        .byte 0
        .word 0
rs      .word 0
zm      .word 0
        ; screen RAM: the hires caption's ink; 8 black: the new page goes in
ramp    .byte 0, 0, 0, 0, 0, 0, 0, 0, 0, $b0, $b0, $c0, $c0, $f0, $f0, $10
TPL     .for k := 0, k < NPAGES, k += 1
        .byte <(TEXT + 320 * k)
        .endfor
        .byte <TEXTH            ; page NPAGES
TPH     .for k := 0, k < NPAGES, k += 1
        .byte >(TEXT + 320 * k)
        .endfor
        .byte >TEXTH
BIT     .byte 1, 2, 4, 8, 16, 32, 64, 128
NBIT    .byte 254, 253, 251, 247, 239, 223, 191, 127
LANE2   .byte 0, 2, 4, 6, 8, 10, 12, 14
OWNC    .byte 0, 0, 11          ; the birds' colour by size: black near, haze far
HGT     .byte 42, 21, 21
EXPB    .byte $ff, 0, 0
ENM     .byte $80, $81, $83, $87, $8f, $9f, $bf, $ff
NCAND   = 16                    ; the drives' list of sprite birds (4 each)
CANO    .for c := 0, c < NCAND, c += 1  ; their places in RAW
        .byte (c >> 2) * F_BLK + F_BPN + 4 * (c & 3)
        .endfor
EHALF   = NCAND + 1             ; the sprite birds' entries: two halves (a step's: 16 and the end)

; ---- the sprite birds' entries, over the framework's setup part (no data in the file) ----
        .virtual EBUF
E_LINE  .fill 2 * EHALF + 1     ; per entry (line order): the IRQ's
E_Y     .fill 2 * EHALF
E_X     .fill 2 * EHALF
E_PTR   .fill 2 * EHALF
E_COL   .fill 2 * EHALF
E_S2    .fill 2 * EHALF
E_SPR   .fill 2 * EHALF
E_MSB   .fill 2 * EHALF
E_EXP   .fill 2 * EHALF
E_BIT   .fill 2 * EHALF
E_P0XL  .fill 2 * EHALF         ; build's: the step's start, projected, and the move
E_P0XH  .fill 2 * EHALF
E_P0YL  .fill 2 * EHALF
E_PMXI  .fill 2 * EHALF
E_PMYI  .fill 2 * EHALF
E_EDG   .fill 2 * EHALF
E_YMX   .fill 2 * EHALF
E_PB    .fill 2 * EHALF
E_SB    .fill 2 * EHALF
        ; $d017, $d01d: at a half's first entry from the top on, at the later uses
E_D17   .fill 2 * EHALF
E_NI    .fill EHALF + 1         ; per half, at its first entry
E_EN    .fill EHALF + 1
        .cerror * > DUSK, "the entries run into the dusk"
        .cerror DUSK + $200 > DUMMY, "the dusk runs into the dots' dummy"
        .cerror DUMMY + 320 > HAWKS, "the dots' dummy runs into the hawk"
        .endvirtual
        .include "hosttab_main.inc"
TEXTH   .binary HEARTBIN        ; the heart's caption page

; gaze: alien X = phase (one a PAL frame, each once a step) looks at the hawk (backdrop.py look):
; its look, GZS, is the pupils' first line in the eyes' cells (0-2) and each eye's column (bit 7 the
; left one's, bit 6 the right one's); when it changes, its pupils go out and in again by XOR as the
; birds' dots, so either may cross the other. Here and not in the tick's interrupt, which could come
; between a dot's lda and sta
gaze    ldx phase
        lda hawkx               ; how far across the hawk is; t2 bit 7: to the right
        sec
        sbc GZX,x
        ror t2
        bmi +
        eor #$ff
+       sta t1
        ldy #6                  ; the line: below the eyes 6, else 1-5: the first where the hawk's
        lda #EYEY               ; height / 2, * 1, * 2, * 4 is as much as it is across
        sec
        sbc hawky
        bcc gz_l
        ldy #1
        lsr a
-       cmp t1
        bcs gz_l
        iny
        asl a
        bcs gz_l
        cpy #5
        bcc -
gz_l    tya
        ldy t1                  ; the columns: its side, or over its head the inner ones
        cpy #CROSS
        bcs +
        ora #$80
        bcc gz_c                ; always
+       bit t2
        bpl gz_c
        ora #$c0
gz_c    cmp GZS,x
        bne +
        rts                     ; as it was
+       pha
        lda GZPL,x              ; the left eye's cell; the right eye's is the next
        sta p1
        lda GZPH,x
        sta p1 + 1
        lda GZS,x               ; the old ones out
        jsr gzd
        pla
        sta GZS,x
gzd     sta t2                  ; alien X's pupils for look A, in or out: their bits
        and #7
        tay
        lda GZA,x
        bit t2
        bpl +
        lsr a
        lsr a
+       sta t0
        lda GZB,x
        bit t2
        bvc +
        lsr a
        lsr a
+       sta t1
        jsr gzr                 ; two lines
        iny
        jmp gzr

; catches: the step's catches (a node's count: bit k in bit 7 of its entry k's second byte)
catches lda #0
        sta ctot
        ldx #NCAND - 1          ; entry k's bit: bit k & 3 of its node's count
-       ldy CANO,x
rw5     lda RAW + 1,y
        bpl +
        txa
        and #3
        tay
        lda BIT,y
        clc
        adc ctot
        sta ctot
+       dex
        bpl -
        lda ctot
        bne catch
        rts
SHXL    .for n := 0, n < NSHAPES, n += 1
        .byte <(SHP + 3 * F_N * n)
        .endfor
SHXH    .for n := 0, n < NSHAPES, n += 1
        .byte >(SHP + 3 * F_N * n)
        .endfor

; catch: A birds caught: the hawk's feathers, the count (cdig) in the last caption page, shown
; now (from its first PAL frames on) unless it is the one shown
catch   tax
        lda #12
        sta hfeath
-       ldy #0
-       lda cdig,y
        clc
        adc #1
        cmp #10
        bcc +
        lda #0
        sta cdig,y
        iny
        cpy #3
        bcc -
        bcs ++
+       sta cdig,y
+       dex
        bne --
        ldy #2                  ; the digits: hundreds first
        ldx #0
-       sty dgi
        lda cdig,y
        asl a
        asl a
        asl a
        tay
-       lda DIG,y
        sta TEXT + 320 * (NPAGES - 1) + DIGX * 8,x
        iny
        inx
        txa
        and #7
        bne -
        ldy dgi
        dey
        bpl --
        lda cpage
        cmp #NPAGES - 1
        beq +
        lda #NPAGES - 2         ; the last page next, at once (the caption goes black first)
        sta cpage
        lda #CPAGE - 8
        sta capc
        rts
+       lda tpage               ; shown: its row too
        cmp #NPAGES - 1
        bne +
        ldx #23
-       lda TEXT + 320 * (NPAGES - 1) + DIGX * 8,x
        sta TROW + DIGX * 8,x
        dex
        bpl -
+       rts
; hkat: X = the entry of the hawk's loop A frames on (C = 0)
hkat    clc
        adc hidx
        sta t0
        lda hidh
        adc #0
        lsr a
        lda t0
        ror a
        tax
        clc
        rts
; lead: A = now + 3 (now - Y), within 0 .. 255 (a move of at most 42 a step)
lead    sta t0
        sty t1
        sec
        sbc t1
        sta t1
        asl a                   ; 3 d (signed)
        clc
        adc t1
        bmi +
        clc
        adc t0
        bcc ++
        lda #255
        rts
+       clc
        adc t0
        bcs +
        lda #0
+       rts

; flsh: a strike's flash, FLASHW PAL frames after it was sent: the borders and the sky above the
; picture white, then fading back over 4 frames
flsh    lda flash
        beq +
        dec flash
        lda flash
        cmp #4
        bcs +
        tax
        lda FLSKY,x
        sta skyc
        lda FLBRD,x
        sta brdc
+       rts
FLSKY   .byte SKY, 14, 15, 1
FLBRD   .byte 0, 11, 12, 1

GZPL    .byte <(BITMAP + EYES_AT)       ; gaze: the aliens' left eyes' cells,
GZPH    .byte >(BITMAP + EYES_AT)
GZA     .byte EYES_L                    ; the eyes' white in their left columns,
GZB     .byte EYES_R
GZX     .byte EYES_X                    ; the place between them (the field's x)
GZS     .byte [$c1] x 4                 ; their looks (the bitmap's: up to the right)
gzr     lda (p1),y                      ; a line of both pupils
        eor t0
        sta (p1),y
        tya
        ora #8
        tay
        lda (p1),y
        eor t1
        sta (p1),y
        tya
        and #7
        tay
        rts
        .cerror * > L_SPR, format("the host runs into the pictures: $%04x", *)

; ---- buffers ($0400-$07ff: no data in the file) ----
        .virtual $0400
RAW     .fill 4 * F_BLK         ; the gather's two pages
RAW2    .fill 4 * F_BLK
BUF     .fill 4 * F_BLK         ; the shown step's moves, laid out as RAW
        .cerror F_BLK != 64 || (<RAW) != 0, "commit, mkplot"
DOT     .fill F_N               ; 1: its dot is on
NPL     .fill 16                ; the next step's placed birds
CPL     .fill 16                ; this step's (their dots' code skipped)
LF      .fill 8                 ; the sprites' free line
        .cerror * > $0800, format("the buffers run past $07ff: $%04x", *)
        .endvirtual

        * = KERNAT
kern81  .binary KERNBIN         ; load address, then the header word
kern81_end
        .virtual KERNAT         ; the shapes go over it: setup2
        .include "hosttab_shp.inc"
CPM     .fill 2 * CPMN          ; commit's copies (mkcpm)
        .cerror * > KERNAT + $1300, "the shapes and commit's copies run past the kernel's image"
        .endvirtual
        .if (<*) != 0
        .align 256
        .endif
        .include "hosttab_plot.inc"
; the dots' masks by the field's x, one pixel or two in one byte (mkmask makes them); loaded there:
; the dusk's code
MASK1   = *
MASK2   = * + $100
L_DUSK  .logical DUSK
        .include "dusk.s"
DUSK_END .endlogical
        .cerror * > MASK1 + $200, format("the dusk is too long for its place: $%04x", * - MASK1)
        * = MASK1 + $200
        .include "hosttab_birds.inc"

        .cerror * > WF_SETUP, "the tables run into the setup"

        * = WF_SETUP
        .binary SETUPPRG, 2
        .cerror * > L_VOICE, "the setup runs into the tune's voices as loaded"
        * = L_VOICE
        .if MUSIC
        .binary VOICES
        .endif
        .cerror * > SCREEN || (<SID_VOICES) != 0 || SID_VOICES + $300 > KERNAT + $1400, "the tune's voices"
        * = SCREEN
        .binary SCRBIN          ; the picture's colours (backdrop.py)
        * = WF_RESIDENT
        .binary RESPRG, 2
        * = RESEND              ; its variables end there
        .include "hosttab_dusk.inc"
        .cerror * > KERNAT, format("the resident and the dusk's tables run into the kernel's image: $%04x", *)

; the pictures as loaded, over the birds' code to come (setup2 copies them)
        * = L_SPR
        .binary SPRBIN
        * = L_HAWK
        .binary HAWKBIN
        * = L_BMP
        .binary BMPBIN          ; the picture's bitmap
        * = TEXT
        .binary TXTBIN
        .cerror * > WF_RESIDENT, "the caption runs into the resident"

; ---- more of the program: some loaded behind the bitmap, for XCODE (pcopy) ----
        * = L_BMP + 8000
XLOAD
        .logical XCODE
; dive: by itself, from above the roost (dvf from 1) the hawk stoops straight down DIVE[dvf]
; under its place in the loop (the loop held), falling faster for DIVED frames, then climbs back;
; at frame DIVES, in the flock, the strike (dvhit: params starts it)
dive    lda dvf
        beq dv_x
        lda hidx                ; the loop held: its step undone, the place it had
        bne +
        dec hidh
+       dec hidx
        lda hidh
        lsr a
        lda hidx
        ror a
        tax
        lda t_hx,x
        sta hawkx
        lda t_hy,x
        sta hawky
        inc dvf
        ldx dvf
        cpx #DIVES
        bne +
        stx dvhit
+       cpx #DIVEN
        bcc +
        lda #0
        sta dvf
        rts
+       lda hawky
        clc
        adc DIVE,x
        cmp #218
        bcc +
        lda #218
+       sta hawky
dv_x    rts
; it dives when within DIVEW of the roost across, DIVEA to DIVEB above
DIVEW   = 24
DIVEA   = 24
DIVEB   = 90
DIVEN   = 130                   ; its frames: down for DIVED, then back up
DIVED   = 40
        .weak
DIVES   = 20                    ; the frame its strike goes out: seen LEADF on, about 80 pixels down
        .endweak
DIVEH   = 100                   ; how far down (pixels)
DIVE    .for f := 0, f < DIVEN, f += 1
        .if f < DIVED
        .byte round(DIVEH * (1 - cos(pi / 2 * f / DIVED)))
        .else
        .byte round(DIVEH * (1 + cos(pi * (f - DIVED) / (DIVEN - DIVED))) / 2)
        .endif
        .endfor

; mkmv2: the second visit's moves: what the first leaves of a long one; bit 7: a short one, done
mkmv2   lda #<MV1Y
        sta mvy
        sta mvx
        ldy #0
-       tya                     ; dy + 8 of the whole
        lsr a
        lsr a
        lsr a
        lsr a
        sta MV0Y,y
        sec
        sbc MV1Y,y              ; dy - dy1 (as dy1 + 8 there)
        sta t0
        tya                     ; dx + 8
        and #15
        sec
        sbc #9
        sta MV0X,y
        clc
        adc #9
        clc
        sbc MV1X,y              ; dx - dx1 + 8 (dx1 - 1 there)
        sec
        sbc #9
        sta MV2X,y              ; dx2 - 1
        eor #$ff                ; both 0: short
        ora t0
        bne +
        lda #$80
        bne ++
+       lda t0
        clc
        adc #8
+       sta MV2Y,y
        iny
        bne -
        rts
        .cerror (<MV1Y) != 0 || (<MV2Y) != 0 || MV1X != MV1Y + $100, "mvy, mvx"
; dots: the dots' visits up to A: a step has 16, the first of each eighth of the flock and the
; second. In the first lev eighths a long move is made in two halves; the others make all of theirs
; at the first visit and have no second. DUE: how many are due by frame; the main loop makes the
; next frame's ahead when it would wait for the drives. An rts after the last bird while they run
dots    sta t0
do_run  ldx qi
        cpx t0
        bcs do_out
        lda t0                  ; the run's end: the same visit, the same moves
        cpx #8
        bcs do_2
        cmp #9
        bcc +
        lda #8
+       ldy #>MV0Y
        cpx lev
        bcs do_go
        cmp lev
        bcc +
        lda lev
+       ldy #>MV1Y
        bne do_go               ; always
do_2    lda lev
        adc #7                  ; C = 1
        cmp t0
        bcc +
        lda t0
+       sta t1
        cpx t1
        bcs do_all              ; no more second visits
        ldy #>MV2Y
do_go   sty mvy + 1
        iny
        sty mvx + 1
        sta qi
        tay
        lda DOSL,x
        sta pq + 1
        lda DOSH,x
        sta pq + 2
        lda DOEL - 1,y
        sta p1
        lda DOEH - 1,y
        sta p1 + 1
        ldy #0
        lda (p1),y
        pha
        lda #$60
        sta (p1),y
        clc
pq      jsr PLOT
        pla
        ldy #0
        sta (p1),y
        jmp do_run
do_all  lda t0
        sta qi
do_out  rts
; how: lev for the next step, by the time the last one had left over (slack, in rounds of the main
; loop, about 110 cycles each; an eighth's second visit is about 14)
how     lda slack
        ldy #0
        sty slack
        sty qi
        cmp #SLACK1
        bcc how_1
        lsr a                   ; time left: more of them
        lsr a
        lsr a
        lsr a
        clc
        adc lev
        cmp #9
        bcc +
        lda #8
+       sta lev
        rts
how_1   lda lev                 ; C = 0
        sbc #LEVDN - 1
        bcs +
        lda #0
+       sta lev
        rts
        .weak
SLACK1  = 6
LEVDN   = 3
        .endweak
DUE     .byte VISITS
DOSL    .byte <(PLOT + F_N / 8 * B_SIZE * (range(16) & 7))
DOSH    .byte >(PLOT + F_N / 8 * B_SIZE * (range(16) & 7))
DOEL    .byte <(PLOT + F_N / 8 * B_SIZE * ((range(16) & 7) + 1))
DOEH    .byte >(PLOT + F_N / 8 * B_SIZE * ((range(16) & 7) + 1))
VISITS  = [4, 8, 8, 12, 16]
        .cerror NPH != 5, "VISITS"
; txt: the caption's parts
TCO     .for k := 0, k < 8, k += 1
        .byte (40 * k) & 255
        .endfor
TCOH    .for k := 0, k < 8, k += 1
        .byte (40 * k) >> 8
        .endfor
XCODE_END
        .endlogical
; the variables, as they start (setup2 copies them to zero page)
zvars   .logical ZVARS
gpg     .byte 0                 ; the gather's page
pend    .byte 0                 ; 1: a gathered step waits there
phase   .byte 0
qi      .byte 0                 ; the step's visits done (dots)
gated   .byte 0                 ; not 0: a block has come
slack   .byte 0                 ; how
lev     .byte 0                 ; how many eighths make long moves in two halves
lastt   .byte 0
ready   .byte 0
ridx    .byte 0
hidx    .byte 0
hidh    .byte 0
idlec   .byte 0
idleh   .byte 0
hawkx   .byte 0
hawky   .byte 0
hsxl    .byte 0
hsxh    .byte 0
hsy     .byte 0
flash   .byte 0                 ; flsh: frames to the strike's flash and through it
skyc    .byte SKY               ; the sky above the picture (itop1), the border
brdc    .byte 0
phx     .byte 128               ; params: the hawk's place at the last step
phy     .byte 100
hptr    .byte 0
hfeath  .byte 0                 ; PAL frames of the catch's feathers left
sage    .byte 0                 ; the strike's age (0: none)
scool   .byte 0                 ; steps before the next strike may start
swant   .byte 0                 ; the stick asks for a strike
shpi    .byte 0                 ; the shape streamed
fmode   .byte 0                 ; 128: a formation
cdig    .byte 0, 0, 0           ; the catches: units, tens, hundreds
dgi     .byte 0
ctot    .byte 0
cbits   .byte 0
hox     .byte 0
hoy     .byte 0
hbv     .byte 0
hfl     .byte 0
jb      .byte 0
tunecnt .word 0
ei      .byte 0
t1i     .byte 0
t3i     .byte 0
t2i     .byte 0
nent    .byte 0
nnent   .byte 0
gdone   .byte 0
pstage  .byte 4
npl     .byte 0
ncpl    .byte 0
fl      .byte 0
bcnt    .byte 0
lst     .byte 0
lr      .byte 0
capc    .byte 0
cpage   .byte 0
ccol    .byte 0
npg     .byte NPAGES            ; the pages in turn: one more while the birds fly the heart
tpage   .byte 0
tcpy    .byte $ff               ; the page being copied in
tchunk  .byte 0
tcol    .byte 0
lk      .byte 0
lend    .byte 0
prevl   .byte 0
el      .byte 0
ylo     .byte 0
yhi     .byte 0
csz     .byte 0
cpmx    .byte 0
cpmy    .byte 0
dvf     .byte 0                 ; by itself: the dive's frame (0: none)
dvhit   .byte 0                 ; not 0: the dive is in the flock, the strike to start
t2u     .byte 0
        ; the dusk (dusk.s): the tick's next threshold, 64 on the sun, $80: between ticks
dk_m    .byte $80
dk_t    .byte 0                 ; the tick
dk_due  .byte 0                 ; ticks due; steps to the next
dk_w    .byte DK_FIRST
dk_c    .byte DK_SY             ; the sun's middle line; the line at work
dk_y    .byte 0
dk_s    .byte 0                 ; stars; to twinkle, which, its colour's round
dk_tw   .byte 0
dk_i    .byte 0
dk_r    .byte 0
ZVARS_END
        .endlogical
; mkmask: MASK1, MASK2 (X kept)
mkmask  stx mm_x + 1
        ldx #0
        txa
-       sta t0                  ; 5 x: its mc pixel * 8
        lsr a
        lsr a
        lsr a
        and #3
        tay
        lda mm_1,y
        sta MASK1,x
        lda mm_2,y
        sta MASK2,x
        lda t0
        clc
        adc #5
        inx
        bne -
mm_x    ldx #0
        rts
mm_1    .byte $80, $20, $08, $02
mm_2    .byte $a0, $28, $0a, $0a
        .cerror * > PLOT + F_N * B_SIZE + 1, "mkmask runs into the program"
        .cerror ZVARS_END > $80, "the variables run into the tune's"
        .cerror * > PLOT + F_N * B_SIZE + 1, "XCODE runs into the program"
        .cerror XCODE_END > MV0Y, "XCODE runs into the whole moves"
        .cerror MV0X + $100 > SID_VOICES, "the whole moves run into the tune's voices"
; ---- and some between the birds' code and the caption ----
        * = PLOT + F_N * B_SIZE + 1
; params: the frame's parameters (flock.py PARAMS): the hawk's place and depth (the roost's), the
; roost's place (in a formation the middle, swaying a little), the mode and the shape's stream.
; Each 256 steps: a new shape at 0 (not the first time; its points streamed by 96), a formation from
; 128 to 243; with the heart its caption page (HEARTW: once the birds are in it). A strike
; (age 1 .. GMAX, then STCOOL frames before the next may start) when the stick asks (fire, going
; down) or, flying by itself, when the hawk comes within 20 of the roost (in a formation only
; from 190 on: it is seen whole first, and forms again before it ends); by itself it dives then
; (dvf, DIVE)
STCOOL  = 60
HEARTW  = 140
LEADF   = 3 * NPH
        ; the hawk where it will be when the drives' step is shown, LEADF frames
params  ldy phx
        lda hawkx               ; on: its move since the last step three times more
        sta phx
        jsr lead
        sta fpar
        ldy phy
        lda hawky
        sta phy
        jsr lead
        cmp #F_H
        bcc +
        lda #F_H - 1
+       sta fpar + 1
        lda idleh               ; by itself: exactly there, from its tables
        beq pa_sh
        lda dvf
        bne +
        lda #LEADF              ; the loop
        jsr hkat
        lda t_hx,x
        sta fpar
        bcc pa_hy               ; always
+       lda #0                  ; a dive: over the place held in the loop
        jsr hkat
        lda dvf
        adc #LEADF              ; C = 0
        cmp #DIVEN
        bcs pa_hy               ; over by then
        tay
        lda t_hy,x
        adc DIVE,y
        cmp #218
        bcc +
        lda #218
        bcs +                   ; always
pa_hy   lda t_hy,x
+       sta fpar + 1
pa_sh
        lda fnum                ; a new shape
        bne pa_k
        lda fnum + 1
        beq pa_k
        ldx shpi
        inx
        cpx #NSHAPES
        bcc +
        ldx #0
+       stx shpi
        .for j := 0, j < 6, j += 1  ; its x, y offsets and depths: N each; the points' halves
        lda SHXL,x
        clc
        adc #<(j * F_N / 2)
        sta PAS[j] + 1
        lda SHXH,x
        adc #>(j * F_N / 2)
        sta PAS[j] + 2
        .endfor
pa_k    lda fnum                ; its points k and k + N / 2 (all are in by step 96; again to 192)
        cmp #F_N / 2
        bcc +
        sbc #F_N / 2
        cmp #F_N / 2
        bcc +
        sbc #F_N / 2
+       sta fpar + 8
        tay
pa_0    lda SHP + 0 * F_N / 2,y
        sta fpar + 9 + 0
pa_1    lda SHP + 1 * F_N / 2,y
        sta fpar + 9 + 3
pa_2    lda SHP + 2 * F_N / 2,y
        sta fpar + 9 + 1
pa_3    lda SHP + 3 * F_N / 2,y
        sta fpar + 9 + 4
pa_4    lda SHP + 4 * F_N / 2,y
        sta fpar + 9 + 2
pa_5    lda SHP + 5 * F_N / 2,y
        sta fpar + 9 + 5
PAS     = [pa_0, pa_1, pa_2, pa_3, pa_4, pa_5]
        lda shpi                ; the depth offset: the heart beats, the others sway
        cmp #SH_HEART
        bne +
        lda fnum
        and #31
        tax
        lda ZBEAT,x
        jmp ++
+       ldx ridx
        lda t_rz,x
        sec
        sbc #72
        cmp #$80
        ror a
+       sta fpar + 7
        ldx #0                  ; a formation
        lda fnum
        cmp #128
        bcc +
        cmp #244
        bcs +
        ldx #128
+       stx fmode
        ldy #NPAGES
        cpx #0
        beq pa_np
        ldx shpi
        cpx #SH_HEART
        bne pa_np
        cmp #HEARTW
        bcc pa_np
        bne +
        lda #NPAGES - 1         ; its page next, at once (the caption goes black first)
        sta cpage
        lda #CPAGE - 8
        sta capc
+       iny
pa_np   sty npg
        ; the roost (the hawk at its depth; in a formation at the formation's)
        ldx ridx
        lda t_rz,x
        sta fpar + 5
        bit fmode
        bpl +
        lda #F_FZ
+       sta fpar + 2
        lda t_rx,x
        bit fmode
        bpl +
        sec                     ; 128 + (rx - 128) / 8
        sbc #128
        cmp #$80
        ror a
        cmp #$80
        ror a
        cmp #$80
        ror a
        clc
        adc #128
+       sta fpar + 3
        lda t_ry,x
        bit fmode
        bpl +
        sec                     ; 100 + (ry - 95) / 4
        sbc #95
        cmp #$80
        ror a
        cmp #$80
        ror a
        clc
        adc #100
+       sta fpar + 4
        lda scool               ; the strike
        beq +
        dec scool
+       lda sage
        beq pa_try
        inc sage
        lda sage
        cmp #F_GMAX + 1
        bcc pa_m
        lda #0
        sta sage
        beq pa_m
pa_try  lda idleh
        bne pa_a2
        sta dvf                 ; the stick has the hawk: a dive by itself ends
        sta dvhit
        lda scool
        bne pa_m
        lda swant
        beq pa_m
        bne pa_go
pa_a2   lda dvhit               ; by itself: the dive has reached the flock: the strike
        bne pa_hit
        lda scool
        bne pa_m
pa_auto bit fmode
        bpl +
        lda fnum
        cmp #190
        bcc pa_m
+       lda hawkx
        sec
        sbc fpar + 3
        bcs +
        eor #$ff
        adc #1
+       cmp #DIVEW
        bcs pa_m
        lda fpar + 4            ; above the roost by DIVEA to DIVEB
        sec
        sbc hawky
        bcc pa_m
        cmp #DIVEA
        bcc pa_m
        cmp #DIVEB + 1
        bcs pa_m
        lda #1                  ; by itself: the dive (the strike when it reaches the flock)
        sta dvf
        lda #STCOOL
        sta scool
        bne pa_m
pa_hit  lda #0
        sta dvhit
pa_go   lda #FLASHW + 4         ; the flash when the strike shows (about three steps on)
        sta flash
        lda #1
        sta sage
        lda #STCOOL
        sta scool
pa_m    lda #0
        sta swant
        lda sage
        ora fmode
        sta fpar + 6
        rts

        .include "hosttab_sun.inc"
        ; the exit: space parks the drives, loads the next part; the stick still IDLEN steps does
        ; too
        .if CHAIN
CHIDLE  = IDLEN
        .include "../demo/chain.inc"
        .endif
        .cerror * > TEXT, format("the program runs into the caption: $%04x", *)

; the shapes, over the teaser's bitmap (loaded last in the chain); below the next part's script
; ($fc00)
        * = SHPAT
        .logical KERNAT
        .include "hosttab_shpd.inc"
        .endlogical
        .cerror * > $fc00, "the shapes run into the script's place"
