# Preview for far2l

Browse images, select a group of photos or inspect a 3 × 3 storyboard from a video without leaving far2l. Preview supports the graphical backend and terminals that can display images.

## Open a file

- From a file panel, select an image and press **F3**, **Enter** or **Ctrl+PgDn**. Each shortcut can be disabled independently in **F9**.
- Press **Ctrl+Q** for Quick View and move through the opposite panel. You can also choose **Preview** from **F11** or enter `preview:/path/to/image.jpg` at the far2l prompt.
- To select photos, use **Right** to pass over a file, **Space** to mark it and advance, and **Backspace** to unmark and step back. Press **Esc** to return the selection to the panel.

Preview preloads adjacent images while you browse. It checks that a cached image still belongs to the file at that path. If another program replaces the file, the stale entry is discarded. Fit-to-window decoding and full-resolution loading are separate, so large images may take a moment to sharpen.

## Key bindings

The function-key row follows far2l colors and accepts clicks. Hold Shift to see alternate actions. Keys below apply **inside** Preview. From a file panel, F3 normally opens Preview instead.

| Key | Action |
|---|---|
| **Navigation** | |
| `Right` / `Left` | Next / previous image |
| `Up` / `Down` | First / last image |
| **Zoom & Fit** | |
| `PgUp` / `+` / `Num+` | Zoom in |
| `PgDn` / `-` / `Num-` | Zoom out |
| `Shift+PgUp` | Fine zoom in (+1%) |
| `Shift+PgDn` | Fine zoom out (-1%) |
| `*` / `A` | Auto-fit image to viewport |
| `/` / `Z` | 100% original size (1:1 pixel mapping) |
| `S` | Cycle fit mode: Auto → Fit Width → Fit Height → 100% |
| `=` / `Num5` | Reset zoom and pan offsets to default |
| `Mouse Wheel` | Smooth zoom in / out |
| **Panning** | |
| `Alt+Arrows` | Pan viewport across zoomed image |
| `Alt+Shift+Arrows` | Fine pan (1 pixel per keypress) |
| `Left Mouse Drag` | Interactive click-and-drag panning |
| **Rotation & Flipping** | |
| `Home` | Rotate 90° counter-clockwise |
| `End` | Rotate 90° clockwise |
| `Shift+Home` | Fine rotate 1° counter-clockwise |
| `Shift+End` | Fine rotate 1° clockwise |
| `Tab` / `Shift+Tab` | Rotate 90° clockwise / counter-clockwise |
| `F6` / `H` | Mirror horizontally (flip X) |
| `F7` / `V` | Mirror vertically (flip Y) |
| `Right Mouse Click` | Rotate 90° clockwise |
| **Selection & Culling** | |
| `Ins` | Toggle selection for current file |
| `Space` | Select current file and advance to next image |
| `Backspace` | Deselect current file and step back to previous image |
| **General** | |
| `Ctrl+C` / `Ctrl+Ins` | macOS only. Copy the rendered image, including transforms, to the clipboard. The terminal must pass the key to far2l. |
| `Enter` / `O` | Open in external default system application |
| `F5` / `F` | Toggle fullscreen mode |
| `F9` | Open Configuration / Settings dialog |
| `F1` | Show context-sensitive help (`previewEng.hlf` / `previewRus.hlf`) |
| `F2` / `Shift+F6` | Rename the current file in its directory, ignoring selection. Existing names are not overwritten |
| `F3` | Built-in Far text/hex viewer, bypassing Preview interception |
| `F4` | Open the built-in text editor. Saving binary data as text may corrupt the file |
| `F8` / `Del` (`Fn+Backspace` on macOS) | Delete marked files, or the current file if none are marked. Honors **Delete to Trash** |
| `Shift+F8` | Delete only the current file. Honors **Delete to Trash** |
| `Shift+Del` | Permanent deletion, bypassing Trash |
| `Esc` / `F10` | Exit viewer and apply selection to far2l panel |

Rename and deletion require opening Preview from a normal local file panel.
They are disabled for standalone paths and virtual/plugin panels. Editing is
disabled for extracted temporary plugin files, whose changes cannot be uploaded
back through this viewer. F3 remains available to inspect their contents.
Successful rename/deletion updates the browsing list. Deleting the last file
returns to the panel. Cancellation returns to Preview.

Deletion reads Far's current **Delete to Trash** setting. When enabled, Preview
uses the macOS Trash API on macOS and the installed `$FARHOME/trash.sh` helper
on other systems. A trash failure stops the operation
without falling back to permanent deletion. Only regular files and symlinks are
deleted. Directories are left intact. Alt+Delete wipe remains a panel operation.


## Configuration

Open **F9** inside the viewer. To change how the panel invokes Preview, use the plugin configuration menu.

| Setting | Effect |
| --- | --- |
| Enable plugin | Enable or disable Preview's hooks |
| Open with Enter, Ctrl+PgDn, F3 and Quick View | Choose the panel actions Preview handles |
| EXIF orientation | Apply camera orientation on open |
| Auto-fit after rotate | Recalculate fit for quarter turns |
| Fast transforms | Prefer nearest-neighbor and integer scaling |
| Compact frame | Reduce the borders around the image |
| Use OS image codec | Prefer ImageIO on macOS and GdkPixbuf where available |
| Default fit mode | Choose Auto, Width, Height or Original (100%) |
| Image masks | Match space-separated patterns such as `*.jpg *.png *.heic *.mp4` |

## Formats and display backends

| Input | Decoder requirements |
| --- | --- |
| JPEG, PNG, GIF, BMP, TGA, PSD, HDR | Native codecs where available, with bundled stb support |
| WebP and TIFF | Native support or the optional WebP and TIFF libraries |
| HEIC, HEIF and AVIF | A suitable OS codec or the libheif backend and a decoder for the image |
| MP4, MOV, MKV, AVI, WebM and other video masks | AVFoundation on macOS or FFmpeg. The result is a contact sheet. |

The [default masks](src/Settings.cpp) decide which paths Preview tries to open. Adding an extension does not install a decoder.

In terminal mode, the terminal and any intermediate session must support Kitty graphics, iTerm2 inline images or Sixel. If Preview reports missing graphics support, first try the same file in far2l's GUI. If only one format fails, check the installed codecs. F1 opens [English](configs/plug/previewEng.hlf) or [Russian](configs/plug/previewRus.hlf) help according to the far2l language.

## Build and installation

From the repository root with a configured build directory, run `cmake --build _build --target preview`. Set `-DPREVIEW=OFF` at configure time to omit it. The [CMake target](CMakeLists.txt) lists the platform dependencies.

Look for `Plugins/preview/plug/preview.far-plug-wide` under `_build/install/` on Linux and BSD, or in the built app's `Contents/MacOS/` on macOS. Keep the module, translations and help together. Use a test copy of the app when replacing plugins and restart far2l.

### Compact builds and optional codecs

`PREVIEW_FFMPEG` defaults to `OFF`. Video uses AVFoundation first on macOS,
then the optional `ffmpeg` executable. Linux uses the executable by default.
Install it with `brew install ffmpeg` or `sudo apt install ffmpeg`. macOS also
checks `/opt/homebrew/bin` and `/usr/local/bin` when Finder's PATH lacks Homebrew.
Set `-DPREVIEW_FFMPEG=ON` to link the FFmpeg libraries instead (requires development
packages when building and matching runtime libraries when running).

`PREVIEW_HEIF` defaults to `ON`. If libheif headers are available at build time,
the HEIC/HEIF/AVIF decoder loads libheif at runtime, without a mandatory library
dependency. Install `brew install libheif`, or on Debian/Ubuntu install `libheif1`
and the decoder plugins provided by your distribution. Failed loads are retried
on the next decode. Building this backend requires `libheif-dev` on Debian/Ubuntu.
Installing libheif later cannot enable a backend compiled without its headers.
On macOS, ImageIO/AVFoundation are tried first when “Use OS image codec” is
enabled. When disabled, cross-platform decoders are tried first and the system
decoders remain a fallback if an optional component is missing or decoding fails.

`PREVIEW_WEBP` and `PREVIEW_TIFF` default to `ON` and link the corresponding
libraries when detected. Disable them explicitly to build with fewer mandatory
image dependencies. stb remains available for JPEG, PNG, BMP, GIF and its other
supported formats. Missing optional video/HEIF support does not prevent Preview
from loading or displaying these images.

The macOS bundle includes only linked dependencies. It does not bundle FFmpeg or
libheif in the default configuration. Debian packages derive mandatory shared
library dependencies using `dpkg-shlibdeps` and suggest the optional tools.

## Verification

Run the following offline tests from the repository root with a C++ compiler and sanitizer support.

```sh
python3 -B plugins/preview/tests/controls.py
python3 -B plugins/preview/tests/panel_refresh.py
python3 -B plugins/preview/tests/view-state.py
python3 -B plugins/preview/tests/file-actions.py
```

For clipboard, real codec and GUI checks, see [Preview regressions](tests/README.md). Use disposable files for rename and delete tests. The [project license](../../LICENSE.txt) applies.
