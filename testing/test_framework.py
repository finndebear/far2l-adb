"""Self-tests for test selection, fixture isolation, statuses and reporting."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import run
from harness.catalog import Case, PYTHON, ROOT, SUITES, prerequisites
from harness.execution import execute, prepare_smoke, report


class Framework(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_inventory(self):
        tests = run.select(run.options([]), self.root)
        self.assertEqual({t.suite for t in tests}, set(SUITES))
        self.assertFalse(any(t.group == 'device' for t in tests))
        covered = {item for case in tests for item in case.command if isinstance(item, Path)}
        for plugin in ('adb', 'mtp', 'memo', 'preview'):
            for path in (ROOT / 'plugins' / plugin / 'tests').glob('*.py'):
                if not path.name.startswith(('.', '_')):
                    self.assertIn(path, covered)
        for directory in (ROOT / 'testing/tests').iterdir():
            if (directory / 'test.js').exists():
                self.assertIn(directory, [t.fixture for t in tests])

    def test_filters_and_prerequisites(self):
        args = run.options(['--suite', 'it', 'dt', '-k', 'hexitor.'])
        cases = run.select(args, self.root)
        self.assertEqual(len(cases), 3)
        self.assertEqual([p.name for p in prerequisites(cases, args, self.root)], ['hexitor_save_test'])
        with self.assertRaises(ValueError):
            run.select(run.options(['-k', 'absent-id']), self.root)
        with self.assertRaises(ValueError):
            run.select(run.options(['--adb-serial', 'one', '--suite', 'UT']), self.root)
        args = run.options(['--group', 'device', '--adb-serial', 'one', '--mtp-address', '001:002'])
        self.assertEqual(args.mtp_address, ['1:2'])
        self.assertEqual([t.name for t in run.select(args, self.root)], ['device.adb.1', 'device.mtp.1'])

    def test_native_plugin_tests(self):
        args = run.options(['--group', 'regression'])
        cases = {c.name: c for c in run.select(args, self.root)}
        for name, target in [('transformer.config', 'transformer_config_test'),
                             ('jumpword.words', 'jumpword_tests')]:
            case = cases[name]
            self.assertIn('--no-tests=error', case.command)
            self.assertIn('^' + target + '$', case.command)
            self.assertEqual([c.name for c in prerequisites([case], args, self.root)], [target])

    def test_default_build_is_not_repeated(self):
        args = run.options(['--build'])
        cases = run.select(args, self.root)
        steps = list(prerequisites(cases, args, self.root))
        self.assertEqual([s.name for s in steps], ['configure', 'build', 'smoke'])
        args = run.options(['--build', '--group', 'device', '--mtp-address', '1:2'])
        steps = list(prerequisites(run.select(args, self.root), args, self.root))
        self.assertEqual([s.name for s in steps], ['configure', 'build', 'mtp_device_test'])

    def test_failed_build_blocks_native_targets(self):
        seen = []
        def fail(case, *args):
            seen.append(case.name)
            return dict(name=case.name, suite=case.suite, status='failed', reason='injected', seconds=0)
        with patch.object(run, 'execute', fail), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run.main(['--build', '-k', 'jumpword.', '--report-dir', str(self.root)]), 1)
        self.assertEqual(seen, ['configure'])
        data = json.loads(next(self.root.glob('*/results.json')).read_text())
        self.assertEqual(data['cases'][-1]['reason'], 'blocked by build')

    def test_readonly_fixture(self):
        source = self.root / 'smoke'
        (source / 'initdir').mkdir(parents=True)
        (source / 'workdir').mkdir()
        (source / 'test.js').write_text('0;')
        original = source / 'initdir/input'
        original.write_text('fixture')
        (source / 'workdir/old').write_text('keep')
        work = self.root / 'private'
        work.mkdir()
        target = prepare_smoke(source, work)
        self.assertFalse((target / 'workdir/old').exists())
        (target / 'workdir/input').write_text('changed')
        self.assertEqual(original.read_text(), 'fixture')
        self.assertEqual((source / 'workdir/old').read_text(), 'keep')
        (source / 'initdir/alias').symlink_to(original)
        other = self.root / 'other'
        other.mkdir()
        with self.assertRaises(ValueError):
            prepare_smoke(source, other)

    def invoke(self, name, code, timeout=10):
        test = Case(name, 'UT', PYTHON + ('-c', code))
        return execute(test, self.root / name, self.root, timeout)

    def test_process_statuses_and_reports(self):
        with patch.dict(os.environ, {'PYTHONOPTIMIZE': '2', 'FAR2L_PROFILE': '/bad'}):
            ok = self.invoke('isolated', 'import os, pathlib; assert __debug__ and "FAR2L_PROFILE" not in os.environ; '
                             'assert pathlib.Path.home().parent == pathlib.Path(os.environ["TMPDIR"])')
        bad = self.invoke('nonzero', 'print("x < y"); raise SystemExit(7)')
        late = self.invoke('slow', 'import time; time.sleep(20)', 0.1)
        self.assertEqual([r['status'] for r in [ok, bad, late]], ['passed', 'failed', 'timeout'])
        self.assertIn('x < y', (self.root / bad['log']).read_text())
        report([ok], self.root, 'abc', 3)
        self.assertFalse(json.loads((self.root / 'results.json').read_text())['complete'])
        report([ok, bad, late], self.root, 'abc', 3)
        self.assertTrue(json.loads((self.root / 'results.json').read_text())['complete'])
        self.assertEqual(json.loads((self.root / 'results.json').read_text())['counts']['passed'], 1)
        xml = ET.parse(self.root / 'junit.xml')
        self.assertEqual(len(xml.findall('testcase/failure')), 2)

    def test_fail_fast_marks_unrun_cases(self):
        tests = [Case('bad', 'UT', PYTHON + ('-c', 'raise SystemExit(2)')),
                 Case('next', 'UT', PYTHON + ('-c', 'pass'))]
        with patch.object(run, 'select', return_value=tests), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run.main(['--report-dir', str(self.root), '--fail-fast']), 1)
        data = json.loads(next(self.root.glob('*/results.json')).read_text())
        self.assertEqual(data['counts'], {'failed': 1, 'skipped': 1})

    def test_foreign_cwd_and_no_match(self):
        command = [*PYTHON, str(ROOT / 'testing/run.py'), '--list', '-k']
        result = subprocess.run(command + ['only_newer'], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('UT adb.only_newer', result.stdout)
        for extra in (['-k', 'missing-name'], ['--group', 'device'], ['--timeout', '0'],
                      ['--mtp-address', 'x'], ['--adb-serial', '-']):
            self.assertEqual(subprocess.run(command[:-2] + extra, cwd=self.root,
                                            capture_output=True).returncode, 2)


if __name__ == '__main__':
    unittest.main()
