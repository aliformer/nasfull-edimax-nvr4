# Technical Deep-Dive

Why the stock-adjacent NAS binaries could not run on the NVR-4, how each
incompatibility was diagnosed, and exactly what the patches do. This is the
reference for anyone modifying or re-porting the binaries.

---

## 1. The fundamental problem: OABI binaries on an EABI system

The NVR-4's runtime is **EABI**: the kernel (CNS3xxx ARM11) and glibc 2.8
(`/lib/libc.so.6`, loaded via `/lib/ld-linux.so.3`) both use the modern AAPCS.
The NAS binaries (Samba 3.0.20, ushare, mt-daapd) come from the sibling Edimax
NS-2502 firmware and were compiled by **GCC 3.4.4 with the old OABI** — proven
by the `.comment` sections (`GCC: (GNU) 3.4.4`) and by disassembly of their
call sites. They were retargeted to the device glibc (interpreter
`/lib/ld-linux.so.2` → `/lib/ld-linux.so.3`, verdef neutralization — see
`tools/patch_interp.py`) but that only fixes *loading*, not *calling*.

Two ABI layers still differed:

| Area | OABI (binaries) | EABI (kernel/glibc) | Effect |
|---|---|---|---|
| `struct stat64` | 96 bytes, packed layout (st_size@0x2c, mtime@0x48, ino@0x58) | 104 bytes, aligned (size@0x30, mtime@0x50, **ino@0x60**) | kernel overruns caller buffers; fields misread (files = 0 bytes) |
| 64-bit args | two consecutive regs (e.g. `lseek64(fd, lo=r1, hi=r2, whence=r3)`) | even-aligned reg pairs + stack args (`lo=r2, hi=r3, whence=[sp]`) | `whence` garbage → `_llseek` EINVAL |
| 64-bit return | r0:r1 | r0:r1 (**same**) | no conversion needed ✓ |

## 2. Crash forensics (from the device core)

`nc.root` (the device core dump of a crashed smbd) decodes perfectly as the
**aligned kernel `struct stat64`** written at the caller's buffer address:

```
0x00 st_dev   = 0x1f03        0x30 st_size  = 0x1a1  (417)
0x0c __st_ino = 0xb3           0x38 st_blksize= 0x1000
0x10 st_mode  = 0x81ed (dir)   0x48 atime    = 0x4e3269d0
0x18 uid=1002 0x1c gid=1003    0x50 mtime    = 0x3beff9ca
                               0x58 ctime    = 0x3beff9ca
0x60 st_ino   = 0xb3   ← overwrites the saved-LR slot on the caller's stack
```

Fault PC = `0xb2` (thumb bit set) — the classic "stat64 clobbered the saved LR"
signature. Samba's sys_stat chain (`__xstat64` → kernel stat64) wrote 8 bytes
too many and at the wrong field offsets.

## 3. Patch 1: stat64 converter shims (`tools/patch_stat.py`)

Every stat call funnels through three PLT stubs: `__xstat64`, `__lxstat64`,
`__fxstat64`. The patcher:

1. Locates each binary's `.plt` (per-binary base, e.g. smbd `0x38248`,
   nmbd `0x1f628`, smbpasswd `0x2b8ec`, ushare `0x9b60`) and computes
   `stub = plt_base + 0x14 + k*12` from the JMPREL index.
2. Assembles a converter into a **code cave** (zero-filled region inside the
   mapped text segment — page-granular mmap means the gap after the text
   segment end is already mapped RX at runtime; no phdr edits needed):
   - makes the raw svc (`r7 = 195/196/197`) into a **private 0x70 scratch
     frame** so no caller buffer is ever overrun,
   - converts aligned→packed **in place** (12 leading words copied verbatim,
     then the divergent fields: size 0x30→0x2c, blocks 0x40→0x38, atime
     0x48→0x40, mtime 0x50→0x48, ctime 0x58→0x50, ino 0x60→0x58),
   - writes exactly 0x60 bytes to the caller's buffer,
   - on failure: `rsb r0`, sets `*__errno_location() = -r0`, returns −1 —
     exactly glibc's error contract.
3. Rewrites the 3 stubs to `b <cave>` (entry points at cave+0/8/16).

Cave locations used (file offset, va = file+0x8000 for the text segment):

| binary | stat cave | note |
|---|---|---|
| smbd | 0x25ed00 (va 0x266d00) | zero gap between text end 0x25eca4 and RW 0x25f000 |
| nmbd | 0xc9b00 (va 0xd1b00) | same kind of gap (0xc9aa0→0xca000) |
| ushare | 0x4be40 (va 0x53e40) | gap |
| smbpasswd | **0xfd87c (va 0x10587c)** | *relocated* — see §5 |

Verified under qemu (passes the old crash point, completes config load) and on
device.

## 4. Patch 2: 64-bit argument shims (`tools/patch_l64.py`)

Imports needing arg conversion (enumerated by scanning JMPREL in all binaries):

| binary | lseek64 | pread64 | pwrite64 | ftruncate64 | fseeko64 |
|---|---|---|---|---|---|
| smbd | ✓ | ✓ | ✓ | ✓ | ✓ |
| nmbd | ✓ | ✓ | ✓ | ✓ | ✓ |
| smbpasswd | ✓ | ✓ | ✓ | ✓ | ✓ |
| ushare | ✓ | – | – | – | ✓ |

**Not** shimmed (safe in both ABIs): `ftello64` (r0-only args, returns r0:r1 in
both), `getrlimit64`/`setrlimit64`/`statvfs64` (all 64-bit struct members land
on 8-byte offsets in both packings), `sendfile64`/`mkstemp64`/`scandir64`/
`glob64` (pointer args; dirent64/glob layouts coincide), `mt-daapd`'s `__fxstat`
(old non-64 struct stat — identical layouts).

**Technique — GOT-jump, not raw syscalls:** each shim rearranges the OABI
arguments into the EABI glibc signature, then calls the *real* glibc function
through its GOT slot using the classic PLT idiom:

```asm
shim:                      @ entry: r0..r3 = OABI args
    push  {r4, r5, lr}
    mov   r5, sp           @ remember sp for exact restore
    ...                   @ reg shuffles per function (see below)
    sub   sp, sp, #0x10
    bic   sp, sp, #7       @ force 8-byte alignment for the callee
    str   r4, [sp]         @ stack args (whence / 64-bit lo,hi)
    bl    go               @ set lr = return-to-cleanup
    mov   sp, r5
    pop   {r4, r5, pc}
go:
    ldr   ip, [pc, #0]     @ ip = GOT slot address (literal word follows)
    ldr   pc, [ip]         @ jump; ip=GOT addr makes lazy binding work
    .word <GOT slot>       @ patched literal
```

With `ip` = GOT slot address and `lr` = the cleanup address, this is exactly
what a normal PLT stub does — so lazy binding resolves correctly on first call.
glibc then performs the EABI syscall itself (kernel arg placement + errno +
64-bit return in r0:r1, which the OABI callers read identically).

Per-function conversions:

| function | caller (OABI) → callee (EABI glibc) |
|---|---|
| `lseek64` | r0=fd, r1=lo, r2=hi, r3=whence → r0=fd, r2=lo, r3=hi, whence→[sp] |
| `pread64`/`pwrite64` | r0=fd, r1=buf, r2=count, r3=lo, [sp]=hi → r0..r2 same, lo/hi→[sp],[sp+4] |
| `ftruncate64` | r0=fd, r1=lo, r2=hi → r0=fd, r2=lo, r3=hi |
| `fseeko64` | r0=fp, r1=lo, r2=hi, r3=whence → r0=fp, r2=lo, r3=hi, whence→[sp] |

Shim placement (right after the stat cave, still inside the file-backed page):

| binary | L64 shims at (va) | total |
|---|---|---|
| smbd | 0x266e30 … 0x266f38 | 0x108 B |
| nmbd | 0xd1c30 … | 0x108 B |
| smbpasswd | 0x1059ac … | 0x108 B |
| ushare | 0x53f70 … | 0x70 B |

## 5. The smbpasswd cave relocation (a loader subtlety worth remembering)

smbpasswd has **no gap** between its text segment and its RW segment, so the
first attempt placed the cave in the `.comment` region (file 0x137148) and
extended the text segment's `p_memsz` to cover it. That **doesn't work**: the
ELF loader file-maps only `p_filesz` bytes (page-rounded — here 0x132000);
everything beyond is an **anonymous zero mapping**, so code stored at file
0x137148 never reaches memory (the file bytes are not read past `p_filesz`).

Fix: relocate the cave into a zero run **inside** the text segment
(file 0xfd87c, va 0x10587c, len 0x3f8 ≥ 0x238 needed), after verifying the run
is reference-free:

- no 4-byte word anywhere in the text/RW segments equals an address in the cave
  range (literal pools / pointer tables),
- no `.rel.dyn`/`.rel.plt` relocation targets the range,
- no `add rd, pc, #imm` / `ldr rd, [pc, #imm]` PC-relative reference points into it.

`tools/patch_l64.py` rebuilds smbpasswd from its pristine backup
(`smbpasswd.pre_stat`) with both the stat shim and the L64 shims at the new
location; no phdr changes are needed at all for this variant.

## 6. Loader-level fixes (`tools/patch_interp.py`)

- **Interpreter**: `/lib/ld-linux.so.2` → `/lib/ld-linux.so.3` (same length,
  in-place patch) — the device's glibc 2.8 loader. glibc 2.8 provides all
  `GLIBC_2.0–2.3` symbols the binaries need (forward compatible).
- **Version neutralization**: the binaries' `DT_VERNEED` references are
  stripped so the loader doesn't demand verdef entries glibc 2.8 doesn't
  publish. Symptom if skipped: `GLIBC_2.2 not found (required by ...)` at
  load time.
- **mt-daapd** needs no ABI shim: it imports only `__fxstat` (old 32-bit
  `struct stat`, identical in both ABIs).

## 7. Verification methodology

1. **Static**: capstone disassembly of every generated shim and stub branch;
   per-binary PLT/GOT computed from the binary's own `.plt`/JMPREL (never
   assumed).
2. **qemu-user** (`qemu-arm -L sysroot -strace`, `LC_ALL=C`): reproduces each
   failure (`_llseek` EINVAL) and proves each fix (`SEEK_SET = 0`,
   `secrets.tdb` → 8192 bytes, machine SID written). qemu's stat64 emulation
   writes the same aligned 104-byte layout as the device, so shim behavior is
   testable. qemu-only artifacts (locale abort, getpwnam NSS) are documented in
   [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
3. **Live device** (RAM-backed rootfs → risk-free): binaries pushed via TFTP to
   `/dev/shm`, swapped in, service behavior verified (ports, PIDs, logs,
   protocol-level SMB tests with impacket, file roundtrips byte-exact).
4. **Flash + reboot ×2**: only after all of the above passed. `fw-tool -u`
   validates the image CRC itself.

## 8. Firmware image format (what `build.py` produces)

```
0x000–0x07F : 128-byte header (copied byte-identical from stock; word[0] =
              real_size S = round_up(128 + stream_len, 4096))
0x080–S     : LZMA-alone stream (lc=3 lp=0 pb=2, dict 32 MiB, unknown-size field)
              → GNU-format tar = root filesystem
S–S+4       : CRC32 (LE) of everything before it
```

`fw-tool -u` copies `S` bytes from offset 0 into mtdblock2. The build
self-verifies: header S, CRC self-check, LZMA roundtrip, and required tar
entries. Total size 7,159,812 bytes ≤ mtd2 partition 0xBA0000 ✓.
