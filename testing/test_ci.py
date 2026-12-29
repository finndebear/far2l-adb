"""Network behavior and workflow coverage without public network access."""
from io import BytesIO
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree
import appstream_links

ROOT = Path(__file__).resolve().parents[1]


class Workflows(unittest.TestCase):
    def test_release_smoke_before_upload(self):
        workflow = (ROOT / '.github/workflows/artifacts.yml').read_text()
        self.assertIn('ctest --no-tests=error', workflow)
        self.assertLess(workflow.index('ctest '), workflow.index('actions/upload-artifact'))
        self.assertNotIn('-DTESTING=yes', workflow)
        self.assertIn('add_test(NAME far2l_version', (ROOT / 'CMakeLists.txt').read_text())

    def test_build_matrix(self):
        workflow = (ROOT / '.github/workflows/build.yml').read_text()
        for job in ['ubuntu-medium-compiler', 'macoslatest-arm64']:
            body = re.split(r'\n  [\w-]+:', workflow.split('\n  '+job+':', 1)[1], maxsplit=1)[0]
            self.assertIn('-DTESTING=yes', body)
            self.assertIn('bash testing/data-loss.sh _build', body)
        self.assertEqual(workflow.count('appstreamcli validate --strict --no-net '), 2)
        self.assertEqual(workflow.count('python3 -B testing/appstream_links.py '), 2)

    def test_mtp_build_coverage(self):
        workflow = (ROOT / '.github/workflows/build.yml').read_text()
        plugin = 'Plugins/mtp/plug/mtp.far-plug-wide'
        self.assertEqual(workflow.count('test -s _build/install/' + plugin), 3)
        self.assertEqual(workflow.count('test -s _build/install/far2l.app/Contents/MacOS/' + plugin), 2)
        self.assertIn('libusb-1.0-0-dev', (ROOT / 'dependencies.txt').read_text().split())
        for compiler in ('gcc7', 'clang7', 'gcc15'):
            with self.subTest(compiler=compiler):
                docker = (ROOT / '_ci' / ('Dockerfile.' + compiler)).read_text()
                install = docker.split('apt-get install', 1)[1].split('mkdir build', 1)[0].split()
                self.assertIn('libusb-1.0-0-dev', install)
                self.assertIn('pkg-config', install)
                self.assertIn('test -s build/install/' + plugin, docker.split('cmake --build', 1)[1])

    def test_regression_selection(self):
        # Exercise the actual CLI with both Travis compiler selections. --list
        # must work on a fresh checkout without a build, Go or USB devices.
        travis = (ROOT / '.travis.yml').read_text()
        self.assertIn('dist: noble', travis)
        jobs = re.findall(r'FAR_CC=([A-Za-z0-9+-]+) FAR_CXX=([A-Za-z0-9+-]+)', travis)
        self.assertEqual(set(jobs), {('gcc-13', 'g++-13'), ('clang-18', 'clang++-18')})
        command = next(line for line in travis.splitlines() if 'testing/run.py' in line)
        flags = shlex.split(command.split('testing/run.py', 1)[1])
        for cc, cxx in jobs:
            args = [s.replace('$FAR_CC', cc).replace('$FAR_CXX', cxx) for s in flags]
            selected = subprocess.check_output(
                [sys.executable, '-B', 'testing/run.py', *args, '--list'], cwd=ROOT, text=True)
            names = {line.split()[1] for line in selected.splitlines()}
            self.assertTrue({'framework', 'workflows', 'hexitor.source', 'memo.save', 'adb.only_newer',
                             'mtp.device_probe', 'preview.controls', 'core.upload_move'} <= names)
            self.assertFalse(any(name.startswith(('go.', 'device.', 'smoke.')) for name in names))

    def test_invalid_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'invalid.xml'
            path.write_text('<component>')
            with self.assertRaises(ElementTree.ParseError):
                appstream_links.validate(path)

    def test_transient_and_permanent(self):
        def simulate(codes):
            def fetch(url, timeout):
                self.assertGreater(timeout, 0)
                status = codes.pop(0)
                if status is None:
                    raise URLError('temporary')
                if status != 200:
                    raise HTTPError(url, status, 'failure', {}, None)
                return BytesIO(b'ok')
            appstream_links.check('https://example.test', fetch, lambda _: None)
            self.assertFalse(codes)
        simulate([503, 200])
        simulate([None, 503, 200])
        codes = [404, 200]
        with self.assertRaises(HTTPError):
            simulate(codes)
        self.assertEqual(codes, [200])


if __name__ == '__main__':
    unittest.main()
