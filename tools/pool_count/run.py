"""Ask every question of questions.tsv and print what `ask` brings, for reading by hand.

    uv run python tools/pool_count/run.py KIND [--chars 260] [--top 4]
Judged by hand into judged.tsv: kind, question, fits | weak | miss (miss: nothing brought answers it).
"""
import argparse
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / 'engine'))
from bench import know  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('kind')
p.add_argument('--chars', type=int, default=260)
p.add_argument('--file', default='questions.tsv')
p.add_argument('--top', type=int, default=4)
a = p.parse_args()
rows = [r for r in csv.reader((HERE / a.file).open(encoding='utf-8'), delimiter='\t') if r[0] == a.kind]
for n, (_, q) in enumerate(rows, 1):
    found = know.ask(q)
    ok = know.answers(q, found)
    print(f'\n## {n}. {q}' + ('' if ok else '   [NOT IN THE POOL]'))
    for f in (ok or found[:2])[:a.top]:
        t = re.sub(r'\s+', ' ', f.text)
        print(f' - {f.where} | {t[:a.chars]}')
