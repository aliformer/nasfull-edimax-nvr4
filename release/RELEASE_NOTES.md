# Release notes — nasfull-edimax-nvr4 v1.0.0

**Date:** 2026-12-08 · **Base firmware:** Edimax NVR-4 1.0.0.19 (2012-02-08)

First public release. Full NAS services for the Edimax NVR-4 (NVR400), built on
the stock 1.0.0.19 rootfs with ABI-corrected Samba/UPnP/iTunes binaries.

## Files in this release

| File | Size | sha256 (first 16) |
|---|---|---|
| `NVR-4_firmware_1.0.0.19_nasfull_full.bin` | 7,159,812 B | `2ce7b9fcdd683a45…` |
| `NVR-4_firmware_1.0.0.19_nasfull_samba.bin` | 6,897,668 B | `7821b7bc86d0b14b…` |
| `SHA256SUMS` | — | checksums for both images |

- **full** — Samba (smbd/nmbd/smbpasswd) + mt-daapd (iTunes/DAAP) + ushare (UPnP-AV)
- **samba** — Samba only (media servers omitted from the image)

Both are flashed identically with `fw-tool -u` (see docs/INSTALL.md). Full
checksums in `SHA256SUMS`.

## Included components

- Samba 3.0.20 (smbd 3.0.20, nmbd, smbpasswd) — **stat64 + 64-bit-ABI shims**
- ushare 1.0 — stat64 + `lseek64`/`fseeko64` shims
- mt-daapd — loader-neutralized (no ABI shims required)
- `libiconv.so.2`, `libuniversalchardet.so` (charsets for the Samba config)
- Boot integration: `init/rcS` hook + `/root/script/nasfull.sh`
  (user sync, config generation, service launch, media-server gating via
  `ITUNES_SERVER`/`UPNP_SERVER` in `/nas/conf/setup.conf`)

## Verified on hardware

- Ports 139/445 listening; protocol-level SMB1 negotiation + auth
- Directory listings show true file sizes; 300 KB/2 MB/5 MB/64 KB-boundary
  uploads and downloads byte-exact
- smbpasswd user sync at boot (admin account); add/delete verified
- secrets.tdb (machine SID) created correctly — the operation that panicked
  with stock-adjacent binaries
- ushare:49200 / mt-daapd:3689 listening when enabled
- Two consecutive clean reboots; web UI restore round-trip; zero PANICs

## Known limitations

- SMB1/NT1 only (Samba 3.0.20 predates SMB2). Clients must use
  `vers=1.0`/`-m NT1`; modern Windows needs the SMB1 feature enabled.
- Media servers ship disabled; enable via `/nas/conf/setup.conf`.
- `nasfull.sh` log entries written before the jffs2 `/etc` mount may be lost
  to a shadowed RAM copy (cosmetic).
- No SMB2 support possible without a Samba rebuild for this platform.

## Upgrade / rollback

- Rollback: flash the stock `edimax_img_20120208_1.0.0.19.bin` with `fw-tool -u`.
- Config cleanup: web UI restore with a `backup.tar.gz` taken from the backup
  page; Samba regenerates at next boot.
