"""Recompute the tables of pool-count-5.md and check that every verdict agrees with what the agent was shown.

First make the retrieval on the measured commit (copy pool-count-5_assign.json to RUN/assign.json):
    PYTHONHASHSEED=0 python tools/pool_count/independent/run3.py POOL RUN
Then:
    python handover/night/pool-count-5_check.py RUN
"""
import collections, csv, json, math, pathlib, re, sys

run = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).parent
R = {r['id']: r for r in json.load(open(run / 'results.json'))}
P = json.load(open(run / 'pages.json'))
V = {r['id']: r for r in csv.DictReader(open(here / 'pool-count-5_verdicts.tsv'), delimiter='\t')}
assert sorted(V) == sorted(R) and len(V) == 300


def shown(q):
    """Where the answering rows of a question reached the agent: 'search' and/or 'page'."""
    r, out = R[q], set()
    for k in filter(None, (V[q]['answering_rows'] or '').split(',')):
        if k.startswith('file:'):
            path = k[5:].replace('knowledge/', '')
            if any(h['where'].replace('knowledge/', '').startswith(path) for h in r['have']):
                out.add('search')
            continue
        if any(h['key'] == k for h in r['have']) or k in r['guess']:
            out.add('search')
        if f'[{k}]' in P[r['maps']]:
            out.add('page')
    return out


def rate(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f'{k}: {100 * p:.1f} % ({max(0, 100 * (c - h)):.1f}-{100 * (c + h):.1f})'


for q, v in V.items():
    if v['verdict'] in 'FWX' and v['answering_rows']:
        assert shown(q), f'{q} is {v["verdict"]} but none of its rows was shown'
    if v['verdict'] == 'F':
        assert v['answering_rows'], f'{q} is FIT with no row'
    if v['verdict'] == 'H':
        assert not shown(q), f'{q} is HIDDEN but a row was shown'
for level in ['C', 'U', 'R', None]:
    ids = [q for q in V if level in (None, R[q]['level'])]
    c = collections.Counter(V[q]['verdict'] for q in ids)
    print(level or 'all', len(ids), {k: rate(c[k], len(ids)) for k in 'FWHMX'}, 'M+H', rate(c['M'] + c['H'], len(ids)))
fit = [q for q in V if V[q]['verdict'] == 'F']
page_only = [q for q in fit if 'search' not in shown(q)]
print('FIT through search alone', rate(len(fit) - len(page_only), 300), '; through the reading page only', len(page_only))
# asked-before split: the ids listed in the report as not asked before (a reader's judgement, not recomputed)
report = (here / 'pool-count-5.md').read_text()
new = re.findall(r'Q\d{3}', report.split('Not asked before:')[1].split('"Nearly the same"')[0])
assert len(new) == len(set(new)) == 43
for name, ids in [('asked before', sorted(set(V) - set(new))), ('not asked before', new)]:
    c = collections.Counter(V[q]['verdict'] for q in ids)
    print(name, len(ids), dict(c), 'M+H', rate(c['M'] + c['H'], len(ids)))
    print('  levels', dict(collections.Counter(R[q]['level'] for q in ids)))
print('all checks passed')
