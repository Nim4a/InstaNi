#!/usr/bin/env python3
"""Remove an element from an Android binary XML by matching one of its attribute values.

Usage: python remove_axml_element.py <in.xml> <out.xml> <attr-raw-value>
Example: python remove_axml_element.py settings_about.xml settings_about.xml donate_mod
(removes the <Preference android:key="donate_mod" .../> element and its end tag)

The XML string pool and resource map are left untouched, so every other element's
string/resource references stay valid; only the XML header size is updated.
"""
import struct
import sys

CH_START_ELEMENT = 0x0102
CH_END_ELEMENT = 0x0103


def chunks(buf):
    off = 8
    while off + 8 <= len(buf):
        ct, hs, sz = struct.unpack_from("<HHI", buf, off)
        if sz < 8:
            break
        yield off, ct, hs, sz
        off += sz


def attr_values(buf, off, hs):
    """Yield rawValue string indexes of a START_ELEMENT chunk."""
    attr_start, attr_size, attr_count = struct.unpack_from("<HHH", buf, off + hs + 8)
    base = off + hs + attr_start
    for i in range(attr_count):
        ns, name, raw, vhs, res0, dtype, data = struct.unpack_from("<IIIHBBI", buf, base + i * attr_size)
        yield raw, data


def main():
    src, dst, needle = sys.argv[1], sys.argv[2], sys.argv[3]
    buf = bytearray(open(src, "rb").read())

    # parse the string pool to read raw string values
    ptype, phs, psize, pcount, psc, pflags, pss, pst = struct.unpack_from("<HHIIIIII", buf, 8)
    utf8 = bool(pflags & (1 << 8))
    strings = []
    base = 8 + pss
    for i in range(pcount):
        o = struct.unpack_from("<I", buf, 8 + 28 + 4 * i)[0]
        p = base + o
        if utf8:
            n = buf[p]; p += 1
            if n & 0x80:
                n = ((n & 0x7F) << 8) | buf[p]; p += 1
            n = buf[p]; p += 1
            if n & 0x80:
                n = ((n & 0x7F) << 8) | buf[p]; p += 1
            strings.append(bytes(buf[p:p + n]).decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", buf, p)[0]; p += 2
            strings.append(bytes(buf[p:p + 2 * n]).decode("utf-16-le", "replace"))

    ch = list(chunks(buf))
    target = None
    for idx, (off, ct, hs, sz) in enumerate(ch):
        if ct != CH_START_ELEMENT:
            continue
        for raw, _data in attr_values(buf, off, hs):
            if raw < len(strings) and strings[raw] == needle:
                target = idx
                break
        if target is not None:
            break
    if target is None:
        raise SystemExit(f"no element with attribute value {needle!r}")

    depth = 0
    end_idx = None
    for idx in range(target, len(ch)):
        ct = ch[idx][1]
        if ct == CH_START_ELEMENT:
            depth += 1
        elif ct == CH_END_ELEMENT:
            depth -= 1
            if depth == 0:
                end_idx = idx
                break
    if end_idx is None:
        raise SystemExit("matching end tag not found")

    a = ch[target][0]
    b = ch[end_idx][0] + ch[end_idx][3]
    removed = b - a
    out = buf[:a] + buf[b:]
    struct.pack_into("<I", out, 4, len(out))      # XML chunk total size
    open(dst, "wb").write(out)
    print(f"  removed chunks {target}..{end_idx} ({removed} bytes) -> {dst} ({len(buf)} -> {len(out)})")


if __name__ == "__main__":
    main()
