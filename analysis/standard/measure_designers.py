"""Measure every file of analysis/standard/files.csv again, with bench.standard.measure, and rewrite its numbers.

    PYTHONPATH=engine uv run python analysis/standard/measure_designers.py <unpacked training-data-v1> [workers]

The labels (file, md5, status, works, note) are the table's own; a file is found by its md5, so its name in the table
need not be its name on disk. Only numbers and words are written.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bench import standard

LABELS = ('file', 'md5', 'status', 'works', 'note')


def numbers(path: Path) -> dict:
    return standard.measure(standard.load(path), walls=True)


def main(argv: list[str]) -> None:
    found = {hashlib.md5(p.read_bytes()).hexdigest()[:12]: p for p in Path(argv[0]).rglob('*.stl')}
    with standard.TABLE.open(encoding='utf-8', newline='') as f:
        rows = [{k: row[k] for k in LABELS} for row in csv.DictReader(f)]
    if missing := [r['file'] for r in rows if r['md5'] not in found]:
        raise SystemExit(f'not found under {argv[0]}: {missing}')
    with ProcessPoolExecutor(int(argv[1]) if len(argv) > 1 else 2) as pool:
        for row, measured in zip(rows, pool.map(numbers, [found[r['md5']] for r in rows]), strict=True):
            row.update(measured)
            print(row['file'], flush=True)
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with standard.TABLE.open('w', encoding='utf-8', newline='') as f:
        out = csv.DictWriter(f, columns, lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


if __name__ == '__main__':
    main(sys.argv[1:])
