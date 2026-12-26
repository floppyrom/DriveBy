; parts/jelly/player.s - Chaos's player, the part of it that runs at every call, faster (build.py
; tune, tools/fastsid.py): the same writes to the SID in the same order, 1,101 cycles a call before,
; 705 now. The tune is called four times a PAL frame; at three of the four calls every voice counts
; its row, slides, steps its wave table and its pulse and writes its seven registers, at the fourth
; it does only the tables, the frequency and the control register. Here each voice has code of its
; own (no index), what it reads most lies in zero page, a slide or a vibrato is one test. What a
; note's start or an effect needs is the player's own code still, run with X the voice, on the same
; variables (fastsid.py points its operands to their new places). Tests that go the same way through
; the whole song are not here: fastsid.py plays all of it with both players, to where it is in a
; state it has been in before.
;
; The tune lies at $0fdb-$2103; its own addresses are written as they are. This code goes over the
; main part of its player and code the song never runs, and to the places host.s leaves free
; (tune.inc: tunemore).

        .cpu "6502i"
; zero page: 21 bytes, 21 + 14, 16 (nothing else in the chain uses it while the tune plays: the
; loader has $e0 on, the KERNAL's serial code $90-$a5)
PZ0     = $a8
PZ1     = $bd
PZ2     = $80
; the voices: what runs at each call (239 bytes), at each row (PLRN), more seldom (PLSN). Nothing of
; it at $4000-$6fff: while the tune plays on after the scene, the next title card and the next tune
; load there (parts/demo/flockgo.s)
PLV0    = $0eec                 ; before the tune, after the kernels' tables of host.s: $0d12 on
PLV1    = $9f00                 ; after host.s's RSB
PLV2    = $0dfd
PLVE    = [$0fdb, $a000, $0eec]
PLRN    = 42
PLR0    = $0da9
PLR1    = PLR0 + PLRN
PLR2    = $1289                 ; in the tune: commands it does not have
PLSN    = 37
PLS0    = $0d3a
PLS1    = PLS0 + PLSN
PLS2    = PLS1 + PLSN
; in the tune
PLM     = $119e                 ; the main part of the player and the init's first part, 156 bytes
PLME    = $123a
PLJ     = $1397                 ; the init's second
PLJE    = $13c1
PLT0    = PLR2 + PLRN           ; its tables
PLT0E   = $12c6
PLT1    = PLV1 + 239
PLT1E   = $a000
PLT2    = $1603
PLT2E   = $1624

; the voices' variables, each at + 0, 7, 14 (X in the player's own code)
z_new   = PZ0                   ; $10f1: a note starts at this call
z_pol   = PZ0 + 1               ; $108b: a slide's step (0: none)
z_poh   = PZ0 + 2               ; $109a
z_vib   = PZ0 + 3               ; $1085: a vibrato's length (0: none)
z_wd    = PZ0 + 4               ; $10d9: the wave table step's calls left, $ff: over
z_pn    = PZ0 + 5               ; $10b1: the pulse step's calls left
z_pl    = PZ0 + 6               ; $10af: the pulse width
z_ph    = PZ1                   ; $10b0
z_dl    = PZ1 + 1               ; $10b2: its step
z_dh    = PZ1 + 2               ; $10b3
z_nt    = PZ1 + 3               ; $109f: the note
z_det   = PZ1 + 4               ; $1073: its detune
z_sr    = PZ1 + 5               ; $104a
z_ad    = PZ1 + 6               ; $1049
z_po    = PZ2                   ; $1076: the pulse stands still
z_gt    = PZ2 + 1               ; $1070: the gate
; the tune's
; $100a: the filter's mode, its voice, its cutoff (11 bits by 8), the volume, the resonance
z_res   = PZ1 + 21
z_fv    = PZ1 + 22              ; $100b
z_fl    = PZ1 + 23              ; $100c
z_fh    = PZ1 + 24              ; $100d
z_vol   = PZ1 + 25              ; $100e
z_rs    = PZ1 + 26              ; $100f
z_spd   = PZ1 + 27              ; $1010: the calls between two rows' ticks
z_cnt   = PZ1 + 28              ; $1011: those left
z_c0    = PZ1 + 29              ; $1016: the cutoff's registers
z_c1    = PZ1 + 30              ; $1017
z_rt    = PZ1 + 31              ; $1019: the voices through the filter
z_fdl   = PZ1 + 32              ; $101a: the filter's step, its calls left
z_fdh   = PZ1 + 33              ; $101b
z_fn    = PZ1 + 34              ; $101c
; where they are in the tune's image: pl_init takes them from there. (fastsid.py reads these lines:
; old place, new)
PLVOICE := [($10f1, z_new), ($108b, z_pol), ($109a, z_poh), ($1085, z_vib), ($10d9, z_wd)]
PLVOICE ..= [($10b1, z_pn), ($10af, z_pl), ($10b0, z_ph), ($10b2, z_dl), ($10b3, z_dh)]
PLVOICE ..= [($109f, z_nt), ($1073, z_det), ($104a, z_sr), ($1049, z_ad), ($1076, z_po)]
PLVOICE ..= [($1070, z_gt)]
PLTUNE  := [($100a, z_res), ($100b, z_fv), ($100c, z_fl), ($100d, z_fh), ($100e, z_vol)]
PLTUNE  ..= [($100f, z_rs), ($1010, z_spd), ($1011, z_cnt), ($1016, z_c0), ($1017, z_c1)]
PLTUNE  ..= [($1019, z_rt), ($101a, z_fdl), ($101b, z_fdh), ($101c, z_fn)]
z_call  = $ff                   ; the tune's own: its calls, 4 to 1; here 0 while the fourth runs


sid     = $d400
; the voices: V0-V2 their code, R0-R2 what it does more seldom
vc      .bfor pv := 0, pv < 3, pv += 1
v       = 7 * pv
        * = [PLV0, PLV1, PLV2][pv]
; the fourth call
short   lda z_pol + v
        ora z_poh + v
        ora z_vib + v
        beq wave
        jmp vr[pv].short
filt    lda z_fn
        beq slow
        jsr pl_filt
        jmp wave
wjump   lda $1c0d,y
        sta $1074 + v
        bcs wnext
slow    jmp vr[pv].slow
wend    jmp vr[pv].wend
zero    jmp vr[pv].zero
start   jmp vr[pv].start
pnew    ldx #v
        jsr $1836
        jmp freq
full    lda z_spd
        beq zero
        cmp z_cnt
        bne go
        dec $1047 + v           ; a row's tick
        beq start
go      lda z_new + v
        ora z_pol + v
        ora z_poh + v
        ora z_vib + v
        bne slow
        lda z_fv
        cmp #v
        beq filt
wave    lda z_wd + v
        bmi pulse
        dec z_wd + v
        bpl pulse
        lda $10c8 + v           ; the wave table's next step: its waveform, its note
        sta z_wd + v
wnext   ldy $1074 + v
        inc $1074 + v
        lax $1bbb,y
        cmp #$90
        beq wjump
        cmp #$91
        beq wend
        and #$f7
        sta $105f + v
        txa
        and #8
        sta $10a0 + v
        beq wrel
        lda $1c0d,y             ; a frequency of its own: its high byte
wnote   sta z_nt + v
pulse   lda z_po + v
        bne freq
        lda z_pn + v
        beq pnew
        lda z_pl + v
        clc
        adc z_dl + v
        sta z_pl + v
        sta sid + v + 2
        lda z_ph + v
        adc z_dh + v
        sta z_ph + v
        sta sid + v + 3
        dec z_pn + v
freq    ldy z_nt + v
        lda $10a0 + v
        bne fown
        lda $1902,y
        clc
        adc z_det + v
        sta sid + v
        lda $1962,y
        adc #0
        sta sid + v + 1
adsr    lda z_call
        beq sctrl
        lda z_sr + v
        sta sid + v + 6
        lda z_ad + v
        sta sid + v + 5
        lda #$fe                ; the gate's bit: only where the waveform has it
        ora z_gt + v
        and $105f + v
        sta sid + v + 4
        .if pv < 2
        jmp vc[pv + 1].full
        .else
        jmp pl_out
        .endif
sctrl   lda #$fe
        ora z_gt + v
        and $105f + v
        sta sid + v + 4
        .if pv < 2
        jmp vc[pv + 1].short
        .else
        jmp pl_sout
        .endif
fown    sty sid + v + 1
        lda #0
        sta sid + v
        beq adsr
wrel    lda $1c0d,y
        clc
        adc $10ca + v
        jmp wnote
        .cerror * > PLVE[pv], "voice ", pv, " runs to ", *
        .endfor

vr      .bfor pv := 0, pv < 3, pv += 1
v       = 7 * pv
        * = [PLR0, PLR1, PLR2][pv]
zero    lda z_cnt               ; the row's quick half (one tick a call), and the tune's first calls
        bne +
        dec $1047 + v
        beq start
+       lda $1047 + v           ; its last ticks: the next note is near
        cmp #3
        bcs go
        lda $10f2 + v
        ora $10c9 + v
        beq go
        ldx #v
        jsr $15d7
        beq next                ; always
go      jmp vc[pv].go
start   ldx #v                  ; a row: its note's start
        jsr pl_note
next    .if pv < 2
        jmp vc[pv + 1].full
        .else
        jmp pl_out
        .endif
        .cerror * > [PLR0, PLR1, PLR2][pv] + PLRN, "voice ", pv, "'s rest runs to ", *
        * = [PLS0, PLS1, PLS2][pv]
slow    ldx #v
        lda z_new + v
        beq +
        jsr $1624               ; the note's first registers
        jmp next
+       jsr $164e               ; a slide or a vibrato, a step of the filter's table
        jsr $188e
        jmp vc[pv].adsr
wend    ldx #v                  ; the wave table's end
        jsr $1820
        jmp vc[pv].freq
short   ldx #v                  ; a slide or a vibrato at the fourth call
        jsr $1635
        .if pv < 2
        jmp vc[pv + 1].short
        .else
        jmp pl_sout
        .endif
        .cerror * > [PLS0, PLS1, PLS2][pv] + PLSN, "voice ", pv, "'s other rest runs to ", *
        .endfor

        * = PLM
pl_play dec z_call              ; the tune's call
        beq pl_4th
        dec z_cnt               ; a row's ticks: its two speeds in turns
        bpl +
        lda pl_sw
        eor #1
        sta pl_sw
        tax
        lda $1042,x
        sta z_spd
        sta z_cnt
+       jmp vc[0].full
pl_4th  jmp vc[0].short
pl_out  lda z_vol
        ora z_res
        sta $d418
        lda z_rt
        ora z_rs
        sta $d417
        lda z_c0
        sta $d415
        lda z_c1
        sta $d416
        rts
pl_sout lda #4
        sta z_call
        rts
pl_sw   .byte 0
pl_note lda $f8                 ; a note's start uses the pointer
        pha
        lda $f9
        pha
        jsr $123a
        pla
        sta $f9
        pla
        sta $f8
        rts
; pl_filt: the cutoff's step
pl_filt dec z_fn
        lda z_fl
        clc
        adc z_fdl
        sta z_fl
        tax
        and #7
        sta z_c0
        lda z_fh
        adc z_fdh
        sta z_fh
        stx pl_ft + 1
        lsr a
        ror pl_ft + 1
        lsr a
        ror pl_ft + 1
        lsr a
        ror pl_ft + 1
pl_ft   lda #0
        sta z_c1
        rts
; pl_init: the tune's own init, then its variables to their places
pl_init jsr $0fdb
        ldy #len(PLVOICE) - 1
-       lda pl_zv,y
        sta pl_st + 1
        lda pl_ov,y
        sta pl_ld + 1
        ldx #14
pl_ld   lda $1000,x
pl_st   sta $00,x
        txa
        sbx #7
        bpl pl_ld
        dey
        bpl -
        jmp pl_ini2
        .cerror * > PLME, "the player's init runs to ", *
        * = PLJ
pl_ini2 ldx #len(PLTUNE) - 1
-       lda pl_ot,x
        sta pl_lt + 1
        ldy pl_zt,x
pl_lt   lda $1000
        sta $00,y
        dex
        bpl -
        rts
        ; the command at $19c2 comes here: its sta $104a,x stays, a note's frequency is read from
        ; there
pl_sr   sta z_sr,x
        jmp $1391
        .cerror * > PLJE, "the player's second init runs to ", *
        * = PLT0
pl_ov   .for o, z in PLVOICE
        .byte <o
        .endfor
        .cerror * > PLT0E
        * = PLT1
pl_zv   .for o, z in PLVOICE
        .byte z
        .endfor
        .cerror * > PLT1E
        * = PLT2
pl_ot   .for o, z in PLTUNE
        .byte <o
        .endfor
pl_zt   .for o, z in PLTUNE
        .byte z
        .endfor
        .cerror * > PLT2E
