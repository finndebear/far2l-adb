"""Discover offline cases from the checkout. Device probes require explicit selectors."""
import os
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTING = ROOT / 'testing'
PYTHON = (sys.executable, '-B')
SUITES = ('UT', 'IT', 'FT', 'DT')


@dataclass(frozen=True)
class Case:
    name: str
    suite: str
    command: tuple
    cwd: Path = ROOT
    group: str = ''
    tools: tuple = ()
    needs: tuple = ()
    fixture: Path = None
    timeout: int = 180


def scripts(directory):
    # Avoid AppleDouble files when a checkout travels on removable storage.
    return sorted(p for p in directory.glob('*.py') if not p.name.startswith(('.', '_'))
                  and p.name not in ('run.py', 'common.py') and not p.stem.endswith('_fixture'))


def catalog(build, scratch, adb=(), mtp=()):
    binary = build / 'install' / ('far2l.app/Contents/MacOS/far2l' if sys.platform == 'darwin' else 'far2l')
    go = TESTING / 'src'
    smoke = scratch / 'far2l-smoke'
    cxx = os.environ.get('CXX', 'clang++')
    yield Case('framework', 'UT', PYTHON + (TESTING / 'test_framework.py',), group='regression')
    yield Case('workflows', 'UT', PYTHON + (TESTING / 'test_ci.py',), group='regression')
    yield Case('go.race', 'UT', ('go', 'test', '-race', '-count=1', '-mod=readonly', './...'),
               go, tools=('go', 'cc'), timeout=600)
    yield Case('go.vet', 'UT', ('go', 'vet', '-mod=readonly', './...'), go, tools=('go',))
    yield Case('go.modules', 'IT', ('go', 'mod', 'verify'), go, tools=('go',))
    faults = {'copy_clone', 'copy_destination', 'copy_fallback', 'copy_short_write',
              'keyfile_rename', 'keyfile_io', 'clipboard_cut', 'vt_reader_start', 'plugin_move',
              'save_failure', 'upload_move', 'write_all', 'panel_list', 'panel_items', 'gutter_io',
              'clipboard_backend', 'registry_io', 'host_export', 'python_clipboard'}
    for path in scripts(TESTING / 'perf-regressions'):
        yield Case('core.' + path.stem, 'DT' if path.stem in faults else 'UT',
                   PYTHON + (path,), group='regression', tools={'install_prefix': ('cmake',), 'python_clipboard': ()}.get(path.stem, (cxx,)))
    for plugin in ('adb', 'mtp', 'memo', 'preview'):
        for path in scripts(ROOT / 'plugins' / plugin / 'tests'):
            suite = 'IT'
            if path.stem in ('only_newer', 'plan', 'controls', 'view-state'):
                suite = 'UT'
            if path.stem in ('pull', 'replacement', 'download', 'transfers', 'save', 'file-actions'):
                suite = 'DT'
            yield Case(plugin + '.' + path.stem, suite, PYTHON + (path,),
                       group='regression', tools=(cxx,))
    for name, suite, folder, target, test in (
        ('transformer.config', 'UT', 'transformer', 'transformer_config_test', 'transformer_config_test'),
        ('jumpword.words', 'UT', 'jumpword/tests', 'jumpword_tests', 'jumpword_tests'),
        *(('hexitor.' + s, 'IT' if s == 'runs' else 'DT', 'hexitor', 'hexitor_save_test',
           'hexitor_save_' + s) for s in ('runs', 'source', 'destination')),
    ):
        yield Case(name, suite,
                   ('ctest', '--test-dir', build / 'plugins' / folder, '--no-tests=error',
                    '--output-on-failure', '--timeout', '30', '-R', '^' + test + '$'),
                   group='regression', needs=(target,), tools=('ctest', 'cmake'))
    yield Case('winport.directory', 'IT', (build / 'WinPort/WinPortDirectoryTest',),
               needs=('WinPortDirectoryTest',), tools=('cmake',))
    yield Case('terminal.interrupt', 'IT', PYTHON + (TESTING / 'vtshell/interrupt.py',),
               tools=(cxx, 'bash'))
    yield Case('keyboard.altgr', 'IT', ('sh', TESTING / 'altgr/run.sh'),
               tools=(os.environ.get('WX_CONFIG', 'wx-config'), cxx))
    if sys.platform == 'darwin':
        for path in scripts(TESTING / 'macos'):
            yield Case('macos.' + path.stem, 'IT', PYTHON + (path,), tools=('clang++',))
    for path in sorted((TESTING / 'tests').glob('*/test.js')):
        if not path.parent.name.startswith('.'):
            yield Case('smoke.' + path.parent.name, 'FT', (smoke, binary), group='smoke',
                       tools=('go',), needs=('app', 'smoke'), fixture=path.parent)
    yield Case('terminal.panel-interrupt', 'FT', (smoke, binary), needs=('app', 'smoke'),
               tools=('go', 'bash'), fixture=TESTING / 'vtshell/integration')
    for test in ('FileOperationSmoke', 'DirectoryPanelSmoke', 'SmallCopyF5'):
        yield Case('winport.' + test, 'FT', PYTHON + (ROOT / 'WinPort/tests' / (test + '.py'), binary),
                   needs=('app',), timeout=360)
    for i, serial in enumerate(adb, 1):
        yield Case('device.adb.' + str(i), 'DT', PYTHON + (TESTING / 'benchmarks/adb_newer.py',
                   '--serial', serial, '--probe'), tools=(cxx, 'adb'), group='device')
    for i, address in enumerate(mtp, 1):
        yield Case('device.mtp.' + str(i), 'DT', (build / 'plugins/mtp/mtp_device_test', address),
                   needs=('mtp_device_test',), tools=('cmake',), group='device')


def prerequisites(tests, args, scratch):
    """Emit setup jobs once, only for the selected cases."""
    needs = {key for test in tests for key in test.needs}
    build = args.build_dir
    cmake = ('cmake', '--build', build, '--parallel', str(args.jobs))
    if args.build:
        yield Case('configure', 'setup', ('cmake', '-S', ROOT, '-B', build, '-G', 'Ninja',
                   '-DCMAKE_BUILD_TYPE=Release', *args.cmake_arg, '-DTESTING=YES'),
                   tools=('cmake', 'ninja'), timeout=600)
        yield Case('build', 'setup', cmake, tools=('cmake',), needs=('configure',), timeout=3600)
        # All offline native tests are now part of the default TESTING build.
        # The hardware probe is deliberately EXCLUDE_FROM_ALL.
        needs = needs & {'mtp_device_test', 'smoke'}
    for name in sorted(needs - {'app', 'smoke'}):
        yield Case(name, 'setup', cmake + ('--target', name), tools=('cmake',),
                   needs=('build',) if args.build else (), timeout=600)
    if 'smoke' in needs:
        yield Case('smoke', 'setup', ('go', 'build', '-mod=readonly', '-o', scratch / 'far2l-smoke', '.'),
                   TESTING / 'src', tools=('go',), timeout=600)
