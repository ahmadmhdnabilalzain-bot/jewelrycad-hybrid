"""A blind copy of the repository for one builder of the brief pilot: one piece hidden, with or without the brief.

    python make_sandbox.py <repo> <out> <piece-id> <photo.png> --arm brief|method

The copy is taken from git HEAD (no history), then everything about the piece is taken out of it. It ends with an
assertion that the piece's id is nowhere in the copy. See REPORT.md for what this cannot hide.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path

import yaml

# what of analysis/ the brief, the knowledge search and the method read; all the rest is records of past work
KEPT_ANALYSIS = ('CONVENTIONS.md', 'judge_card', 'pairs', 'proof_plan/runs/rehearsal_minutes.md',
                 'proof_plan/20_agent.md', 'bench_complex/selection.json')
DROPPED_TOP = ('tools', 'HANDOVER.md', 'FOUNDER_INSTRUCTIONS.md')
BRIEF_FILES = ('engine/bench/brief.py', 'engine/bench/brief_page.py', 'engine/bench/must.py', 'agent/brief_map.yaml',
               'agent/examples/readings')
TEXT = ('.py', '.md', '.yaml', '.yml', '.json', '.jsonl', '.csv', '.txt', '.toml', '.sh')
STAND_IN = 'another-piece'


def export(repo: Path, out: Path) -> None:
    out.mkdir(parents=True)
    tar = subprocess.run(['git', '-C', str(repo), 'archive', 'HEAD'], check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', str(out)], input=tar, check=True)


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def prune_analysis(out: Path) -> None:
    keep = [out / 'analysis' / k for k in KEPT_ANALYSIS]
    for path in sorted((out / 'analysis').rglob('*'), reverse=True):
        wanted = any(path == k or k in path.parents or path in k.parents for k in keep)
        if not wanted:
            _remove(path)


def drop_lessons(out: Path, piece: str) -> int:
    pool = out / 'agent/lessons/pool.yaml'
    entries = yaml.safe_load(pool.read_text(encoding='utf-8'))
    kept = [e for e in entries if not re.search(piece, str(e), re.IGNORECASE)]
    pool.write_text(yaml.safe_dump(kept, sort_keys=False, width=120, allow_unicode=True), encoding='utf-8')
    return len(entries) - len(kept)


def scrub(out: Path, piece: str) -> None:
    """Markdown loses the lines that name the piece; other text keeps its structure and gets a stand-in name."""
    name = re.compile(re.escape(piece), re.IGNORECASE)
    for path in sorted(out.rglob('*'), reverse=True):
        if name.search(path.name):
            _remove(path)
        elif path.is_file() and path.suffix in TEXT:
            text = path.read_text(encoding='utf-8', errors='ignore')
            if not name.search(text):
                continue
            if path.suffix == '.md':
                text = ''.join(line for line in text.splitlines(keepends=True) if not name.search(line))
            else:
                text = name.sub(STAND_IN, text)
            path.write_text(text, encoding='utf-8')


def _cut(path: Path, pattern: str) -> None:
    text, cuts = re.subn(pattern, '', path.read_text(encoding='utf-8'), flags=re.DOTALL if '.*?' in pattern else 0)
    assert cuts, f'{path}: nothing matches {pattern!r}'
    path.write_text(text, encoding='utf-8')


def without_brief(out: Path) -> None:
    for name in BRIEF_FILES:
        _remove(out / name)
    _cut(out / 'agent/README.md', r'## The brief of a piece.*?(?=\n## |\Z)')
    _cut(out / 'agent/README.md', r'[^\n]*brief_map\.yaml[^\n]*\n')
    method = out / 'agent/METHOD.md'
    _cut(method, r'## 1b\..*?(?=## 2\.)')
    _cut(method, r' brief read,')


def check_hidden(out: Path, piece: str) -> None:
    name = re.compile(re.escape(piece), re.IGNORECASE)
    for path in out.rglob('*'):
        assert not name.search(path.name), f'{path}: the piece is in the file name'
        if path.is_file() and not path.is_symlink():
            assert not name.search(path.read_bytes().decode('utf-8', 'ignore')), f'{path}: still names the piece'


def make(repo: Path, out: Path, piece: str, photo: Path, arm: str) -> int:
    export(repo, out)
    for top in DROPPED_TOP:
        _remove(out / top)
    prune_analysis(out)
    _remove(out / 'agent/pieces' / piece)
    lessons = drop_lessons(out, piece)
    scrub(out, piece)
    if arm == 'method':
        without_brief(out)
    check_hidden(out, piece)
    (out / 'job').mkdir()
    shutil.copy(photo, out / 'job/photo.png')
    (out / 'render/.venv').symlink_to(repo / 'render/.venv')
    return lessons


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    for name in ('repo', 'out', 'piece', 'photo'):
        p.add_argument(name)
    p.add_argument('--arm', choices=('brief', 'method'), required=True)
    a = p.parse_args(argv)
    lessons = make(Path(a.repo).resolve(), Path(a.out).resolve(), a.piece, Path(a.photo), a.arm)
    print(f'{a.out}: {a.arm} arm, {lessons} lessons of the piece dropped, no file names it')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
