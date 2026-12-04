"""Assemble the Android game folder from a Steam copy of BLACK SOULS.

usage: python -I tools/bs_stage.py --game <game folder> --archive <unpacked Game.rgss3a> --out <new game folder>

The game folder's loose files go in first, the unpacked archive on top of them
(on PC the archive wins: 10 of its files are newer), then Fonts/ and a legacy
Data/MapInfos.rvdata copy are added.  Left out: System/, omake/, the rgss3a,
the Steam files, every readme and the saves (Save01.rvdata2 & co. stay on the
PC; the user does not want a copy of a PC save on the handheld).

Fonts/ is built here rather than copied.  mkxp-z only looks at the *.ttf / *.otf
lying directly in the game folder's "fonts" directory, while the stock game
keeps VL Gothic one level deeper (fonts/VLGothic/), so the fonts get flattened.
The source fonts folder must not be copied as well: on Windows and on Android
/sdcard "fonts" and "Fonts" are the same directory, and an earlier version of
this script that copied it and cleaned it up afterwards ended up deleting the
fonts — which is why Chinese used to render as boxes on the handheld.

The game folder and the unpacked archive are only read.  The output folder is
rebuilt from scratch (an existing one is deleted first).
"""
import filecmp
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"system", "omake"}  # compared lower-cased
SKIP_FILES = {"Game.rgss3a", "steam_api.dll", "steam_autocloud.vdf", "read_me.txt", "ver.txt",
              "地図.png", "攻略.txt", "注意！！！.txt", "BLACK SOULS CN patch.exe"}  # the last one: the patch's Windows installer
FONTS = "Fonts"
FONT_SUFFIXES = (".ttf", ".otf")
WANTED_FONT = "lolita.ttf"  # Font.default_name starts with "Lolita" (script #120)


def in_fonts(rel):
    """True for the top-level fonts folder (either spelling) and everything below it."""
    return rel.parts[0].lower() == "fonts" if rel.parts else False


def is_save(name):
    """Save01.rvdata2 and friends, which the game writes next to itself on the PC."""
    return name[:4].lower() == "save" and name[-8:].lower() == ".rvdata2"


def wanted(rel):
    """Which loose files of the game folder to take; rel is relative to its root."""
    if in_fonts(rel) or (len(rel.parts) > 1 and rel.parts[0].lower() in SKIP_DIRS):
        return False
    if len(rel.parts) == 1 and (rel.name in SKIP_FILES or is_save(rel.name)):
        return False
    return rel.suffix.lower() not in (".txt", ".doc", ".url")


def child_ignorecase(folder, name):
    """The entry of `folder` called `name` in any letter case (None if there is none)."""
    return next((c for c in folder.iterdir() if c.name.lower() == name.lower()), None)


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main():
    args = sys.argv[1:]
    if len(args) != 6 or [a for a in args[::2]] != ["--game", "--archive", "--out"]:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    game, archive, out = (Path(args[i]).resolve() for i in (1, 3, 5))
    for folder in (game, archive):
        if not folder.is_dir():
            sys.exit(f"not a directory: {folder}")
    # The output is deleted first, so it must not be one of the sources or lie inside them.
    if any(out == p or out.is_relative_to(p) for p in (game, archive)):
        sys.exit(f"the output folder must be outside the game folder and the archive: {out}")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir()

    n_loose = 0
    for src in sorted(game.rglob("*")):
        rel = src.relative_to(game)
        if src.is_file() and wanted(rel):
            copy(src, out / rel)
            n_loose += 1
    print(f"loose files copied: {n_loose}")

    same = diff = new = 0
    diffs = []
    for src in sorted(archive.rglob("*")):
        rel = src.relative_to(archive)
        if not src.is_file() or in_fonts(rel):
            continue
        dst = out / rel
        if dst.exists():
            if filecmp.cmp(src, dst, shallow=False):
                same += 1
                continue
            diff += 1
            diffs.append(rel)
        else:
            new += 1
        copy(src, dst)
    print(f"archive files: identical={same} differ={diff} new={new}")
    for d in diffs[:40]:
        print("   differs:", d)

    fonts = []
    src_fonts = child_ignorecase(game, "fonts")
    if src_fonts is not None:
        for src in sorted(src_fonts.iterdir()):
            if src.is_file() and src.suffix.lower() in FONT_SUFFIXES:
                copy(src, out / FONTS / src.name)
                fonts.append(src.name)
    print(f"{FONTS}/: {fonts}")

    map_infos = out / "Data" / "MapInfos.rvdata2"
    if not map_infos.is_file():
        sys.exit("Data/MapInfos.rvdata2 is missing: is --archive the unpacked Game.rgss3a?")
    shutil.copy2(map_infos, map_infos.with_suffix(".rvdata"))  # script #128 reads the .rvdata name

    files = [p for p in out.rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    print(f"staged: {len(files)} files, {total / 1024 / 1024:.1f} MB")
    print("top level:", sorted(p.name for p in out.iterdir()))
    print("ini:", (out / "Game.ini").read_text(encoding="utf-8").strip().replace("\n", " | "))

    fonts_dir = child_ignorecase(out, "fonts")
    if fonts_dir is None or WANTED_FONT not in fonts:
        sys.exit(f"{FONTS}/{WANTED_FONT} is missing: the game asks for that font, Chinese would render as boxes")
    if fonts_dir.name != FONTS:
        sys.exit(f"fonts ended up in the wrong folder: {fonts_dir}")


if __name__ == "__main__":
    main()
