# BLACK SOULS：用 mkxp-z 原生运行（安卓 / 掌机）

> [!IMPORTANT]
> **本仓库仅供学习参考。** 仓库里只有自己写的脚本、配置和文档，**不含任何游戏数据**——没有游戏本体、补丁、存档，也没有打包好的 APK。
> BLACK SOULS 的版权归它的作者，想玩游戏请通过 Steam 购买正版。**如涉及版权问题，仓库会立即下架。** 完整说明见 [DISCLAIMER.md](DISCLAIMER.md)。

把 Steam 版 BLACK SOULS（RPG Maker VX Ace / RGSS3）放到安卓掌机上，用开源运行时 **mkxp-z 原生运行**：
中文正常、实体按键全部可用、点桌面图标直接进游戏、能存能读。手机上另有一个“装完即玩”的**一体包 APK**。

这里记录的是完整做法和踩过的坑，给两类人看：

- 想在掌机或手机上玩这款游戏的人——需要你自己持有正版游戏，再照着[动手做一遍](#动手做一遍)。
- 想把自己的 RPG Maker 游戏搬上安卓的人——先看[原理](#原理)，再跳到[换一款游戏](#换一款游戏)。

## 目录

- [这是什么](#这是什么)
- [原理](#原理)
- [做到了什么](#做到了什么)
- [按键方案](#按键方案)
- [动手做一遍](#动手做一遍)
- [踩过的坑](#踩过的坑)
- [一体包](#一体包)
- [换一款游戏](#换一款游戏)
- [目录说明](#目录说明)
- [工具与许可证](#工具与许可证)

## 这是什么

| | |
| --- | --- |
| 游戏 | Steam 版 BLACK SOULS，RPG Maker VX Ace（RGSS3）+ 简中补丁，分辨率 640×480 |
| 设备 | Retroid Pocket Nova（骁龙 8 Gen 2，Android 13，arm64，1280×960）。别的安卓设备没测过，但方法是一样的 |
| 运行时 | [mkxp-z 安卓版](https://github.com/BookerRues9/mkxp-z-android-reworked)（GPLv2+，tag 1.0.2，APK 0.3.0） |

做出来的东西有两个，**都不在本仓库里**，要用自己的游戏和这里的脚本生成：

| 成品 | 给谁用 | 游戏放哪 | 权限 | 虚拟手柄 |
| --- | --- | --- | --- | --- |
| `BLACK SOULS.apk`（约 15 MB） | 有实体按键的掌机 | 设备的 `/sdcard/mkxp-z/` | 需要“所有文件访问” | 默认隐藏 |
| `BLACK SOULS-all-in-one.apk`（约 789 MB） | 手机 | 打包在 APK 里，首次启动自动释放 | 不需要任何权限 | 默认显示 |

游戏自己的文件一个都不用改，只是在外面挂了一个很小的按键补丁（`overlay/` 里两个文件）。

## 原理

RPG Maker 的游戏由三部分组成：**游戏数据、Ruby 脚本、引擎**。引擎叫 RGSS，在 Windows 上就是 `Game.exe`，它负责画面、声音和输入，里面还带着一个 Ruby 解释器去跑游戏脚本。

mkxp-z 是 RGSS 的开源重实现。编译成 arm64 原生库以后，它替掉了 `Game.exe` 这个角色：

```
Windows：  Game.exe（RGSS 引擎，内嵌 Ruby）                  ──运行──▶  游戏数据 + Ruby 脚本
安卓：     mkxp-z（RGSS 的开源重实现，arm64 原生库，          ──运行──▶  同一份游戏数据 + Ruby 脚本
           SDL2 负责画面和输入，OpenAL 负责声音，真正的 Ruby）
```

所以这是**原生运行**：

- 不是模拟器。没有去模拟一台 Windows 或者 x86 电脑，CPU 跑的就是 arm64 的原生代码。
- 不是 Wine、Box64 那类转译层。
- 也不是“把游戏代码移植过来”。游戏的数据和脚本原样搬过去，换的只是引擎。

这个游戏有一处要先处理：它的 `Game.rgss3a` 是**自定义加密**的归档（不是标准的 RGSSAD），mkxp-z 读不了，所以得先在电脑上解包成散装文件（`tools/bs_unpack.py`）。标准的 `.rgssad` / `.rgss2a` / `.rgss3a` 归档 mkxp-z 本来就能直接读，不需要这一步。

## 做到了什么

全部在 Retroid Pocket Nova 上实测过（2026-12-05）：

- 中文正常显示。
- 实体按键全部可用，包括战斗和结束游戏。
- 桌面图标点开直接进游戏，不用先进启动器。
- 掌机上自己存的档能读回来。
- 屏幕虚拟手柄按这个游戏重排过，一个按钮只干一件事。
- 一体包：第一次启动释放文件、直接进游戏、第二次启动跳过释放、存档读写，都验过。

**还没测过的**，照实说：

- 一体包没有在真手机上试过（安装器能不能装 789 MB 的 APK、虚拟按键在手机长屏上的位置）。
- 一体包释放到一半被打断之后会怎样。
- 开新游戏的开场剧情。
- 掌机上的存档拷回电脑。
- L1 / R1 翻页、L3 / R3 的作用，是按游戏脚本和按键绑定推出来的，没找到能触发的场景。

### 截图

| | | |
| --- | --- | --- |
| <img src="docs/shots/01-launcher-detected.png" width="260" alt="原版启动器识别到游戏"> | <img src="docs/shots/02-title-virtual-gamepad.png" width="260" alt="最初的现场：中文是方框，虚拟手柄是通用布局"> | <img src="docs/shots/03-title-after-physical-keys.png" width="260" alt="实体按键生效"> |
| ① 原版 mkxp-z 的启动器认出了游戏 | ② 最初的现场：中文全是方框，虚拟手柄是通用布局 | ③ 实体按键映射生效 |
| <img src="docs/shots/04-title-chinese-fixed.png" width="260" alt="中文修好以后"> | <img src="docs/shots/05-standalone-direct-launch.png" width="260" alt="独立图标直进游戏"> | <img src="docs/shots/06-menu-opened-by-Y.png" width="260" alt="按 Y 打开菜单"> |
| ④ 修好字体以后 | ⑤ 改包后的 APK，点图标直接进标题画面 | ⑥ 地图上按 Y 打开菜单 |
| <img src="docs/shots/07-map-after-B-no-menu.png" width="260" alt="按 B 不开菜单"> | <img src="docs/shots/08-saved-on-device-slot2.png" width="260" alt="在掌机上存档"> | <img src="docs/shots/09-load-list-with-device-save.png" width="260" alt="读档列表"> |
| ⑦ 地图上按 B 不开菜单 | ⑧ 在掌机上存进档位 2 | ⑨ 「继续游戏」里出现掌机上的存档 |
| <img src="docs/shots/10-touch-gamepad-layout.png" width="260" alt="重排后的虚拟手柄"> | <img src="docs/shots/11-all-in-one-unpacking.png" width="260" alt="一体包首次启动"> | <img src="docs/shots/12-all-in-one-title.png" width="260" alt="一体包进入标题画面"> |
| ⑩ 重排后的虚拟手柄，按钮上直接写作用 | ⑪ 一体包第一次启动：释放游戏文件 | ⑫ 释放完直接到标题画面，虚拟手柄已显示 |
| <img src="docs/shots/13-all-in-one-saves-in-file-picker.png" width="260" alt="文件选择界面里的存档"> | | |
| ⑬ 任何应用的“选择文件”界面里都能看到一体包的存档 | | |

## 按键方案

### 掌机的实体按键

| 掌机按键 | 补丁发给游戏的键 | RGSS 按钮 | 作用 | 实测 |
| --- | --- | --- | --- | --- |
| 十字键 / 左摇杆 | —（运行时原本就处理） | 方向 | 移动光标、走路 | ✓ |
| A | Z | C | 确认、对话、调查 | ✓ |
| B | X | B | 取消 / 返回；**地图上不开菜单** | ✓ |
| Y | Esc | B | 地图上开菜单；菜单里是返回 | ✓ |
| X | 左 Shift | A | 按住跑步 | ✓ |
| L2 / R2 | 左 Shift | A | 按住跑步 | ✓ |
| L1 / R1 | Q / W | L / R | 翻页（长列表、战斗中切换目标） | 未实测 |
| L3 / R3（按下摇杆） | D | Z | 道具合成界面切换窗口 | 未实测 |
| Start / Select | Esc | B | 地图上开菜单；菜单里是返回 | ✓ |

B 和“菜单”为什么要分开、怎么分开的，见[踩过的坑](#踩过的坑)第 3 条。想改成别的键位，只动 `tools/patch_apk.py` 里的 `KEY_MAP`。

### 屏幕虚拟手柄

手机上用，掌机上也能从屏幕上方的「≡」菜单打开。按钮上写的字就是它的作用：

| 按钮 | 发给游戏的键 | 作用 | 实测 |
| --- | --- | --- | --- |
| 方向键 | 方向键 | 移动光标、走路 | ✓ |
| 确认 | Z | 确认、对话、调查 | ✓ |
| 取消 | X | 取消 / 返回；地图上不开菜单 | ✓ |
| 跑步 | 左 Shift | 按住跑步 | ✓ |
| 菜单 | Esc | 地图上开菜单；菜单里是返回 | ✓ |
| 切换 | D | 道具合成界面切换窗口 | 未实测 |
| 上页 / 下页 | Q / W | 翻页 | 未实测 |

位置和大小可以在「≡」→ Edit touch controls 里调。在那里保存过布局的话，保存的布局优先于默认布局。想改默认布局，只动 `tools/patch_apk.py` 里的 `TOUCH_BUTTONS`。

## 动手做一遍

下面每一步都在 Windows + Git Bash 上跑通过。命令都在仓库根目录执行。

### 0. 准备

1. **游戏**：Steam 版 BLACK SOULS。**游戏目录只读，任何一步都不改它。** 下文用 `GAME` 指代这个目录，比如：

   ```bash
   GAME="C:/Program Files (x86)/Steam/steamapps/common/BLACK SOULS"
   ```

   路径用 `C:/…` 这种写法，不要用 `/c/…`。

2. **电脑上的软件**：Git Bash、Python 3、JDK（要有 `java`、`keytool`、`javac`）、[Android platform-tools](https://developer.android.com/tools/releases/platform-tools)（adb）。

3. **下载工具**，放进 `dl/`（都不入库）：

   | 放到 | 大小（字节） | 地址 |
   | --- | --- | --- |
   | `dl/original-apk/mkxp-z-0.3.0-arm64-v8a-release.apk` | 15,068,606 | `https://github.com/BookerRues9/mkxp-z-android-reworked/releases/download/1.0.2/mkxp-z-0.3.0-arm64-v8a-release.apk` |
   | `dl/apktool/apktool_3.0.3.jar` | 15,478,013 | `https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar` |
   | `dl/uber-apk-signer/uber-apk-signer-1.3.0.jar` | 3,208,194 | `https://github.com/patrickfav/uber-apk-signer/releases/download/v1.3.0/uber-apk-signer-1.3.0.jar` |
   | `dl/android/android-34.jar`（做一体包才要） | 26,439,984 | 从 <https://dl.google.com/android/repository/platform-34-ext12_r01.zip> 里取出 `android-34-ext12/android.jar` |
   | `dl/r8/r8-8.5.35.jar`（做一体包才要） | 16,745,967 | `https://dl.google.com/android/maven2/com/android/tools/r8/8.5.35/r8-8.5.35.jar` |

   ```
   3f330963902487ad1aebdebcc343dc4aa48991d87dec6e3cbd6d22295fe35c67  mkxp-z-0.3.0-arm64-v8a-release.apk
   dbf930b076c6b9be08d57c449cacefc3bdd6b71ebd59b3066fc0e1f5b14f9423  apktool_3.0.3.jar
   e1299fd6fcf4da527dd53735b56127e8ea922a321128123b9c32d619bba1d835  uber-apk-signer-1.3.0.jar
   cacbe3424c397500d0061159c61302dbfd83c7e2585474b99d3a3e4c71a7133f  android-34.jar
   4733945987ee0a840fafc34080b135259e01678412e07212b23f706334290294  r8-8.5.35.jar
   ```

4. **生成自己的签名钥匙**。APK 必须签名才能安装，而且以后要更新就必须一直用同一把：

   ```bash
   mkdir -p dl/keystore
   keytool -genkeypair -keystore dl/keystore/black-souls-port.jks -alias black-souls-port -keyalg RSA -keysize 2048 -validity 36500
   ```

   把刚才设的密码原样写进 `dl/keystore/keystore-password.txt`（只有一行，不要有引号和空格）。**把 `dl/keystore/` 另外备份好**：钥匙丢了，以后做出来的 APK 就不能覆盖安装，只能卸载重装，存档会一起没掉。

5. **写下自己电脑上的路径**。建一个 `tools/local.env`（这个文件不入库）：

   ```bash
   JAVA_HOME="C:/Program Files/Java/jdk-21"                                   # 有 javac 的 JDK
   GAME_EXE="C:/Program Files (x86)/Steam/steamapps/common/BLACK SOULS/Game.exe"  # 只读，用来取图标
   # CERT_SHA256="…"   # 可选，见下
   ```

   两个变量也可以直接在命令行前面给出，比如 `JAVA_HOME=… bash tools/build_apk.sh`。

### 1. 解包并拼出安卓上的游戏目录

约半分钟，只读游戏目录：

```bash
python -I tools/bs_unpack.py "$GAME/Game.rgss3a" out/extracted out/manifest.json
python -I tools/bs_stage.py --game "$GAME" --archive out/extracted --out out/game
```

得到 `out/game/`：解包出来的文件 + 游戏自带的散装资源 + `Fonts/` 里的中文字体，不带存档。这个游戏解出 821 个条目，拼出来 1708 个文件、约 817 MB。

游戏用的是标准的 `.rgss3a` 归档的话，没有第一步，把游戏目录里的东西准备好就行（字体怎么放见[踩过的坑](#踩过的坑)第 1 条）。

### 2. 做独立 APK（掌机用）

约 30 秒：

```bash
bash tools/build_apk.sh
```

脚本每次都从原版 APK 重新做起，不依赖上一次留下的东西：

1. 校验原版 APK 的 SHA-256。
2. apktool 解包。
3. `tools/patch_apk.py` 打补丁：实体按键表、桌面入口挪到 `MainActivity`（点图标直进游戏）、应用名、虚拟手柄默认隐藏、虚拟手柄默认布局。
4. `tools/exe_icon.py` 从 `Game.exe` 里取最大的图标，生成各分辨率的启动图标。
5. apktool 回编，uber-apk-signer 对齐并签名。

产物是 `out/apk/BLACK SOULS.apk`。

**证书校验（可选）**：把钥匙的证书指纹写进 `tools/local.env` 的 `CERT_SHA256`，脚本每次都会检查签出来的是不是这把钥匙，不是就中止：

```bash
keytool -list -v -keystore dl/keystore/black-souls-port.jks | grep SHA256
```

把打印出来的那串字符去掉冒号填进去即可。

### 3. 装到掌机上

```bash
adb install -r "out/apk/BLACK SOULS.apk"                    # 装过官方原版的话先 adb uninstall com.hatkid.mkxpz（签名不同）
adb shell appops set --uid com.hatkid.mkxpz MANAGE_EXTERNAL_STORAGE allow   # 打开“所有文件访问”
adb push out/game/. /sdcard/mkxp-z/                         # Git Bash 下命令前面加 MSYS_NO_PATHCONV=1
adb push overlay/bs_android_keys.rb overlay/mkxp.json /sdcard/mkxp-z/
```

最后两个文件是按键补丁，必须和游戏放在一起。以后更新 APK 还是 `adb install -r`：签名一样，不用卸载，存档和设置都保留。

### 4. 测试

`tools/rc.sh` 是几个 adb 操作的封装：按键、截图、看日志。

```bash
bash tools/rc.sh press Y              # 按一下，默认 300 毫秒
bash tools/rc.sh hold "L2 LEFT" 1000  # 组合按住
bash tools/rc.sh shot <名字>           # 截图到 tmp/<名字>.png
```

它用 `sendevent` 往掌机自己的输入设备里写事件，设备路径（`/dev/input/event7`）是 Retroid Pocket Nova 上的，换设备要先改。键名见脚本顶部的注释。

### 5. 交付文件夹（可选）

```bash
bash tools/make_delivery.sh            # 生成 out/delivery/BLACK SOULS 安卓移植/
bash tools/make_delivery.sh --push     # 顺便推到掌机的 /sdcard/BLACK SOULS 安卓移植/
```

里面有：改包 APK、原版 APK、按键补丁、签名钥匙、`使用说明.txt`、`开源许可与源码地址.txt`。

### 6. 手机包

```bash
bash tools/make_phone_package.sh       # 约 4 分钟，得到 out/phone/
```

- `BLACK SOULS-all-in-one.apk`——**发这一个文件就够**，装上点开即玩，不需要任何权限。怎么做的见[一体包](#一体包)。
- `手机安装步骤.txt`。
- `小体积备选/`：手机空间不够时用的小 APK + 游戏目录的 zip，要自己解压、给权限、手动打开虚拟手柄。

只做一体包：`bash tools/build_apk.sh --bundle <mkxp-z.zip>`，zip 由 `python -I tools/make_phone_zip.py --game out/game --out <文件夹>` 生成。

### 7. 看日志

```bash
adb logcat -s mkxp                          # 运行时的输出
adb logcat | grep "Unknown keycode"         # 应该是 0 条
```

游戏进程名是 `com.hatkid.mkxpz:game`。

## 踩过的坑

按卡住的顺序。前四个是花时间最多的。

1. **中文全是方框 → 字体没放进游戏目录。** mkxp-z 找字体的规则（`font.cpp`、`filesystem.cpp`）：只扫描游戏目录**顶层**那个叫 `fonts` 的目录（不分大小写）里**直接放着**的 `.ttf` / `.otf`，按字体的内部族名登记。汉化补丁要的字体 `Lolita` 得摊平放到 `Fonts/` 里。另外拼装目录时不能既拷游戏自带的 `fonts/`、又另外建一个 `Fonts/`——在 Windows 上这是**同一个目录**，后一步会把前一步放进去的字体删掉。`tools/bs_stage.py` 现在两个来源都跳过 `fonts`，由脚本统一生成 `Fonts/`，结尾自检字体在不在。
2. **实体键 A / B / X / Y 没反应 → 运行时把手柄键码原样交给了 SDL。** mkxp-z 安卓版 0.3.0 的 `Gamepad.processGamepadEvent` 对带 GAMEPAD / DPAD 来源的设备，把安卓的 `KEYCODE_BUTTON_A/B/…`（96–107）原样转给 `SDLActivity.onNativeKeyDown`，SDL 只认键盘键码，logcat 里全是 `SDL: Unknown keycode 96…`。十字键的键码（19–22）SDL 本来就认识，摇杆轴走另一条路，所以一直正常。修法：`tools/patch_apk.py` 在 smali 里插入 `Gamepad.mapGamepadKey(I)I`，把每个手柄键码翻译成 SDL 认识的键盘键码（`KEY_MAP`），再由 mkxp-z 的默认绑定落到 RGSS 按钮（Z→C，X→B，Esc→B，A/S/D→X/Y/Z，Q/W→L/R，左 Shift→A）。
3. **B 既取消又开菜单 → 游戏自己把两件事绑在同一个按钮上。** VX Ace 的默认脚本用 `Input.trigger?(:B)` 在地图上开菜单，而 B 同时也是取消键，只改键码分不开。所以加了一层脚本补丁 `overlay/bs_android_keys.rb`：给 `Input.trigger?` 包一层，只在 `Scene_Map#update_call_menu` 执行期间，让 `:B` 只在 **Esc 键按着**时才算触发。别处的 `:B` 原样放行，B 在菜单里照常是返回。`overlay/mkxp.json` 里用 `preloadScript` 让 mkxp-z 把它当**预加载脚本**执行；那时 `Scene_Map` 还不存在，所以用 `Module.prepend` 挂 `method_added`，等游戏定义这个方法的那一刻把它包住。
4. **虚拟手柄的默认布局是通用的，一半按钮对这个游戏没用 → 重排。** 运行时的默认布局给按钮标的是 RGSS 名字（A/B/C/X/Y/Z…），而 mkxp-z 的默认绑定里 C 键没绑任何功能，RGSS 的 X / Y 这个游戏也从不读；虚拟手柄上还没有 Esc / Start，配上第 3 条的补丁就开不了菜单。`tools/patch_apk.py` 用一张表（`TOUCH_BUTTONS`）重新生成默认布局：按钮按作用命名、一职一键。虚拟手柄发的是和实体键同一套键，游戏那边的补丁不用区分设备。
5. **预加载脚本抛异常会被运行时静默吞掉。** 一定要自己写日志标记。`bs_android_keys.rb` 用 `System.puts` 写了两行，`adb logcat -s mkxp` 里能看到 `bs_android_keys: loaded` 和 `bs_android_keys: Scene_Map#update_call_menu wrapped`，没有就是没生效。
6. **`adb shell input keyevent` 对这个游戏没用。** 它是零时长的按下即抬起，游戏每帧只采样一次按键状态，看不到；手柄的 `BUTTON_*` 也不是 keyevent 认识的名字。要用 `sendevent` 往手柄自己的输入设备里写带持续时间的按下 / 抬起。这台掌机的十字键是 `ABS_HAT0X/Y` 轴，不是四个按键。
7. **掌机息屏后游戏是暂停的。** 注入按键没反应时，先看 `dumpsys power | grep mWakefulness`；唤醒用 `input keyevent KEYCODE_WAKEUP`，再 `wm dismiss-keyguard`。
8. **虚拟手柄可以用触摸注入来测**：`adb shell input swipe X Y X Y 300`（按住 300 毫秒），坐标按 `TOUCH_BUTTONS` 里的比例乘屏幕宽高。但多指没法注入（两个并发的 `input swipe` 会互相取消），也不能拿触摸配实体键——一来实体键事件，运行时就把虚拟手柄自动隐藏。
9. **菜单的光标会记住上次停在哪儿。** 自动化操作前先截图确认，否则“按下、再按确认”可能选中完全不同的一项。
10. **`adb shell` 的输出每行带 `\r`**，和本地比对文件列表之前要先 `tr -d '\r'`；两边都用 `LC_ALL=C sort`，否则日文文件名的排序不同。
11. **掌机自己存的档比 PC 存档大**（181,304 对 81,844 字节），属于正常，读回没有问题。
12. **一体包的 `game.zip` 要让 aapt2 原样存放**：`apktool.yml` 的 `doNotCompress` 里加 `zip`（脚本会改），否则构建时会白白把 800 多 MB 再压一遍。打完可以用 Python 的 `zipfile` 看 `assets/game.zip` 的 `compress_type` 是不是 0。
13. **d8 的 `--lib` 要用 SDK 的 `android.jar`**（里面有 `java.*`）。运行时自带的类（`ZipUtil` 等）不在编译类路径上，所以 `tools/bundle/stubs/` 里有只含签名的桩，编出来的 class 打成 jar 给 d8 当 `--classpath`。桩本身不进 dex。
14. **用 `adb shell "… cat > 文件" < 本地文件` 传二进制会被截断**（stdin 被当成终端），要用 `adb exec-in`。
15. **一体包的存档在私有目录里**，普通 adb 删不到，游戏里也没有“删除存档”。所以测试一律用 `--debuggable` 的包（可以 `adb shell run-as com.hatkid.mkxpz` 进私有目录），测完清干净再换回正式包。这种 APK 不要发出去。

## 一体包

掌机用的那个小 APK 不含游戏，放到手机上要另外解压 800 多 MB 的 zip、给“所有文件访问”权限、手动打开虚拟手柄。一体包把这些全省了：

- **怎么工作**：游戏目录打成 `mkxp-z.zip` 原样放进 APK 的 `assets/game.zip`；桌面入口换成一个很小的启动页 `BootstrapActivity`（源码在 `tools/bundle/src/`，用 javac + d8 编成 `classes2.dex`）。第一次打开它把 zip 释放到应用私有目录 `files/games/BLACK SOULS/`（复用运行时自带的 `ZipUtil.extract`，带防路径穿越），再带着 `mkxpz.game_path` 启动 `MainActivity`；之后每次直接启动游戏。游戏目录的路径本来就是 Java 经 `GAME_PATH` 传给 native 的，所以不用重编 native。
- **完成标记**：`files/games/BLACK SOULS.installed.<指纹>` 是个空目录，指纹是 zip 条目清单（文件名、大小、CRC）的散列，写在 `assets/game.version` 里。没有当前指纹的标记就重新释放一遍、盖在原有文件上，所以中途被打断不会留下“半套”游戏；换新版一体包也是这样覆盖。存档不在 zip 里，所以保留。
- **不需要权限**：游戏和存档都在应用私有目录，“受限设置”的坑也就没了。
- **存档**在 `files/games/BLACK SOULS/Save01.rvdata2`……普通文件管理器看不到。运行时自带一个文件提供器：在任何应用的“选择文件”界面里有一项「BLACK SOULS」（里面是 games / runtime / touch），能进去拷出、拷入存档。**卸载应用 = 存档一起删除；覆盖安装会保留。**
- **代价**：APK 789 MB（827,520,554 字节）。安装时手机上同时有三份——传过去的安装包、装进系统的应用、释放出来的游戏（约 821 MB）——所以要留出约 2.5 GB；装完删掉安装包，之后长期占用约 1.6 GB。第一次打开要先释放（掌机上 11 秒、1710 个文件）。

## 换一款游戏

这套做法不只对这一款游戏有效。换一款 RPG Maker XP / VX / VX Ace 的游戏，要动的地方：

1. **游戏归档**。标准的 `.rgssad` / `.rgss2a` / `.rgss3a` mkxp-z 能直接读，不用解包。自定义加密的才需要写一个类似 `tools/bs_unpack.py` 的解包器。
2. **名字和图标**：应用名、游戏目录名、游戏 id 在 `tools/patch_apk.py` 和 `tools/bundle_apk.py` 里；图标由 `tools/exe_icon.py` 从 `Game.exe` 里取。
3. **字体**：游戏脚本 `Font.default_name` 要什么字体，就把它放到游戏目录顶层的 `Fonts/` 里（规则见[踩过的坑](#踩过的坑)第 1 条）。
4. **按键**：`KEY_MAP` 和 `TOUCH_BUTTONS` 按这款游戏怎么用按键来改。要不要“菜单键补丁”，看游戏的 `Scene_Map` 是怎么开菜单的。
5. **兼容性**：看游戏脚本有没有用到 mkxp-z 不支持的东西（`Win32API`、特殊的分辨率切换等）。`tools/bs_audit.py` 可以把游戏的脚本解码出来做关键词审计。

## 目录说明

```
LICENSE                       本仓库自己的脚本和文档：MIT
DISCLAIMER.md                 免责声明
tools/                        脚本
  bs_unpack.py    解包 Game.rgss3a
  bs_stage.py     拼装安卓上的游戏目录（--game / --archive / --out）
  bs_audit.py     解码 Scripts.rvdata2 并审计
  rm_marshal.py   Ruby Marshal 读取器
  font_cmap.py    看字体的内部族名和 cmap 覆盖了哪些 Unicode 区段
  patch_apk.py    给 apktool 解开的运行时打补丁（KEY_MAP、TOUCH_BUTTONS 都在这里）
  exe_icon.py     从 Game.exe 里取图标，生成安卓各密度的启动图标
  bundle_apk.py   跟在 patch_apk.py 后面把游戏打进 APK：编译启动页、放 assets/game.zip、桌面入口换成启动页
  bundle/         启动页 BootstrapActivity 的源码（src/）和编译桩（stubs/）
  build_apk.sh    一键做出独立 APK；--bundle <zip> 出一体包
  make_delivery.sh        组装交付文件夹，--push 推到掌机
  make_phone_package.sh   生成手机包 out/phone/
  make_phone_zip.py       组装游戏目录的 zip
  apk_peek.py     只读查看 APK 的条目、清单字符串、图标候选
  rc.sh           adb 操作助手（截图 / 点按 / 真实按键 / 截日志）
  archive/        探索期的诊断脚本，仅供参考；其中 bs_extract.py 是旧版解包器，文件名是错的，不要用
overlay/                      放在设备游戏目录里的两个文件：bs_android_keys.rb + mkxp.json
delivery/                     随 APK 一起给的说明：使用说明、开源许可与源码地址、手机安装步骤
docs/                         最初的方案（plan.md）和实机截图（shots/）
out/、dl/、tmp/               自己生成的：解包产物、APK、下载的工具、临时文件（不入库）
```

## 工具与许可证

- 本仓库自己写的脚本和文档：**MIT**，见 [LICENSE](LICENSE)。
- 运行时 mkxp-z：**GPL-2.0-or-later**。基于它改出来的 APK 要发给别人，就必须同时提供对应的源码（运行时源码见上面的地址，启动页源码和修改脚本都在本仓库），并保留许可说明。
- 用到的工具：apktool 3.0.3（Apache-2.0）、uber-apk-signer 1.3.0（Apache-2.0）、OpenJDK 21（GPL-2.0 + Classpath 例外）、r8 8.5.35 里的 d8（BSD-3-Clause）、Android SDK Platform 34 的 `android.jar` 和 platform-tools（Android SDK 许可）、Python 3（PSF 许可）。
- 完整清单见 [`delivery/开源许可与源码地址.txt`](delivery/开源许可与源码地址.txt)。

游戏数据归其作者所有。本仓库仅供学习参考，如涉及版权问题会立即下架。
