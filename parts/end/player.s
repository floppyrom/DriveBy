; parts/end/player.s - Saturday Night's player, the part of it that runs at every call, faster
; (parts/end/tune.py puts it into the relocated tune): the same writes to the SID in the
; same order, from about 1,250 cycles a call to about 800. The player calls itself four times a PAL
; frame; at each call every voice steps its pulse, its wave table and its seven registers. Here each
; voice has code of its own (no index), the variables of it are in zero page, and the waves'
; commands ($7b on) are one test. What a note's start or an effect needs is the player's own code
; still: it runs with X the voice, on the same variables (build.py points its operands to them), and
; comes back at three places (dhot, dout, dnext).
;
; T: the tune's page 0. The variables, three bytes each (voices 0-2), at ZV on; what the player's
; code uses besides stays.

        .cpu "6502"
note    = ZV                    ; these five lie in the image's page 0, the others in page 8: init
trans   = ZV + 3
frl     = ZV + 6                ; the frequency
frh     = ZV + 9
gate    = ZV + 12               ; ands the waveform
dur     = ZV + 15               ; the pulse step's calls left
pp      = ZV + 18               ; its place in the table
sgn     = ZV + 21               ; $80: down
pwl     = ZV + 24               ; the pulse width
pwh     = ZV + 27
wp      = ZV + 30               ; the wave table's place
wf      = ZV + 33               ; the waveform
det     = ZV + 36
wd      = ZV + 39               ; the wave step's calls left
wr      = ZV + 42               ; its calls
slide   = ZV + 45               ; effects: not 0
vib     = ZV + 48
; a note started in the last frame call: the voice waits for the next
dirty   = ZV + 51
ad      = ZV + 54
sr      = ZV + 57
fp      = ZV + 60               ; the filter table's place, its calls left, the cutoff
fd      = ZV + 61
fv      = ZV + 62

tick    = $ff                   ; the tune's own: its calls
tempo   = T + $0857
cnt     = T + $0868             ; by voice: the row's ticks left
f86e    = T + $086e             ; flags a note's start sets, cleared by the voice's next pass
f871    = T + $0871
f874    = T + $0874
T73     = T + $0a73             ; the pulse table
T72     = T + $0a72
T71     = T + $0a71
T70     = T + $0a70
F44     = T + $0a44             ; the filter table
WT      = T + $08f6             ; the wave table: the notes, the waveforms
WFT     = T + $099d
FRQ     = T + $077a

; the three places the player's code comes back to, X the voice the frame call's way into voice v: a
; new row at tempo 0 (its note's start) or 2 (its row read), else on as ever
rowin   .macro v
        lda tempo
        beq r0
        cmp #2
        beq r2
rh      jmp vc[\v].hot
r0      dec cnt + \v
        bpl rh
        ldx #\v
        jmp T + $03bd
r2      lda cnt + \v
        bne rh
        ldx #\v
        jmp T + $011d
        .endm
dispatch .macro at              ; at: which label
        cpx #1
        bne +
        jmp vc[1].\at
+       bcs +
        jmp vc[0].\at
+       jmp vc[2].\at
        .endm
        * = T + $04c7
dhot    #dispatch hot
free_a
        * = T + $06d5
dout    #dispatch out
free_b
        * = T + $0713
dnext   #dispatch next
free_c

        * = free_a
; every fourth call: a row's time, then the voices with their rows
frame   dec tempo
        bpl +
        lda T + $0a45           ; the row's length, two in turns
        ldy T + $08ac
        bne fr_1
        lsr a
        lsr a
        lsr a
        lsr a
fr_1    and #$0f
        sta tempo
        tya
        eor #1
        sta T + $08ac
+       ldx #1
        stx tkf
row2    #rowin 2
; the variables' places in the image, by ZV
ZVA     := [$0014, $0017, $000c, $000f, $001a, $0898, $0895, $08a1, $089b, $089e, $08ad, $086b]
ZVA     ..= [$0854, $08b0, $08b3, $085f, $085c, $08e0, $08d7, $08da]
zvt     .for place in ZVA
        .byte <(T + place), <(T + place + 1), <(T + place + 2)
        .endfor
        .byte <(T + $08a4), <(T + $08a5), <(T + $08a6)
        .cerror * - zvt != 63
        .cerror * > T + $055a, "player: free_a"

        * = free_c
play                            ; the tune's play call
        lda tick
        inc tick
        and #3
        bne +
        jmp frame
        ; the three calls between: every voice, but one whose note has just started
+       lda #0
        sta tkf
        lda dirty + 2
        bne +
        jmp vc[2].hot
+       lda dirty + 1
        bne +
        jmp vc[1].hot
+       lda dirty
        bne global
        jmp vc[0].hot
global  ldy T + $08a9           ; the filter's slow move, then its four registers
        lda T + $08ab
        clc
        adc F44,y
        sta T + $08ab
        lda T + $08aa
        adc F44 + 1,y
        sta T + $08aa
        lda T + $08ab
        clc
        adc T + $08a7
        sta $d415
        lda T + $08aa
        adc fv
        sta $d416
        jmp glob2
        .cerror * > T + $077a, "player: free_c"

        * = free_b
row1    #rowin 1
        .cerror * > T + $0713, "player: free_b"

        ; commands of the player's that the song does not have: three gaps in its code
        * = T + $0348
glob2   lda T + $000a
        sta $d417
        lda T + $08a8
        ora #$15
        sta $d418
        rts
        .cerror * > T + $0364, "player: the second gap"
        * = T + $0328
        ; the tune's init, on its own variables; then those of zero page as it left them
init    jsr T
        ldx #62
-       ldy zvt,x
        lda #>(T + $0800)
        cpx #15
        bcs +
        lda #>T
+       sta in_l + 2
in_l    lda T + $0800,y
        sta ZV,x
        dex
        bpl -
        rts
        .cerror * > T + $0344, "player: the first gap"

        * = TAIL
vc      .bfor v in [0, 1, 2]    ; vc[v]: voice v's code; they lie in this order
hot     dec dur + v             ; the pulse: a step of its table over: the next
        bpl p
        ldy pp + v
        lda T73,y
        sta pp + v
        tay
        lda T72,y
        and #$80
        sta sgn + v
        lda T72,y
        and #$7f
        sta dur + v
        lda T70,y
        cmp #$ff                ; the width stays
        beq p1
        and #$f0
        sta pwl + v
        lda T70,y
        and #$0f
        sta pwh + v
        bpl p1                  ; always
down    lda pwl + v
        sec
        sbc T71,y
        sta pwl + v
        bcs f
        dec pwh + v
        jmp f
p       ldy pp + v
p1      lda sgn + v
        bne down
        clc
        lda pwl + v
        adc T71,y
        sta pwl + v
        bcc f
        inc pwh + v
f
        .if v == 0              ; the filter's table, with voice 0
        dec fd
        bpl g
        ldy fp
        lda F44 + 3,y
        sta fp
        tay
        lda F44 + 2,y
        sta fd
        lda F44,y
        cmp #$ff
        beq g
        sta fv
g       ldy fp
        lda fv
        clc
        adc F44 + 1,y
        sta fv
        .endif
        lda slide + v           ; a slide: the player's own code
        bne fx
        ; the wave table: a note on top of the voice's, or (bit 7) a frequency
w       ldy wp + v
        lda WT,y
        bmi abs
        cmp #$7b
        bcs cmd
        adc note + v
        asl a
        clc
        adc trans + v
w1      tax
        lda WFT,y               ; the waveform
        sta wf + v
        lda FRQ,x
        clc
        adc det + v
        sta frl + v
        lda FRQ + 1,x
        adc #0
        sta frh + v
        dec wd + v
        bpl +
        lda wr + v
        sta wd + v
        inc wp + v
+       lda vib + v             ; a vibrato: its own code too, from here
        bne vx
out     lda pwl + v             ; its registers
        sta $d402 + 7 * v
        lda pwh + v
        sta $d403 + 7 * v
        lda frl + v
        sta $d400 + 7 * v
        lda frh + v
        sta $d401 + 7 * v
        lda ad + v
        sta $d405 + 7 * v
        lda sr + v
        sta $d406 + 7 * v
        lda wf + v
        and gate + v
        sta $d404 + 7 * v
        lda tkf
        bne frm
        .if v > 0               ; the next voice, unless its note has just started
        lda dirty + v - 1
        bne +
        jmp vc[v - 1].hot
+
        .endif
        .if v == 2
        lda dirty
        bne +
        jmp vc[0].hot
+
        .endif
        jmp global
fx      ldx #v
        jmp T + $055a
vx      ldx #v
        jmp T + $063e
abs     asl a
        jmp w1
cmd     cmp #$7f                ; on at another place
        bne +
        lda WFT,y
        sta wp + v
        jmp w
+       cmp #$7e                ; the calls a step takes from now on
        bne +
        lda WFT,y
        sta wd + v
        sta wr + v
        jmp cn
+       lda WFT,y               ; $7d: the filter's mode (the song has no $7b, $7c)
        sta T + $08a8
cn      inc wp + v
        jmp w
frm     lda #0                  ; a frame call: its flags off, then the next voice's row
        sta dirty + v
        sta f86e + v
        sta f871 + v
        sta f874 + v
next
        .if v > 0
        jmp v == 2 ? row1 : vc[0].row
        .else
        jmp global
        .endif
        .if v == 0
row     #rowin v
        .endif
        .endfor
pl_end
