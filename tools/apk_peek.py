"""Read-only peek into an APK: entry list, manifest string pool, icon candidates."""
import collections
import struct
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def axml_strings(data):
    """Dump the string pool of a binary XML (chunk type 0x0001)."""
    out = []
    if data[:4] != b"\x03\x00\x08\x00":
        return None
    off = 8
    ctype, hdr_size, size = struct.unpack_from("<HHI", data, off)
    if ctype != 0x0001:
        return out
    count, style_count, flags, str_start, style_start = struct.unpack_from("<IIIII", data, off + 8)
    utf8 = bool(flags & 0x100)
    offsets = struct.unpack_from(f"<{count}I", data, off + 28)
    base = off + str_start
    for o in offsets:
        p = base + o
        if utf8:
            n = data[p]
            p += 2 if n & 0x80 else 1
            if n & 0x80:
                n = ((n & 0x7F) << 8) | data[p - 1]
            s = data[p:p + n].decode("utf-8", "replace")
        else:
            n = struct.unpack_from("<H", data, p)[0]
            p += 2
            if n & 0x8000:
                n2 = struct.unpack_from("<H", data, p)[0]
                n = ((n & 0x7FFF) << 16) | n2
                p += 2
            s = data[p:p + 2 * n].decode("utf-16-le", "replace")
        out.append(s)
    return out


def main(apk):
    z = zipfile.ZipFile(apk)
    infos = z.infolist()
    print(f"entries={len(infos)} compressed={sum(i.compress_size for i in infos) / 1e6:.1f}MB "
          f"uncompressed={sum(i.file_size for i in infos) / 1e6:.1f}MB")
    top = collections.Counter()
    for i in infos:
        parts = i.filename.split("/")
        key = parts[0] if len(parts) == 1 else parts[0] + "/" + (parts[1] if parts[0] == "res" else "")
        top[key] += i.file_size
    for k, v in sorted(top.items()):
        print(f"  {v / 1e6:9.2f}MB  {k}")
    print("--- lib")
    for i in infos:
        if i.filename.startswith("lib/"):
            print(f"  {i.file_size:>10} {i.filename}")
    print("--- assets")
    for i in infos:
        if i.filename.startswith("assets/"):
            print(f"  {i.file_size:>10} {i.filename}")
    print("--- res (non-mipmap drawables listed briefly)")
    for i in infos:
        if i.filename.startswith("res/") and "mipmap" not in i.filename:
            print(f"  {i.file_size:>10} {i.filename}")
    print("--- mipmaps")
    for i in infos:
        if "mipmap" in i.filename:
            print(f"  {i.file_size:>10} {i.filename}")
    print("--- meta-inf / other root files")
    for i in infos:
        if i.filename.startswith("META-INF") or "/" not in i.filename:
            print(f"  {i.file_size:>10} {i.filename}")
    man = z.read("AndroidManifest.xml")
    print(f"--- AndroidManifest.xml {len(man)} bytes")
    for n, s in enumerate(axml_strings(man) or []):
        print(f"  [{n}] {s!r}")
    for name in ("assets/mkxp.json", "mkxp.json"):
        if name in z.namelist():
            print(f"--- {name}")
            print(z.read(name).decode("utf-8", "replace")[:3000])


if __name__ == "__main__":
    main(sys.argv[1])
