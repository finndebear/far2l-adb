# far2l review state

See [the final checkpoint](#final-checkpoint-2026-12-29) for test totals, the baseline and remaining uncertainties.

## Baseline and scope

2026-12-29 · FULL · repository · local main. Started clean at `1056ae208a17afb980f3328d9e5c92ee858d4ff3` (3,039 tracked paths). The candidate is the uncommitted tree over this revision. No prior tracked changes, new input files, project AGENTS.md or existing review ledger were present. Existing ignored releases, symbols and Git bundles were excluded. [Decisions](HISTORY.md) use stable IDs. [Project instructions](../../AGENTS.md) cover future changes.

Host macOS 27.3.1 arm64, Mac16,8, 12 logical CPUs, 24 GiB. Git 2.98.0, AppleClang 21.0.0, Homebrew clang-tidy 23.1.8, CMake 4.5.2, Ninja 1.13.2, Python 3.15.3, Go 1.27.5, wxWidgets 3.4.0, SDL 2.32.76, libusb 1.0.30. The default macOS configuration used the vendored MTP implementation, native Preview, legacy registry, Python, WX and TTY with TTYX. Xi was unavailable.

## Coverage by boundary

“Run” means the named path executed on the host. “Reviewed” means implementation and callers were read. “Partial” means only identified paths, builds or models were checked. Compiling a plugin does not establish interactive correctness. All 29 enabled plugin directories appeared in the normal bundle. FarFTP was built separately. The remaining plugins/common directory provides shared code.

| Component | Status and boundary |
|---|---|
| Root CMake, cmake/modules, resource copying, build.sh, packaging/osx | Run. Two normal Release builds plus SDL and legacy variants. Tested staged system install and macOS package fixtures. Reviewed CPack, bootstrap and signing boundaries. No new signed DMG. |
| .github/workflows, _ci, .travis.yml, .cirrus.yml, Brewfile, dependencies and Dockerfile | Partial. Verified matrix and artifact guards locally. Docker GCC 7/15 and Clang 7, Ubuntu GCC 12/14 and Clang 15/18/20, hosted ARM jobs and monthly cleanup were not dispatched. Cirrus is historical. |
| packaging/debian, NixOS, buildroot, SUSE, man, bash-completion, themes, .vscode, editor/format configs | Partial. Checked manifests, copy rules, completion syntax, launch paths and resource generation. No platform packaging, publication or IDE launch. |
| far2l/bootstrap, farlng, locale, help, scripts | Run. Generated language and help resources from the m4 templates. Partial coverage of localizations and platform shell helpers. No raw device or unmount operations. |
| main, ControlObject, Manager, console, panels, masks, Find File, ShellCopy, scan, viewer and editor | Run. JS and PTY cover start, settings, word wrap, edit, search, F5/F6, selection, overwrite, cancellation and panel refresh. File completion, cache and Cut have controlled failure tests. |
| cfg, hist, bookmarks, macro, mix, base, shoco | Partial. Read configuration mapping, cache ownership, mount resolution, notification and diagnostic paths. Simulated read errors, late workers and limits. Macro allocation and editor fixtures ran. No exhaustive macro language or compression proof. |
| far2sdk, plug, plugins/common, far2l/src/vt, utils | Run/partial. Traced wide and legacy callbacks, metadata, command dispatch, shell startup, pipes, path normalization, staged writes, key files, time and shared dialog resources. No exhaustive ABI or encoding matrix. |
| WinPort file APIs, TTY, VT input, registry, clipboard and diagnostics | Run. Actual enumeration, PTY tests, controlled scheduler, registry, helper and signal-report fixtures. WX and SDL compiled. AltGr and private AppKit pasteboard ran. Real GUI, X11 peers, printers, privileged helpers and all Wine tables remain partial. |
| adb and mtp | Run on models. FARPlugin → conflict choices → queued transfer → local stage. Real PTY and local shell tests, synthetic devices, metadata delays and failure injection. No hardware commands. |
| memo, hexitor, preview, ImageViewer | Run. Versioned save, retries, source and destination conflicts, selection, graphics cancellation and prefetch. Native image clipboard and optional codec tests used synthetic media. Quick View and modal callbacks use doubles. |
| colorer | Partial. pcolorer2 → FarEditorSet, spelling and HRC/HRD boundaries. Built bundled parser. No live Enchant dictionary or exhaustive grammar/Unicode corpus. |
| tmppanel, gitgutter, jumpword, transformer | Run. List load/save and ownership failures, diff input generation, actual JumpWordCore and Transformer preset tests. External user-defined filters and interactive gutter UI remain partial. |
| align, SimpleIndent, autowrap, drawline, editcase, editorcomp, edsort, truncate, incsrch | Partial. ECTL input, selection, undo, redraw and ownership paths inspected. Align rollback ran. Other individual interactive commands were not automated. |
| compare, filecase, OpenWith, calc, inside | Partial. Panel data, filename changes, application provider lookup, calculator dispatch, virtual storage and file transfer entry points inspected. No external app launch or exhaustive format suite. |
| multiarc, arclite | Partial. Traced legacy FAT comparison, listing, extraction and callback ownership. Built bundled formats and inspected compilation diagnostics. No exhaustive external archiver or codec corpus. |
| NetRocks | Run locally, read only by owner request. Six tests for transfer, local I/O, SFTP close, symlinks, buffer and destination policy. No real remote operations. AWS, NFS and SMB disabled in the measured configuration. |
| farftp | Run/partial. Explicit Darwin build, offline host-export, error mapping and packed descriptor tests. No server, real registry or historical profile touched. |
| python | Partial. Built bridge and generated CFFI declarations. Checked dispatcher, examples, clipboard, image/PDF fallback, cleanup and resize with stubs. Real CPython exception recovery and typed CFFI probes ran separately. No end-to-end optional Pillow/PDFium UI. |
| testing, harness, perf-regressions, altgr, vtshell, macos, benchmarks, testing/src, testing/tests | Run. See totals and diagnostics below. Physical DT, weak-machine tests, remote outage, device wakeups, assistive GUI, frame cadence and energy remain unmeasured. No application SQL migration was identified in the changed paths. |

## State, ownership and recurring work

- Profile startup selects `-u` before WinPortMain. Viewer/editor → position cache → key file → close and rename. Disabled state stays local. A second writer is modeled in scratch files. The legacy registry is a directory tree with typed values. There is no format migration in this change.
- A panel action captures selection and metadata, workers enumerate or copy, then the owner publishes after completion. Trace source removal backwards through the successful publication and the user's decision. Directory containers can legitimately change timestamps during staging. Path checks cannot guarantee isolation if every observed field stays identical.
- The input loop dispatches callbacks and idle events (roughly once per second, with shorter event waits). VT readers are command-owned. Startup failure and EOF notify the same waiter. Mount menu workers publish under the pending lock only until the deadline. The menu may return while a blocked statfs call is still alive.
- GitGutter schedules changes at its configured interval (500 ms default, minimum 50 ms), checks the watched repository every 2 s and coalesces pending UI callbacks. Preview has bounded adjacent slots and one resolution worker. ImageViewer owns a separate subprocess pipeline. Cancel on navigation and join on teardown.
- ADB uses a bounded PTY wait and delayed progress. MTP waits 300 ms before showing progress and ticks every 250 ms only while needed. The worker wakes waiters on completion. NetRocks uses bounded waits around interruptible local/remote operations. Network timing, battery and real USB throughput are unknown.

## Reproduction

Run at repository root on macOS with [test prerequisites](../../testing/TESTING.md). Use a different directory and a separate checkout for comparison. The actual baseline was an isolated local clone. All input, device doubles and reports used temporary directories. Do not select real devices for the offline suite.

```sh
T=$(mktemp -d)
export GOPATH="$T/go" GOMODCACHE="$T/go/pkg/mod" GOCACHE="$T/gocache"
python3 -B testing/run.py --build --doctor
python3 -B testing/run.py --build --jobs 9 --build-dir "$T/build" --report-dir "$T/reports" \
  --cmake-arg="-DCMAKE_PREFIX_PATH=$(brew --prefix)" --cmake-arg=-DPYTHON=yes \
  --cmake-arg=-DNR_AWS=OFF --cmake-arg=-DNR_NFS=OFF --cmake-arg=-DNR_SMB=OFF \
  --cmake-arg=-DCMAKE_EXPORT_COMPILE_COMMANDS=ON
ctest --test-dir "$T/build" --no-tests=error --output-on-failure
python3 -B testing/run.py --build-dir "$T/build" -k core.keyfile_io -k core.panel_list -k core.host_export
python3 -B testing/test_framework.py
python3 -B testing/test_ci.py
for check in plugins/NetRocks/tests/*.py; do python3 -B "$check" || exit 1; done
```

For the independent SDL variant use a separate Ninja build with `-DUSEWX=OFF -DUSESDL=ON -DTESTING=NO -DPYTHON=OFF` and disable the optional plugin switches in root CMake. Build, run root CTest, then enable `-DFARFTP=YES`, build targets `farftp far2l_sdl` and rerun CTest. The installer check used an absolute temporary configured prefix, a different spaced `--prefix`, a third temporary DESTDIR and `--component system` twice. Never exercise the reference removal rules against a live prefix.

For codec checks use [the Preview commands](../../plugins/preview/tests/README.md) with a 320×200 test-pattern PNG, its HEIC conversion and 12 s H.264 testsrc2 video at 15 fps. Both priorities, absent codecs, cancellation, output limits, recovery, AVFoundation, CLI fallback and the private PNG/TIFF pasteboard passed. No external media was fetched.

## Measurement protocol

Set `B` and `A` to the absolute paths of the baseline and candidate executables. On macOS append `/install/far2l.app/Contents/MacOS/far2l` to their respective build directories. Run from the repository root with an isolated home and temporary directory. The operation tests create disposable trees and validate results. The PTY fixture uses a 120×40 terminal. Its output markers are proxies for visible content. No screen pixels or end-user rendering cadence were measured.

```sh
python3 -B testing/benchmarks/panel_lifecycle.py "$B" "$A"
python3 -B WinPort/tests/BenchmarkDirectoryOpen.py "$B" "$A" --entries 10000 --opens 4 --sessions 3 --phase-report
python3 -B WinPort/tests/BenchmarkDirectoryOpen.py "$B" "$A" --entries 10000 --opens 8 --sessions 6
python3 -B WinPort/tests/BenchmarkFileOperations.py "$B" "$A" --operation F5 --warmup-pairs 2 --pairs 24 --files 64
python3 -B WinPort/tests/BenchmarkFileOperations.py "$B" "$A" --operation F5 --warmup-pairs 1 --pairs 6 --files 512
python3 -B WinPort/tests/BenchmarkFileOperations.py "$B" "$A" --operation F6 --pairs 3 --files 64
```

All times below are milliseconds unless otherwise noted. Each sample count applies to each variant. First launch uses a new profile, without evicting OS caches. T0 is process spawn or sending Enter. The help marker is the first identified UI, not the earliest possible paint. Directory content requires both a known row and the expected path. F5/F6 end when the destination marker reaches the other panel. File contents and move identity are checked afterwards. No distinct time-to-first-pixel, screen-reader, background/resume, search latency or weak-device result was obtained.

| Scenario and metric | Before | After | Range before → after, N | Interpretation and cost |
|---|---:|---:|---|---|
| Five completion entries, metadata calls | 8 | 3 | deterministic fixture | Known types skip the extra lookup. Links and unknown types still incur I/O. |
| Invalid config read, requested sleeps | 1,001 | 0 | two faults, intercepted clock | No delay on a stable I/O error. Detecting replacement still needs metadata checks. |
| List file mappings / row conversions | 20 / 40 | 0 / 20 | ten two-line loads | Streaming input retains one owned string per accepted row. |
| Two images, decoder calls | 5 | 2 | right, right, left, left | Slots reuse the same neighbor, with a freshness check. |
| MTP worker return delay, 2 ms task | 26.54 | 0.07 | 24.18–27.88 → 0.03–1.06, 5 | Condition-variable wakeup. A model, no USB device. |
| MTP worker return delay, 410 ms task | 182.25 | 0.07 | 170.77–188.24 → 0.05–7.66, 5 | Completion wakes the modal ticker. Same 300 ms display policy. |
| Fresh profile → help, initial integrated build | 878.85 | 1,001.11 | 678.29–2,185.09 → 450.86–4,176.96, 3 | No stable improvement. |
| First 1k directory entry | 9.92 | 9.28 | 7.67–12.38 → 8.29–9.89, 3 | First per process. |
| 1k directory re-entry | 14.75 | 10.90 | 7.38–31.07 → 7.50–126.86, 15 | Substantial outlier. |
| RSS change after six entries, KiB | +48 | −912 | −752…+48 → −1,168…+64, 3 | No leak or peak-memory conclusion from endpoint samples. |
| Idle CPU in one second | 0 | 0 | 0–0 → 0–0, 3 | Below ps resolution, no energy claim. |
| 10k re-entry with phase diagnostics | 26.10 | 33.35 | 22.13–36.04 → 25.62–39.24, 12 | Slower in this instrumented run. |
| 10k re-entry without phase diagnostics | 23.84 | 23.28 | 21.52–44.23 → 21.87–28.58, 48 | No repeatable win. |
| F5, 64 fresh files of 4 KiB | 42.77 | 37.54 | 29.13–82.19 → 30.25–63.34, 24 | Two warm-up pairs. Earlier smaller samples varied in both directions. |
| F5, 512 fresh files | 704.52 | 613.80 | 551.35–1,030.51 → 572.05–722.50, 6 | One warm-up pair. No throughput guarantee. |
| F6, 64 files | 12.88 | 7.13 | 7.72–15.62 → 6.77–8.96, 3 | Same volume. No cross-device inference. |

Other F5 series on 64 files, with no samples removed. Fresh pairs N=3 had 90.75 [54.60–187.69] → 136.18 [101.23–900.37]. N=7 had 38.82 [32.02–58.53] → 53.30 [32.75–58.96]. Reversing the binary arguments with one warm-up pair, N=12 gave 35.45 [31.45–56.28] → 42.64 [31.16–60.84]. Reusing the source with one warm-up pair, N=10 gave 25.69 [13.40–47.02] → 17.64 [11.66–57.98]. Running the same candidate twice as a control, N=6 gave 38.03 [32.03–60.38] versus 45.58 [31.54–53.76]. The initial baseline-only calibration during a concurrent build had help times of 10,568, 6,672 and 4,966 ms. Do not compare calibration to the paired trials.

### Repeat after the Python integration

The last paired run was on the same host with high competing load. No run used an artificially relaxed assertion or a dropped outlier. The fresh-profile median to help was 3,766.72 [901.46–4,441.42] → 1,345.84 [581.64–4,159.31] ms, N=3. First entry was 6.78 [6.40–8.39] → 10.59 [6.40–65.81] ms, N=3. Re-entry was 24.61 [8.36–1,100.71] → 9.16 [7.04–21.13] ms, N=15. RSS deltas were −992 [−22,304…64] → 48 [−1,712…176] KiB, N=3. Idle CPU remained below resolution.

For 10k entries, six sessions with eight warm re-entries each gave 46.50 [29.09–809.51] → 83.62 [35.35–521.82] ms. F5 on 64 files with two warm-ups and 12 pairs gave 462.79 [107.20–2,274.37] → 646.75 [135.08–2,176.88] ms. The candidate was faster in six pairs and slower in six. Median paired difference was −8.21 ms, compared with −0.49 ms for the earlier 24 pairs. Neither an overall speedup nor a stable regression was established. Repeat on an idle host before setting a performance budget. Keep the separately counted reductions in work distinct from wall-clock measurements.

## Checks and reproducibility notes

- The macOS test build and CTest ran locally. The small Release variant built SDL against SDL2 2.32.76. Its binary startup test passed, including after enabling obsolete FarFTP. The 94 FarFTP objects had zero remaining misaligned 64-bit data relocations. The plugin ABI headers were preserved.
- Ran six NetRocks fixtures on both revisions. The standalone JumpWord CTest passed before integration. `testing/benchmarks/path_parts.py` compares with a historical revision and is excluded from current before/after claims.
- The initial 24-file clang-tidy sample required a retry for ArcLite with the text PCH header instead of an unavailable Apple binary PCH. The expanded pass parsed 48 C++ files using Ninja compile commands, the macOS SDK and the same adjustment. It reported 37 value-parameter diagnostics, 12 branch-clone diagnostics, eight concatenation diagnostics and one unused return. These include template instantiations and declaration/implementation pairs. The counts are advisory, not a clean lint result. In particular shared ownership and alternative case labels are not interchangeable. The signal fallback in SafeMMap still assumes replacement mmap succeeds. Failure enters the existing second signal path. No new signal-safety guarantee.
- Reproduce the sample on affected files with `clang-tidy -p "$T/build" --extra-arg=-isysroot --extra-arg="$(xcrun --show-sdk-path)" --extra-arg=-Wno-elaborated-enum-base --checks='-*,bugprone-use-after-move,bugprone-infinite-loop,bugprone-branch-clone,bugprone-unused-return-value,performance-unnecessary-value-param,performance-for-range-copy,performance-inefficient-string-concatenation' FILE.cpp`. Use a temporary copy of compile_commands.json removing the binary `-Xclang -include-pch -Xclang PATH.pch` pair while retaining `-include`. The expanded sample predates the last Python bridge edit, which passed AppleClang and a separate embedded CPython probe.
- A syntax sweep compiled 159 Python files with SyntaxWarning treated as an error and checked 26 shell scripts plus Bash completion with extglob. No shellcheck, cppcheck, actionlint, Docker, Podman, Colima or Linux VM available. No GitHub jobs, PRs or CodeRabbit runs were triggered. Remote CI results from earlier branches are not results for this tree.
- The baseline full command ran in 1,643.00 s including revision detection. Five setup steps took 739.92 s, 89 scenario times summed to 766.16 s. The first combined run exposed two stale extraction boundaries. The subsequent clean Release run before Python work passed 106/106 plus three setup steps in 574.81 s. Setup took 302.94 s and the cases took 269.28 s, including 242.69 s for the 89 common cases. These are single runs with changing background work, a cold module download only on baseline, and different Git index costs. There is no comparable suite acceleration measurement.

## Tree identity and remaining experiments

The checked tree is over main 1056ae208. The non-Markdown change fingerprint is `2d4637033f139454adcc198bdce373e8f4cee2e5a93fd301c0c94804588d6847`. To recompute before committing, sort the union of `git diff --name-only HEAD` and `git ls-files --others --exclude-standard`, omit .md files and concatenate each UTF-8 repository-relative path, one zero byte and the raw SHA-256 digest of its contents. SHA-256 of that stream covers 98 paths. Four Markdown files are outside the digest.

The root build specifies CMake 3.13 and C++17. The optional portable runner requires Python 3.10+ and CMake/CTest 3.20+ as described in the testing guide. The minimum versions were not run on this host. Extra tests require the selected compiler, sanitizers and platform SDKs. To repeat the code checks, run the full command above and verify complete=true, case statuses and JUnit counts. With device selectors omitted the expected current Darwin inventory is 46 UT, 19 IT, 16 FT and 27 DT. Counts include 17 new scripts and two newly registered native tests. Existing scenarios were not removed or combined. CTest is a partially overlapping view and must not be added to the 108. The registry and PTY fault tests check synchronous errors and preserve previous data. Hard-linked source aliases, symbolic links, changed destination identity and selected metadata are exercised. ACL, xattr, hardware, concurrent checks between the last stat and replacement, and an adversarial writer preserving every observed version field are outside the guarantee.

The first expanded run returned 107/108 in 1,045.97 seconds. Its single failed ADB version probe was investigated as R24. Three baseline and three pre-fix independent reruns passed. The updated command was checked without extending timeouts. Separately, the move-resume functional test from R03 never failed on this host. The original Ubuntu Clang 15 observation remains unexplained. No Linux, BSD, Windows terminal peer, real Android/MTP, assistive GUI or slow physical device is represented by the local probes.

- **R03, P2.** On Ubuntu 22.04 with Clang 15 repeat `python3 -B testing/run.py --build-dir _build -k smoke.0003-move-files` on a TESTING build. Keep all failed screens and compare callback timestamps with the file checks and F10.
- **S04, P3.** Determine whether a case-only key distinction is intentional from a historical KeyMacros profile and expected command resolution. Preserve both keys until demonstrated.
- **S05, P3.** Trace a real caller that creates a missing relative target before changing cwd and saving. Test it in a temporary directory. The current paths examined use an absolute profile location or do not move between construction and save.
- No delivered schema was changed. Verify old settings in disposable profiles with `-k core.keyfile_io -k core.registry_io -k memo.save`. Changes to copy or host export require `-k core.host_export -k core.panel_list -k core.python_clipboard -k core.audit_shared`. A changed CFFI boundary also needs the actual generator and an isolated typed-callback test.

## Final checkpoint, 2026-12-29

58 distinct causes, 59 ledger identifiers. R13 is the integration follow-up to R02. 51 CONFIRMED and VERIFIED at the documented boundaries, four REFUTED (S10, P10, R04, R06), three UNKNOWN (S04, S05, R03). No CONFIRMED item remains OPEN, BLOCKED, CHANGED_UNVERIFIED or REVERTED.

| Run | UT | IT | FT | DT | Setup | Total scenario time |
|---|---:|---:|---:|---:|---:|---:|
| Clean baseline | 37/37 | 19/19 | 16/16 | 17/17 | 5/5 | 766.16 s |
| First integrated tree | 44/45 | 18/19 | 16/16 | 25/25 | 7/7 | 739.73 s |
| Clean rebuild before Python integration | 45/45 | 19/19 | 16/16 | 26/26 | 3/3 | 269.28 s |
| Expanded suite before R24 | 46/46 | 18/19 | 16/16 | 27/27 | 3/3 | 971.11 s |
| Final rerun | 46/46 | 19/19 | 16/16 | 27/27 | 3/3 | 275.09 s |

Final wall time 292.96 s with a warm incremental build. The common 89 cases took 246.48 s. The remaining 19 took 28.62 s. The two slowest final scenarios were winport.SmallCopyF5 (23.73 s) and winport.DirectoryPanelSmoke (17.53 s), compared with 106.75 s and 65.48 s respectively on baseline. The time utility reported peak resident set sizes of 687,554,560 and 729,235,456 bytes across the respective build/test commands. These are not measurements of the interactive application's peak. Check the independent run-to-run and cache limitations above.

Both final JSON and JUnit contained 111 successful entries, no missing log, timeout, failure or skip. The ADB probe now uses the installed shell and a separate version script. Three targeted runs and one full run passed after R24. A deliberately wrong command argument still fails. An instrumented overload series had residual timeouts, see R24 in [HISTORY](HISTORY.md). The move-file prompt test passed the baseline suite and three independent baseline repeats, three intermediate repeats, and each integrated suite. Its one earlier failure belonged to a different branch and host.

Coverage and outcome are local. Stable scope-specific checks are in [AGENTS.md](../../AGENTS.md). No data migration, remote update or branch operation is pending. The next independent experiment is the Ubuntu Clang 15 reproduction for R03 above. On a new revision compare the inventory and rerun `python3 -B testing/run.py --build --doctor` before using the full command.
