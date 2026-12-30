# Memo for far2l

Open **F11 → Memo** to keep ten pages of plain text in the current far2l profile. Switch between notes without choosing a filename. Use **F2** when you want a separate text file.

## Controls

| Key or button | Action |
| --- | --- |
| Ctrl+1 through Ctrl+9, Ctrl+0 | Switch pages. Zero selects the tenth page. |
| Alt+1 through Alt+0 or the numbered buttons | Select the same pages when the terminal intercepts Ctrl+digits |
| F2 · Save | Export the current text to a path you choose |
| F9 · Config | Enable Memo or change its global shortcut |
| Esc | Save changes and close. Reopening Memo restores the last page. |

### Saving and exporting

Memo writes changed text when you switch pages or close the dialog. If a write fails, the dialog stays open with your edits. If the next page cannot be read, Memo keeps the current page visible. Export to a fresh path before resolving a permissions problem or a conflicting change from another session.

**F2** suggests a name such as `memo-01.txt`. A path starting with `~/` uses your home directory. Shell variables and `~otheruser` are literal. Existing files require confirmation. Exporting a copy leaves the active page in the profile.

### Shortcut conflicts

With the shortcut enabled, **Ctrl+Alt+S** opens Memo through the common macro `callplugin(0x4D454D4F)`. If another macro already owns the shortcut at startup, Memo leaves it in place and disables its own binding. Open Memo from the menu and review **F9** before enabling it again.

The binding lives in `settings/key_macros.ini`. Memo backs up the macro file before replacing another binding and removes its own older Ctrl+S or Ctrl+Shift+S assignments during migration. The plugin ID is `0x4D454D4F`.

## Where notes are stored

Look in `plugins/memo/` under the active far2l configuration directory, usually `~/.config/far2l/plugins/memo/`.

| File | Contents |
| --- | --- |
| `memo-01.txt` through `memo-09.txt`, then `memo-00.txt` | UTF-8 page text |
| `state.ini` | Last page, plugin enablement and shortcut preference |

If notes appear to be missing, check which far2l profile you opened before creating replacement files. Notes are plain text. Keep credentials elsewhere.

## Build and test

From the repository root, use a configured far2l build tree. Replace `_build` with its actual path.

```sh
cmake --build _build --target memo
```

The module is `Plugins/memo/plug/memo.far-plug-wide` relative to the build's install tree. On macOS look inside `install/far2l.app/Contents/MacOS/`. On Linux and BSD start at `install/`. Keep the whole `memo/` directory together so the module can find its resources. Restart far2l after installation. See the [far2l build guide](../../README.md) for platform prerequisites.

The build copies [English and Russian strings](lang/) with the module. Macro registration happens at runtime in [memo.cpp](src/memo.cpp). Set `-DMEMO=OFF` at configuration time to omit the plugin.

Run `python3 -B plugins/memo/tests/save.py` from the repository root for save and conflict regressions. For a manual check use a scratch far2l profile, edit pages 1 and 0, export to a new path and reopen the dialog. Confirm the last page and both texts survive.

[Project license](../../LICENSE.txt)
