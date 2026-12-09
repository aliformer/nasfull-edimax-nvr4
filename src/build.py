#!/usr/bin/env python3
"""Repack Edimax NVR-4 firmware with full NAS services (nasfull mod).

Run from the repository (src/build.py). Stock firmware payload is read from
src/stock/ (override with NASFULL_STOCK_TAR / NASFULL_STOCK_BIN env vars);
output goes to ../release/ (override with NASFULL_OUT_DIR).

Image format (verified):
  0x000-0x07F : 128-byte header (kept byte-identical)
  0x080-end   : LZMA-alone stream (lc=3 lp=0 pb=2, dict=32MiB, size=unknown)
                -> POSIX tar = root filesystem
"""
import io, lzma, os, struct, sys, tarfile, hashlib, zlib

BASE = os.path.dirname(os.path.abspath(__file__))
ORIG_TAR = os.environ.get("NASFULL_STOCK_TAR", os.path.join(BASE, "stock", "fw_payload.bin"))
ORIG_BIN = os.environ.get("NASFULL_STOCK_BIN", os.path.join(BASE, "stock", "edimax_img_20120208_1.0.0.19.bin"))
OUTDIR = os.environ.get("NASFULL_OUT_DIR", os.path.join(BASE, "..", "release"))

RC_HOOK = """# === nasfull mod: Samba + media services ===
/root/script/nasfull.sh 2>/dev/null &
"""

# modern UI skin appended to the stock stylesheet (all web pages import it)
MODERN_UI = open(os.path.join(BASE, "webapp", "modern_ui.css"), "rb").read()


def patch_rcs(text: str) -> str:
    assert text.rstrip().endswith("/etc/rc"), "unexpected rcS tail"
    idx = text.rfind("/etc/rc")
    return text[:idx] + RC_HOOK + text[idx:]


def build(variant: str, include_media: bool):
    # rcS must be pre-read: streaming extraction can't seek backwards
    with tarfile.open(ORIG_TAR) as tf:
        rcs_text = tf.extractfile("./init/rcS").read().decode("utf-8", "replace")
    patched_rcs = patch_rcs(rcs_text).encode()

    out_tar = io.BytesIO()
    src = tarfile.open(ORIG_TAR, "r|")
    dst = tarfile.open(fileobj=out_tar, mode="w", format=tarfile.GNU_FORMAT)

    n_copied = n_nodes = 0
    for member in src:
        m = tarfile.TarInfo(member.name)
        m.uid, m.gid, m.uname, m.gname = member.uid, member.gid, member.uname, member.gname
        m.mode, m.mtime = member.mode, member.mtime
        m.type = member.type
        m.linkname = member.linkname
        m.devmajor, m.devminor = member.devmajor, member.devminor
        if member.isfile():
            data = src.extractfile(member).read()
            if member.name == "./usr/webroot/scripts/ping.css":
                data = data + b"\n" + MODERN_UI   # modern UI skin
            elif member.name == "./usr/webroot/top.php":
                data = open(os.path.join(BASE, "webapp", "top.php"), "rb").read()  # text nav
            m.size = len(data)
            dst.addfile(m, io.BytesIO(data))
        else:
            dst.addfile(m)  # dirs, symlinks, device nodes (no payload)
            if member.ischr() or member.isblk():
                n_nodes += 1
        n_copied += 1

        if member.name == "./init/rcS":
            p = tarfile.TarInfo("./init/rcS")
            p.uid, p.gid, p.uname, p.gname = 1002, 1003, "1002", "1003"
            p.mode = 0o755
            p.mtime = member.mtime
            p.size = len(patched_rcs)
            dst.addfile(p, io.BytesIO(patched_rcs))
            n_copied += 1

    src.close()

    def add_file(tar, name, path, mode=0o755, uid=0, gid=0):
        data = open(path, "rb").read()
        t = tarfile.TarInfo(name)
        t.uid, t.gid, t.uname, t.gname = uid, gid, str(uid), str(gid)
        t.mode, t.size = mode, len(data)
        tar.addfile(t, io.BytesIO(data))

    # startup script
    script = open(os.path.join(BASE, "nasfull.sh"), "rb").read()
    if not include_media:
        # samba-only variant: drop the media server sections
        s = script.decode()
        s = s.split("# --- iTunes / DAAP media server (mt-daapd) ---")[0] + "=== nasfull mod done $(date) ===\"\n"
        script = s.encode()
    t = tarfile.TarInfo("./root/script/nasfull.sh")
    t.uid, t.gid, t.uname, t.gname = 0, 0, "0", "0"
    t.mode, t.size = 0o755, len(script)
    dst.addfile(t, io.BytesIO(script))

    # bundled files
    add_file(dst, "./nasfull/smbd", os.path.join(BASE, "binaries", "smbd"))
    add_file(dst, "./nasfull/nmbd", os.path.join(BASE, "binaries", "nmbd"))
    add_file(dst, "./nasfull/libiconv.so.2", os.path.join(BASE, "binaries", "libiconv.so.2"), 0o644)
    add_file(dst, "./nasfull/smbpasswd", os.path.join(BASE, "binaries", "smbpasswd"))
    add_file(dst, "./nasfull/smb.conf", os.path.join(BASE, "nasfull_fallback_smb.conf"), 0o644)
    if include_media:
        add_file(dst, "./nasfull/mt-daapd", os.path.join(BASE, "binaries", "mt-daapd"))
        add_file(dst, "./nasfull/ushare", os.path.join(BASE, "binaries", "ushare"))
        add_file(dst, "./nasfull/libuniversalchardet.so", os.path.join(BASE, "binaries", "libuniversalchardet.so"), 0o644)
        add_file(dst, "./nasfull/mt-daapd-admin-root/index.html", os.path.join(BASE, "binaries", "mt-daapd-admin-root", "index.html"), 0o644)

    # nasfile web file manager -> /usr/webroot/nasfile (served by lighttpd)
    webdir = os.path.join(BASE, "webapp", "nasfile")
    for fn, mode in [("index.php", 0o644), ("api.php", 0o644),
                     ("up.cgi", 0o755), ("dl.cgi", 0o755), ("hexdec.awk", 0o644)]:
        add_file(dst, "./usr/webroot/nasfile/" + fn, os.path.join(webdir, fn), mode)

    dst.close()
    tar_data = out_tar.getvalue()

    # LZMA-alone, matching the stock stream parameters exactly
    filters = [{"id": lzma.FILTER_LZMA1, "preset": 9, "dict_size": 1 << 25, "lc": 3, "lp": 0, "pb": 2}]
    comp = lzma.LZMACompressor(format=lzma.FORMAT_ALONE, filters=filters)
    payload = comp.compress(tar_data) + comp.flush()
    assert payload[:5] == b"]\x00\x00\x00\x02", payload[:5].hex()
    assert payload[5:13] == b"\xff" * 8, payload[5:13].hex()  # unknown-size field, same as stock

    header = bytearray(open(ORIG_BIN, "rb").read(128))
    # header[0:4] = real_size S = round_up(128 + stream_len, 4096)
    # (fw-tool -u copies S bytes from file offset 0 into mtdblock2)
    S = (128 + len(payload) + 4095) & ~4095
    struct.pack_into("<I", header, 0, S)
    img = bytes(header) + payload
    img = img + b"\x00" * (S - len(img))
    # Stock trailer: zero-pad to S, then CRC32 LE at offset S (file total = S+4);
    # CRC covers everything except the final 4-byte CRC field itself.
    # (verified: stock file S=0x54A000, CRC=0xbba6da6e; fw-tool -s => CRC32 CHECK OK)
    img = img + struct.pack("<I", zlib.crc32(img) & 0xFFFFFFFF)

    os.makedirs(OUTDIR, exist_ok=True)
    name = f"NVR-4_firmware_1.0.0.19_nasfull_{'full' if include_media else 'samba'}.bin"
    out_path = os.path.join(OUTDIR, name)
    open(out_path, "wb").write(img)

    # roundtrip verification
    assert len(img) == S + 4, (len(img), S)
    assert int.from_bytes(img[:4], "little") == S, "header S mismatch"
    assert struct.unpack_from("<I", img, S)[0] == (zlib.crc32(img[:-4]) & 0xFFFFFFFF), "CRC self-check"
    assert S <= 0xBA0000, f"S={S:#x} exceeds mtd2 partition size 0xBA0000"
    d = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)
    rt = d.decompress(img[128:])
    assert rt == tar_data, "roundtrip mismatch"
    names = {m.name for m in tarfile.open(fileobj=io.BytesIO(rt))}
    for req in ["./nasfull/smbd", "./nasfull/nmbd", "./root/script/nasfull.sh", "./init/rcS",
                "./bin/busybox", "./usr/webroot/nasfile/index.php", "./usr/webroot/nasfile/up.cgi"]:
        assert req in names, f"missing {req}"
    if include_media:
        for req in ["./nasfull/mt-daapd", "./nasfull/ushare"]:
            assert req in names, f"missing {req}"

    print(f"[{variant}] tar: {len(tar_data):,} bytes ({n_copied} entries, {n_nodes} device nodes) | "
          f"bin: {len(img):,} bytes | sha256 {hashlib.sha256(img).hexdigest()}")
    print(f"      -> {out_path}")


if __name__ == "__main__":
    build("full", True)
    build("samba", False)
