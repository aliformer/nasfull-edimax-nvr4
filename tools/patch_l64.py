import struct, keystone, capstone, hashlib, shutil, sys, re

BASE = "/home/aligator/homelab/apps/nvr4-firmware/mod_build/nasfull/"
ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)

STAT_CAVE = {"smbd": 0x25ed00, "nmbd": 0xc9b00, "smbpasswd": 0xfd87c, "ushare": 0x4be40}
STAT_SYMS = {
  "smbd":      {"__xstat64":0x0388b0, "__lxstat64":0x038a9c, "__fxstat64":0x038d18, "__errno_location":0x038544},
  "nmbd":      {"__xstat64":0x01fba0, "__lxstat64":0x01fd5c, "__fxstat64":0x01ff90, "__errno_location":0x01f8ac},
  "smbpasswd": {"__xstat64":0x02be58, "__lxstat64":0x02bff0, "__fxstat64":0x02c218, "__errno_location":0x02bb70},
  "ushare":    {"__xstat64":0x009ebc, "__errno_location":0x009ce8},
}
L64_SYMS = {
  "smbd":      ["lseek64","pread64","pwrite64","ftruncate64","fseeko64"],
  "nmbd":      ["lseek64","pread64","pwrite64","ftruncate64","fseeko64"],
  "smbpasswd": ["lseek64","pread64","pwrite64","ftruncate64","fseeko64"],
  "ushare":    ["lseek64","fseeko64"],
}

STAT_SRC = """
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

# OABI caller -> EABI glibc arg converters, then GOT-jump into the real glibc fn.
# Each shim: force 8-byte stack alignment for the callee, rearrange regs, push stack args.
T_LSEEK = """
push {r4, r5, lr}      @ r0=fd, r1=lo, r2=hi, r3=whence
mov r5, sp
mov r4, r3             @ whence
mov r3, r2             @ hi
mov r2, r1             @ lo
sub sp, sp, #0x10
bic sp, sp, #7
str r4, [sp]           @ whence on stack
bl go
mov sp, r5
pop {r4, r5, pc}
go:
ldr ip, [pc, #0]
ldr pc, [ip]
"""
T_PREAD = """
push {r4, r5, lr}      @ r0=fd, r1=buf, r2=count, r3=lo, [sp]=hi
mov r5, sp
ldr r4, [r5, #0xc]     @ hi from entry stack
sub sp, sp, #0x10
bic sp, sp, #7
str r3, [sp]           @ lo
str r4, [sp, #4]       @ hi
bl go
mov sp, r5
pop {r4, r5, pc}
go:
ldr ip, [pc, #0]
ldr pc, [ip]
"""
T_FTRUNC = """
push {r4, r5, lr}      @ r0=fd, r1=lo, r2=hi
mov r5, sp
mov r3, r2             @ hi
mov r2, r1             @ lo
sub sp, sp, #0x10
bic sp, sp, #7
bl go
mov sp, r5
pop {r4, r5, pc}
go:
ldr ip, [pc, #0]
ldr pc, [ip]
"""
T_FSEEKO = """
push {r4, r5, lr}      @ r0=fp, r1=lo, r2=hi, r3=whence
mov r5, sp
mov r4, r3             @ whence
mov r3, r2             @ hi
mov r2, r1             @ lo
sub sp, sp, #0x10
bic sp, sp, #7
str r4, [sp]           @ whence on stack
bl go
mov sp, r5
pop {r4, r5, pc}
go:
ldr ip, [pc, #0]
ldr pc, [ip]
"""
TEMPL = {"lseek64": T_LSEEK, "pread64": T_PREAD, "pwrite64": T_PREAD,
         "ftruncate64": T_FTRUNC, "fseeko64": T_FSEEKO}

def branch(op, target, at):
    dlt = target - (at + 8)
    assert -(1<<25) <= dlt < (1<<25), hex(dlt)
    return struct.pack("<I", (0xEA000000 if op == "b" else 0xEB000000) | ((dlt >> 2) & 0xFFFFFF))

def parse(d):
    e_phoff = struct.unpack_from("<I", d, 0x1C)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", d, 0x2A)
    segs = []; dyn_off = None
    for i in range(e_phnum):
        o = e_phoff + i*e_phentsize
        t = struct.unpack_from("<I", d, o)[0]
        if t == 1:
            p_off, p_va, _, p_fsz, p_memsz = struct.unpack_from("<IIIII", d, o+4)
            segs.append((p_off, p_va, p_fsz, p_memsz))
        if t == 2:
            dyn_off = struct.unpack_from("<I", d, o+4)[0]
    tags = {}; j = 0
    while True:
        tag, val = struct.unpack_from("<II", d, dyn_off+j*8)
        if tag == 0: break
        tags[tag] = val; j += 1
    symtab, strtab = tags[6], tags[5]
    plt_base = None
    e_shoff = struct.unpack_from("<I", d, 0x20)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", d, 0x2E)
    stroff = struct.unpack_from("<I", d, e_shoff + e_shstrndx*e_shentsize + 16)[0]
    for i in range(e_shnum):
        o = e_shoff + i*e_shentsize
        nm, _, _, addr, offset, size = struct.unpack_from("<IIIIII", d, o)
        s = d[stroff+nm:d.index(b"\0", stroff+nm)].decode("latin1")
        if s == ".plt": plt_base = addr
    imports = {}
    for k in range(tags[2]//8):
        o = tags[0x17] - 0x8000 + k*8
        r_off, r_info = struct.unpack_from("<II", d, o)
        assert (r_info & 0xFF) == 22, hex(r_info)   # R_ARM_JUMP_SLOT
        symidx = r_info >> 8
        noff = struct.unpack_from("<I", d, symtab-0x8000+symidx*16)[0]
        s = strtab-0x8000+noff
        name = d[s:d.index(b"\0", s)].decode()
        stub = plt_base + 0x14 + k*12
        imports[name] = (k, stub, r_off)
    return segs, imports

def apply_stat(d, cave_off, syms, tag):
    cave_va = cave_off + 0x8000
    errloc = syms["__errno_location"]
    code, _ = ks.asm(STAT_SRC.replace("{errloc}", hex(errloc)), cave_va)
    code = bytes(code)
    assert len(code) <= 0x130 and all(c == 0 for c in d[cave_off:cave_off+len(code)]), "stat cave not zero"
    d[cave_off:cave_off+len(code)] = code
    e_x, e_l, e_f = cave_va, cave_va+8, cave_va+16
    for sym, tgt in (("__xstat64", e_x), ("__lxstat64", e_l), ("__fxstat64", e_f)):
        if sym not in syms: continue
        stub = syms[sym]; off = stub - 0x8000
        assert (d[off+3] & 0xFC) in (0xE0, 0xE4), f"stub {sym} unexpected"
        d[off:off+4] = branch("b", tgt, stub)
    print(f"  [{tag}] stat cave @va 0x{cave_va:06x} len 0x{len(code):x}")
    return cave_off + 0x130   # fixed size of stat shim

def apply_l64(d, cave_off, l64, tag):
    segs, imports = parse(bytes(d))
    text = segs[0]
    page_end = (text[0] + text[2] + 0xFFF) & ~0xFFF   # file-backed limit
    va = cave_off + 0x8000
    total = 0
    for name in l64:
        k, stub, got = imports[name]
        code, _ = ks.asm(TEMPL[name], va + total)
        code = bytes(code)
        word = struct.pack("<I", got)
        blob = code + word                      # literal follows ldr pc
        off = cave_off + total
        assert all(c == 0 for c in d[off:off+len(blob)]), f"cave not zero for {name}"
        assert off + len(blob) <= page_end, f"{name} beyond file-backed page"
        d[off:off+len(blob)] = blob
        # patch stub -> b entry
        soff = stub - 0x8000
        assert (struct.unpack_from("<I", d, soff)[0] & 0xFFFFF000) == 0xE28FC000, f"stub {name} unexpected"
        d[soff:soff+4] = branch("b", va + total, stub)
        print(f"  [{tag}] {name:12s} shim @va 0x{va+total:06x} len 0x{len(blob):x}  stub 0x{stub:06x} GOT 0x{got:06x}")
        total += len(blob)
    return total

for bname in (sys.argv[1:] or list(L64_SYMS)):
    path = BASE + bname
    d = bytearray(open(path, "rb").read())
    segs, imports = parse(bytes(d))
    # double-patch guard: first L64 stub already a branch?
    s0 = imports[L64_SYMS[bname][0]][1] - 0x8000
    if (struct.unpack_from("<I", d, s0)[0] & 0xFF000000) == 0xEA000000:
        print(f"{bname}: already L64-patched, skipping"); continue
    if bname == "smbpasswd":
        # rebuild from pristine backup (old cave location was beyond file-backed mapping!)
        d = bytearray(open(path + ".pre_stat", "rb").read())
        cave_off = STAT_CAVE[bname]
        assert all(c == 0 for c in d[cave_off:cave_off+0x238]), "smbpasswd cave run not zero"
        cave_off = apply_stat(d, cave_off, STAT_SYMS[bname], bname)
        apply_l64(d, cave_off, L64_SYMS[bname], bname)
        open(path, "wb").write(bytes(d))
        print(f"{bname}: REBUILT from .pre_stat, md5={hashlib.md5(open(path,'rb').read()).hexdigest()[:12]}")
    else:
        shutil.copy(path, path + ".pre_l64")
        cave_off = STAT_CAVE[bname] + 0x130
        apply_l64(d, cave_off, L64_SYMS[bname], bname)
        open(path, "wb").write(bytes(d))
        print(f"{bname}: md5={hashlib.md5(open(path,'rb').read()).hexdigest()[:12]}")
