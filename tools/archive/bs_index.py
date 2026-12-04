"""Parse the index of BLACK SOULS' custom Game.rgss3a.

Layout (reverse engineered):
  0x00  "RGSSAD\0"  ver(1)=3  key0(u32)
  0x0C  u32 ^ K  size of region 1 (entry records)
  0x10  u32 ^ K  size of region 2 (unknown table)
  0x14  u32 ^ K  unknown (41)
  0x18  entries, each:
          nameLen(u32 ^ K)
          name[nameLen], byte i XOR K-bytes[i % 4]
          offset(u32 ^ K)  size(u32 ^ K)  key(u32 ^ K)

usage: python -I tools/archive/bs_index.py <Game.rgss3a> <out.json> [<region2.bin>]
"""
import json
import struct
import sys
from pathlib import Path

K = 0x000441E4
KB = struct.pack("<I", K)


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def unmask_name(b):
    return bytes(c ^ KB[i % 4] for i, c in enumerate(b))


def decode_name(raw):
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp932"), "cp932"


def main(path):
    """Parse the index; returns (entries, region 2 unmasked or None)."""
    data = Path(path).read_bytes()
    assert data[:7] == b"RGSSAD\0", data[:8]
    ver = data[7]
    key0 = u32(data, 8)
    s1 = u32(data, 0x0C) ^ K
    s2 = u32(data, 0x10) ^ K
    s3 = u32(data, 0x14) ^ K
    print(f"version={ver} key0=0x{key0:08X} K=0x{K:08X} "
          f"(key0*9+3=0x{(key0 * 9 + 3) & 0xFFFFFFFF:08X})")
    print(f"region1={s1} region2={s2} extra={s3} "
          f"sum={s1 + s2} first-data=0x{s1 + s2:X}")

    entries = []
    pos = 0x18
    while pos + 4 <= len(data):
        n = u32(data, pos) ^ K
        if n == 0 or n > 512:
            break
        raw_name = unmask_name(data[pos + 4:pos + 4 + n])
        if any(c < 0x20 for c in raw_name):
            break
        name, enc = decode_name(raw_name)
        p = pos + 4 + n
        off = u32(data, p) ^ K
        size = u32(data, p + 4) ^ K
        key = u32(data, p + 8) ^ K
        entries.append({"name": name.replace("\\", "/"), "enc": enc,
                        "offset": off, "size": size, "key": key})
        pos = p + 12
    end = pos
    print(f"entries={len(entries)} index_end=0x{end:X} ({end})  "
          f"0x0C+region1=0x{0x0C + s1:X}  0x18+region1=0x{0x18 + s1:X}")
    print(f"next raw bytes: {data[end:end + 32].hex(' ')}")

    srt = sorted(entries, key=lambda e: e["offset"])
    print(f"first offset=0x{srt[0]['offset']:X} last end=0x{srt[-1]['offset'] + srt[-1]['size']:X} "
          f"file size=0x{len(data):X}")
    overlaps = gaps = 0
    for a, b in zip(srt, srt[1:]):
        d = b["offset"] - (a["offset"] + a["size"])
        if d < 0:
            overlaps += 1
        elif d > 0:
            gaps += 1
            if gaps <= 10:
                print(f"  gap {d:6d} after {a['name']}  before {b['name']}")
    print(f"overlaps={overlaps} gaps={gaps}")
    print(f"max key=0x{max(e['key'] for e in entries):X}")

    exts = {}
    for e in entries:
        ext = e["name"].rsplit(".", 1)[-1].lower() if "." in e["name"] else ""
        exts[ext] = exts.get(ext, 0) + 1
    print("extensions:", dict(sorted(exts.items())))
    tops = {}
    for e in entries:
        t = e["name"].split("/")[0]
        tops[t] = tops.get(t, 0) + 1
    print("top dirs:", tops)
    cp932 = [e["name"] for e in entries if e["enc"] == "cp932"]
    print(f"cp932 names: {len(cp932)} e.g. {cp932[:5]}")
    nonascii = sum(1 for e in entries if any(ord(c) > 127 for c in e["name"]))
    print(f"non-ascii names: {nonascii} e.g. {[e['name'] for e in entries if any(ord(c) > 127 for c in e['name'])][:5]}")
    bad = [e["name"] for e in entries if any(c in e["name"] for c in ':*?"<>|')]
    print(f"names with reserved chars: {bad[:10]}")

    # region 2: the table between the index and the first data block, unmasked with K
    start, stop = 0x0C + s1, min(0x0C + s1 + s2, srt[0]["offset"])
    blob = bytes(c ^ KB[i % 4] for i, c in enumerate(data[start:stop]))
    print(f"region2: 0x{start:X}..0x{stop:X} ({stop - start} bytes)")
    return entries, blob


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    entries, blob = main(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(entries, ensure_ascii=False, indent=0), encoding="utf-8")
    if len(sys.argv) == 4:
        Path(sys.argv[3]).write_bytes(blob)
        print(f"region2 dumped: {len(blob)} bytes")
