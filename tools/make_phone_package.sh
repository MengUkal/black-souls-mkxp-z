#!/usr/bin/env bash
# Assemble the phone package in out/phone/:
#   BLACK SOULS-all-in-one.apk   the one-click APK (789 MB as the phone shows it): the game is inside the
#                                APK, so the phone needs nothing else - no zip to extract,
#                                no storage permission (tools/build_apk.sh --bundle)
#   手机安装步骤.txt              short instructions (delivery/)
#   小体积备选/                   for phones short on the 2.5 GB the all-in-one APK needs
#                                (the copied APK, the installed app and the unpacked game):
#     BLACK SOULS.apk              the small runtime APK (game not included)
#     mkxp-z.zip                   the game folder, to extract to /sdcard/mkxp-z by hand
#
# usage: bash tools/make_phone_package.sh
# Needs the staged game folder (out/game, tools/bs_stage.py), the standalone APK
# (out/apk/BLACK SOULS.apk, tools/build_apk.sh) and what build_apk.sh lists for --bundle.
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="out/phone"
SMALL="$OUT/小体积备选"
PY="${PYTHON:-python}"

[ -f "out/apk/BLACK SOULS.apk" ] || { echo "missing: out/apk/BLACK SOULS.apk (bash tools/build_apk.sh)" >&2; exit 1; }
rm -rf "${OUT:?}"   # fixed path (out/phone), rebuilt below
"$PY" -I tools/make_phone_zip.py --game out/game --out "$SMALL"
bash tools/build_apk.sh --bundle "$SMALL/mkxp-z.zip"
cp "out/apk/BLACK SOULS-all-in-one.apk" "$OUT/"
cp "delivery/手机安装步骤.txt" "$OUT/"
echo
echo "phone package:"
(cd "$OUT" && find . -type f | sort | while read -r f; do printf '  %10d  %s\n' "$(stat -c %s "$f")" "$f"; done)
