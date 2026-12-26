"""Isolated subprocess execution and reports. The checkout is never a fixture."""
from collections import Counter
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def prepare_smoke(fixture, work):
    target = work / fixture.name
    target.mkdir()
    shutil.copyfile(fixture / 'test.js', target / 'test.js')
    initial = fixture / 'initdir'
    destination = target / 'workdir'
    if initial.exists():
        if initial.is_symlink() or any(p.is_symlink() for p in initial.rglob('*')):
            raise ValueError('Smoke fixtures may not link outside their private work directory')
        shutil.copytree(initial, destination)
    else:
        destination.mkdir()
    return target


def environment(case, work):
    env = os.environ.copy()
    env.pop('PYTHONOPTIMIZE', None)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if case.suite == 'setup' or case.name.startswith('go.'):
        return env
    for key in list(env):
        if key.startswith(('FAR2L_', 'MTP_', 'XDG_')):
            del env[key]
    # adb needs the developer's existing authorization. No automatic USB selection.
    if case.group != 'device':
        home = work / 'home'
        home.mkdir()
        env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
                   XDG_CACHE_HOME=str(home / '.cache'), XDG_DATA_HOME=str(home / '.local/share'))
    env.update(TMPDIR=str(work), TMP=str(work), TEMP=str(work), TERM='xterm-256color',
               LC_ALL='en_US.UTF-8' if sys.platform == 'darwin' else 'C.UTF-8',
               SHELL='/bin/bash', MTP_NO_ICDD_BYPASS='1')
    return env


def run_command(command, cwd, env, log, timeout):
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=log, stderr=subprocess.STDOUT, start_new_session=True) as child:
        try:
            return child.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(child.pid, sig)
                except ProcessLookupError:
                    break
                except PermissionError:
                    # Darwin may return EPERM when the whole group has already exited.
                    if child.poll() is None:
                        child.send_signal(sig)
                if sig == signal.SIGTERM:
                    time.sleep(0.25)
            raise


def execute(case, work, reports, seconds):
    work.mkdir()
    path = reports / (case.name + '.log')
    command = list(case.command)
    result = dict(name=case.name, suite=case.suite, status='failed', log=path.name, reason='')
    start = time.monotonic()
    try:
        if case.fixture:
            command.append(prepare_smoke(case.fixture, work))
        with path.open('wb') as log:
            code = run_command(command, case.cwd, environment(case, work), log, seconds)
        if code:
            result['reason'] = 'exit ' + str(code)
        elif case.fixture and b'[DONE]' not in path.read_bytes():
            result['reason'] = 'missing smoke completion marker'
        else:
            result['status'] = 'passed'
    except subprocess.TimeoutExpired:
        result.update(status='timeout', reason=f'timed out after {seconds}s')
    except (OSError, ValueError) as error:
        result['reason'] = str(error)
    result['seconds'] = round(time.monotonic() - start, 3)
    if result['reason']:
        with path.open('a', encoding='utf-8') as log:
            print('\n' + result['reason'], file=log)
        if case.fixture:
            for p in (work / case.fixture.name / 'workdir').glob('snapshot-*.txt'):
                shutil.copyfile(p, reports / (case.name + '-' + p.name))
    return result


def report(results, reports, revision, planned):
    counts = dict(Counter(row['status'] for row in results))
    suites = {}
    for row in results:
        bucket = suites.setdefault(row['suite'], Counter())
        bucket[row['status']] += 1
    summary = dict(revision=revision, system=platform.system(), arch=platform.machine(),
                   python=platform.python_version(), planned=planned, complete=len(results) == planned,
                   counts=counts, suites=suites, cases=results)
    root = ET.Element('testsuite', name='far2l', tests=str(len(results)),
                      failures=str(counts.get('failed', 0) + counts.get('timeout', 0)),
                      skipped=str(counts.get('skipped', 0)),
                      time=f"{sum(row['seconds'] for row in results):.3f}")
    for row in results:
        case = ET.SubElement(root, 'testcase', name=row['name'], classname=row['suite'],
                             time=str(row['seconds']))
        if row['status'] != 'passed':
            tag = 'skipped' if row['status'] == 'skipped' else 'failure'
            ET.SubElement(case, tag, message=row['reason']).text = row.get('log', '')
    # Polling agents must never observe a partially written document.
    for name, data in [('junit.xml', ET.tostring(root, encoding='utf-8', xml_declaration=True)),
                       ('results.json', (json.dumps(summary, indent=2) + '\n').encode())]:
        temp = reports / (name + '.tmp')
        temp.write_bytes(data)
        temp.replace(reports / name)
    return counts
