"""List index-order neighbourhoods of entries whose content type disagrees with the extension.

usage: python -I tools/archive/bs_mismatch.py <entries.json> <extracted folder>

The entry names come from the index; a file is only read when its path lies
inside the folder given.
"""
import json
import sys
from pathlib import Path


def kind(root, name):
    """Content type of entry `name` under the folder `root`, which it must not leave."""
    root = Path(root).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise SystemExit(f"entry would be read outside the extracted folder, refusing: {name}")
    if not path.is_file():
        return "MISSING"
    h = path.read_bytes()[:16]
    if h.startswith(b"\x89PNG"):
        return "png"
    if h.startswith(b"\xff\xd8"):
        return "jpg"
    if h.startswith(b"\x04\x08"):
        return "marshal"
    return "other:" + h[:4].hex()


def main(entries_json, root):
    root = Path(root).resolve()
    entries = json.loads(Path(entries_json).read_text(encoding="utf-8"))
    ent = [e for e in entries if e["offset"] >= 12]
    srt = sorted(ent, key=lambda e: e["offset"])
    rank = {e["name"]: i for i, e in enumerate(srt)}
    bad = []
    for i, e in enumerate(entries):
        k = kind(root, e["name"])
        ext = e["name"].rsplit(".", 1)[-1].lower()
        exp = {"png": "png", "jpg": "jpg", "rvdata2": "marshal", "dat": "other"}.get(ext, "?")
        if k != exp and not (ext == "dat"):
            bad.append(i)
    shown = set()
    for i in bad:
        for j in range(max(0, i - 3), min(len(entries), i + 4)):
            e = entries[j]
            mark = ">>" if j in bad else "  "
            if j not in shown:
                shown.add(j)
                print(f"{mark} #{j:3d} storagerank={rank.get(e['name'], -1):3d} size={e['size']:>8} "
                      f"{kind(root, e['name']):8s} {e['name']}")
        print("   ---")
    print("total entries", len(entries), "bad", len(bad))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
