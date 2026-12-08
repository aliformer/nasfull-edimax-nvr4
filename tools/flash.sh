#!/usr/bin/env bash
# Flash a nasfull firmware image onto the Edimax NVR-4.
#
# Everything is dynamic — the script resolves the repo from its own location,
# so this repository can live anywhere on disk:
#
#     tools/flash.sh                                     # default image + NVR
#     NVR_IP=192.168.10.4 tools/flash.sh                 # explicit device IP
#     IMAGE=release/…_samba.bin tools/flash.sh           # different image
#     NVR_PASSWORD=toor tools/flash.sh                   # root password
#
# Prerequisites: python3 + pexpect, SSH access to the device (see docs/USAGE.md),
# and a firmware image with its checksum listed in release/SHA256SUMS.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# ---- configuration (all overridable via environment) ------------------------
NVR_IP="${NVR_IP:-192.168.10.4}"
NVR_USER="${NVR_USER:-root}"
NVR_PASSWORD="${NVR_PASSWORD:-toor}"
TFTP_PORT="${TFTP_PORT:-1069}"
IMAGE="${IMAGE:-$REPO_DIR/release/NVR-4_firmware_1.0.0.19_nasfull_full.bin}"
TFTP_ROOT="${TFTP_ROOT:-$REPO_DIR/tftp_root}"
REMOTE_TMP="/dev/shm/fw_new.bin"

SSH="python3 $REPO_DIR/tools/device_ssh.py --ip $NVR_IP --user $NVR_USER --password $NVR_PASSWORD --timeout 300"

# ---- 0. sanity checks -------------------------------------------------------
[ -f "$IMAGE" ] || { echo "ERROR: image not found: $IMAGE" >&2; exit 1; }
command -v python3 >/dev/null || { echo "ERROR: python3 required" >&2; exit 1; }
python3 -c "import pexpect" 2>/dev/null || { echo "ERROR: pip install pexpect" >&2; exit 1; }

echo "== verifying image checksum =="
( cd "$(dirname "$IMAGE")" && sha256sum -c "$REPO_DIR/release/SHA256SUMS" ) \
    || { echo "ERROR: checksum mismatch — refusing to flash" >&2; exit 1; }

# ---- 1. serve the image over TFTP -------------------------------------------
mkdir -p "$TFTP_ROOT"
cp -f "$IMAGE" "$TFTP_ROOT/"
FIRMWARE_NAME="$(basename "$IMAGE")"

echo "== starting TFTP server (root=$TFTP_ROOT port=$TFTP_PORT) =="
python3 "$REPO_DIR/tools/tftpd.py" "$TFTP_ROOT" &
TFTPD_PID=$!
trap 'kill $TFTPD_PID 2>/dev/null || true' EXIT
sleep 1

# host IP as seen from the device
HOST_IP="$(ip route get "$NVR_IP" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1); exit}')"
[ -n "$HOST_IP" ] || { echo "ERROR: cannot determine host IP toward $NVR_IP" >&2; exit 1; }
echo "device $NVR_IP  <-  host $HOST_IP"

# ---- 2. pull image onto the device (into RAM) --------------------------------
echo "== pulling image on device =="
$SSH "cd /dev/shm && rm -f fw_new.bin && /bin/busybox tftp -g -r $FIRMWARE_NAME -l $REMOTE_TMP $HOST_IP $TFTP_PORT && md5sum $REMOTE_TMP"
LOCAL_MD5="$(md5sum "$IMAGE" | cut -d' ' -f1)"
echo "expected md5: $LOCAL_MD5 (compare with the device output above)"

# ---- 3. flash mtd2 + reboot ---------------------------------------------------
echo "== flashing (fw-tool -u) — expect: real_size 7159808 =="
$SSH "/sbin/fw-tool -u $REMOTE_TMP"
echo "== rebooting device =="
$SSH "reboot" || true

echo
echo "Done. Wait ~2 min for the device to come back, then verify:"
echo "  $SSH \"pidof smbd nmbd; netstat -tln | grep -E ':(139|445) '\""
echo "  $SSH \"ls -l /etc/config/private/secrets.tdb\"   # 8192 bytes expected"
