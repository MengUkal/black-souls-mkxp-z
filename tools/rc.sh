#!/usr/bin/env bash
# Helpers for driving the handheld over adb:  bash tools/rc.sh <cmd> [args]
#   shot <name>                 screenshot -> tmp/<name>.png (prints the Windows path)
#   tap X Y | key NAME | text STR | swipe X1 Y1 X2 Y2 [ms]     (Android-level input)
#   press NAME [ms]             one real button press, ms long (default 300)
#   hold "NAME [NAME...]" ms    hold buttons/directions together, e.g. "L2 LEFT" 1000
#   sh "<shell command>"        run inside adb shell
#   <anything else>             passed straight to adb
#
# Why press/hold exist: `input keyevent` is a zero-length tap and the game samples
# the key state once per frame, so it never sees it (and the controller's BUTTON_*
# codes are no keyevent names anyway).  press/hold write evdev records straight
# into the handheld's own controller device with sendevent, i.e. exactly what a
# finger produces.  The D-pad is a hat axis on this hardware, not four keys.
# Names: A B X Y L1 R1 L2 R2 L3 R3 START SELECT UP DOWN LEFT RIGHT
#
# adb lookup: $ADB env var, else %LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe, else PATH.
# adb must live OUTSIDE the workspace (workspace-controlled adb is blocked by the harness).
# $PAD_NAME / $PAD_DEV override which event device is used (default: looked up by name).
if [ -n "$ADB" ]; then
  :
elif [ -x "$(cygpath -u "$LOCALAPPDATA")/Android/Sdk/platform-tools/adb.exe" ]; then
  ADB="$(cygpath -u "$LOCALAPPDATA")/Android/Sdk/platform-tools/adb.exe"
else
  ADB="$(command -v adb)"
fi
OUT="$(cd "$(dirname "$0")/.." && pwd)/tmp"
mkdir -p "$OUT"
# Git Bash would otherwise rewrite /sdcard/... into C:/Program Files/Git/sdcard/...
export MSYS_NO_PATHCONV=1
cmd="$1"; shift

# --- real presses (sendevent) ----------------------------------------------------------
PAD_NAME="${PAD_NAME:-Retroid Pocket Controller}"
pad_dev() {
  if [ -z "${PAD_DEV:-}" ]; then
    # "add device 7: /dev/input/event7" followed by "  name:     "Retroid Pocket Controller""
    PAD_DEV="$("$ADB" shell getevent -pl 2>/dev/null | tr -d '\r' \
      | awk -v want="$PAD_NAME" '/^add device/{dev=$NF} index($0, "name:") && index($0, want){print dev; exit}')"
    if [ -z "$PAD_DEV" ]; then
      echo "rc.sh: no input device named \"$PAD_NAME\" (adb shell getevent -pl); set PAD_DEV=/dev/input/eventN" >&2
      return 1
    fi
  fi
}
# "type code value" to make a name go down (EV_KEY=1 button, EV_ABS=3 hat axis)
pad_down_code() {
  case "$1" in
    A) echo "1 304 1" ;;      B) echo "1 305 1" ;;
    X) echo "1 307 1" ;;      Y) echo "1 308 1" ;;
    L1) echo "1 310 1" ;;     R1) echo "1 311 1" ;;
    L2) echo "1 312 1" ;;     R2) echo "1 313 1" ;;
    L3) echo "1 317 1" ;;     R3) echo "1 318 1" ;;
    START) echo "1 315 1" ;;  SELECT) echo "1 314 1" ;;
    UP) echo "3 17 -1" ;;     DOWN) echo "3 17 1" ;;
    LEFT) echo "3 16 -1" ;;   RIGHT) echo "3 16 1" ;;
    *) echo "rc.sh: unknown button '$1' (A B X Y L1 R1 L2 R2 L3 R3 START SELECT UP DOWN LEFT RIGHT)" >&2; return 1 ;;
  esac
}
pad_down() {
  local spec
  spec="$(pad_down_code "$1")" || return 1
  echo "sendevent $PAD_DEV $spec; sendevent $PAD_DEV 0 0 0;"
}
pad_up() {
  local spec type code _rest
  spec="$(pad_down_code "$1")" || return 1
  read -r type code _rest <<<"$spec"
  echo "sendevent $PAD_DEV $type $code 0; sendevent $PAD_DEV 0 0 0;"
}
seconds() { awk -v ms="$1" 'BEGIN{printf "%.2f", ms/1000}'; }
press() {  # press NAME [ms]
  pad_dev || exit 1
  local down up
  down="$(pad_down "$1")" || exit 1
  up="$(pad_up "$1")" || exit 1
  "$ADB" shell "$down sleep $(seconds "${2:-300}"); $up"
}
hold() {   # hold "NAME [NAME...]" ms
  pad_dev || exit 1
  local script="" n part
  for n in $1; do part="$(pad_down "$n")" || exit 1; script+="$part "; done
  script+="sleep $(seconds "$2"); "
  for n in $1; do part="$(pad_up "$n")" || exit 1; script+="$part "; done
  "$ADB" shell "$script"
}

case "$cmd" in
  shot)   "$ADB" exec-out screencap -p > "$OUT/$1.png" && cygpath -w "$OUT/$1.png" ;;
  tap)    "$ADB" shell "input tap $1 $2" ;;
  key)    "$ADB" shell "input keyevent $1" ;;
  swipe)  "$ADB" shell "input swipe $1 $2 $3 $4 ${5:-300}" ;;
  text)   "$ADB" shell "input text '$1'" ;;
  press)  press "$@" ;;
  hold)   hold "$@" ;;
  sh)     "$ADB" shell "$@" ;;
  *)      "$ADB" "$@" ;;
esac
