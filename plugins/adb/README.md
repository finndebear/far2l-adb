# ADB panel for far2l

Browse an Android device from one panel and keep a local folder in the other. The ADB panel also runs commands on the selected device. For USB file transfer without enabling Android debugging, use the [MTP panel](../mtp/README.md).

## Connect

1. Install [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools). If you already use the Android SDK, put its `platform-tools` directory on `PATH`.
2. Enable USB debugging, connect the device and approve this computer on the device. Run `adb devices -l`. Wait for the state `device`. An `unauthorized` or `offline` entry isn't ready.
3. Open **F11 → ADB Plugin** or **Alt+F1 / Alt+F2 → ADB**. With several devices, select the intended serial and press Enter. With one device the panel connects directly.

The plugin also looks for `adb` under `ANDROID_HOME`, `ANDROID_SDK_ROOT`, common SDK locations and Homebrew or system binary directories. If detection fails, compare `adb version` in the environment that launched far2l with the one in your terminal.

## Copy, move and rename

Start with **F5** to copy. **F6** moves the selection. **Shift+F5** proposes a duplicate name and **Shift+F6** renames the item under the cursor. The same destination rules apply to all four commands.

| Example | Destination |
| --- | --- |
| `adb:/sdcard/Download/` | Absolute directory **on Android** |
| `/tmp/photos/` | Absolute directory **on the computer** |
| `../archive/` | Directory relative to the current Android folder |
| `cover.jpg` | New name for one item |

A final slash makes a directory explicit. The plugin can create missing intermediate directories. When both panels point to the same device, the plugin first tries a device-side copy or move. If that operation is unsupported, the data can travel through the computer.

On a conflict, choose **Overwrite**, **Skip**, **Newer**, **Rename** or **Cancel**. **Newer** needs two known timestamps and a strictly newer source. **Rename** picks an available name such as `photo(2).jpg`. **Remember choice** applies to the batch. Click the incoming or existing file row to inspect it.

An overwrite temporarily moves the old destination aside. If a replacement fails, check the reported recovery path before retrying. A move from the computer refuses a file with multiple hard links, even inside a selected directory. Use **F5** if you need to keep those links.

## Panel controls and shell

| Key | Action |
| --- | --- |
| Enter, `..`, Ctrl+\ | Open a directory, go up, or return to the root. Above the root is the device list. |
| F3 | Pull a temporary copy and open it in the viewer |
| F7 / F8 | Create a directory / delete the selection |
| Esc | Request cancellation of a transfer |
| Ctrl+R | Refresh after another app changed the directory |
| Ctrl+O | Revisit command output |
| F1 / F10 | Open localized help / close the panel |

Commands typed with the ADB panel active run on Android. For example, `getprop ro.build.version.release` prints the Android version. A successful `cd` updates the panel. Interactive programs need a terminal and cannot run in this shell.

A metadata command has a 30-second limit. For transfers with progress output the 30 seconds measure **inactivity**. A long transfer that continues to report progress can finish. Silent device-side file operations use a separate path. After a disconnect, reconnect to the same serial and refresh both panels before retrying a move.

## Build and test

From the repository root, use a configured far2l build tree. Replace `_build` with its actual path.

```sh
cmake --build _build --target adb
```

The module is `Plugins/adb/plug/adb.far-plug-wide` relative to the build's install tree. On macOS look inside `install/far2l.app/Contents/MacOS/`. On Linux and BSD start at `install/`. Keep the whole `adb/` directory together so the module can find its resources. Restart far2l after installation. See the [far2l build guide](../../README.md) for platform prerequisites.

An explicit `-DADB=OFF` at configure time omits this target. English and Russian help and messages live under [configs/plug](configs/plug/). Debug builds use `adb_plugin.log`.

Run the offline checks from the repository root. They exercise child process status, shell time limits, failed replacements and pulls using temporary files.

```sh
python3 -B plugins/adb/tests/pty_status.py
python3 -B plugins/adb/tests/shell_deadline.py
python3 -B plugins/adb/tests/replacement.py
python3 -B plugins/adb/tests/pull.py
```

For USB behavior, use a disposable folder on an explicitly selected test device. See [test notes](tests/README.md) and the [project license](../../LICENSE.txt).
