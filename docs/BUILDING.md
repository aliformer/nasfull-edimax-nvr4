# Building & Patching

How to rebuild the firmware images from source and how the binary patchers work,
so you can re-apply them to other binary sets.

---

## Rebuild the firmware images

```bash
git clone <this repo>
cd nasfull-edimax-nvr4/src
python3 build.py
```

- Reads the stock payload from `src/stock/` (override: `NASFULL_STOCK_TAR`,
  `NASFULL_STOCK_BIN`)
- Writes both variants into `release/` (override: `NASFULL_OUT_DIR`):

  ```
  NVR-4_firmware_1.0.0.19_nasfull_full.bin   # Samba + mt-daapd + ushare
  NVR-4_firmware_1.0.0.19_nasfull_samba.bin  # Samba only
  ```

- The build is deterministic: same inputs → identical sha256
  (`2ce7b9fc…` full / `7821b7bc…` samba). The script self-verifies header,
  CRC trailer, LZMA roundtrip and required tar entries.

Requires Python 3 with only the standard library (lzma, tarfile, zlib).

### Getting the stock payload

`src/stock/` should contain the two files extracted from the official
`NVR-4_firmware_1.0.0.19.zip`:

- `fw_payload.bin` — the LZMA-compressed rootfs tar
- `edimax_img_20120208_1.0.0.19.bin` — the full stock image (its 128-byte
  header is reused byte-identically)

## Using the binary patchers

The patchers are standalone and idempotent (they refuse to double-patch and
take backups). They require `pip install keystone-engine capstone`.

### 1. Loader/interp patch — `tools/patch_interp.py`

```bash
cd src/binaries
python3 ../../tools/patch_interp.py          # patches smbd nmbd smbpasswd mt-daapd ushare
```

- `/lib/ld-linux.so.2` → `/lib/ld-linux.so.3` (in-place, same length)
- This is the *first* step for any NS-2502-origin binary.

### 2. stat64 shim — `tools/patch_stat.py`

```bash
python3 tools/patch_stat.py [names...]       # default: smbd nmbd smbpasswd ushare
```

- Patches `__xstat64`/`__lxstat64`/`__fxstat64` PLT stubs to branch into a
  code cave containing the aligned→packed converter (raw svc + field mapping).
- Backs up each input as `<name>.pre_stat` before modifying.
- smbpasswd variant: rebuilds from `.pre_stat` with the cave at file
  0xfd87c (text zero-run — see [TECHNICAL.md §5](TECHNICAL.md)).

### 3. 64-bit ABI shims — `tools/patch_l64.py`

```bash
python3 tools/patch_l64.py [names...]        # smbd nmbd smbpasswd ushare
```

- Adds the `lseek64`/`pread64`/`pwrite64`/`ftruncate64`/`fseeko64` GOT-jump
  shims after the stat cave (ushare: `lseek64` + `fseeko64` only).
- Backs up non-smbpasswd inputs as `<name>.pre_l64`.
- Compute per-binary `.plt`, JMPREL and GOT addresses from the binaries
  themselves — if you port to different binaries, verify the parse output
  before flashing.

### 4. mt-daapd

Needs no ABI shim (only imports `__fxstat`), but *does* need the interp/verdef
treatment (step 1). The repo's `src/binaries/mt-daapd` is already prepared.

## Sanity-checking after patching

```bash
# disassemble the shims + verify stub branches (see TECHNICAL.md §7)
python3 - <<'EOF'
import capstone
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
d = open("src/binaries/smbd","rb").read()
for va, off in [(0x266d00, 0x25ed00), (0x266e30, 0x25ee30)]:
    for i in md.disasm(d[off:off+0x60], va):
        print(f"0x{i.address:06x} {i.mnemonic} {i.op_str}")
EOF
```

Then test under qemu before touching the device:

```bash
# minimal sysroot with the device's ARM libs (see repo issue history),
LC_ALL=C qemu-arm -L sysroot -strace src/binaries/smbd \
    -i -s test-smb.conf -d 3 2>&1 | grep -E 'llseek|secrets'
# want: _llseek(...SEEK_SET) = 0  and no PANIC
```

## Helper scripts for flashing / device access

The repo's `tools/` includes ready-made, path-dynamic helpers (they resolve the
repo from their own location, so they work from anywhere):

- **`tools/flash.sh`** — end-to-end flash: checksum → TFTP serve → pull on
  device → `fw-tool -u` → reboot. Defaults: image `release/…_full.bin`,
  device `NVR_IP=192.168.10.4`, root password `NVR_PASSWORD=toor`,
  TFTP port `TFTP_PORT=1069`.
- **`tools/device_ssh.py`** — run any command over SSH with the legacy-crypto
  option set (`python3 tools/device_ssh.py "pidof smbd"`).
- **`tools/tftpd.py`** — minimal RFC 1350 TFTP server; serves `<repo>/tftp_root`
  by default (`python3 tools/tftpd.py [root] [port]`).

or use `tftpd-hpa` as shown in [INSTALL.md](INSTALL.md).
