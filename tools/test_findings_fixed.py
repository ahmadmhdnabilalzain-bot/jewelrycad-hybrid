"""A finding marked fixed says by which commit, and which test keeps it fixed (or `no test: <reason>`).

A line of a findings file's `status:` block is `ID: [state, commit(s), test(s) or "no test: reason", ...]`.
A commit this checkout does not hold is printed, not failed: branches not merged yet hold some (and CI's checkout is shallow).
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FINDINGS = 'analysis/audit_2026-12-23/findings'


TEST_FILE = re.compile(r'[\w./-]*(?:test_\w+\.py|\.spec\.ts)(?:::\w+)?|\btest_\w+(?:::\w+|(?=: ))')    # .py may be left out
UNDER = ('', 'engine', 'web', 'tools')          # a test is often named from inside one of these


def _test_fault(root: Path, said: str) -> str:
    if said.startswith('no test:'):
        return '' if said.removeprefix('no test:').strip() else 'no test, and no reason'
    named = TEST_FILE.findall(said)
    if not named:
        return 'no test named (or `no test: <reason>`)'
    for name in named:
        path, _, function = name.partition('::')
        path += '' if path.endswith(('.py', '.ts')) else '.py'
        found = [p for folder in UNDER for p in (root / folder).glob(path)] or list(root.rglob(path))
        if not found:
            return f'{path} does not exist'
        if function and not re.search(rf'def (test_)?{function}\b', found[0].read_text()):
            return f'{path} has no {function}'
    return ''


def check(root: Path) -> tuple[list[str], list[str]]:
    """(findings marked fixed that do not say enough, commits named that this checkout does not hold)."""
    bad, missing = [], []
    for file in sorted((root / FINDINGS).glob('*.yaml')):
        read = yaml.load(file.read_text(), yaml.BaseLoader) or {}          # everything a string: a commit is no number
        for finding, row in (read.get('status') or {}).items():
            row = [row] if isinstance(row, str) else row
            if not row or row[0] != 'fixed':
                continue
            at = f'{file.name} {finding}'
            commits = re.findall(r'\b[0-9a-f]{7,40}\b', row[1]) if len(row) > 1 else []
            if not commits:
                bad.append(f'{at}: no commit named')
                continue
            for commit in commits:
                if subprocess.run(['git', 'cat-file', '-e', f'{commit}^{{commit}}'], cwd=root,
                                  capture_output=True).returncode:
                    missing.append(f'{at}: {commit}')
            if fault := _test_fault(root, row[2] if len(row) > 2 else ''):
                bad.append(f'{at}: {fault}')
    return bad, missing


# ---- the guard itself, on a repository made for it ----

def repo(status: str) -> tuple[Path, str]:
    root = Path(tempfile.mkdtemp())
    def git(*args):
        return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *args], cwd=root, check=True,
                              capture_output=True, text=True).stdout.strip()
    git('init', '-q')
    (root / 'engine/cad').mkdir(parents=True)
    (root / 'engine/cad/test_x.py').write_text('def test_a_thing():\n    pass\n')
    git('add', '-A')
    git('commit', '-qm', 'x')
    (root / FINDINGS).mkdir(parents=True)
    (root / FINDINGS / '01.yaml').write_text(status.replace('HEAD', git('rev-parse', 'HEAD')[:10]))
    return root, git('rev-parse', 'HEAD')[:10]


def of(line: str):
    return check(repo(f'status:\n  {line}\n')[0])


def test_a_fix_with_its_commit_and_test_passes():
    for line in ('A-1: [fixed, HEAD, engine/cad/test_x.py]', 'A-1: [fixed, "HEAD", "cad/test_x.py a_thing and more"]',
                 'A-1: [fixed, HEAD, "engine/cad/test_x.py::test_a_thing"]', 'A-1: [fixed, HEAD, "no test: a page only"]',
                 'A-1: [fixed, HEAD, "test_x::test_a_thing"]', 'A-1: [fixed, HEAD, "test_x: it is told"]',
                 'A-1: [open, "not worked on", 40]'):
        assert of(line) == ([], []), (line, of(line))


def test_a_fix_without_a_commit_or_a_test_is_named():
    for line, word in (('A-1: [fixed]', 'no commit'), ('A-1: [fixed, "in this branch", engine/cad/test_x.py]', 'no commit'),
                       ('A-1: [fixed, HEAD]', 'no test'), ('A-1: [fixed, HEAD, "looked at it"]', 'no test'),
                       ('A-1: [fixed, HEAD, engine/test_gone.py]', 'engine/test_gone.py'),
                       ('A-1: [fixed, HEAD, "engine/cad/test_x.py::test_gone"]', 'test_gone'),
                       ('A-1: [fixed, HEAD, "no test:"]', 'no test')):
        bad, _ = of(line)
        assert len(bad) == 1 and 'A-1' in bad[0] and word in bad[0], (line, bad)


def test_a_commit_that_is_not_here_is_reported_not_failed():
    bad, missing = of('A-1: [fixed, 1234abc, engine/cad/test_x.py]')
    assert bad == [] and '1234abc' in missing[0]


# ---- this repository ----

def test_every_fixed_finding_names_its_commit_and_test():
    bad, missing = check(ROOT)
    for line in missing:
        print('  not on this branch:', line)
    assert not bad, '\n'.join(bad)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
