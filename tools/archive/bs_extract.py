"""Extract every entry of BLACK SOULS' custom Game.rgss3a into loose files.

Index: custom (see bs_index.py).  Data: standard RGSSAD v3 stream:
each 4-byte block is XORed with the little-endian key word, then key = key*7+3.

usage: python -I tools/archive/bs_extract.py <Game.rgss3a> <entries.json> <output folder>

Superseded by tools/bs_unpack.py: the names of this index are shifted by one
entry against the data, so the files come out under the wrong names.  Kept for
reference only.  Entry names are taken from the index, so every file is written
to a path that is checked to lie inside the output folder first.
"""
import json
import struct
import sys
from pathlib import Path

PNG_SIG = b"\x89PNG\r\n\x1a\n"
PNG_END = b"IEND\xaeB`\x82"


def entry_path(root, name):
    """Path of entry `name` under the folder `root`, which it must not leave."""
    root = Path(root).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise SystemExit(f"entry would be written outside the output folder, refusing: {name}")
    return path


def decrypt(buf, key):
    n = len(buf)
    out = bytearray(n)
    k = key
    for o in range(0, n - 3, 4):
        struct.pack_into("<I", out, o, struct.unpack_from("<I", buf, o)[0] ^ k)
        k = (k * 7 + 3) & 0xFFFFFFFF
    rest = n & 3
    if rest:
        kb = struct.pack("<I", k)
        o = n - rest
        for i in range(rest):
            out[o + i] = buf[o + i] ^ kb[i]
    return bytes(out), k


def check(name, plain, size):
    low = name.lower()
    if low.endswith(".png"):
        return plain.startswith(PNG_SIG) and plain.endswith(PNG_END)
    if low.endswith((".jpg", ".jpeg")):
        return plain.startswith(b"\xff\xd8\xff") and plain.endswith(b"\xff\xd9")
    if low.endswith(".rvdata2"):
        return plain[:2] == b"\x04\x08"
    return True


def main(archive, entries_json, out_dir):
    data = Path(archive).read_bytes()
    entries = json.loads(Path(entries_json).read_text(encoding="utf-8"))
    ok = bad = skipped = 0
    total = 0
    fails = []
    for e in entries:
        if e["offset"] < 12:
            skipped += 1
            print(f"skip (not stored): {e}")
            continue
        raw = data[e["offset"]:e["offset"] + e["size"]]
        plain, _ = decrypt(raw, e["key"])
        path = entry_path(out_dir, e["name"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(plain)
        total += len(plain)
        if check(e["name"], plain, e["size"]):
            ok += 1
        else:
            bad += 1
            fails.append((e["name"], e["key"], plain[:16].hex(" ")))
    print(f"extracted ok={ok} bad={bad} skipped={skipped} bytes={total}")
    for name, key, head in fails:
        tail = entry_path(out_dir, name).read_bytes()[-16:]
        print(f"  BAD {name} key={key:#x} head={head} tail={tail.hex(' ')}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
