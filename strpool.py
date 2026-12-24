"""ResStringPool rebuild helper (shared by patch_arsc_brand.py and patch_axml_strings.py).

Rebuilds a string pool chunk from a list of python strings so that replacements
may have any length. String indexes never change, so resource/attribute
references stay valid; only the pool chunk grows/shrinks (and the container's
total size field is updated by the caller).

Pool chunk layout (ResStringPool_header, 28 bytes):
  u16 type(=1), u16 headerSize(=28), u32 size, u32 stringCount, u32 styleCount,
  u32 flags, u32 stringsStart, u32 stylesStart
followed by stringCount u32 offsets (relative to stringsStart), styleCount u32
style offsets (relative to chunk start), string data, optional 4-byte padding,
style data.
"""
import struct

UTF8_FLAG = 1 << 8


def _enc_len8(n):
    if n < 0x80:
        return bytes([n])
    return bytes([0x80 | ((n >> 8) & 0x7F), n & 0xFF])


def _dec_len8(buf, p):
    n = buf[p]
    p += 1
    if n & 0x80:
        n = ((n & 0x7F) << 8) | buf[p]
        p += 1
    return n, p


class Pool:
    def __init__(self, buf, off):
        self.buf = buf
        self.off = off
        (t, hs, self.size, self.count, self.stylecount, self.flags,
         sstart, ststart) = struct.unpack_from("<HHIIIIII", buf, off)
        if t != 0x0001:
            raise ValueError(f"not a string pool at {off}: type={t:#x}")
        self.utf8 = bool(self.flags & UTF8_FLAG)
        self.strings_start = sstart
        self.styles_start = ststart
        self.strings = []
        base = off + sstart
        for i in range(self.count):
            o = struct.unpack_from("<I", buf, off + 28 + 4 * i)[0]
            p = base + o
            if self.utf8:
                _u16len, p = _dec_len8(buf, p)
                ln, p = _dec_len8(buf, p)
                raw = buf[p:p + ln]
                self.strings.append(raw.decode("utf-8", "surrogatepass"))
            else:
                ln = struct.unpack_from("<H", buf, p)[0]
                p += 2
                raw = buf[p:p + 2 * ln]
                self.strings.append(raw.decode("utf-16-le", "surrogatepass"))
        self.style_offsets = [struct.unpack_from("<I", buf, off + 28 + 4 * self.count + 4 * i)[0]
                              for i in range(self.stylecount)]

    def _encode(self, s):
        if self.utf8:
            b = s.encode("utf-8", "surrogatepass")
            u16 = len(s.encode("utf-16-le", "surrogatepass")) // 2
            return _enc_len8(u16) + _enc_len8(len(b)) + b + b"\x00"
        b = s.encode("utf-16-le", "surrogatepass")
        return struct.pack("<H", len(b) // 2) + b + b"\x00\x00"

    def rebuild(self, new_strings):
        """Return (new_pool_bytes, old_size). new_strings must have same length."""
        assert len(new_strings) == self.count
        buf = self.buf
        off = self.off

        data = bytearray()
        offsets = []
        for s in new_strings:
            offsets.append(len(data))
            data += self._encode(s)
        while len(data) % 4:               # styles must start 4-byte aligned
            data += b"\x00"

        strings_start = 28 + 4 * self.count + 4 * self.stylecount
        new_styles_start = 0
        styles = b""
        style_entries = []
        if self.stylecount:
            old_ss = self.styles_start
            old_styles_end = self.size
            styles_raw = bytes(buf[off + old_ss:off + old_styles_end])
            new_styles_start = strings_start + len(data)
            delta = new_styles_start - old_ss
            style_entries = [v + delta if v else 0 for v in self.style_offsets]
            styles = styles_raw
        while (strings_start + len(data) + len(styles)) % 4:
            styles += b"\x00"
        total = strings_start + len(data) + len(styles)

        out = bytearray()
        out += struct.pack("<HHI", 0x0001, 28, total)
        out += struct.pack("<IIIII", self.count, self.stylecount, self.flags,
                           strings_start, new_styles_start)
        out += b"".join(struct.pack("<I", o) for o in offsets)
        out += b"".join(struct.pack("<I", o) for o in style_entries)
        out += data
        out += styles
        return bytes(out), self.size


def replace_pool_strings(data, pool_off_new, pairs):
    """Apply exact-match replacements (old -> new, any length) to a pool.

    `pool_off_new` is the function that writes data; here data is a bytearray.
    Returns (new_data, src, dst) counts."""
    pass
