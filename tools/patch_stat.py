import struct, keystone, capstone, hashlib, shutil, sys, re

BASE = "/home/aligator/homelab/apps/nvr4-firmware/mod_build/nasfull/"
ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)

PLAN = {
  # name: (cave_file_off, extend_text_memsz_to or None, {sym: stub_va})
  "smbd":      (0x25ed00, None, {"__xstat64":0x0388b0, "__lxstat64":0x038a9c, "__fxstat64":0x038d18, "__errno_location":0x038544}),
  "nmbd":      (0x00c9b00, None, {"__xstat64":0x01fba0, "__lxstat64":0x01fd5c, "__fxstat64":0x01ff90, "__errno_location":0x01f8ac}),
  "smbpasswd": (0x137148, 0x137300, {"__xstat64":0x02be58, "__lxstat64":0x02bff0, "__fxstat64":0x02c218, "__errno_location":0x02bb70}),
  "ushare":    (0x04be40, None, {"__xstat64":0x009ebc, "__errno_location":0x009ce8}),
}

SRC = """
conv_x:
    mov r12, #195
    b conv
conv_l:
    mov r12, #196
    b conv
conv_f:
    mov r12, #197
conv:
    push {r4, r5, r6, r7, r8, lr}
    mov r8, r12
    mov r4, r2
    mov r5, r1
    sub sp, sp, #0x70
    mov r0, r5
    mov r1, sp
    mov r7, r8
    svc #0
    cmn r0, #0x1000
    bhi err
    mov r0, #0
    mov r1, sp
    mov r3, r4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1], #4
    str r12, [r3], #4
    ldr r12, [r1, #0x04]
    str r12, [r3, #0x00]
    ldr r12, [r1, #0x08]
    str r12, [r3, #0x04]
    ldr r12, [r1, #0x0c]
    str r12, [r3, #0x08]
    ldr r12, [r1, #0x14]
    str r12, [r3, #0x0c]
    ldr r12, [r1, #0x18]
    str r12, [r3, #0x10]
    ldr r12, [r1, #0x1c]
    str r12, [r3, #0x14]
    ldr r12, [r1, #0x20]
    str r12, [r3, #0x18]
    ldr r12, [r1, #0x24]
    str r12, [r3, #0x1c]
    ldr r12, [r1, #0x28]
    str r12, [r3, #0x20]
    ldr r12, [r1, #0x2c]
    str r12, [r3, #0x24]
    ldr r12, [r1, #0x30]
    str r12, [r3, #0x28]
    ldr r12, [r1, #0x34]
    str r12, [r3, #0x2c]
    ldr r12, [r1, #0x38]
    str r12, [r3, #0x30]
    add sp, sp, #0x70
    pop {r4, r5, r6, r7, r8, pc}
err:
    rsb r0, r0, #0
    mov r5, r0
    bl {errloc}
    str r5, [r0]
    mvn r0, #0
    add sp, sp, #0x70
    pop {r4, r5, r6, r7, r8, pc}
"""

def branch(op, target, at):
    d = target - (at + 8)
    assert -(1<<25) <= d < (1<<25), hex(d)
    return struct.pack("<I", (0xEA000000 if op=="b" else 0xEB000000) | ((d>>2) & 0xFFFFFF))

import os
for bname, (cave_off, memsz_new, syms) in PLAN.items():
    if len(sys.argv) > 1 and bname not in sys.argv[1:]: continue
    path = BASE + bname
    shutil.copy(path, path + ".pre_stat")
    d = bytearray(open(path, "rb").read())
    cave_va = cave_off + 0x8000
    first_stub_off = list(syms.values())[0] - 0x8000
    if (struct.unpack_from("<I", d, first_stub_off)[0] & 0xFF000000) == 0xEA000000:
        print(f"{bname}: already patched, skipping")
        continue
    errloc = syms["__errno_location"]
    code, _ = ks.asm(SRC.replace("{errloc}", hex(errloc)), cave_va)
    code = bytes(code)
    region = d[cave_off:cave_off+len(code)]
    if not all(c==0 for c in region):
        assert all(c == 0 for c in region) or all(c in b"\x00GCC: (GNU)3.4." for c in region), "cave region unexpected content"
        print(f"  {bname}: overwriting .comment in cave")
    assert cave_off + len(code) <= 0x260000  # stays within segment mapping sanity
    d[cave_off:cave_off+len(code)] = code
    # entry points
    e_x = cave_va; e_l = cave_va+8; e_f = cave_va+16
    for sym in ("__xstat64","__lxstat64","__fxstat64"):
        if sym not in syms: continue
        stub = syms[sym]
        tgt = {"__xstat64":e_x, "__lxstat64":e_l, "__fxstat64":e_f}[sym]
        off = stub - 0x8000
        old = d[off:off+12]
        # sanity: original stub must be add/add/ldr pattern
        assert old[3] in (0xE2, 0xE5), f"{bname} stub {sym} unexpected {old.hex()}"
        d[off:off+4] = branch("b", tgt, stub)
    if memsz_new:
        e_phoff = struct.unpack_from("<I", d, 0x1C)[0]
        e_phentsize, e_phnum = struct.unpack_from("<HH", d, 0x2A)
        for i in range(e_phnum):
            o = e_phoff + i*e_phentsize
            if struct.unpack_from("<I", d, o)[0] == 1:
                p_off, p_va = struct.unpack_from("<II", d, o+4)
                if p_off == 0 and p_va == 0x8000:
                    old_m = struct.unpack_from("<I", d, o+20)[0]
                    struct.pack_into("<I", d, o+20, memsz_new)
                    print(f"  {bname}: text memsz 0x{old_m:x} -> 0x{memsz_new:x}")
    open(path, "wb").write(bytes(d))
    print(f"{bname}: cave va 0x{cave_va:06x} size 0x{len(code):x}  md5={hashlib.md5(open(path,'rb').read()).hexdigest()[:12]}")
