"""Set 2: check every cited row against what run2.py showed, then count.
usage: python count2.py REPO_ROOT OUT_OF_run2"""
import collections, csv, glob, json, math, re, sys
from pathlib import Path
import yaml

root, out, here = Path(sys.argv[1]), Path(sys.argv[2]), Path(__file__).parent
dec = {}
for f in glob.glob(str(root / 'knowledge/decisions/*.yaml')):
    dec.update(yaml.safe_load(open(f))['decisions'])
pages = json.load(open(out / 'pages.json'))
Q = {r['id']: r for f in glob.glob(str(out / '*.q.json')) for r in json.load(open(f))}
V = {r['id']: r for r in csv.DictReader(open(here / 'judged2.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE)}
assert set(Q) == set(V), 'verdicts and questions differ'
norm = lambda s: ' '.join(str(s).split())
NEG = re.compile(r'\b(not|never|no|nor|without|refuse)\b', re.I)


def shown_entries(r):
    return r['have'] + ([] if r['have'] else r['related'])


def prefix(full, text):
    lo, hi = 0, len(full)
    while lo < hi:
        m = (lo + hi + 1) // 2
        lo, hi = (m, hi) if full[:m].rstrip() in text else (lo, m - 1)
    return lo


def state(full, text):
    n = prefix(full, text)
    if n >= len(full.rstrip(' .')):
        return 'whole'
    return 'lost' if re.search(r'\d', full[n:]) or NEG.search(full[n:]) else 'cut'


def page_row(page, key):
    m = re.search(r'^\[%s\].*?(?=^\[[a-z0-9_]+\]|^#|\Z)' % key, page, re.M | re.S)
    return norm(m.group(0)) if m else None


# 1. every cited row was (FIT, WEAK, WRONG) or was not (HIDDEN) on screen
bad = []
for i, v in V.items():
    r, row = Q[i], v['row']
    page = pages[' '.join(r['maps'])]
    keys = {h['key'] for h in shown_entries(r)} | set(re.findall(r'^\[([a-z0-9_]+)\]', page, re.M))
    if not row:
        assert v['verdict'] == 'MISSING', i
    elif row in dec:
        if (v['verdict'] == 'HIDDEN') == (row in keys):
            bad.append((i, v['verdict'], row))
    else:
        path, line = row.rsplit(':', 1)
        seen = any(h['where'] and path in h['where'] and line in h['where'] for h in shown_entries(r))
        if v['verdict'] in ('FIT', 'WEAK', 'WRONG') and not seen:
            bad.append((i, v['verdict'], row))
print('citations checked:', len(V), 'failures:', bad)


# 2. shares with 95 % Wilson intervals
def wilson(x, n, z=1.96):
    p, d = x / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f'{x}/{n} = {100 * p:.1f}% [{100 * max(0, c - h):.1f}, {100 * (c + h):.1f}]'


def count(ids):
    c = collections.Counter()
    for i in ids:
        v = V[i]
        c[v['verdict']] += 1
        if v['verdict'] == 'FIT':
            c[('A/B' if dec[v['row']]['grade'] in 'AB' else 'C') if v['row'] in dec else 'file'] += 1
    return c


for label, ids in (('CRITICAL', [i for i in V if V[i]['level'] == 'CRITICAL']),
                   ('USEFUL', [i for i in V if V[i]['level'] == 'USEFUL']), ('ALL', list(V))):
    c, n = count(ids), len(ids)
    print(label)
    for name in ('MISSING', 'HIDDEN', 'WRONG', 'WEAK', 'FIT', 'A/B', 'C', 'file'):
        print(f'  {name:8s}', wilson(c[name], n))
    print('  M+H     ', wilson(c['MISSING'] + c['HIDDEN'], n))
for kind in dict.fromkeys(v['kind'] for v in V.values()):
    c = count([i for i in V if V[i]['kind'] == kind])
    print(kind, *[f'{k}={c[k]}' for k in ('A/B', 'C', 'file', 'WEAK', 'HIDDEN', 'WRONG', 'MISSING')])
hid = [i for i, v in V.items() if v['verdict'] == 'HIDDEN']
print('hidden rows that the NOT SURE list would have shown:', [i for i in hid if V[i]['row'] in Q[i]['guess']])

# 3. answers cut short so that a number or a 'not' is lost
entries, lost_rows, all_rows = collections.Counter(), set(), set()
for page in pages.values():
    for k in re.findall(r'^\[([a-z0-9_]+)\]', page, re.M):
        if k in dec:
            s = state(norm(dec[k]['answer']), page_row(page, k))
            entries[s] += 1
            all_rows.add(k)
            lost_rows.update([k] if s == 'lost' else [])
print('page row entries', dict(entries), 'distinct rows', len(all_rows), 'with a loss', len(lost_rows))
search, lines, qs = collections.Counter(), collections.Counter(), set()
for i, r in Q.items():
    for h in shown_entries(r):
        if h['key'] in dec:
            search[state(norm(dec[h['key']]['answer']), norm(h['seen']))] += 1
        elif 'read on in' in h['seen']:
            s = state(norm(h['body']), norm(h['seen']))
            lines[s] += 1
            qs.update([i] if s == 'lost' else [])
print('search: decision rows', dict(search), '; other lines cut', dict(lines), 'in', len(qs), 'questions')
for i, v in V.items():
    r, row = Q[i], v['row']
    if row in dec and v['verdict'] in ('FIT', 'WEAK'):
        full = norm(dec[row]['answer'])
        states = [state(full, norm(h['seen'])) for h in shown_entries(r) if h['key'] == row]
        p = page_row(pages[' '.join(r['maps'])], row)
        states += [state(full, p)] if p else []
        if states and all(s == 'lost' for s in states):
            print('  cited row cut on every route:', i, v['verdict'], row)
