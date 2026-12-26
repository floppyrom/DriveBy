; parts/demo/flockgo.s - the jelly's exit loads the flock (parts/flock, CHAIN = 1) with this
; (parts/demo/build.py): drive 8 runs the framework's loader and the exit's interrupt plays the
; jelly's tune (parts/demo/xmusic.inc), on under the teaser and until the flock's drives have their
; kernels. First the teaser screen (TEASE2, parts/demo/tease.s: VIC bank 3, its bitmap at $e000, its
; screen at $dc00, its sprites at $d000), then the flock's pieces, each unpacked as it loads:
;
;   FLOCKE  its formations' shapes, at $4000; copied under the I/O, beside the teaser's screen
;   FLOCKB  $2400 to the picture's bitmap, FLOCKD from behind it to $bfff, FLOCKC $c000-$cfff
;   FLOCKA  $0801 to the jelly's player (TUNELO), over this script: the last
;
; Both tunes are at $0fc0-$23ff. So what goes from TUNELO to $23ff waits, still packed, in the
; bitmap's place, and the bitmap itself as well: nearly plain, it packs well. The flock unpacks them
; when the old tune has faded, and the bitmap when the teaser is off (parts/flock/host.s setup2,
; card). One page of the jelly's player lies where FLOCKD goes: the script has it for another place
; (V1AT, in the bitmap's too), and moves the player over between two calls. fade.inc's code is
; behind it.
;
; Each piece comes through the framework's loader (wulf64/src/c64/ldr.s at LDR_AT, drive 8 running
; wulf64/src/drive/ldr81.s) from the raw tracks, packed in place, and is unpacked where it lands.
; The last steps, from FLOCKA on, run from page 2. All of it runs with $01 at $35 (the trampoline
; sets it: the unpacker reads back what it wrote).

        .weak
; the framework's loader (wulf64/src/c64/ldr.s): ld_load, ld_park, ld_unpack
LDR_AT  = $0400
TEASEGO = $4000
SHPAT   = $4000                 ; where FLOCKE unpacks to
SHPTMP  = $d200                 ; parts/flock/host.s
SHPN    = 7
TUNELO  = $0d3a                 ; the jelly's tune's player: from here on
        .endweak
LASTGO  = $02a7                 ; the last steps (after BASIC's input buffer, before the vectors)
ptr     = $04                   ; the flock's, not in use yet
        .include "fade.inc"

        * = $0800
go      ldx #<rq_s              ; the teaser screen first (tease.s), packed
        ldy #>rq_s
        jsr ldc
        jsr TEASEGO
        ldx #<rq_e
        ldy #>rq_e
        jsr ldc
        ldx #0
-       .for i := 0, i < SHPN, i += 1
        sei                     ; a page at a time: the tune's calls come in time
        lda #$34                ; RAM under the I/O
        sta $01
-       lda SHPAT + 256 * i,x
        sta SHPTMP + 256 * i,x
        inx
        bne -
        lda #$35
        sta $01
        cli
        .endfor
        ldx #<rq_x              ; the player's page for its new place, the fade; the bitmap and the
        ldy #>rq_x              ; new tune, still packed: as they are
        jsr LDR_AT
        sei
        ldx #MOVEN - 1
-       lda movelo,x
        sta ptr
        lda movehi,x
        sta ptr + 1
        ldy #0
        lda moveto,x
        sta (ptr),y
        dex
        bpl -
        cli
        ldx #<rq_b
        ldy #>rq_b
        jsr ldc
        ldx #<rq_d
        ldy #>rq_d
        jsr ldc
        ldx #<rq_c
        ldy #>rq_c
        jsr ldc
        ldx #last_end - last_beg - 1
-       lda last_beg,x
        sta LASTGO,x
        dex
        bpl -
        jmp LASTGO
; a piece: X/Y = its request (track, sector, bytes, its packed place): loaded and unpacked at
; once (ld_lunp: it unpacks while the drive reads)
ldc     jmp LDR_AT + 9

last_beg
        .logical LASTGO
        ldx #<rq_a
        ldy #>rq_a
        jsr LDR_AT + 9
        #fade_on                ; the tune fades while the drives get their kernels
        rts
        .include RQLAST         ; parts/demo/build.py: rq_a
        .cerror * > $0300, "the last steps run into the vectors"
        .endlogical
last_end
        .include RQINC          ; parts/demo/build.py: rq_s, rq_e, rq_x, rq_b, rq_d, rq_c;
                                ; MOVEN, movelo, movehi, moveto: the player's addresses to change
        .cerror * > TUNELO, "the script runs into the jelly's player"
