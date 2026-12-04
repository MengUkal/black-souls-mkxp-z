"""Inspect oddities of the rgss3a index: the offset-0 entry, the index tail and region 2.

usage: python -I tools/archive/bs_inspect.py <Game.rgss3a> <entries.json> <region2.bin>
"""
import json
import struct
import sys
from pathlib import Path

K = 0x000441E4
KB = struct.pack("<I", K)


def main(archive, entries_json):
    """Print the oddities; returns region 2 unmasked with K."""
    data = Path(archive).read_bytes()
    entries = json.loads(Path(entries_json).read_text(encoding="utf-8"))

    odd = [e for e in entries if e["offset"] < 46549 or e["size"] == 0]
    print("odd entries (offset < first-data or size 0):")
    for e in odd:
        print("  ", e)
    srt = sorted(entries, key=lambda e: e["offset"])
    print("first 6 by offset:")
    for e in srt[:6]:
        print(f"   {e['offset']:>#10x} size={e['size']:>9} key={e['key']:#x} {e['name']}")
    print("last 3 by offset:")
    for e in srt[-3:]:
        print(f"   {e['offset']:>#10x} size={e['size']:>9} key={e['key']:#x} {e['name']}")
    big = sorted(entries, key=lambda e: -e["key"])[:5]
    print("largest keys:", [(hex(e["key"]), e["name"]) for e in big])
    print("index-order keys of first 16:", [hex(e["key"]) for e in entries[:16]])
    print("key parity: odd", sum(1 for e in entries if e["key"] & 1), "even",
          sum(1 for e in entries if not e["key"] & 1))
    print("keys >= 0x8000:", [(hex(e["key"]), e["name"]) for e in entries if e["key"] >= 0x8000][:10])

    # raw tail of the entry region
    print("raw 0x89F0..0x8A50:")
    for o in range(0x89F0, 0x8A50, 16):
        print(f"  {o:06X}: {data[o:o + 16].hex(' ')}")

    r2 = data[0x8A3F:0xB5D5]
    print(f"region2 len={len(r2)}")
    print("region2 raw head:")
    for o in range(0, 96, 16):
        print(f"  {o:06X}: {r2[o:o + 16].hex(' ')}")
    dec = bytes(c ^ KB[i % 4] for i, c in enumerate(r2))
    print("region2 XOR K head:")
    for o in range(0, 96, 16):
        print(f"  {o:06X}: {dec[o:o + 16].hex(' ')}  {''.join(chr(c) if 32 <= c < 127 else '.' for c in dec[o:o + 16])}")
    # how many fully-zero 4-byte words in dec / raw
    zr = sum(1 for o in range(0, len(r2), 4) if r2[o:o + 4] == b"\0\0\0\0")
    zd = sum(1 for o in range(0, len(r2), 4) if dec[o:o + 4] == b"\0\0\0\0")
    print(f"zero words: raw={zr} dec={zd} of {len(r2) // 4}")
    print("first bytes of some entries by extension:")
    for ext in ("rvdata2", "png", "jpg", "dat"):
        for e in [x for x in entries if x["name"].lower().endswith(ext)][:3]:
            print(f"  {ext:8s} {e['name'][:50]:50s} key={e['key']:#08x} data={data[e['offset']:e['offset'] + 16].hex(' ')}")
    return dec


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    Path(sys.argv[3]).write_bytes(main(sys.argv[1], sys.argv[2]))
