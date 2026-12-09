# Release notes — nasfull-edimax-nvr4 v1.1.2

**Date:** 2026-12-10 · **Base firmware:** Edimax NVR-4 1.0.0.19 (2012-02-08)

Tree-view sidebar in nasfile (lazy folder expand) + session-bootstrap fix on page reload.

## What's new

- **nasfile** (`http://<device>/nasfile/`) — modern browser file manager:
  - drag & drop uploads (files *and* folders) with progress bars — no SMB
    client needed for simple transfers
  - **tree-view sidebar** with lazy folder expansion (v1.1.2)
  - browse / download / rename / delete / create folders on `/nas/public`,
    `/volume1`, `/volume2`
  - own login (same credentials as the web UI, validated against the device's
    user store); session-cookie auth on every endpoint incl. the CGI transports
- Transfers deliberately bypass PHP 4.4.7 FastCGI (control requests only):
  uploads/downloads run as per-request CGI processes — immune to the state
  wedging observed on this device's lighttpd/PHP combination
- Path parameters are hex-encoded with an awk decoder (device busybox lacks
  `base64`/`tr`)

## Files in this release

| File | Size | sha256 (first 16) |
|---|---|---|
| `NVR-4_firmware_1.0.0.19_nasfull_full.bin` | 7,168,004 B | `d88ef75ac518eb46…` |
| `NVR-4_firmware_1.0.0.19_nasfull_samba.bin` | 6,909,956 B | `d6217435b610ba45…` |
| `SHA256SUMS` | — | checksums for both images |

Both flashed identically with `fw-tool -u` (docs/INSTALL.md). The **full**
variant includes Samba + mt-daapd + ushare + nasfile; the **samba** variant
includes Samba + nasfile only.

## v1.0.0 features (still included)

- Samba 3.0.20 with stat64 + 64-bit-ABI shims (file serving works, correct
  sizes, byte-exact transfers)
- smbpasswd boot-time user sync; mt-daapd / ushare media servers (disabled by
  default via `ITUNES_SERVER`/`UPNP_SERVER` in `/nas/conf/setup.conf`)

## Verified on hardware

- Flash via `fw-tool -u` (`real_size 7168000`), clean reboot
- nasfile UI served after reboot from the freshly flashed rootfs
- API end-to-end: login/list/mkdir/rename/delete; 8 MB × 6 sequential uploads
  byte-exact (PHP transport); 2 MB and 3 × 2 MB chunk uploads byte-exact via
  CGI; downloads byte-exact on both transports
- SMB1 auth + shares intact after upgrade (in-place, config untouched)

## Known limitations

- `/nas/public` lives on the 62 MB RAM rootfs — test-only, not persistent;
  real storage targets are `/volume1`/`/volume2` (created by the disk wizard)
- HTTP only (no TLS); SMB1/NT1 only; media servers ship disabled
