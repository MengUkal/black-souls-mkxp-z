"""Patch an apktool-decoded mkxp-z Android runtime (v0.3.0, tag 1.0.2) for BLACK SOULS.

usage: python -I tools/patch_apk.py <apktool-decoded-dir>
       python -I tools/patch_apk.py <decoded-dir> --check     # verify only, change nothing

All patches are idempotent (running twice changes nothing):

  1. Physical gamepad keys.  Gamepad.processGamepadEvent() hands the Android
     KEYCODE_BUTTON_* codes of a controller straight to SDL, and SDL only knows
     keyboard keycodes, so every face button / shoulder / Start / Select shows
     up as "Unknown keycode" and never reaches the game.  A translation table
     (KEY_MAP below) now maps them onto the keyboard keys mkxp-z binds by
     default.  D-pad and stick axes were already fine and are untouched.
  2. Desktop entry: the MAIN/LAUNCHER intent filter moves from the game-library
     LauncherActivity to MainActivity (which runs /sdcard/mkxp-z when started
     without extras), and MainActivity becomes exported.
  3. App name "mkxp-z" -> "BLACK SOULS".
  4. On-screen gamepad hidden by default (Prefs.showGamepad); the in-game menu
     can still turn it on, and the choice persists.
  5. Default layout of the on-screen gamepad (TouchLayout.genericDefault) rebuilt
     for this game, one job per button, labelled in Chinese by what it does.
     The stock layout labels its buttons with RGSS names, but "C" sends the
     keyboard's C key, which mkxp-z binds to nothing, and "X" / "Y" are read by
     no script of this game.  Now: 确认 (confirm), 取消 (cancel), 跑步 (hold to run),
     菜单 (menu), 切换 (item synthesis), 上页 / 下页 (page); X, CTRL, ALT and the
     second run button SHIFT are dropped (see TOUCH_BUTTONS).
     A layout saved with "Edit touch controls" on the device is kept and wins.
"""
import re
import struct
import sys
from pathlib import Path

# Android keycodes.  Letters are the keyboard keys mkxp-z binds for RGSS3:
# Z -> C (confirm), X -> B (cancel), A/S/D -> X/Y/Z, Q/W -> L/R (page),
# LEFT SHIFT -> A (hold to run), ESCAPE -> B as well.  X and ESCAPE are the
# same RGSS button, so "B = cancel only, Escape = menu" needs the script
# overlay/bs_android_keys.rb next to the game (it tells the two keys apart).
Z, X, A, S, D, Q, W = 54, 52, 29, 47, 32, 45, 51
SHIFT, ESCAPE = 59, 111
KEY_MAP = {
    96: Z,        # BUTTON_A     confirm
    97: X,        # BUTTON_B     cancel
    98: Z,        # BUTTON_C     confirm (third face button on some pads)
    99: SHIFT,    # BUTTON_X     hold to run
    100: ESCAPE,  # BUTTON_Y     menu (map) / back (everywhere else)
    101: D,       # BUTTON_Z     RGSS Z
    102: Q,       # BUTTON_L1    RGSS L (page)
    103: W,       # BUTTON_R1    RGSS R (page)
    104: SHIFT,   # BUTTON_L2    hold to run
    105: SHIFT,   # BUTTON_R2    hold to run
    106: D,       # THUMBL (L3)  RGSS Z
    107: D,       # THUMBR (R3)  RGSS Z
    108: ESCAPE,  # START        menu
    109: ESCAPE,  # SELECT       menu
}
# On-screen buttons of the default touch layout: (keycode, label, x, y) as
# fractions of the screen, labelled by what they do in this game (the runtime
# draws labels of up to two characters in a large font, so they stay at two).
TOUCH_BUTTONS = [
    (SHIFT, "跑步", 0.93, 0.62),   # hold to run; right above 取消, where the thumb rests
    (X, "取消", 0.85, 0.76),       # cancel / back
    (Z, "确认", 0.77, 0.88),       # confirm
    (ESCAPE, "菜单", 0.93, 0.36),  # menu on the map, back inside menus
    (D, "切换", 0.77, 0.62),       # item synthesis: switch window (the only reader of RGSS Z)
    (Q, "上页", 0.06, 0.12),       # page up
    (W, "下页", 0.94, 0.12),       # page down
]
GAMEPAD_SMALI = "smali/com/hatkid/mkxpz/gamepad/Gamepad.smali"
PREFS_SMALI = "smali/com/hatkid/mkxpz/Prefs.smali"
TOUCH_SMALI = "smali/com/hatkid/mkxpz/touch/TouchLayout.smali"
STRINGS_XML = "res/values/strings.xml"
MANIFEST_XML = "AndroidManifest.xml"
HELPER = "mapGamepadKey"
LAUNCHER = "com.hatkid.mkxpz.launcher.LauncherActivity"
MAIN = "com.hatkid.mkxpz.MainActivity"


def map_method():
    """Smali for `static int mapGamepadKey(int)`: a packed switch over KEY_MAP."""
    low, high = min(KEY_MAP), max(KEY_MAP)
    keys = sorted(KEY_MAP)
    if keys != list(range(low, high + 1)):
        raise SystemExit("KEY_MAP must cover a contiguous keycode range for packed-switch")
    cases, targets = [], []
    for i, code in enumerate(keys):
        label = f":pswitch_{i:x}"
        cases.append(f"    {label}\n    const/16 p0, 0x{KEY_MAP[code]:x}\n\n    return p0\n")
        targets.append(f"        {label}")
    return (
        f"\n.method public static {HELPER}(I)I\n"
        "    .locals 0\n\n"
        f"    packed-switch p0, :pswitch_data_0\n\n"
        "    return p0\n\n"
        + "\n".join(cases)
        + "\n    :pswitch_data_0\n"
        f"    .packed-switch 0x{low:x}\n"
        + "\n".join(targets)
        + "\n    .end packed-switch\n.end method\n"
    )


def patch_gamepad(text):
    """Route the keycode through the translation table and add that table."""
    if HELPER in text:
        return text, ["gamepad keys: already patched"]
    get_key = (
        "    invoke-virtual {p1}, Landroid/view/KeyEvent;->getKeyCode()I\n\n"
        "    move-result v0\n"
    )
    call = (
        "    invoke-virtual {p1}, Landroid/view/KeyEvent;->getKeyCode()I\n\n"
        "    move-result v0\n\n"
        f"    invoke-static {{v0}}, Lcom/hatkid/mkxpz/gamepad/Gamepad;->{HELPER}(I)I\n\n"
        "    move-result v0\n"
    )
    method = re.search(r"\.method public processGamepadEvent\(Landroid/view/KeyEvent;\)Z.*?\.end method", text, re.S)
    if not method or text.count(get_key) != 1:
        raise SystemExit("Gamepad.processGamepadEvent does not look like mkxp-z 0.3.0; not patching")
    return text.replace(get_key, call) + map_method(), ["gamepad keys: BUTTON_* now mapped via Gamepad.mapGamepadKey"]


def patch_prefs(text):
    """Default of the show_gamepad preference: true -> false."""
    method = re.search(r"\.method public static showGamepad\(Landroid/content/Context;\)Z.*?\.end method", text, re.S)
    if not method:
        raise SystemExit("Prefs.showGamepad not found; not patching")
    body = method.group(0)
    if "const/4 v1, 0x0" in body:
        return text, ["gamepad default: already hidden"]
    if body.count("const/4 v1, 0x1") != 1:
        raise SystemExit("Prefs.showGamepad does not look like mkxp-z 0.3.0; not patching")
    body = body.replace("const/4 v1, 0x1", "const/4 v1, 0x0")
    return text[: method.start()] + body + text[method.end() :], ["gamepad default: hidden"]


def patch_strings(text):
    old, new = '<string name="app_name">mkxp-z</string>', '<string name="app_name">BLACK SOULS</string>'
    if new in text:
        return text, ["app name: already BLACK SOULS"]
    if old not in text:
        raise SystemExit("app_name string not found; not patching")
    return text.replace(old, new), ["app name: BLACK SOULS"]


def patch_manifest(text):
    """Move the launcher intent filter to MainActivity and export it."""
    activity = lambda name: re.compile(
        r'(<activity\b[^>]*android:name="' + re.escape(name) + r'"[^>]*>)(.*?)(</activity>)', re.S
    )
    launcher, main = activity(LAUNCHER).search(text), activity(MAIN).search(text)
    if not launcher or not main:
        raise SystemExit("LauncherActivity / MainActivity not found in the manifest; not patching")
    if "category.LAUNCHER" in main.group(2):
        return text, ["launcher entry: already on MainActivity"]

    intent_filter = re.search(r"[ \t]*<intent-filter>.*?</intent-filter>[ \t]*", launcher.group(2), re.S)
    if not intent_filter:
        raise SystemExit("no intent filter under LauncherActivity; not patching")
    filter_xml = intent_filter.group(0).strip()

    # Drop it from the launcher (leave a well-formed, empty activity element).
    text = text[: launcher.start(2)] + "\n        " + text[launcher.end(2) :]
    main = activity(MAIN).search(text)
    tag = main.group(1)
    for old, new in (('android:exported="false"', 'android:exported="true"'),
                     ('android:label="mkxp-z"', 'android:label="@string/app_name"')):
        if old not in tag:
            raise SystemExit(f"{old} not found on MainActivity; not patching")
        tag = tag.replace(old, new)
    body = main.group(2).rstrip() + "\n\n        " + filter_xml + "\n        "
    text = text[: main.start()] + tag + body + main.group(3) + text[main.end() :]
    return text, ["launcher entry: moved to MainActivity (exported)"]


def float_literal(value):
    """Smali literal of a float constant."""
    return f"0x{struct.unpack('<I', struct.pack('<f', value))[0]:08x}"


def smali_string(text):
    """A string literal for smali, non-ASCII characters written as \\u escapes."""
    return '"' + text.encode("ascii", "backslashreplace").decode("ascii") + '"'


def touch_layout_method():
    """Smali for `static TouchLayout genericDefault()`: the D-pad plus TOUCH_BUTTONS."""
    touch = "Lcom/hatkid/mkxpz/touch/"
    add = [f"    invoke-interface {{v1, v2}}, Ljava/util/List;->add(Ljava/lang/Object;)Z", ""]
    lines = [
        ".method public static genericDefault()Lcom/hatkid/mkxpz/touch/TouchLayout;",
        "    .locals 9",
        "",
        f"    new-instance v0, {touch}TouchLayout;",
        "",
        f"    invoke-direct {{v0}}, {touch}TouchLayout;-><init>()V",
        "",
        f"    iget-object v1, v0, {touch}TouchLayout;->controls:Ljava/util/List;",
        "",
        f"    new-instance v2, {touch}TouchControl;",
        "",
        '    const-string v3, "dpad"',
        "",
        "    const/4 v4, 0x0",
        "",
        '    const-string v5, ""',
        "",
        f"    const v6, {float_literal(0.13)}    # 0.13f",
        "",
        f"    const v7, {float_literal(0.68)}    # 0.68f",
        "",
        f"    const v8, {float_literal(150.0)}    # 150.0f",
        "",
        f"    invoke-direct/range {{v2 .. v8}}, {touch}TouchControl;-><init>(Ljava/lang/String;ILjava/lang/String;FFF)V",
        "",
    ] + add
    for code, label, x, y in TOUCH_BUTTONS:
        lines += [
            f"    const/16 v2, 0x{code:x}",
            "",
            f'    const-string v3, {smali_string(label)}',
            "",
            f"    const v4, {float_literal(x)}    # {x}f",
            "",
            f"    const v5, {float_literal(y)}    # {y}f",
            "",
            f"    invoke-static {{v2, v3, v4, v5}}, {touch}TouchLayout;->b(ILjava/lang/String;FF)Lcom/hatkid/mkxpz/touch/TouchControl;",
            "",
            "    move-result-object v2",
            "",
        ] + add
    lines += ["    return-object v0", ".end method", ""]
    return "\n".join(lines)


def patch_touch_layout(text):
    """Replace genericDefault() with this game's on-screen layout (TOUCH_BUTTONS)."""
    method = re.search(r"\.method public static genericDefault\(\)Lcom/hatkid/mkxpz/touch/TouchLayout;.*?\.end method\n", text, re.S)
    if not method:
        raise SystemExit("TouchLayout.genericDefault not found; not patching")
    body = method.group(0)
    if smali_string(TOUCH_BUTTONS[0][1]) in body:
        return text, ["touch layout: already patched"]
    if not all(f'"{name}"' in body for name in ("A", "B", "C", "X", "Y", "Z", "SHIFT", "CTRL", "ALT")):
        raise SystemExit("TouchLayout.genericDefault does not look like mkxp-z 0.3.0; not patching")
    return text[: method.start()] + touch_layout_method() + text[method.end() :], \
        ["touch layout: " + " / ".join(label for _code, label, _x, _y in TOUCH_BUTTONS)]


# (file inside the decoded tree, patch) - the names are fixed, never taken from input
PATCHES = [
    (GAMEPAD_SMALI, patch_gamepad),
    (PREFS_SMALI, patch_prefs),
    (TOUCH_SMALI, patch_touch_layout),
    (STRINGS_XML, patch_strings),
    (MANIFEST_XML, patch_manifest),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if len(args) == 2 and args[1] == "--check":
        check_only = True
    elif len(args) == 1:
        check_only = False
    else:
        sys.exit(__doc__)

    # Only ever touch files inside the decoded tree given on the command line:
    # every target is resolved and must be relative to that directory.
    root = Path(args[0]).resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {args[0]}")

    pending = []
    for rel, patch in PATCHES:
        target = (root / rel).resolve()
        if not target.is_relative_to(root) or ".." in Path(rel).parts:
            sys.exit(f"refusing to touch a file outside the decoded directory: {rel}")
        # Text mode normalises CRLF to LF while patching and restores the
        # platform line ending on write, so apktool's output style is kept.
        text = target.read_text(encoding="utf-8")
        patched, notes = patch(text)
        print(f"[{'ok ' if patched == text else 'NEW'}] {rel}: {'; '.join(notes)}")
        if patched != text:
            pending.append((target, rel, patched))

    if check_only:
        sys.exit(1 if pending else 0)
    for target, rel, text in pending:
        if not target.resolve().is_relative_to(root):
            sys.exit(f"refusing to write outside the decoded directory: {rel}")
        target.write_text(text, encoding="utf-8")
        print(f"      wrote {rel}")
    if not pending:
        print("nothing to do: already patched")


main()
