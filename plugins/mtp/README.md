# MTP panel for far2l

Use a USB cable to browse files on phones, cameras and media players. The panel works through libmtp. Android USB debugging is unnecessary. Use [ADB](../adb/README.md) if you also need a device shell.

## Open a storage volume

1. Unlock the device and select **File transfer (MTP)**. Accept the access prompt if one appears. Close other applications using the USB device.
2. Open **Alt+F1** or **Alt+F2**, select **MTP**, then choose the device.
3. Choose a volume, such as internal storage or an SD card. A device with one volume opens directly into its files.
4. To open the same device on the opposite side, use **Other panel** in the drive menu and select its suggested path.

A connected device with no files may still be waiting for approval. Unlock it and reopen the panel before attempting an upload. On Linux, check the USB permissions and udev rules supplied by your distribution. The required group varies by system.

On macOS, Image Capture can hold the device exclusively. By default the plugin leaves camera processes and preferences alone. The opt-in `MTP_ALLOW_ICDD_BYPASS=1` temporarily changes automatic launch and forcibly restarts camera services. It can interrupt other sessions. The plugin restores the preference after the connection attempt. `MTP_NO_ICDD_BYPASS=1` takes precedence.

## Transfers

| Key | Operation |
| --- | --- |
| Enter / `..` | Open an item or move up toward the storage and device lists |
| F3 | View a temporary local copy |
| F5 / F6 | Copy or move between panels |
| Shift+F5 | Duplicate or copy to another folder on the device |
| Shift+F6 | Rename or relocate on the device |
| F7 / F8 | Create a directory or delete the selection |
| Esc | Request cancellation |
| F1 / F10 | Show help or close the panel |

The destination can be a new name, a relative path such as `./sub/` or `../`, or a path starting with the volume name, such as `Internal/Temp/report.pdf`. Use the name displayed by your device.

For two panels on the same device, the plugin asks the device to copy or move the object. If the device rejects that operation, a download followed by an upload may be necessary. Allow enough space on the computer for this fallback. The plugin checks device capabilities and supported file types for each session.

### Existing files

- **Newer** replaces a file only when both dates are known and the source is newer. A missing date skips that conflict. **Overwrite** explicitly replaces it.
- **Rename** chooses a free name. **Skip** keeps the existing item. **Remember choice** applies to the batch. Use the incoming and existing file rows to view the two versions.
- A failed or cancelled download should leave the old local file intact. If the device disconnects during replacement, reconnect and inspect the source, destination and any recovery copy before retrying.
- **F6** refuses to upload and remove a local file with multiple hard links, including one in a selected folder. Use **F5** to keep the original link structure.

## Build and dependencies

From the repository root, use a configured far2l build tree. Replace `_build` with its actual path.

```sh
cmake --build _build --target mtp
```

The module is `Plugins/mtp/plug/mtp.far-plug-wide` relative to the build's install tree. On macOS look inside `install/far2l.app/Contents/MacOS/`. On Linux and BSD start at `install/`. Keep the whole `mtp/` directory together so the module can find its resources. Restart far2l after installation. See the [far2l build guide](../../README.md) for platform prerequisites.

| CMake setting | Default | Effect |
| --- | --- | --- |
| `MTP` | Enabled | Set `-DMTP=OFF` to skip the plugin. |
| `MTP_SYSTEM_LIBUSB` | `ON` | Find libusb via pkg-config. The vendored 1.0.30 backend is available on macOS and Linux. |
| `MTP_SYSTEM_LIBMTP` | `OFF` | Build the bundled libmtp 1.1.23. System libmtp requires system libusb and uses per-handle enumeration. |

If CMake skips the target, inspect the configure warning. On Debian or Ubuntu the default build needs `libusb-1.0-0-dev` and pkg-config. A system libmtp build also needs `libmtp-dev`. See [USB vendoring notes](libusb/VENDORING.md).

## Verification and logs

Run these checks from the repository root. They cover replacement, cancellation and planning without touching a phone.

```sh
python3 -B plugins/mtp/tests/transfers.py
python3 -B plugins/mtp/tests/download.py
python3 -B plugins/mtp/tests/plan.py
```

[Device checks](tests/) require a separate test device and disposable files. Debug builds can produce `mtp.log` and `mtp_libmtp.log`. To investigate a protocol failure, enable `MTP_LIBMTP_DEBUG=usb,ptp` for one run and remove device identifiers and personal filenames before sharing a trace.

[English and Russian resources](configs/plug/) · [Project license](../../LICENSE.txt)
