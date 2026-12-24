#!/usr/bin/env python3
"""Neutralize the DexShield native integrity guard in libapksam.so.

InstaPro v16.25 ships `com.dexshield.runtime.DexIntegrityGuard.verify()` (JNI,
libapksam.so). Its static initializers hash the classes*.dex files and throw
`Application integrity check failed` on any repacked build. We replace the
first instruction of the JNI entry point with `ret` so verify() becomes a no-op.

Usage: python patch_dexshield.py <decoded_dir>
Writes build/libs/<abi>/libapksam.so and build/so_args.txt
"""
import os
import struct
import sys

RET = 0xD65F03C0
SYM = b"Java_com_dexshield_runtime_DexIntegrityGuard_verify__"


def find_symbol_vaddr(data, name):
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    secs = []
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link = struct.unpack_from(
            "<IIQQQQI", data, o)
        secs.append(dict(name=sh_name, type=sh_type, addr=sh_addr, off=sh_offset,
                         size=sh_size, link=sh_link))
    for s in secs:
        if s["type"] != 11:  # SHT_DYNSYM
            continue
        strsec = secs[s["link"]]
        n = s["size"] // 24
        for i in range(n):
            o = s["off"] + i * 24
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from(
                "<IBBHQQ", data, o)
            if st_name == 0:
                continue
            end = data.index(b"\0", strsec["off"] + st_name)
            if data[strsec["off"] + st_name:end] == name:
                return st_value, st_size
    return None, 0


def vaddr_to_off(data, vaddr):
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize, e_shnum = struct.unpack_from("<HH", data, 0x3A)
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        sh_type, sh_flags, sh_addr, sh_offset, sh_size = struct.unpack_from(
            "<IQQQQ", data, o + 4)
        if sh_addr and sh_addr <= vaddr < sh_addr + sh_size:
            return sh_offset + (vaddr - sh_addr)
    return None


def patch_so(path, out_path):
    data = bytearray(open(path, "rb").read())
    if b"Application integrity check failed" not in data:
        print("no DexShield guard in", path)
        return False
    vaddr, size = find_symbol_vaddr(data, SYM)
    if vaddr is None:
        print("JNI symbol not found in", path)
        return False
    off = vaddr_to_off(data, vaddr)
    cur = struct.unpack_from("<I", data, off)[0]
    if cur == RET:
        print("already patched:", path)
    else:
        if cur != 0xD10103FF:  # sub sp, sp, #0x40 (expected prologue)
            print("unexpected prologue %08x at 0x%x in %s" % (cur, off, path))
            return False
        struct.pack_into("<I", data, off, RET)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(data)
    print("dexshield guard -> ret  vaddr=0x%x off=0x%x  %s" % (vaddr, off, out_path))
    return True


def main():
    decoded = sys.argv[1]
    args = []
    ok = False
    for abi in sorted(os.listdir(os.path.join(decoded, "lib"))):
        so = os.path.join(decoded, "lib", abi, "libapksam.so")
        if not os.path.isfile(so):
            continue
        out = "build/libs/%s/libapksam.so" % abi
        if patch_so(so, out):
            args.append("lib/%s/libapksam.so=%s" % (abi, out))
            ok = True
    if not ok:
        print("!! DexShield guard not found in any libapksam.so")
        sys.exit(1)
    with open("build/so_args.txt", "w") as f:
        f.write("\n".join(args) + "\n")
    print("wrote build/so_args.txt:", args)


if __name__ == "__main__":
    main()
