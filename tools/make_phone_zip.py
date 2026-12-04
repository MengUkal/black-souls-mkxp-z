"""Pack the game folder for a phone that uses the small APK (the fallback when there is
not enough room for the all-in-one APK, tools/build_apk.sh --bundle):

  BLACK SOULS.apk      the standalone runtime (tools/build_apk.sh); the game is not in it
  mkxp-z.zip           the game folder plus the key overlay, as one top-level
                       folder "mkxp-z": extract it to the internal storage root
                       and the APK finds the game at /sdcard/mkxp-z
                       (this zip is also what the all-in-one APK carries inside)
  手机安装步骤.txt      short instructions (delivery/)

File names in the zip are stored as UTF-8 with the flag set, which Android
file managers honour; some command-line zip tools store them unflagged, and
Japanese / Chinese names then come out garbled and the game cannot find them.

usage: python -I tools/make_phone_zip.py --game <staged game folder> --out <folder>
"""
import shutil
import sys
import zipfile
from pathlib import Path

APK = Path("out/apk/BLACK SOULS.apk")
OVERLAY = (Path("overlay/bs_android_keys.rb"), Path("overlay/mkxp.json"))
STEPS = Path("delivery/手机安装步骤.txt")
ROOT = "mkxp-z"  # the folder the standalone APK runs when started without extras


def main():
    args = sys.argv[1:]
    if len(args) != 4 or args[0] != "--game" or args[2] != "--out":
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    game, out = Path(args[1]).resolve(), Path(args[3]).resolve()
    if not (game / "Game.ini").is_file():
        sys.exit(f"not a staged game folder (no Game.ini): {game}")
    if out == game or out.is_relative_to(game):
        sys.exit("the output folder must be outside the game folder")
    for f in (APK, STEPS, *OVERLAY):
        if not f.is_file():
            sys.exit(f"missing: {f}")

    out.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in game.rglob("*") if p.is_file())
    target = out / f"{ROOT}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
        for p in files:
            archive.write(p, f"{ROOT}/{p.relative_to(game).as_posix()}")
        for p in OVERLAY:
            archive.write(p, f"{ROOT}/{p.name}")
    shutil.copy2(APK, out / APK.name)
    shutil.copy2(STEPS, out / STEPS.name)
    print(f"{target}: {len(files) + len(OVERLAY)} files, {target.stat().st_size / 1024 / 1024:.0f} MB")
    print(f"{out / APK.name}: copied")


if __name__ == "__main__":
    main()
