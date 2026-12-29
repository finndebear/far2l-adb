"""Measure fresh-profile TTY startup, directory re-entry and idle cost on macOS/Linux."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'WinPort/tests'))
from BenchmarkDirectoryOpen import Terminal


def process_stat(pid, column):
    return subprocess.check_output(['ps', '-p', str(pid), '-o', column + '='], text=True).strip()


def cpu_seconds(pid):
    fields = process_stat(pid, 'time').split(':')
    return sum(float(value) * 60**i for i, value in enumerate(reversed(fields)))


def elapsed(start):
    return round(1000 * (time.monotonic() - start), 3)


def sample(binary, root, profile):
    profile.mkdir()
    left = root / 'left'
    env = dict(HOME=str(profile), SHELL='/bin/bash', XDG_CONFIG_HOME=str(profile / '.config'),
               XDG_CACHE_HOME=str(profile / '.cache'), XDG_DATA_HOME=str(profile / '.local/share'))
    start = time.monotonic()
    term = Terminal(str(binary), profile, left, root / 'right', None, extra_environment=env)
    try:
        term.wait_for(b'Help - FAR2L')
        help_ms = elapsed(start)
        term.send(b'\x1b')
        term.wait_for(b'OSC52')
        term.send(b'\x1b')
        term.drain(0.125)
        term.send(b'\x1b[B')
        term.drain(0.05)
        rss_before = int(process_stat(term.pid, 'rss'))
        opens = []
        for _ in range(6):
            start = time.monotonic()
            term.send(b'\r')
            term.wait_for(b'f-000000', os.fsencode(left / 'sample') + b'}')
            opens.append(elapsed(start))
            term.send(b'\x1b[H\r')
            term.wait_for(os.fsencode(left) + b'}')
            term.drain(0.03)
        term.drain(0.2)
        rss_after = int(process_stat(term.pid, 'rss'))
        cpu = cpu_seconds(term.pid)
        term.drain(1)
        return dict(help_ms=help_ms, first_ms=opens[0], reentry_ms=opens[1:],
                    rss_kib=[rss_before, rss_after],
                    idle_cpu_ms=round(1000 * (cpu_seconds(term.pid) - cpu), 2))
    finally:
        term.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    binaries = [('baseline', args.baseline.resolve(strict=True)), ('candidate', args.candidate.resolve(strict=True))]
    with tempfile.TemporaryDirectory(prefix='open-', dir='/tmp') as tmp:
        root = Path(tmp)
        directory = root / 'left/sample'
        directory.mkdir(parents=True)
        (root / 'right').mkdir()
        for i in range(1000):
            (directory / f'f-{i:06}').touch()
        for session in range(3):
            for name, binary in binaries:
                data = sample(binary, root, root / f'{name}-{session}')
                print(json.dumps(dict(build=name, session=session, **data)), flush=True)
            binaries.reverse()


if __name__ == '__main__':
    main()
