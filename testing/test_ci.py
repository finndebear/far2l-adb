"""Network behavior and workflow coverage without public network access."""
from io import BytesIO
from pathlib import Path
import re
import tempfile
import unittest
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree
import appstream_links

ROOT = Path(__file__).resolve().parents[1]


class Workflows(unittest.TestCase):
    def test_build_matrix(self):
        workflow = (ROOT / '.github/workflows/build.yml').read_text()
        for job in ['ubuntu-medium-compiler', 'macoslatest-arm64']:
            body = re.split(r'\n  [\w-]+:', workflow.split('\n  '+job+':', 1)[1], maxsplit=1)[0]
            self.assertIn('-DTESTING=yes', body)
            self.assertIn('bash testing/data-loss.sh _build', body)
        self.assertEqual(workflow.count('appstreamcli validate --strict --no-net '), 2)
        self.assertEqual(workflow.count('python3 -B testing/appstream_links.py '), 2)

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
