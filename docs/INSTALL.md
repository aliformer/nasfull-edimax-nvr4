# Installation & Flashing Guide

Complete procedure to flash the nasfull firmware onto an Edimax NVR-4 (NVR400)
running firmware 1.0.0.19. Total time: ~10 minutes.

---

## 0. Prerequisites

- Edimax NVR-4 (NVR400) on firmware **1.0.0.19**, powered on and reachable on your LAN
- A Linux host on the same network with:
  - `python3` (3.8+) — only needed if you build the image yourself
  - `pexpect` (`pip install pexpect`) — for scripted SSH
  - Any TFTP server (`tftpd-hpa`, or the minimal `tftpd.py` pattern in
    [docs/BUILDING.md](BUILDING.md)) — UDP port reachable from the device
- Web-UI credentials: `admin` / `1234` (stock)
- The firmware image from [`release/`](../release/) — **verify the checksum**:

  ```bash
  sha256sum -c release/SHA256SUMS
  ```

> **Why flashing is safe here:** only **mtd2 (Ramdisk/rootfs)** is written. The
> bootloader (mtd0, U-Boot) and kernel (mtd1) partitions are untouched, so a bad
> rootfs still boots; you can re-flash or re-run this whole procedure at any time.
> The stock layout and image format are preserved byte-exactly.

---

## 1. One-command flash (recommended)

The repo ships a helper that does all the steps below (checksum → TFTP → push →
`fw-tool -u` → reboot). Paths are resolved relative to the repo, so it works from
anywhere; the device IP defaults to **192.168.10.4**:

```bash
pip install pexpect
tools/flash.sh                          # default image, NVR at 192.168.10.4
NVR_IP=192.168.10.5 tools/flash.sh      # different device
IMAGE=release/NVR-4_firmware_1.0.0.19_nasfull_samba.bin tools/flash.sh
NVR_PASSWORD=toor tools/flash.sh        # root password override
```

Or run the steps manually:

## 1b. Manual: serve the image over TFTP

Start a TFTP server on your host (port 1069 in these examples; any free UDP port
works) with the firmware file in its root directory:

```bash
# example with tftpd-hpa (add -R/-r to remap port):
sudo in.tftpd --listen --port 1069 --foreground \
    --address 0.0.0.0:1069 -s /path/to/tftp_root &
```

Your host IP is referenced below as `<HOST-IP>`.

## 2. Push the image to the device

Get a root shell on the device (see [docs/USAGE.md](USAGE.md#ssh-access) for SSH
options) and fetch the image into RAM (`/dev/shm` — the rootfs itself is RAM-backed
and the image is ~7 MB, well within RAM limits):

```sh
cd /dev/shm
/bin/busybox tftp -g -r NVR-4_firmware_1.0.0.19_nasfull_full.bin -l /dev/shm/fw_new.bin <HOST-IP> 1069
md5sum /dev/shm/fw_new.bin        # must match the SHA256SUMS entry
```

## 3. Flash mtd2

On the device shell:

```sh
/sbin/fw-tool -u /dev/shm/fw_new.bin
```

Expected output:

```
Copied 16515072 bytes from /dev/shm/fw_new.bin to address 0x00000000 in flash; real_size 7159808
```

`real_size 7159808` confirms the tool validated the image header (the firmware's
own CRC check) and wrote exactly the image payload.

## 4. Reboot

```sh
reboot
```

The device takes ~2 minutes to come back (ping / web UI are the quickest
indicators). Wait for it before the next step.

## 5. Post-flash verification

SSH back in and check:

```sh
# boot script ran?
tail /var/log/nasfull.log          # look for "=== nasfull mod done ==="

# Samba running and listening?
pidof smbd nmbd
netstat -tln | grep -E ':(139|445) '

# machine account database created (proves the lseek64 shim works)?
ls -l /etc/config/private/secrets.tdb   # should be 8192 bytes, not 0

# patched binaries in place?
md5sum /nasfull/smbd               # see release/SHA256SUMS.binaries
```

From your host, smoke-test SMB:

```bash
smbclient -L //<DEVICE-IP> -U admin%1234 -m NT1 \
  --option='client min protocol=NT1' --option='client max protocol=NT1' \
  --option='client lanman auth=yes' --option='client ntlmv2 auth=no'
# should list IPC$ and ADMIN$ (file shares appear after disk setup)
```

Web UI: `http://<DEVICE-IP>` must load (HTTP 200).

---

## 6. First NAS setup (disks)

1. Install SATA disks (the device supports internal SATA; drives show up as `/dev/sd*`)
2. Open the web wizard (`http://<DEVICE-IP>`, `admin`/`1234`) and complete the
   storage setup — this creates the RAID volumes and the **`volume1` / `volume2`**
   shares (`/etc` moves to the RAID array `md0` automatically)
3. Confirm shares appear:

   ```bash
   smbclient -L //<DEVICE-IP> -U admin%1234 -m NT1 \
     --option='client min protocol=NT1' --option='client max protocol=NT1' \
     --option='client lanman auth=yes' --option='client ntlmv2 auth=no'
   ```

---

## 7. Enable the media servers (optional)

SSH in and set the flags in the NAS config, then reboot:

```sh
sed -i 's/ITUNES_SERVER=no/ITUNES_SERVER=yes/' /nas/conf/setup.conf
sed -i 's/UPNP_SERVER=no/UPNP_SERVER=yes/' /nas/conf/setup.conf
reboot
```

After reboot: iTunes/DAAP on port **3689**, UPnP-AV on port **49200**.

---

## Rollback / cleanup

The nasfull boot script only **adds** services; it restores nothing destructive.
To return the device configuration (`/etc`) to its pristine state, use the web UI's
**System → backup/restore** page and upload a previously downloaded config backup
(`backup.tar.gz`). Samba is re-created at the next boot from the device's own
configuration (`confrenew.php`), so the restore is safe.

To revert completely to stock: flash the original
`edimax_img_20120208_1.0.0.19.bin` the same way (`fw-tool -u`).
