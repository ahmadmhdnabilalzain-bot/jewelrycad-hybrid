"""Write analysis/audit_2026-12-23/c_rules.md: the grade C figures that can decide a build, worst risk first.

    uv run python tools/list_c_rules.py
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
from bench import grade  # noqa: E402

OUT = ROOT / 'analysis/audit_2026-12-23/c_rules.md'
# what goes wrong if the figure is wrong, worst first: the casting fails or breaks, a part does not fit or move, a stone
# is lost, the look is off
RISKS = (('fails or breaks', r'wall|thick|wire|gauge|prong|claw|bridge|min|floor|sprue|hollow'),
         ('does not fit or move', r'clearance|gap|size|diameter|length|width|fit|play|hole|opening'),
         ('stone lost', r'seat|bearing|girdle|bead|bezel|stone|depth'),
         ('looks wrong', r''))


def rows():
    for path in sorted((ROOT / 'knowledge/expert').rglob('*.csv')):
        with path.open(encoding='utf-8', errors='replace', newline='') as f:
            reader = csv.DictReader(f)
            for r in reader:
                r = {k: (v or '') for k, v in r.items() if k}
                if r.get('unit', '').strip() == 'mm':
                    yield path.relative_to(ROOT).as_posix(), reader.line_num, r


def main() -> None:
    graded, c = Counter(), []
    for rel, line, r in rows():
        g = grade.of_text(f'{r.get("source_url", "")} {r.get("source_name", "")} {r.get("designer_evidence", "")}')
        graded[g] += 1
        if g == 'C':
            name = ' '.join(filter(None, (r.get('id'), r.get('parameter') or r.get('rule') or r.get('topic'))))
            risk = next(n for n, (_, p) in enumerate(RISKS) if re.search(p, name, re.IGNORECASE))
            c.append((risk, rel.split('/')[2], name, r.get('value', ''), f'{rel}:{line}'))
    out = ['# Grade C figures in mm that can decide a build (made by tools/list_c_rules.py)', '',
           f'Rows in mm: A {graded["A"]}, B {graded["B"]}, C {graded["C"]}. Grades: knowledge/source_grades.yaml.',
           'Each is to be replaced by an A or B source, or written as a range with "ask the caster" or "measure".']
    for n, (risk, _) in enumerate(RISKS[:3]):
        for folder in sorted({x[1] for x in c if x[0] == n}):
            found = [x for x in c if x[0] == n and x[1] == folder]
            out += ['', f'## {risk}: {folder} ({len(found)})', '']
            out += [f'- {name}: {value} ({where})' for _, _, name, value, where in found]
    OUT.write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(out[2], 'by risk:', dict(sorted(Counter(x[0] for x in c).items())))


if __name__ == '__main__':
    main()
