#!/usr/bin/env python3
"""Patch ELF PT_INTERP "/lib/ld-linux.so.2" -> "/lib/ld-linux.so.3" (same length).

The NVR-4's glibc 2.8 (CodeSourcery toolchain) uses ld-linux.so.3; it lives in
the kernel initramfs (mtd1) and is NOT part of the mtd2 firmware tar. Our
NS-2502 binaries were linked against glibc 2.3.2 (ld-linux.so.2) but only
require GLIBC_2.0-2.3 symbols, which glibc 2.8 provides (forward compatible).
"""
import os, struct, sys

BASE = os.path.dirname(os.path.abspath(__file__))
OLD = b"/lib/ld-linux.so.2\x00"
NEW = b"/lib/ld-linux.so.3\x00"
assert len(OLD) == len(NEW)

def patch(path: str) -> bool:
    data = open(path, "rb").read()
    if OLD not in data:
        print(f"  {os.path.basename(path)}: interpreter {data and 'not found (skipped)'}")
        return False
    off = data.index(OLD)
    # sanity: offset should be in the first program-header mapped area
    e_phoff = struct.unpack_from("<I", data, 0x1C)[0]
    e_phnum = struct.unpack_from("<H", data, 0x2C)[0]
    interp_off = None
    for i in range(e_phnum):
        p = e_phoff + i * 32
        if struct.unpack_from("<I", data, p)[0] == 3:  # PT_INTERP
            interp_off = struct.unpack_from("<I", data, p + 4)[0]  # p_offset
    assert interp_off is not None and interp_off <= off < interp_off + 64, \
        f"interp string at {off:#x} outside PT_INTERP segment?"
    open(path, "r+b").write(data[:off] + NEW + data[off + len(NEW):])
    print(f"  {os.path.basename(path)}: patched PT_INTERP @{off:#x}")
    return True

if __name__ == "__main__":
    targets = sys.argv[1:] or ["smbd", "nmbd", "smbpasswd", "mt-daapd", "ushare"]
    for name in targets:
        patch(os.path.join(BASE, "nasfull", name))
