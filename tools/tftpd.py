#!/usr/bin/env python3
"""Minimal RFC 1350 TFTP server (read requests only) for NVR-4 flashing.

The TFTP root directory is dynamic — it is resolved from the script's own
location by default (``<repo>/tftp_root``), so the repo can live anywhere:

    tools/tftpd.py                    # serves <repo>/tftp_root on :1069
    tools/tftpd.py /some/other/root   # explicit root
    TFTP_PORT=69 tools/tftpd.py       # different port

Only RRQ is needed: the device *pulls* the firmware from us (tftp -g).
"""
import os
import socket
import sys

DEFAULT_PORT = int(os.environ.get("TFTP_PORT", "1069"))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ROOT = os.path.join(REPO_DIR, "tftp_root")

BLK = 512


def send_err(s, addr, msg):
    try:
        s.sendto(b"\x00\x05\x00\x00" + msg + b"\x00", addr)
    except OSError:
        pass


def serve(root, port):
    os.makedirs(root, exist_ok=True)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", port))
    print(f"TFTP root: {root}\nlistening on udp/{port}", flush=True)
    while True:
        data, addr = s.recvfrom(65536)
        try:
            handle(s, data, addr, root)
        except Exception as e:  # keep the server alive on any per-request error
            print(f"[{addr[0]}] error: {e}", flush=True)
            send_err(s, addr, str(e).encode()[:400])


def handle(s, data, addr, root):
    if len(data) < 4 or data[0:2] != b"\x00\x01":  # RRQ only
        send_err(s, addr, b"only read requests supported")
        return
    fname = data[2:].split(b"\x00")[0].decode(errors="replace")
    path = os.path.join(root, os.path.normpath(fname).lstrip("/"))
    try:
        payload = open(path, "rb").read()
    except OSError as e:
        send_err(s, addr, f"cannot open {fname}: {e}".encode()[:400])
        return
    blk = 1
    while True:
        chunk = payload[(blk - 1) * BLK:blk * BLK]
        pkt = b"\x00\x03" + blk.to_bytes(2, "big") + chunk
        for _ in range(10):  # retransmit until acked
            s.sendto(pkt, addr)
            r, _ = s.recvfrom(4096)
            if r[0:2] == b"\x00\x04" and int.from_bytes(r[2:4], "big") == blk:
                break
        else:
            raise RuntimeError("no ACK from client")
        if len(chunk) < BLK:
            print(f"[{addr[0]}] sent {fname} ({len(payload)} bytes)", flush=True)
            return
        blk += 1


if __name__ == "__main__":
    root = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROOT
    port = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_PORT
    serve(root, port)
