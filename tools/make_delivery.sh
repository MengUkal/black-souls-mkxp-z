#!/usr/bin/env bash
# Assemble the delivery folder for the handheld and, with --push, copy it there:
#   bash tools/make_delivery.sh [--push]
# Result: out/delivery/BLACK SOULS 安卓移植/
#   BLACK SOULS.apk                      the standalone build (tools/build_apk.sh)
#   mkxp-z-0.3.0-arm64-v8a-release.apk   the untouched runtime
#   overlay/                             backup copy of the two files that live next to the
#                                        game on the device (/sdcard/mkxp-z/); copy them there
#                                        again with adb when setting up a new device
#   keystore/                            signing key and its password file: every future
#                                        update of the APK must be signed with this key
#   使用说明.txt, 开源许可与源码地址.txt   from delivery/
# --push replaces the contents of /sdcard/BLACK SOULS 安卓移植/ on the connected handheld.
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="BLACK SOULS 安卓移植"
DEST="out/delivery/$NAME"
APK="out/apk/BLACK SOULS.apk"
ORIGINAL="dl/original-apk/mkxp-z-0.3.0-arm64-v8a-release.apk"
KEYSTORE_DIR="dl/keystore"

for f in "$APK" "$ORIGINAL" "$KEYSTORE_DIR/black-souls-port.jks" "$KEYSTORE_DIR/keystore-password.txt" \
         overlay/bs_android_keys.rb overlay/mkxp.json "delivery/使用说明.txt" "delivery/开源许可与源码地址.txt"; do
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
done

rm -rf "${DEST:?}"   # fixed path (out/delivery/<NAME>), rebuilt below
mkdir -p "$DEST/overlay" "$DEST/keystore"
cp "$APK" "$ORIGINAL" "$DEST/"
cp overlay/bs_android_keys.rb overlay/mkxp.json "$DEST/overlay/"
cp "$KEYSTORE_DIR"/*.jks "$KEYSTORE_DIR"/keystore-password.txt "$DEST/keystore/"
cp "delivery/使用说明.txt" "delivery/开源许可与源码地址.txt" "$DEST/"
echo "delivery folder: $DEST"
(cd "$DEST" && find . -type f | sort | while read -r f; do printf '  %10d  %s\n' "$(stat -c %s "$f")" "$f"; done)

if [ "${1:-}" = "--push" ]; then
  if [ -n "${ADB:-}" ]; then ADB_BIN="$ADB"
  else ADB_BIN="$(cygpath -u "$LOCALAPPDATA")/Android/Sdk/platform-tools/adb.exe"; fi
  DEST_DEVICE="/sdcard/$NAME"
  echo "push: $(MSYS_NO_PATHCONV=1 "$ADB_BIN" push "$DEST/." "$DEST_DEVICE/" 2>&1 | tail -1)"
  echo "on device:"
  MSYS_NO_PATHCONV=1 "$ADB_BIN" shell "cd '$DEST_DEVICE' && find . -type f | sort"
fi
