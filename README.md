# nasfull-edimax-nvr4

**Full NAS services (Samba, iTunes/DAAP, UPnP-AV) for the Edimax NVR-4 (NVR400).**

This project repacks the official Edimax NVR-4 firmware `1.0.0.19` with a "nasfull"
mod that enables complete NAS functionality: file sharing via Samba, an iTunes/DAAP
media server (mt-daapd), and a UPnP-AV media server (ushare) — all booted automatically
from the stock firmware.

The stock firmware's Samba could not actually run on this device: the injected NAS
binaries were built with Edimax's **GCC 3.4.4 OABI** toolchain, while the device's
kernel and glibc 2.8 are **EABI**. Two fundamental ABI incompatibilities made every
Samba binary crash (or silently corrupt data). This project fixes that by patching
the shipped binaries with hand-written **code-cave shims** that convert the calling
conventions at runtime — no source rebuild required.

> ⚠️ **Disclaimer** — This modifies embedded device firmware. Flashing is done with
> the device's own `fw-tool` and leaves the bootloader (mtd0) and kernel (mtd1)
> untouched, but you do this at your own risk. Tested on Edimax NVR-4 / NVR400
> firmware 1.0.0.19.

---

## What you get

| Service | Details |
|---|---|
| **Modern web UI** | stock pages restyled (scripts/ping.css) + text tab nav & breadcrumb replacing the GIF header (top.php), v1.3.0 |
| **nasfile file manager** | `/nasfile/` — drag & drop, tree view, chunked uploads (v1.1.0+) |
| **Samba 3.0.20** (smbd/nmbd) | Ports 139/445, guest + user shares, web-UI managed (`confrenew.php` regeneration), correct file sizes and byte-exact transfers |
| **smbpasswd** | Boot-time sync of web-UI users (`/nas/conf/user.conf`) into the Samba account database |
| **mt-daapd** (iTunes/DAAP) | Port 3689, serves `/volume1` audio to iTunes/Rhythmbox |
| **ushare** (UPnP-AV) | Port 49200, serves `/volume1`,`/volume2` to DLNA renderers |

Media servers are installed but **disabled by default** (`ITUNES_SERVER=no`,
`UPNP_SERVER=no` in `/nas/conf/setup.conf`); flip to `yes` to enable.

Ready-made firmware images are in [`release/`](release/) — including checksums and
[release notes](release/RELEASE_NOTES.md).

## Quick start

1. Download `release/NVR-4_firmware_1.0.0.19_nasfull_full.bin`
2. Follow [`docs/INSTALL.md`](docs/INSTALL.md) to flash (TFTP + `fw-tool -u`, ~5 min)
3. Install SATA disks, run the web wizard (`http://<device-ip>`, `admin`/`1234`)
4. Mount from CasaOS/any client — see [`docs/USAGE.md`](docs/USAGE.md)

## Documentation

| Document | Contents |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | Prerequisites, flashing, post-flash verification, config restore |
| [docs/USAGE.md](docs/USAGE.md) | SSH access (legacy crypto), shares, CasaOS mounting, media servers, boot sequence |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Every failure encountered and its fix (SMB EOF, SSH key-exchange, panics, …) |
| [docs/TECHNICAL.md](docs/TECHNICAL.md) | The full OABI/EABI story: crash analysis, stat64 layout, code-cave shims |
| [docs/screenshots/](docs/screenshots/) | Before/after UI captures (stock vs. modernized) |
| [docs/BUILDING.md](docs/BUILDING.md) | Rebuilding the firmware from source, using the binary patchers |

## Repository layout

```
nasfull-edimax-nvr4/
├── README.md                 ← you are here
├── docs/                     ← guides, troubleshooting, technical deep-dive
├── release/                  ← ready-to-flash firmware images + SHA256SUMS
│   ├── NVR-4_firmware_1.0.0.19_nasfull_full.bin    (Samba + media servers)
│   └── NVR-4_firmware_1.0.0.19_nasfull_samba.bin   (Samba only)
├── src/
│   ├── build.py              ← firmware repacker (stock payload → nasfull image)
│   ├── nasfull.sh            ← boot script installed at /root/script/nasfull.sh
│   ├── nasfull_fallback_smb.conf
│   ├── binaries/             ← the patched ARM binaries embedded in the image
│   └── stock/                ← stock 1.0.0.19 payload (build input)
└── tools/                    ← binary patchers + flashing/SSH helpers (all path-dynamic)
    ├── patch_interp.py       ← loader/interpreter fix (reference)
    ├── patch_stat.py         ← stat64 shim patcher
    ├── patch_l64.py          ← 64-bit ABI shim patcher
    ├── flash.sh              ← one-command flash (NVR_IP=192.168.10.4 by default)
    ├── device_ssh.py         ← run commands on the device (legacy-crypto SSH)
    └── tftpd.py              ← minimal TFTP server (serves <repo>/tftp_root)
```

All helper scripts resolve their paths **relative to the repo itself**, so the
repository can live anywhere; the NVR's IP (`192.168.10.4`) is the built-in
default and can be overridden with `NVR_IP=…`.

## How it works (30-second version)

The device's stock-adjacent NAS binaries are OABI-built but run on an EABI system:

1. **`struct stat64`** — the EABI kernel writes a 104-byte aligned struct into the
   binaries' 96-byte packed buffers → stack corruption crash + all files appearing
   as 0 bytes. Fixed by routing `__xstat64`/`__lxstat64`/`__fxstat64` PLT stubs into
   a shim that makes the raw syscall into a private frame and converts
   aligned→packed before returning.
2. **64-bit arguments** — OABI passes 64-bit args in consecutive registers; EABI
   glibc expects even-aligned pairs plus stack words. `lseek64`, `pread64`,
   `pwrite64`, `ftruncate64`, `fseeko64` were all scrambled (→ `secrets.tdb` /
   machine-SID panic). Fixed by shims that rearrange the arguments and call the
   **real glibc function through its GOT slot**, so glibc itself handles the kernel
   syscall convention and errno.

Full details in [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Credits / context

- Stock firmware: Edimax NVR-4 1.0.0.19 (`edimax_img_20120208_1.0.0.19.bin`)
- Samba/ushare/mt-daapd binaries originate from the sibling Edimax NS-2502 NAS
  firmware (GCC 3.4.4 OABI, glibc 2.3.2) — retargeted to the NVR-4's glibc 2.8 EABI
  runtime by this project's patchers
- Analysis performed with capstone/keystone (Python), qemu-user 8.2.2, and the
  device's own `fw-tool`
