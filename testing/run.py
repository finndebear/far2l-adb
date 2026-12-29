#!/usr/bin/env python3
"""Portable Linux/macOS test entry point. See testing/TESTING.md."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
from harness.catalog import ROOT, SUITES, catalog, prerequisites
from harness.execution import execute, report


def positive(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError('expected a positive integer')
    return n


def options(argv):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--suite', type=str.upper, choices=SUITES, nargs='+', help='default: all suites')
    cli.add_argument('--group', choices=['regression', 'smoke', 'device'], help='select a CI or device group')
    cli.add_argument('-k', '--match', action='append', default=[], help='case name substring (repeat for OR)')
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--list', action='store_true', help='print selected cases without running them')
    mode.add_argument('--doctor', action='store_true', help='check prerequisites without building or running')
    cli.add_argument('--build-dir', type=Path, default=ROOT / '_build')
    cli.add_argument('--build', action='store_true', help='configure Ninja and build with TESTING enabled')
    cli.add_argument('--jobs', type=positive, default=4, help='maximum CMake build parallelism')
    cli.add_argument('--cmake-arg', action='append', default=[], help='repeat --cmake-arg=-DNAME=value')
    cli.add_argument('--report-dir', type=Path, default=ROOT / '.cache/test-results',
                     help='parent directory for a unique run directory')
    cli.add_argument('--timeout', type=positive, help='override each test timeout in seconds')
    cli.add_argument('--fail-fast', action='store_true')
    cli.add_argument('--adb-serial', action='append', default=[], help='explicit ADB serial, repeatable')
    cli.add_argument('--mtp-address', action='append', default=[], help='explicit MTP BUS:ADDRESS, repeatable')
    args = cli.parse_args(argv)
    args.build_dir = args.build_dir.resolve()
    args.report_dir = args.report_dir.resolve()
    if args.cmake_arg and not args.build:
        cli.error('--cmake-arg requires --build')
    if args.build_dir == ROOT:
        cli.error('Choose an out-of-source build directory')
    if any(not s.strip() or s.startswith('-') for s in args.adb_serial):
        cli.error('invalid ADB serial')
    if any(not re.fullmatch(r'[0-9]{1,10}:[0-9]{1,3}', s) or int(s.split(':')[1]) > 255
           for s in args.mtp_address):
        cli.error('expected numeric MTP BUS:ADDRESS')
    args.mtp_address = [':'.join(str(int(item)) for item in address.split(':'))
                        for address in args.mtp_address]
    if args.group == 'device' and not (args.adb_serial or args.mtp_address):
        cli.error('select a device with --adb-serial or --mtp-address')
    return args


def select(args, scratch):
    cases = [case for case in catalog(args.build_dir, scratch, args.adb_serial, args.mtp_address)
             if (not args.suite or case.suite in args.suite)
             and (not args.group or case.group == args.group)
             and (not args.match or any(s in case.name for s in args.match))]
    if not cases:
        raise ValueError('no tests matched the selection')
    if len({c.name for c in cases}) != len(cases):
        raise ValueError('duplicate test name')
    if sum(c.group == 'device' for c in cases) != len(args.adb_serial) + len(args.mtp_address):
        raise ValueError('filters excluded an explicitly requested device')
    return cases


def check_tools(args, cases):
    problems = []
    for tool in sorted({name for case in cases for name in case.tools}):
        if not shutil.which(tool):
            problems.append('missing executable: ' + tool)
    needs = {key for test in cases for key in test.needs}
    if not args.build and needs - {'smoke'}:
        cache = args.build_dir / 'CMakeCache.txt'
        lines = cache.read_text(errors='replace') if cache.is_file() else ''
        if not re.search(r'^TESTING:\w+=(ON|1|YES|TRUE)$', lines, re.I | re.M):
            problems.append(f'expected a TESTING=YES build at {args.build_dir} (try --build)')
        source = re.search(r'^CMAKE_HOME_DIRECTORY:INTERNAL=(.*)$', lines, re.M)
        if source and Path(source[1]).resolve() != ROOT:
            problems.append('build directory belongs to another checkout')
        if 'app' in needs:
            for test in cases:
                if 'app' in test.needs:
                    if not os.access(test.command[-1], os.X_OK):
                        problems.append('missing far2l binary (try --build)')
                    break
    return problems


def revision():
    try:
        def git(*args):
            return subprocess.check_output(['git', *args], cwd=ROOT, text=True,
                                           stderr=subprocess.DEVNULL).strip()
        head = git('rev-parse', 'HEAD')
        return head + ('-dirty' if git('status', '--porcelain') else '')
    except (OSError, subprocess.CalledProcessError):
        return 'unknown'


def run(args, scratch):
    tests = select(args, scratch)
    if args.list:
        for case in tests:
            print(case.suite, case.name)
        return 0
    setup = list(prerequisites(tests, args, scratch))
    problems = check_tools(args, setup + tests)
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        return 2
    if args.doctor:
        print(f'Prerequisites found for {len(tests)} cases on {sys.platform}')
        return 0
    args.report_dir.mkdir(parents=True, exist_ok=True)
    reports = Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'), dir=args.report_dir))
    print('Reports:', reports, flush=True)
    if not (args.adb_serial or args.mtp_address) and any(t.suite == 'DT' for t in tests):
        print('DT uses isolated fault fixtures. No hardware selected.', flush=True)
    rows, failed = [], set()
    sha = revision()
    for case in setup + tests:
        dependencies = set(case.needs)
        if args.build and case.suite != 'setup' and dependencies - {'smoke'}:
            dependencies.add('build')
        blocked = failed & dependencies
        if blocked or (args.fail_fast and failed):
            reason = 'blocked by ' + ', '.join(sorted(blocked)) if blocked else 'fail-fast'
            result = dict(name=case.name, suite=case.suite, status='skipped', seconds=0, reason=reason)
        else:
            print('RUN', case.suite, case.name, flush=True)
            seconds = case.timeout if case.suite == 'setup' else (args.timeout or case.timeout)
            result = execute(case, scratch / case.name, reports, seconds)
        if result['status'] != 'passed':
            failed.add(case.name)
        print(result['status'].upper(), case.name, result['reason'], flush=True)
        if result.get('reason') and result.get('log') and case.group != 'device':
            with (reports / result['log']).open('rb') as log:
                log.seek(max(0, os.fstat(log.fileno()).st_size - 4000))
                print(log.read().decode(errors='replace'), file=sys.stderr)
        rows.append(result)
        counts = report(rows, reports, sha, len(setup) + len(tests))
    for suite in SUITES:
        selected = [r for r in rows if r['suite'] == suite]
        if selected:
            passed = sum(r['status'] == 'passed' for r in selected)
            print(f'{suite} {passed}/{len(selected)} passed')
    print(f'{len(tests)} tests, {len(setup)} setup steps. Totals including setup: {counts}')
    return 1 if failed else 0


def main(argv=None):
    args = options(argv)
    try:
        # Keep Unix-domain socket and PTY paths short on macOS.
        with tempfile.TemporaryDirectory(prefix='f2-', dir='/tmp') as tmp:
            return run(args, Path(tmp))
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
