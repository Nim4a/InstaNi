#!/usr/bin/env python3
"""InstaNi branding pass over resources.arsc (arbitrary-length, pool rebuilt).

Rules (all applied to the global string pool, indexes unchanged):
  * "InstaPro <crown>" / "InstaPro" -> "InstaNi", the crown char (♚♛👑) is removed
  * "Author: SamMods" -> "Author: Nim4a"
  * the two base64 "About mod" / "Custom options" HTML blocks (xstrings st065/st066)
    are re-encoded with Nim4a credits (same base64 length, exact, no whitespace)

Usage: python patch_arsc_brand.py <in.arsc> <out.arsc>
"""
import base64
import re
import struct
import sys

from strpool import Pool

CROWN_RE = re.compile("[\u265a\u265b\U0001f451]")

ABOUT_HTML = "\n".join([
    "Mod by: <b>Nim4a</b><br><br>",
    "Original GBInsta made by: <b>atnfas hoak</b> and krogon<br><br>",
    "Special thanks to:<br><br>",
    "<b>OGMods</b> - for the OGInsta<br>",
    "<b>SamMods</b> - the base mod<br>",
    "<b>And to all users</b> - who tested, sent bug reports<br><br>",
])


def b64_same_len(text, old_b64):
    """base64(text + trailing spaces) with the SAME char length as old_b64."""
    L = len(old_b64)
    n_min = 3 * (L // 4) - 2
    n_max = 3 * (L // 4)
    raw = text.encode("utf-8")
    if len(raw) > n_max:
        raise SystemExit(f"text is {len(raw)} bytes; need <= {n_max} for len {L}")
    raw = raw + b" " * (n_max - len(raw))     # spaces collapse in HTML
    out = base64.b64encode(raw).decode("ascii")
    assert len(out) == L, (len(out), L)
    return out


def try_b64(s):
    if len(s) < 40 or not re.fullmatch(r"[A-Za-z0-9+/=]+", s):
        return None
    try:
        return base64.b64decode(s, validate=True).decode("utf-8")
    except Exception:
        return None


def transform(s):
    out = s
    if "InstaPro" in out or CROWN_RE.search(out):
        out = out.replace("InstaPro \u265a", "InstaNi")
        out = CROWN_RE.sub("", out)
        out = out.replace("InstaPro", "InstaNi")
        out = re.sub(r" {2,}", " ", out).strip()
    if out == "Author: SamMods":
        out = "Author: Nim4a"
    dec = try_b64(out)
    if dec is not None:
        if dec.startswith("Mod support by:"):
            out = b64_same_len(ABOUT_HTML, out)
        elif dec.startswith("Custom options from"):
            new = dec.replace("Custom options from  <b>Sam</b>", "Custom options from <b>Nim4a</b>")
            new = new.replace("Custom options from <b>Sam</b>", "Custom options from <b>Nim4a</b>")
            if new != dec:
                out = b64_same_len(new, out)
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    buf = open(src, "rb").read()
    pool = Pool(buf, 12)
    new_strings = []
    changed = []
    for i, s in enumerate(pool.strings):
        n = transform(s)
        if n != s:
            changed.append(i)
        new_strings.append(n)
    pool_bytes, old_size = pool.rebuild(new_strings)
    out = bytearray(buf[:12])
    struct.pack_into("<I", out, 4, 0)          # patched below
    out += pool_bytes
    out += buf[12 + old_size:]
    struct.pack_into("<I", out, 4, len(out))
    open(dst, "wb").write(out)
    print(f"  arsc: {len(changed)} strings changed, pool {old_size} -> {len(pool_bytes)} bytes, file {len(buf)} -> {len(out)}")
    for i in changed[:30]:
        print(f"   [{i}] {pool.strings[i][:60]!r} -> {new_strings[i][:60]!r}")


if __name__ == "__main__":
    main()
