#!/usr/bin/env bash
# Build the standalone BLACK SOULS APK from the pristine mkxp-z runtime:
#   decode -> patch (tools/patch_apk.py) -> icons (tools/exe_icon.py)
#   -> apktool build -> align + sign (always with the same key).
#
# usage: bash tools/build_apk.sh [--install] [--bundle <mkxp-z.zip> [--debuggable]]
#   --install             also update the app on the connected handheld (same signature,
#                         so no uninstall; the in-game preferences are kept)
#   --bundle <zip>        the all-in-one APK instead: the game travels inside the APK
#                         (789 MB as the phone shows it) and its first start unpacks it into the app's
#                         private storage, so a phone needs nothing else - no storage
#                         permission either.  <zip> is the mkxp-z.zip of
#                         tools/make_phone_zip.py.  Output: out/apk/BLACK SOULS-all-in-one.apk
#   --debuggable          tests only, with --bundle: the all-in-one APK built so that
#                         "adb shell run-as com.hatkid.mkxpz" can enter the private storage
#                         (look at the unpacked game and the saves, put in and remove test
#                         saves).  Output: out/apk/BLACK SOULS-all-in-one-debug.apk.
#                         Never give that one to anyone.
#
# Everything is rebuilt from the original APK, so the result never depends on
# what an earlier run left behind.  Needed (none of it is in git):
#   dl/original-apk/mkxp-z-0.3.0-arm64-v8a-release.apk
#   dl/apktool/apktool_3.0.3.jar
#   dl/uber-apk-signer/uber-apk-signer-1.3.0.jar
#   dl/keystore/black-souls-port.jks + keystore-password.txt
#   JAVA_HOME (JDK with java.exe/keytool.exe/javac.exe), python on PATH,
#   GAME_EXE   the game's Game.exe (read only, for the icon)
#   Both come from the environment, or from tools/local.env when that file exists
#   (a few shell assignments with your own paths; it is not part of the public repository).
#   with --bundle also: dl/android/android-34.jar, dl/r8/r8-8.5.35.jar (tools/bundle_apk.py)
# adb: $ADB, else %LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe (tools/rc.sh looks it up the same way).
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f tools/local.env ]; then . tools/local.env; fi   # own paths, see the header

INSTALL=0
BUNDLE=""
DEBUGGABLE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --install) INSTALL=1 ;;
    --bundle)  BUNDLE="${2:-}"; shift ;;
    --debuggable) DEBUGGABLE=1 ;;
    *) echo "usage: bash tools/build_apk.sh [--install] [--bundle <mkxp-z.zip> [--debuggable]]" >&2; exit 2 ;;
  esac
  shift
done

ORIGINAL="dl/original-apk/mkxp-z-0.3.0-arm64-v8a-release.apk"
ORIGINAL_SHA256="3f330963902487ad1aebdebcc343dc4aa48991d87dec6e3cbd6d22295fe35c67"
APKTOOL="dl/apktool/apktool_3.0.3.jar"
SIGNER="dl/uber-apk-signer/uber-apk-signer-1.3.0.jar"
KEYSTORE="dl/keystore/black-souls-port.jks"
PASS_FILE="dl/keystore/keystore-password.txt"
ANDROID_JAR="dl/android/android-34.jar"
R8="dl/r8/r8-8.5.35.jar"
# SHA-256 of the signing certificate, upper or lower case, without colons (optional).  With it
# every build is checked to be signed by your key: Android refuses an update of an installed
# app when it is signed with another one.  How to get it:
#   keytool -list -v -keystore dl/keystore/black-souls-port.jks | grep SHA256
CERT_SHA256="${CERT_SHA256-}"
[ -n "${JAVA_HOME:-}" ] || { echo "JAVA_HOME is not set (a JDK with java.exe, keytool.exe and javac.exe); set it, or put it into tools/local.env" >&2; exit 1; }
[ -n "${GAME_EXE:-}" ] || { echo "GAME_EXE is not set (the game's Game.exe, read only, used for the icon); set it, or put it into tools/local.env" >&2; exit 1; }
JAVA="$JAVA_HOME/bin/java.exe"
export JAVA_HOME   # tools/bundle_apk.py reads it too
PY="${PYTHON:-python}"
WORK="out/apk"
NAME="BLACK SOULS"

NEEDED=("$ORIGINAL" "$APKTOOL" "$SIGNER" "$KEYSTORE" "$PASS_FILE" "$JAVA" "$GAME_EXE")
BUNDLE_ARGS=()
if [ -n "$BUNDLE" ]; then
  NAME="BLACK SOULS-all-in-one"
  BUNDLE_ARGS=(--zip "$BUNDLE")
  NEEDED+=("$ANDROID_JAR" "$R8" "$BUNDLE")
fi
if [ "$DEBUGGABLE" = 1 ]; then
  [ -n "$BUNDLE" ] || { echo "--debuggable needs --bundle" >&2; exit 2; }
  NAME="BLACK SOULS-all-in-one-debug"
  BUNDLE_ARGS+=(--debuggable)
fi
for f in "${NEEDED[@]}"; do
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
done
[ "$(sha256sum "$ORIGINAL" | cut -d' ' -f1)" = "$ORIGINAL_SHA256" ] \
  || { echo "the original APK is not the expected mkxp-z 0.3.0 build" >&2; exit 1; }

mkdir -p "$WORK/build/signed"
echo "[1/5] decode"
"$JAVA" -jar "$APKTOOL" d -f -o "$WORK/decoded" "$ORIGINAL" | tail -1
echo "[2/5] patch"
"$PY" -I tools/patch_apk.py "$WORK/decoded"
if [ -n "$BUNDLE" ]; then
  echo "[2b/5] bundle: game inside the APK, bootstrap entry"
  "$PY" -I tools/bundle_apk.py "$WORK/decoded" "${BUNDLE_ARGS[@]}"
fi
echo "[3/5] icons"
"$PY" -I tools/exe_icon.py "$GAME_EXE" "$WORK/decoded" | head -1
echo "[4/5] build"
"$JAVA" -jar "$APKTOOL" b "$WORK/decoded" -o "$WORK/build/BLACK-SOULS-unsigned.apk" | tail -1
echo "[5/5] align + sign"
SIGNED="$WORK/build/signed/BLACK-SOULS-aligned-signed.apk"
rm -f "$SIGNED" "$SIGNED.idsig"   # a failed signing must not pass off the previous build's file as the new one
KS_PASS="$(tr -d '\r\n' < "$PASS_FILE")"
SIGN_ARGS=(--apks "$WORK/build/BLACK-SOULS-unsigned.apk" --ks "$KEYSTORE" --ksAlias black-souls-port
           --ksPass "$KS_PASS" --ksKeyPass "$KS_PASS" --out "$WORK/build/signed")
if [ -n "$CERT_SHA256" ]; then SIGN_ARGS+=(--verifySha256 "$CERT_SHA256"); fi
# uber-apk-signer signs first and checks the fingerprint afterwards: on a mismatch it prints
# "ERROR: The following hash does not match" but still leaves a signed APK behind, so the build
# is only accepted when its exit code is 0 and its output has no error line.
SIGN_OUT="$("$JAVA" -jar "$SIGNER" "${SIGN_ARGS[@]}" 2>&1)" && rc=0 || rc=$?
printf '%s\n' "$SIGN_OUT" | grep -E "verified|SUCCESS|FAIL|ERROR|Exception|certificate" || true
unset KS_PASS SIGN_ARGS
if [ "$rc" -ne 0 ] || printf '%s\n' "$SIGN_OUT" | grep -qE "does not match|ERROR|FAIL|Exception"; then
  unset SIGN_OUT
  rm -f "$SIGNED" "$SIGNED.idsig"
  echo "signing was refused (signer exit code $rc); a CERT_SHA256 that does not match the key is the usual cause" >&2
  exit 1
fi
unset SIGN_OUT
[ -f "$SIGNED" ] || { echo "signing did not produce $SIGNED" >&2; exit 1; }
cp "$SIGNED" "$WORK/$NAME.apk"
rm -f "$SIGNED.idsig"
echo "built: $WORK/$NAME.apk  ($(stat -c %s "$WORK/$NAME.apk") bytes)  sha256 $(sha256sum "$WORK/$NAME.apk" | cut -d' ' -f1)"

if [ "${1:-}" = "--install" ]; then
  if [ -n "${ADB:-}" ]; then ADB_BIN="$ADB"
  else ADB_BIN="$(cygpath -u "$LOCALAPPDATA")/Android/Sdk/platform-tools/adb.exe"; fi
  echo "install: $(MSYS_NO_PATHCONV=1 "$ADB_BIN" install -r "$WORK/$NAME.apk" 2>&1 | tail -1)"
fi
