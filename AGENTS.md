# Working on far2l

Make only the changes I explicitly request. Ask for my explicit approval before making any additional changes, including edits to prompts.

## Find the owner

- Start at `far2l/src/main.cpp`. The process name and `--libexec` also select helper
  entry points. Normal startup selects the profile before `WinPortMain` calls `FarAppMain`.
  Run interactive tests with an isolated home, both panel directories and `-u`.
- The root `CMakeLists.txt` selects features. Check the configure output for optional
  dependencies and the actual module in `install/Plugins` (inside the app on macOS).
  On a feature-disabled build check both fresh installation and upgrade.
- The executable exports WinPort. Use the existing SDK declarations in
  `far2l/far2sdk`, loaders under `far2l/src/plug` and the plugin's own CMake target.
  Keep wide and legacy multibyte entry points distinct. Do not link a second
  WinPort into a plugin. Check `HACKING.md` before changing callbacks or struct layouts.
- Change language and help sources in `far2l/bootstrap/scripts`. The bootstrap
  target and `farlng` generate their outputs. Plugin languages and resources belong
  under each plugin's configs. Check both the resource copy rule and installed paths.
- Python callbacks enter through `plugins/python/src/python.cpp` and the CFFI
  manager in `configs/plug/far2l`. A file probe that does not own the file returns
  False so the next handler can run. Check nullable C API results before release.
  Edit the bundled module list and example sources together. Use
  `-k core.python_views -k core.python_clipboard` for the offline fixtures.
- Use `CODESTYLE.md` for new native code and match adjacent legacy code. Keep
  generated headers, release packages and local build directories out of source edits.

## Follow state across boundaries

- `WinPort/src/APIFiles.cpp` supplies file metadata to `far2l/src/panels`.
  Keep unknown directory types, symlinks, permission errors and partial reads distinct.
  Test optimized enumeration against the fallback with the same fixture.
- A sort comparator can execute many times per item. Keep row storage stable,
  borrow metadata only during the call, and avoid per-comparison ownership changes.
  Check `core.plugin_item`, `core.plugin_sort` and `core.sort_order`.
- A confirmed overwrite can be delayed by a dialog, a queue or a retry. Carry the
  approved identity to publication. Use `ApprovedDestination::Version` when a
  concurrent in-place edit must also invalidate the decision. An empty approval
  means create only. Recheck the source before removing it on a move.
- `utils/src/StagedFile.cpp` owns local staging and rollback. Close a successful
  write before publication. Keep the prior file on failure. Preserve recovery
  copies on rollback conflicts. Remote ADB shell and MTP handle operations have
  different confirmation and cancellation semantics. A local rename is no model
  for a remote move. Test partial transfer, cancellation and source replacement.
- `KeyFileHelper` normally saves dirty data on destruction. Decide explicitly who
  commits disposable state. A failed save must be observable to its owner. Test
  rename failure and concurrent replacement with a scratch profile.
- In the editor, distinguish copying, cutting and internal block moves. Check
  clipboard failure before destroying selection data. Clipboard payload ownership
  crosses the WinPort boundary. An asynchronous handoff cannot confirm delivery.
- Keep UI callbacks on the owner thread. Pair worker startup with failure handling,
  wakeup and shutdown in `far2l/src/vt` and `WinPort/src/Backend`. A timeout may
  leave work in flight. Guard publication as well as object lifetime.
- Preview has adjacent-image and full-resolution workers. A path alone cannot
  distinguish a replaced file. Recheck freshness before consuming a cached result,
  cancel and join workers before releasing captured state. ImageViewer uses a
  separate external-tool pipeline. Test navigation during work and rapid reversal.

## Verify from the repository root

- See [testing/TESTING.md](testing/TESTING.md) for platform prerequisites and
  [testing/README.md](testing/README.md) for the JS harness. Run
  `python3 -B testing/run.py --list` and `python3 -B testing/run.py --build --doctor`.
  The latter checks executable availability only.
- Run `ctest --test-dir _build --no-tests=error --output-on-failure` for the
  configured native cases. A non-testing release checks binary startup only.
  For changes to install rules, also run `python3 -B testing/perf-regressions/install_prefix.py`.
  Resolve both DESTDIR and the selected prefix at install time, including cleanup.
- After source changes rebuild with `python3 -B testing/run.py --build --jobs 4`,
  adding the documented macOS CMake flags where appropriate. Use a distinct
  `--build-dir` for each checkout and configuration. Use `-k` for a narrow rerun.
- For harness or CI edits run `python3 -B testing/test_framework.py` and
  `python3 -B testing/test_ci.py`. Check JSON completion, blocked cases, timeouts
  and JUnit results. Distinguish setup steps from scenarios.
- Use `--group smoke` for end-to-end panels and `--group regression` for fault
  fixtures. Changes crossing backends, storage or shared helpers need the full
  suite. Device probes require explicit selectors and are outside the offline set.
- For enumeration use `WinPort/tests/BenchmarkDirectoryOpen.py` with identical
  entry counts and alternating binaries. Confirm successful reads before comparing
  timings. Record setup cost, cache state, sample count and dispersion separately.
- Update this map when a contract, entry point or verification command changes.
  Keep observations and limitations in [STATE](docs/review/STATE.md) and
  evidence of decisions in [HISTORY](docs/review/HISTORY.md).
