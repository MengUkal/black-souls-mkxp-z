"""Fingerprint every extracted archive block: what does the block stored under each name really contain?

usage: python -I tools/archive/bs_fingerprint.py <extracted folder> <entries.json> <out.json>
"""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # tools/, where rm_marshal.py lives
import rm_marshal  # noqa: E402


def png_size(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack_from(">II", raw, 16)
    if raw[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(raw):
            if raw[i] != 0xFF:
                i += 1
                continue
            m = raw[i + 1]
            if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            n = struct.unpack_from(">H", raw, i + 2)[0]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack_from(">HH", raw, i + 5)
                return (w, h)
            i += 2 + n
    return None


def marshal_sig(raw):
    if raw[:2] != b"\x04\x08":
        return "NOT-MARSHAL " + raw[:6].hex(" "), None
    try:
        v = rm_marshal.loads(raw)
    except Exception as e:  # noqa: BLE001
        return f"PARSE-ERROR {str(e)[:120]}", None
    if isinstance(v, list):
        if v and all(isinstance(x, list) and len(x) == 3 for x in v):
            return f"Scripts-like array[{len(v)}]", v
        first = next((x for x in v if x is not None), None)
        cls = getattr(first, "cls", type(first).__name__)
        extra = ""
        if cls == "RPG::MapInfo" and first is not None:
            extra = f" first_name={first.ivars.get('@name')!r}"
        return f"Array[{len(v)}] non-nil={sum(1 for x in v if x is not None)} of {cls}{extra}", v
    if isinstance(v, dict):
        ks = list(v)[:6]
        return f"Hash[{len(v)}] keys~{[str(k) for k in ks]}", v
    if hasattr(v, "cls"):
        extra = ""
        if v.cls == "RPG::Map":
            extra = f" id={v.ivars.get('@map_id')} {v.ivars.get('@width')}x{v.ivars.get('@height')} name={v.ivars.get('@display_name')!r}"
        if v.cls == "RPG::System":
            extra = f" title={v.ivars.get('@title')!r}"
        return f"Object {v.cls}{extra}", v
    return type(v).__name__, v


def main(root, entries_json):
    """Print what each entry contains; returns the same as a list of dicts."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = Path(root).resolve()
    entries = json.loads(Path(entries_json).read_text(encoding="utf-8"))
    info = []
    for e in entries:
        if e["offset"] < 12:
            info.append({"name": e["name"], "size": e["size"], "sig": "MISSING"})
            continue
        p = (root / e["name"]).resolve()
        if not p.is_relative_to(root):
            raise SystemExit(f"entry lies outside the extracted folder, refusing to read it: {e['name']}")
        raw = p.read_bytes()
        if e["name"].lower().endswith((".png", ".jpg")):
            sig = f"img {png_size(raw)}"
            v = None
        else:
            sig, v = marshal_sig(raw)
        info.append({"name": e["name"], "size": e["size"], "sig": sig})
    for i, x in enumerate(info):
        n = x["name"]
        if n.startswith("Data/") and (not n.startswith("Data/Map0") and not n.startswith("Data/Map1")):
            print(f"#{i:3d} {x['size']:>8} {x['sig'][:110]:110s} {n}")
    print("--- maps sample ---")
    for i, x in enumerate(info):
        if n := x["name"].startswith("Data/Map"):
            if i % 17 == 0 or i in (8, 9, 10, 11, 160, 161):
                print(f"#{i:3d} {x['size']:>8} {x['sig'][:110]:110s} {x['name']}")
    print("--- Graphics/System, Tilesets, Titles, Window ---")
    for i, x in enumerate(info):
        if x["name"].startswith(("Graphics/System", "Graphics/Tilesets", "Graphics/Titles")):
            print(f"#{i:3d} {x['size']:>8} {x['sig'][:60]:60s} {x['name']}")
    return info


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    info = main(sys.argv[1], sys.argv[2])
    Path(sys.argv[3]).write_text(json.dumps(info, ensure_ascii=False, indent=0), encoding="utf-8")
