"""The film's ts_unpack (src/film_host.s: TSCrunch's in-place decoder) as a model, and the change
that lets a part packed in place unpack from anywhere (the film unpacks straight from its ring).

A part packed in place (tscrunch -i) ends where its data ends: its last few bytes are left raw,
already where they belong, and the decoder stops before them. streamed() moves them into final
literals, so that the decoder writes them too and stops on the end mark, the part's last byte."""

END = 0x20  # the end mark


def decode(src):
    """src: a part as the decoder reads it (destination, run length, last byte, tokens): its
    destination, the bytes it writes, the bytes it reads (up to and with the end mark)"""
    put = src[0] | src[1] << 8
    optrun, last, start, mem, g = src[2], src[3], put, {}, 4
    while True:
        t = src[g]
        if t < 0x20:  # literal
            for i in range(t):
                mem[put + i] = src[g + 1 + i]
            put += t
            g += 1 + t
        elif t == END:
            mem[put] = last
            return start, bytes(mem[a] for a in range(start, put + 1)), g + 1
        elif t < 0x80:  # two bytes from up to 94 back
            for i in range(2):
                mem[put + i] = mem[put - (127 - (t & 0x7F)) + i]
            put += 2
            g += 1
        elif t & 1:  # a run (of zeros, optrun + 1 long, for $81)
            a = (t & 0x7F) >> 1
            n, v, adv = (optrun, 0, 1) if a == 0 else (a, src[g + 1], 2)
            for i in range(n + 1):
                mem[put + i] = v
            put += n + 1
            g += adv
        else:  # a copy from back
            a = (t & 0x7F) >> 1
            n = a >> 1
            if a & 1:
                lz, adv = put - src[g + 1], 2
            else:
                b1, b2 = src[g + 1], src[g + 2]
                n = n * 2 + (b2 >= 0x80)
                lz, adv = put + b1 + (((b2 | 0x80) - 256) << 8), 3
            for i in range(n + 1):
                mem[put + i] = mem[lz + i]
            put += n + 1
            g += adv


def streamed(src, data):
    """src: a part packed in place (as tscrunch -i writes it, without its load address), data: what
    it unpacks to. The same part, its raw tail moved into last literals: it unpacks from anywhere
    and ends on its end mark."""
    start, out, n = decode(src)
    tail = bytes(src[n:])
    assert src[n - 1] == END and out + tail == data, 'unexpected in-place layout'
    if tail:
        lit = bytes([src[3]]) + tail[:-1]  # the old last byte, then all but the new last
        lits = [lit[i : i + END - 1] for i in range(0, len(lit), END - 1)]
        src = (
            bytes(src[:3])
            + tail[-1:]
            + bytes(src[4 : n - 1])
            + b''.join(bytes([len(l)]) + l for l in lits)
            + bytes([END])
        )
    assert decode(src) == (start, data, len(src))
    return src
