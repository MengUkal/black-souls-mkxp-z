"""Identify what each Data/*.rvdata2 really contains.

usage: python -I tools/archive/bs_ident.py <folder holding the Data/*.rvdata2 files> <entries.json>

The entry names come from the index; only the file name part of each is used,
and a file is only read when its path lies inside the folder given.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # tools/, where rm_marshal.py lives
import rm_marshal  # noqa: E402


def describe(path):
    raw = Path(path).read_bytes()
    if raw[:2] != b"\x04\x08":
        return "NOT-MARSHAL " + raw[:8].hex(" ")
    try:
        v = rm_marshal.loads(raw)
    except Exception as e:  # noqa: BLE001
        return f"PARSE-ERROR {e!r}"
    if isinstance(v, list):
        n = len(v)
        first = next((x for x in v if x is not None), None)
        if isinstance(first, list):
            kinds = {type(x[0]).__name__ for x in v if isinstance(x, list) and x}
            f0 = v[0] if v else None
            return f"Array[{n}] of lists; elem0 types={kinds}; " + str(
                [type(x).__name__ for x in (f0 or [])])
        cls = getattr(first, "cls", type(first).__name__)
        nn = sum(1 for x in v if x is not None)
        return f"Array[{n}] non-nil={nn} of {cls}"
    if hasattr(v, "cls"):
        extra = ""
        if v.cls == "RPG::Map":
            extra = f" map_id={v.ivars.get('@map_id')} w={v.ivars.get('@width')} h={v.ivars.get('@height')}"
        if v.cls == "RPG::System":
            extra = f" title={v.ivars.get('@title')!r}"
        if v.cls == "RPG::MapInfo":
            extra = f" name={v.ivars.get('@name')!r}"
        return f"Object {v.cls}{extra}"
    return type(v).__name__


def main(data_dir, entries_json):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = Path(data_dir).resolve()
    entries = json.loads(Path(entries_json).read_text(encoding="utf-8"))
    for e in entries:
        nm = e["name"]
        if not nm.startswith("Data/") or not nm.endswith(".rvdata2") or "Map0" in nm or nm == "Data/MapInfos.rvdata2":
            continue
        p = (root / Path(nm).name).resolve()
        if not p.is_relative_to(root):
            raise SystemExit(f"entry would be read outside the data folder, refusing: {nm}")
        print(f"{p.name:24s} {p.stat().st_size:>9} {describe(p)}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
