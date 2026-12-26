; parts/demo/endgo.s - the flock's exit loads the end part with this (parts/demo/build.py): drive 8
; runs the framework's loader and the exit's interrupt plays the flock's tune (parts/demo/xmusic.inc),
; on under the teaser and until the end part's drives have their kernels. First the teaser screen
; (TEASE3, parts/demo/tease.s: VIC bank 3, its bitmap at $e000, its screen at $dc00 and its sprites
; at $d000, under the I/O), then the end part's pieces (parts/end, built with STANDALONE = 0), each
; unpacked as it loads:
;
;   ENDA  $2400-$3fff, the program
;   ENDB  $4000-$7fff, the kernel set, the setup part, the sprites, and behind the setup part the last
;         piece of the tune's player (parts/end/build.py TUNE_TAIL)
;   ENDC  $8000 through WFRES_END - 1, the resident (see build/demo/end.lbl)
;   ENDD  $b500-$cfff, the rest of the shift tables, the templates, the text and the font
;   ENDT, ENDX  still packed: the end part's tune (Saturday Night by Dane, 4 calls a PAL frame) but
;         for that piece, in two, as its place ($e000 on) is under the teaser's bitmap, and the shift
;         tables' first pages ($b000-$b4ff), as the flock's tune has its voices there
;
; The flock's tune has $0fc0-$23ff and $b200-$b4ff, and fades out at the end (fade.inc). The teaser
; stays on: the part takes it off when its drives are ready, unpacks the rest and starts its tune
; (parts/end/host.s st_card). The exit's interrupt runs on until the part sets up its own.
;
; Each piece comes through the framework's loader (wulf64/src/c64/ldr.s at LDR_AT, drive 8 running
; wulf64/src/drive/ldr81.s) from the raw tracks, packed in place. The script sits where no piece
; goes ($0800-$08ff) and runs with $01 at $35 (the trampoline's: the unpacker reads back what it
; wrote).

        .weak
; the framework's loader (wulf64/src/c64/ldr.s): ld_load, ld_park, ld_unpack
LDR_AT  = $0400
TEASEGO = $4000
        .endweak

        * = $0800
go      ldx #<rq_s              ; the teaser screen first (tease.s), packed
        ldy #>rq_s
        jsr ldc
        jsr TEASEGO
        ldx #<rq_a
        ldy #>rq_a
        jsr ldc
        ldx #<rq_b
        ldy #>rq_b
        jsr ldc
        ldx #<rq_c
        ldy #>rq_c
        jsr ldc
        ldx #<rq_d
        ldy #>rq_d
        jsr ldc
        ldx #<rq_t              ; the end part's tune in two pieces, with the second one the shift
        ldy #>rq_t              ; tables' start: as they are
        jsr LDR_AT
        ldx #<rq_x
        ldy #>rq_x
        jsr LDR_AT
        #fade_on                ; the tune fades while the drives get their kernels
        rts
; a piece: X/Y = its request (track, sector, bytes, its packed place): loaded and unpacked at
; once (ld_lunp: it unpacks while the drive reads)
ldc     jmp LDR_AT + 9

FD_PLAY = $0fcb                 ; Hyperclass
FD_VOL  = SID_VOL
FD_STILL = [(SID_RAMP, $a9), (SID_RAMP + 1, 0)]  ; lda #0: the song's own way up or down is over
FD_KERNAL = 1
        .include "fade.inc"
        #fade_code

        .include RQINC          ; parts/demo/build.py: rq_s, rq_a, rq_b, rq_c, rq_d, rq_t, rq_x
        .cerror * > $0900, "the script runs into the packed tune"
