"""The questions the pool cannot answer, or only weakly, in one file: knowledge/open_questions.yaml.

    uv run python tools/pool_gaps.py --list                    # the open ones, worst first
    uv run python tools/pool_gaps.py JOB/misses.yaml [...]     # add what jobs asked, then print GAP % and WEAK %

A job's misses.yaml: {asked: 40, misses: [{question, kind, part, why: none | c_only | none_fits, breaks, decided}]}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / 'knowledge/open_questions.yaml'
SEVERITY = ('breaks', 'stone lost', 'does not fit', 'looks', 'not sorted')     # worst first
GAP, WEAK = ('none', 'none_fits'), ('c_only',)


def _plain(text: str) -> str:
    return ' '.join(text.lower().split()).rstrip('?. ')


def merge(entries: list[dict], jobs: list[dict]) -> tuple[list[dict], dict[str, list[int]]]:
    """(the entries with the jobs' misses added, {kind: [asked, gaps, weak]}). Equal questions are joined."""
    entries = [dict(e) for e in entries]
    known = {_plain(q): e for e in entries for q in (e.get('question'), e.get('asked')) if q}
    counts: dict[str, list[int]] = {}
    for job in jobs:
        if job['asked'] < len(job['misses']):
            raise ValueError(f'asked is all the questions of the job, not fewer than its misses: {job["asked"]}')
        kinds = [m['kind'] for m in job['misses']]
        total = counts.setdefault(kinds[0] if kinds else 'no miss', [0, 0, 0])      # one job is one piece
        total[0] += job['asked']
        for miss in job['misses']:
            why = miss['why']
            if why not in GAP + WEAK:
                raise ValueError(f'why must be one of {GAP + WEAK}, not {why!r}: {miss["question"]}')
            total[1 if why in GAP else 2] += 1
            entry = known.get(_plain(miss['question']))
            if entry is None:
                entry = {'question': miss['question'], 'proposal': '', 'matters': 'not sorted', 'kind': miss['kind'],
                         'to_close': 'sort it', 'times': 0, 'improvised': '', 'status': 'open'}
                known[_plain(miss['question'])] = entry
                entries.append(entry)
            if miss.get('breaks'):
                entry['matters'] = 'breaks'
            entry['times'] += 1
            entry['improvised'] = miss.get('decided') or entry['improvised']
    return entries, counts


def listing(entries: list[dict], decided: dict) -> str:
    """The open entries, numbered, worst first and then the most often asked."""
    open_ = sorted((e for e in entries if e['status'] == 'open'),
                   key=lambda e: (SEVERITY.index(e['matters']), -e['times']))
    out = [f'{len(open_)} open questions']
    for n, e in enumerate(open_, 1):
        row = decided.get(e.get('row'), {})
        proposal = e.get('proposal') or row.get('answer') or 'no answer yet'
        improvised = f' The agent improvised: {e["improvised"]}.' if e['improvised'] else ''
        out.append(f'\n{n}. [{e["matters"]}; {e["kind"]}; asked {e["times"]} times] '
                   f'{e.get("question") or row["question"]}\n   We say now: {proposal}.{improvised} '
                   f'To close it: {e["to_close"]}.')
    return '\n'.join(out)


def decided() -> dict:
    return {key: row for path in sorted((ROOT / 'knowledge/decisions').glob('*.yaml'))
            for key, row in yaml.safe_load(path.read_text(encoding='utf-8'))['decisions'].items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('misses', nargs='*', type=Path)
    parser.add_argument('--list', action='store_true', help='print the open questions')
    args = parser.parse_args(argv)
    text = QUESTIONS.read_text(encoding='utf-8')
    head = text[:text.index('questions:')]
    entries = yaml.safe_load(text)['questions']
    if args.misses:
        jobs = [yaml.safe_load(p.read_text(encoding='utf-8')) for p in args.misses]
        entries, counts = merge(entries, jobs)
        QUESTIONS.write_text(head + yaml.safe_dump({'questions': entries}, sort_keys=False, allow_unicode=True,
                                                   width=120), encoding='utf-8')
        counts['all kinds'] = [sum(c[i] for c in counts.values()) for i in range(3)]
        for kind, (asked, gaps, weak) in counts.items():
            print(f'{kind}: {asked} asked, GAP {100 * gaps / asked:.1f} %, WEAK {100 * weak / asked:.1f} %')
    if args.list:
        print(listing(entries, decided()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
