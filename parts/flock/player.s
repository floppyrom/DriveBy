; parts/flock/player.s - Hyperclass's player, the part of it that runs at every call, faster
; (build.py tune, tools/fastsid.py): the same writes to the SID in the same order. It is a
; relative of Chaos's player (parts/jelly/player.s) and what was done to it is the same: each voice
; has code of its own (no index), what it reads lies in zero page, a slide or a vibrato is one test.
; What a note's start or an effect needs is the player's own code still, run with X the voice, on
; the same variables (fastsid.py points its operands to their new places).
;
; The tune lies at $0fc0-$23e0; its own addresses are written as they are. The voices' code lies at
; PLX (host.s copies it there), the rest over the main part of its player.

        .cpu "6502i"
PZ      = $80                   ; zero page: 3 * 21 bytes, 17
PLX     = $b200                 ; the voices, 3 pages
PLXE    = $b500
; the main part of the player and its voice's first instructions, 156 bytes
PLM     = $11f2
PLME    = $128e
PLT     = $20e4                 ; notes the song never plays, 179 bytes
PLTE    = $2197

; the voices' variables, each at + 0, 7, 14 (X in the player's own code)
z_new   = PZ                    ; $1145: 1: a note starts at this call; bit 7: the voice is off
z_pol   = PZ + 1                ; $10df: a slide's step (0: none)
z_poh   = PZ + 2                ; $10ee
z_vib   = PZ + 3                ; $10d9: a vibrato's length (0: none)
z_wd    = PZ + 4                ; $112d: the wave table step's calls left, $ff: over
z_pn    = PZ + 5                ; $1105: the pulse step's calls left
z_pl    = PZ + 6                ; $1103: the pulse width
z_ph    = PZ + 21               ; $1104
z_dl    = PZ + 22               ; $1106: its step
z_dh    = PZ + 23               ; $1107
z_nt    = PZ + 24               ; $10f3: the note
z_det   = PZ + 25               ; $10c7: its detune
z_sr    = PZ + 26               ; $109e
z_ad    = PZ + 27               ; $109d
z_po    = PZ + 42               ; $10ca: the pulse stands still
z_gt    = PZ + 43               ; $10c4: the gate
z_wf    = PZ + 44               ; $10b3: the waveform
z_own   = PZ + 45               ; $10f4: not 0: a frequency of its own
z_row   = PZ + 46               ; $109b: the row's ticks left
z_wi    = PZ + 47               ; $10c8: the wave table's next step
z_ws    = PZ + 48               ; $111c: the calls of a step
; the tune's
; $107e: the filter's mode, its voice, its cutoff (11 bits by 8), the volume, the resonance
z_res   = PZ + 63
z_fv    = PZ + 64               ; $107f
z_fl    = PZ + 65               ; $1080
z_fh    = PZ + 66               ; $1081
z_vol   = PZ + 67               ; $1082
z_rs    = PZ + 68               ; $1083
z_spd   = PZ + 69               ; $1084: the calls between two rows' ticks
z_cnt   = PZ + 70               ; $1085: those left
z_c0    = PZ + 71               ; $108a: the cutoff's registers
z_c1    = PZ + 72               ; $108b
z_rt    = PZ + 73               ; $108d: the voices through the filter
z_fdl   = PZ + 74               ; $108e: the filter's step, its calls left
z_fdh   = PZ + 75               ; $108f
z_fn    = PZ + 76               ; $1090
z_foff  = PZ + 77               ; $1089: not 0: the filter stands still
z_fade  = PZ + 78               ; $1087: the volume's step (0: none), its calls left
z_fc    = PZ + 79               ; $1088
; where they are in the tune's image: pl_take takes them from there. (fastsid.py reads these lines:
; old place, new)
PLVOICE := [($1145, z_new), ($10df, z_pol), ($10ee, z_poh), ($10d9, z_vib), ($112d, z_wd)]
PLVOICE ..= [($1105, z_pn), ($1103, z_pl), ($1104, z_ph), ($1106, z_dl), ($1107, z_dh)]
PLVOICE ..= [($10f3, z_nt), ($10c7, z_det), ($109e, z_sr), ($109d, z_ad), ($10ca, z_po)]
PLVOICE ..= [($10c4, z_gt), ($10b3, z_wf), ($10f4, z_own), ($109b, z_row), ($10c8, z_wi)]
PLVOICE ..= [($111c, z_ws)]
PLTUNE  := [($107e, z_res), ($107f, z_fv), ($1080, z_fl), ($1081, z_fh), ($1082, z_vol)]
PLTUNE  ..= [($1083, z_rs), ($1084, z_spd), ($1085, z_cnt), ($108a, z_c0), ($108b, z_c1)]
PLTUNE  ..= [($108d, z_rt), ($108e, z_fdl), ($108f, z_fdh), ($1090, z_fn), ($1089, z_foff)]
PLTUNE  ..= [($1087, z_fade), ($1088, z_fc)]

sid     = $d400
        * = PLX
vc      .bfor pv := 0, pv < 3, pv += 1
v       = 7 * pv
full    lda z_spd
        cmp z_cnt
        bne go
        dec z_row + v           ; a row's tick
        bne go
        ldx #v                  ; a row: its note's start
        jsr pl_note
next    .if pv < 2
        jmp vc[pv + 1].full
        .else
        jmp pl_out
        .endif
last    lda z_cnt               ; the row's last tick, at its end the next note is near
        cmp #2
        bcs go2
        lda $1146 + v
        ora $111d + v
        beq go2
        ldx #v
        jsr $162b
        jmp next
slow    ldx #v
        ldy z_new + v
        dey
        bne +
        jsr $1678               ; the note's first registers
        jmp next
+       jsr $1689               ; a slide or a vibrato, a step of the filter's table
        jsr $18c9
        jmp adsr
filt    lda z_foff
        bne wave
        lda z_fn
        beq slow
        jsr pl_filt
        jmp wave
wjump   lda $1d68,y
        sta z_wi + v
        bcs wnext               ; always
wend    ldx #v                  ; the wave table's end
        jsr $185b
        jmp freq
pnew    ldx #v
        jsr $1871
        jmp freq
go      lda z_row + v
        cmp #1
        beq last
go2     lda z_new + v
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
        lda z_ws + v            ; the wave table's next step: its waveform, its note
        sta z_wd + v
wnext   ldy z_wi + v
        inc z_wi + v
        lax $1d0b,y
        cmp #$90
        beq wjump
        cmp #$91
        beq wend
        and #$f7
        sta z_wf + v
        txa
        and #8
        sta z_own + v
        cmp #1
        lda $1d68,y             ; a frequency of its own: its high byte; or a note over the voice's
        bcs +
        adc $111e + v
+       sta z_nt + v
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
        lda z_own + v
        bne fown
        lda $193d,y
        clc
        adc z_det + v
        sta sid + v
        lda $199d,y
        adc #0
        sta sid + v + 1
adsr    lda z_sr + v
        sta sid + v + 6
        lda z_ad + v
        sta sid + v + 5
        lda #$fe                ; the gate's bit: only where the waveform has it
        ora z_gt + v
        and z_wf + v
        sta sid + v + 4
        .if pv < 2
        jmp vc[pv + 1].full
        .else
        jmp pl_out
        .endif
fown    sty sid + v + 1
        lda #0
        sta sid + v
        beq adsr
        .endfor
        .cerror * > PLXE, "the voices run to ", *

        * = $0fcb
        ; the tune's own entry: the exit's interrupt calls it, parts/demo/xmusic.inc
pl_play jmp pl_go

        * = PLM
pl_go   dec z_cnt               ; the tune's call: a row's ticks, its two speeds in turns
        bpl +
        lda pl_sw
        eor #1
        sta pl_sw
        tax
        lda $1096,x
        sta z_spd
        sta z_cnt
+       lda z_spd
        beq +
        jmp vc[0].full + 2
+       jmp pl_first
pl_out  lda z_fade              ; the volume's way up or down
        beq pl_vol
        dec z_fc
        bne pl_vol
        lda pl_fs
        sta z_fc
        lda z_vol
        clc
        adc z_fade
        sta z_vol
        cmp #$ff
        beq pl_foff
        cmp #$10
        bne pl_vol
        ldx #15                 ; up: there it stays, no more steps
        bne +
pl_foff ldx #0
+       stx z_vol
        lda #0
        sta z_fade
pl_vol  lda z_vol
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
pl_note lda $f8                 ; a note's start uses the pointer
        pha
        lda $f9
        pha
        jsr $128e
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
pl_sw   .byte 0                 ; the init writes it: $118c
pl_fs   .byte 4                 ; two commands write it: $12e7, $12ff
        .cerror * > PLME, "the player's main part runs to ", *

        * = PLT
; pl_init: the tune's own init, then its variables to their places
pl_init jsr $0fc1
pl_take ldy #len(PLVOICE) - 1
-       lda pl_zv,y
        sta pl_st + 1
        lda pl_ov,y
        sta pl_ld + 1
        lda pl_oh,y
        sta pl_ld + 2
        ldx #14
pl_ld   lda $1000,x
pl_st   sta $00,x
        txa
        sbx #7
        bpl pl_ld
        dey
        bpl -
        ldx #len(PLTUNE) - 1
-       lda pl_ot,x
        sta pl_lt + 1
pl_lt   lda $1000
        sta PZ + 63,x
        dex
        bpl -
        rts
; the first calls after the init, before there is a speed: the tune's own code for a voice
pl_first ldx #0
        jsr +
        ldx #7
        jsr +
        ldx #14
        jsr +
        jmp pl_out
+       lda z_cnt
        bne +
        dec z_row,x
+       jmp $1615
        ; a voice is switched off, $13ef: only its frequency goes on, the slow way: $1109 says so
        ; there
pl_off  lda #$80
        sta z_new,x
        jmp $1595
pl_ov   .for o, z in PLVOICE
        .byte <o
        .endfor
pl_oh   .for o, z in PLVOICE
        .byte >o
        .endfor
pl_zv   .for o, z in PLVOICE
        .byte z
        .endfor
pl_ot   .for o, z in PLTUNE
        .byte <o
        .cerror (>o) != $10
        .endfor
        .cerror * > PLTE, "the player's init runs to ", *
