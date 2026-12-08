# Troubleshooting

Every issue encountered while building/running this mod, with the fix. Grouped by
symptom.

---

## SSH

### `Unable to negotiate ... no matching key exchange method found. Their offer: diffie-hellman-group1-sha1`
The device's sshd is ancient; your OpenSSH client refuses the legacy KEX by default.
Use the option set from [USAGE.md](USAGE.md#ssh-access) or the `Host nvr` ssh-config
alias:

```
KexAlgorithms +diffie-hellman-group1-sha1
HostKeyAlgorithms +ssh-rsa
Ciphers +aes128-cbc,3des-cbc,aes256-cbc
MACs +hmac-sha1
```

### `Permission denied, please try again.` on SSH
The current root password isn't `toor` — this happens after restoring a stock
config backup (the backup contains the *previous owner's* password hash). Fix via
the web UI restore mechanism: build a config backup containing a known shadow
entry (see [INSTALL.md](INSTALL.md#rollback--cleanup) and the restore flow in
[TECHNICAL.md](TECHNICAL.md)). Web UI stays reachable with `admin`/`1234` even
when SSH is locked out.

### SSH hangs after a config restore
The restore's `network_service_action("stop")` restarts services and the device
may reboot. Wait ~2 minutes; if the web UI answers but SSH still refuses, reboot
the device (web UI → system, or power-cycle).

---

## SMB connectivity

### Client fails immediately with `EOF` / `NT_STATUS_CONNECTION_DISCONNECTED`
The server speaks **SMB1 only** (Samba 3.0.20). Your client defaulted to SMB2/3
and the negotiation died. Add `-m NT1` (smbclient) or `vers=1.0` (mount.cifs).

### `lp_load_ex: Max protocol NT1 is less than min protocol SMB2_02.`
Your *client* refuses to speak SMB1 (its own minimum is SMB2). Override:

```bash
--option='client min protocol=NT1' --option='client max protocol=NT1'
```

or put `client min protocol = NT1` + `client max protocol = NT1` in the
`[global]` section of your own `/etc/samba/smb.conf`.

### `Server requested LANMAN password (share-level security) but 'client lanman auth = no'`
Another client-side policy. Allow it:

```bash
--option='client lanman auth=yes' --option='client ntlmv2 auth=no'
```

(The server's share-level security (`security = share`) wants LANMAN-style auth.)

### `NT_STATUS_BAD_NETWORK_NAME` when connecting to `volume1`
The share doesn't exist — **no disks installed / web wizard not run yet**. Only
`IPC$`/`ADMIN$` exist until the storage setup creates `volume1`/`volume2`. This
is expected on a fresh flash; do the disk setup first.

### `mount error(22)` / `Operation not permitted` with `vers=1.0`
Your kernel's cifs module may have legacy SMB1 disabled. Check:

```bash
zgrep CONFIG_CIFS_ALLOW_INSECURE_LEGACY /proc/config.gz   # want =y
```

Ubuntu/Debian generic kernels ship with it enabled. If not, use a client host
whose kernel supports SMB1, or a userspace SMB1 client.

### `STATUS_ACCESS_DENIED` from smbclient to a guest share
Use the share's configured access level. Web-managed users (`admin`) always
authenticate with the web password; guest shares allow `nobody`/empty password.

---

## Samba service problems on the device

### `PANIC: Could not generate a machine SID` (+ `Failed to open .../secrets.tdb`)
This is the classic symptom of the **unpatched binaries** (64-bit ABI mismatch →
`_llseek` returns EINVAL → TDB creation fails). Confirm you're running the
patched binaries (md5 in `release/SHA256SUMS.binaries`) and that
`/etc/config/private` exists — `nasfull.sh` creates it at every boot.

### `tdb_mmap failed for size NNN (Invalid argument)` warnings in the log
Benign. TDB falls back to read/write access instead of mmap; functionality is
unaffected. (Seen under qemu-user in particular.)

### `account_policy_get: tdb_fetch_uint32 failed for field 10`
Benign Samba 3.0 behavior when the policy table lacks that field; it returns 0.

### `User nobody in passdb, but getpwnam() fails!`
Seen **only under qemu-user testing**: the guest NSS stack can't read host
`/etc/passwd` properly. Not an on-device issue — the device's `/etc/passwd` has
`nobody` (uid 99).

### smbd aborts on config load with charset errors under qemu
`loadlocale.c: Assertion ... failed` is a **qemu-user + locale environment
artifact**. Run tests with `LC_ALL=C LANG=C`.

### `/var/log/nasfull.log` missing this boot's entries
`nasfull.sh` starts logging ~30 s into boot; writes that happen before the jffs2
`/etc` mounts can land in a shadowed RAM copy. Cosmetic. Check actual state with
`pidof smbd nmbd; netstat -tln | grep -E ':(139|445) '`.

---

## Flashing

### `fw-tool -u` says nothing / wrong size
Confirm the image is intact first (`sha256sum -c SHA256SUMS` on your host) and
that the transfer completed (`md5sum` on device matches). Expected success line:

```
Copied ... bytes from /dev/shm/fw_new.bin to address 0x00000000 in flash; real_size 7159808
```

### "Restored config but device behaves oddly / no reboot"
The web restore (`function.php`, `opt=5`) extracts the uploaded tar to `/tmp` and
copies `/tmp/etc/*` into `/etc`. If the upload is a **plain tar named `.tar.gz`**
(a classic mistake — `tarfile` writes uncompressed tars by default), the device's
`tar -xvzf` fails silently and nothing changes. Re-export the archive with real
gzip compression.

### Device won't boot after flash
The rootfs (mtd2) is written but the bootloader/kernel (mtd0/mtd1) are untouched,
so recovery is straightforward: re-flash the stock
`edimax_img_20120208_1.0.0.19.bin` with `fw-tool -u` (you still need a root
shell; if SSH is broken, use serial console or re-flash from a running session).

---

## Building / testing

### Rebuilt image differs from the release
The build is deterministic (same inputs → identical sha256). If it differs, you
either have different `src/binaries/*` (check md5s) or a different stock payload
in `src/stock/`.

### qemu-user exits silently (rc=1, no output)
The target binary lacks the executable bit (`chmod +x`) — qemu exits quietly.

### `GLIBC_2.x not found (required by ...)` when loading a binary
The binary still carries `DT_VERNEED` references the device glibc doesn't
define. Re-run the version neutralization (`tools/patch_interp.py` handles the
interpreter; verdef stripping is described in [TECHNICAL.md](TECHNICAL.md)).

---

## Quick diagnosis recipe

```sh
ssh nvr
pidof smbd nmbd                       # 2-3 PIDs expected (smbd forks)
netstat -tln | grep -E ':(139|445) '  # 2 lines expected
ls -l /etc/config/private/secrets.tdb # 8192 bytes expected
tail -20 /var/log/smbd.log            # PANIC grep
grep 'nasfull mod' /var/log/nasfull.log
md5sum /nasfull/smbd /nasfull/nmbd    # compare with SHA256SUMS.binaries
```
