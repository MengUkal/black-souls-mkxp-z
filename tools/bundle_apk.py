"""Turn the patched mkxp-z tree into the all-in-one APK: the game travels inside the APK.

usage: python -I tools/bundle_apk.py <apktool-decoded-dir> --zip <mkxp-z.zip>
          [--android-jar <jar>] [--r8 <jar>] [--java-home <JDK>] [--debuggable]
       python -I tools/bundle_apk.py --compile <out folder>     # only BootstrapActivity -> classes.dex

The JDK is taken from JAVA_HOME (tools/build_apk.sh exports it) unless --java-home is given.

Run it after tools/patch_apk.py on the same decoded tree (tools/build_apk.sh
--bundle does both), then build and sign as usual.  --debuggable is for tests
only: it lets "adb shell run-as com.hatkid.mkxpz" into the app's private
storage, to look at the unpacked game and the saves, put test saves there and
remove them again.  Never ship such an APK.  What it adds:

  1. classes2.dex: BootstrapActivity (tools/bundle/src), compiled here from
     source with javac + d8.  It is the desktop entry of the all-in-one APK:
     the first start unpacks assets/game.zip into the app's private storage
     (files/games/BLACK SOULS) and starts MainActivity on that folder, which
     needs no storage permission at all; later starts go straight to the game.
     tools/bundle/stubs holds the signatures of the two runtime classes it
     calls; the real ones are in classes.dex already.
  2. assets/game.zip, the zip the small APK asks the user to extract by hand
     (tools/make_phone_zip.py): one top-level folder with Game.ini in it.  It
     is stored, not deflated, and assets/game.version carries a fingerprint of
     its entry list, by which the bootstrap tells a complete unpack from an
     interrupted one.
  3. AndroidManifest.xml: the MAIN/LAUNCHER intent filter moves from
     MainActivity to BootstrapActivity, and MainActivity is no longer exported.
  4. The on-screen gamepad is shown by default: this APK is for phones, which
     have no buttons.  (patch_apk.py hides it for the handheld; the in-game
     menu still toggles it.)
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "bundle"
DEFAULT_ANDROID_JAR = ROOT / "dl" / "android" / "android-34.jar"  # SDK platform 34's android.jar
DEFAULT_R8 = ROOT / "dl" / "r8" / "r8-8.5.35.jar"
GAME_ZIP = "assets/game.zip"
GAME_VERSION = "assets/game.version"
TOP_FOLDER = "mkxp-z"  # of mkxp-z.zip; the runtime's ZipUtil strips it
MANIFEST_XML = "AndroidManifest.xml"
APKTOOL_YML = "apktool.yml"
PREFS_SMALI = "smali/com/hatkid/mkxpz/Prefs.smali"
MAIN = "com.hatkid.mkxpz.MainActivity"
BOOTSTRAP = "com.hatkid.mkxpz.BootstrapActivity"
MIN_SDK = 19  # of the APK (apktool.yml)


def inside(root, rel):
    """Path of `rel` under the decoded directory `root`, which it must not leave."""
    root = Path(root).resolve()
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise SystemExit(f"refusing to touch a file outside the decoded directory: {rel}")
    return path


def compile_bootstrap(java_home, android_jar, r8):
    """BootstrapActivity as a dex (bytes): javac against the stubs, then d8."""
    for f in (android_jar, r8):
        if not Path(f).is_file():
            sys.exit(f"missing: {f} (see README, 下载清单)")
    exe = ".exe" if os.name == "nt" else ""
    javac = str(Path(java_home) / "bin" / ("javac" + exe))
    java = str(Path(java_home) / "bin" / ("java" + exe))
    common = [javac, "--release", "8", "-encoding", "UTF-8", "-Xlint:-options"]
    with tempfile.TemporaryDirectory(prefix="mkxpz-bundle-") as tmp:
        tmp = Path(tmp).resolve()
        stubs, classes, dex = (tmp / n for n in ("stubs", "classes", "dex"))
        for d in (stubs, classes, dex):
            d.mkdir()
        # The stubs are only compiled, never dexed: the runtime's classes are in classes.dex.
        # They still go on d8's classpath, as a jar, so that it can see the interfaces it
        # implements have no default methods.
        subprocess.run(common + ["-cp", str(android_jar), "-d", str(stubs),
                                 *map(str, sorted((SRC / "stubs").rglob("*.java")))], check=True)
        stubs_jar = tmp / "stubs.jar"
        with zipfile.ZipFile(stubs_jar, "w") as jar:
            for f in sorted(stubs.rglob("*.class")):
                jar.write(f, f.relative_to(stubs).as_posix())
        subprocess.run(common + ["-cp", os.pathsep.join([str(android_jar), str(stubs)]), "-d", str(classes),
                                 *map(str, sorted((SRC / "src").rglob("*.java")))], check=True)
        subprocess.run([java, "-cp", str(r8), "com.android.tools.r8.D8", "--release", "--min-api", str(MIN_SDK),
                        "--lib", str(android_jar), "--classpath", str(stubs_jar), "--output", str(dex),
                        *map(str, sorted(classes.rglob("*.class")))], check=True)
        return (dex / "classes.dex").read_bytes()


def zip_fingerprint(zip_path):
    """Fingerprint of the zip's entry list (name, size, CRC): changes when the game or the overlay do."""
    with zipfile.ZipFile(zip_path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
    tops = {i.filename.split("/")[0] for i in infos}
    if len(tops) != 1 or f"{TOP_FOLDER}/Game.ini" not in {i.filename for i in infos}:
        sys.exit(f"not a game zip with one top-level folder '{TOP_FOLDER}/': {zip_path}")
    summary = "\n".join(f"{i.filename}\t{i.file_size}\t{i.CRC:08x}" for i in sorted(infos, key=lambda i: i.filename))
    return hashlib.sha256(summary.encode("utf-8")).hexdigest()[:16], len(infos)


def patch_manifest(text):
    """Move the launcher intent filter to BootstrapActivity; MainActivity back to not exported."""
    activity = lambda name: re.compile(
        r'(<activity\b[^>]*android:name="' + re.escape(name) + r'"[^>]*>)(.*?)(</activity>)', re.S
    )
    boot = activity(BOOTSTRAP).search(text)
    if boot:
        if "category.LAUNCHER" not in boot.group(2):
            raise SystemExit("BootstrapActivity is in the manifest without the launcher filter; not patching")
        return text, ["launcher entry: already on BootstrapActivity"]
    main = activity(MAIN).search(text)
    if not main:
        raise SystemExit("MainActivity not found in the manifest; not patching")
    intent_filter = re.search(r"[ \t]*<intent-filter>.*?</intent-filter>[ \t]*", main.group(2), re.S)
    if not intent_filter:
        raise SystemExit("no intent filter under MainActivity: run tools/patch_apk.py first")
    filter_xml = intent_filter.group(0).strip()

    # Leave MainActivity well-formed without it; from now on only the bootstrap starts it (same app).
    text = text[: main.start(2)] + "\n        " + text[main.end(2):]
    main = activity(MAIN).search(text)
    if 'android:exported="true"' not in main.group(1):
        raise SystemExit("MainActivity is not exported; expected the result of tools/patch_apk.py")
    tag = main.group(1).replace('android:exported="true"', 'android:exported="false"')
    bootstrap = (
        '        <activity android:exported="true" android:label="@string/app_name"'
        f' android:name="{BOOTSTRAP}" android:screenOrientation="sensorLandscape"'
        ' android:theme="@style/LauncherTheme">\n'
        "            " + filter_xml + "\n"
        "        </activity>\n"
    )
    text = text[: main.start()] + bootstrap + "        " + tag + text[main.end(1):]
    return text, ["launcher entry: moved to BootstrapActivity (MainActivity no longer exported)"]


def patch_apktool_yml(text):
    """apktool's list of what aapt2 must not compress (apktool.yml doNotCompress) plus "zip"."""
    block = re.search(r"^doNotCompress:[ \t]*\n((?:- .*(?:\n|$))*)", text, re.M)
    if not block:
        raise SystemExit("doNotCompress list not found in apktool.yml; not patching")
    items = [line[2:].strip() for line in block.group(1).splitlines() if line.startswith("- ")]
    if "zip" in items:
        return text, ["game.zip: already stored uncompressed"]
    new_block = "doNotCompress:\n" + "".join(f"- {item}\n" for item in items + ["zip"])
    return text[: block.start()] + new_block + text[block.end():], ["game.zip: stored uncompressed (doNotCompress + zip)"]


def patch_prefs(text):
    """Default of the show_gamepad preference: false (patch_apk.py) -> true; phones have no buttons."""
    method = re.search(r"\.method public static showGamepad\(Landroid/content/Context;\)Z.*?\.end method", text, re.S)
    if not method:
        raise SystemExit("Prefs.showGamepad not found; not patching")
    body = method.group(0)
    if "const/4 v1, 0x0" not in body:
        return text, ["gamepad default: already shown"]
    if body.count("const/4 v1, 0x0") != 1:
        raise SystemExit("Prefs.showGamepad does not look like the patched mkxp-z 0.3.0; not patching")
    body = body.replace("const/4 v1, 0x0", "const/4 v1, 0x1")
    return text[: method.start()] + body + text[method.end():], ["gamepad default: shown"]


def patch_debuggable(text):
    """Tests only: android:debuggable="true" on <application>, so that adb run-as can enter the private storage."""
    if 'android:debuggable="true"' in text:
        return text, ["debuggable: already set"]
    if text.count("<application ") != 1:
        raise SystemExit("<application> not found once in the manifest; not patching")
    return text.replace("<application ", '<application android:debuggable="true" ', 1), ["debuggable: set (test build)"]


def patch_file(root, rel, patch):
    """Apply `patch` to one text file of the decoded tree; writes it back only when it changed."""
    target = inside(root, rel)
    text = target.read_text(encoding="utf-8")
    patched, notes = patch(text)
    print(f"[{'ok ' if patched == text else 'NEW'}] {rel}: {'; '.join(notes)}")
    if patched != text:
        target.write_text(patched, encoding="utf-8")


def need_java(java_home):
    """The JDK to compile with: --java-home, else JAVA_HOME (tools/build_apk.sh exports it)."""
    if java_home is None:
        sys.exit("JAVA_HOME is not set (a JDK with javac) and --java-home was not given")
    return java_home


def main():
    args = sys.argv[1:]
    java_home = Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None
    android_jar, r8 = DEFAULT_ANDROID_JAR, DEFAULT_R8

    if len(args) == 2 and args[0] == "--compile":  # toolchain check: the bootstrap alone
        dex = compile_bootstrap(need_java(java_home), android_jar, r8)
        Path(sys.argv[2]).resolve().mkdir(parents=True, exist_ok=True)
        Path(sys.argv[2]).joinpath("classes.dex").write_bytes(dex)
        print(f"classes.dex: {len(dex)} bytes -> {args[1]}")
        return

    root = zip_path = debuggable = None
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--android-jar", "--r8", "--java-home", "--zip"):
            if i + 1 >= len(args):
                sys.exit(__doc__)
            if a == "--android-jar":
                android_jar = Path(args[i + 1])
            elif a == "--r8":
                r8 = Path(args[i + 1])
            elif a == "--java-home":
                java_home = Path(args[i + 1])
            else:
                zip_path = Path(args[i + 1])
            i += 2
        elif a == "--debuggable":
            debuggable = True
            i += 1
        elif root is None and not a.startswith("--"):
            root = Path(a).resolve()
            i += 1
        else:
            sys.exit(__doc__)
    if root is None or zip_path is None or not root.is_dir():
        sys.exit(__doc__)

    dex = compile_bootstrap(need_java(java_home), android_jar, r8)
    inside(root, "classes2.dex").write_bytes(dex)
    print(f"[NEW] classes2.dex: BootstrapActivity, {len(dex)} bytes")

    fingerprint, count = zip_fingerprint(zip_path)
    inside(root, GAME_ZIP).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(zip_path, inside(root, GAME_ZIP))
    inside(root, GAME_VERSION).write_text(fingerprint + "\n", encoding="utf-8")
    print(f"[NEW] {GAME_ZIP}: {count} files, fingerprint {fingerprint}")

    patch_file(root, MANIFEST_XML, patch_manifest)
    patch_file(root, APKTOOL_YML, patch_apktool_yml)
    patch_file(root, PREFS_SMALI, patch_prefs)
    if debuggable:
        patch_file(root, MANIFEST_XML, patch_debuggable)


if __name__ == "__main__":
    main()
