#!/usr/bin/env python3
"""Run a command on the NVR-4 over SSH (legacy crypto, pexpect-driven).

Paths and addresses are dynamic:
  - NVR IP defaults to 192.168.10.4, override with NVR_IP env or --ip
  - works from any directory; nothing here depends on absolute locations

Usage:
  tools/device_ssh.py "md5sum /nasfull/smbd"
  NVR_IP=192.168.10.5 tools/device_ssh.py "pidof smbd"
  tools/device_ssh.py --ip 192.168.10.4 --password root "reboot"

Requires: pip install pexpect
"""
import argparse
import os

try:
    import pexpect
except ImportError:
    raise SystemExit("pip install pexpect")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", help="shell command to run on the device")
    ap.add_argument("--ip", default=os.environ.get("NVR_IP", "192.168.10.4"))
    ap.add_argument("--user", default=os.environ.get("NVR_USER", "root"))
    ap.add_argument("--password", default=os.environ.get("NVR_PASSWORD", "toor"))
    ap.add_argument("--timeout", type=int,
                    default=int(os.environ.get("NVR_SSH_TIMEOUT", "120")))
    args = ap.parse_args()

    cmd = ("ssh -oKexAlgorithms=+diffie-hellman-group1-sha1 "
           "-oHostKeyAlgorithms=+ssh-rsa "
           "-oCiphers=+aes128-cbc,3des-cbc,aes256-cbc "
           "-oMACs=+hmac-sha1 -oPubkeyAcceptedKeyTypes=+ssh-rsa "
           "-oStrictHostKeyChecking=no -oUserKnownHostsFile=/dev/null "
           f"{args.user}@{args.ip} {args.command!r}")

    c = pexpect.spawn("/bin/bash", ["-c", cmd], encoding="utf-8",
                      timeout=args.timeout)
    i = c.expect(["password:", pexpect.TIMEOUT, pexpect.EOF], timeout=30)
    if i == 0:
        c.sendline(args.password)
        c.expect(pexpect.EOF, timeout=args.timeout)
    out = c.before.strip()
    rc = c.exitstatus if c.exitstatus is not None else 1
    if out:
        print(out)
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
