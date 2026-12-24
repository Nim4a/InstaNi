#!/usr/bin/env python3
"""Rewrite strings inside an Android binary XML (AXML) file, any length.

Rebuilds the XML string pool (indexes unchanged) and fixes the XML chunk size;
all element/attribute chunks are copied verbatim.

Usage: python patch_axml_strings.py <in.xml> <out.xml> "Old=New" ...
"""
import struct
import sys

from strpool import Pool


def main():
    src, dst = sys.argv[1], sys.argv[2]
    pairs = []
    for a in sys.argv[3:]:
        old, new = a.split("=", 1)
        pairs.append((old, new))

    buf = open(src, "rb").read()
    xtype, xhdr, xsize = struct.unpack_from("<HHI", buf, 0)
    if xtype != 0x0003:
        raise SystemExit(f"not an AXML file: type={xtype:#x}")
    pool = Pool(buf, xhdr)
    strings = list(pool.strings)
    for old, new in pairs:
        hits = [i for i, s in enumerate(strings) if s == old]
        for i in hits:
            strings[i] = new
        print(f"  {len(hits)}x  {old!r} -> {new!r}")
        if not hits:
            raise SystemExit(f"string not found: {old!r}")
    pool_bytes, old_size = pool.rebuild(strings)
    rest = buf[xhdr + old_size:]
    total = xhdr + len(pool_bytes) + len(rest)
    out = bytearray()
    out += struct.pack("<HHI", xtype, xhdr, total)
    out += pool_bytes
    out += rest
    open(dst, "wb").write(out)
    print(f"  wrote {dst} ({len(buf)} -> {len(out)} bytes)")


if __name__ == "__main__":
    main()
