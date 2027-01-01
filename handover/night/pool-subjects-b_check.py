"""Recompute the held-back scores of pool-subjects-b and check every verdict against what the agent was shown.

First make the retrieval on the measured commit (copy pool-subjects-b_heldback_assign.json to RUN/assign.json):
    PYTHONHASHSEED=0 python tools/pool_count/independent/run3.py POOL RUN
Then:
    python handover/night/pool-subjects-b_check.py RUN [heldback|second40]
"""
import collections, csv, json, pathlib, sys

run = pathlib.Path(sys.argv[1])
name = sys.argv[2] if len(sys.argv) > 2 else 'heldback'
here = pathlib.Path(__file__).parent
R = {r['id']: r for r in json.load(open(run / 'results.json'))}
P = json.load(open(run / 'pages.json'))
V = {r['id']: r for r in csv.DictReader(open(here / f'pool-subjects-b_{name}_verdicts.tsv'), delimiter='\t',
                                        quoting=csv.QUOTE_NONE)}
assert sorted(V) == sorted(R)
G = {q['id']: q['group'] for q in json.load(open(run / 'assign.json'))['Q']}


def shown(q):
    r = R[q]
    for k in filter(None, (V[q]['answering_rows'] or '').split(',')):
        if '/' in k:
            path = k.removeprefix('file:').split(':')[0]
            if any(h['where'].startswith(path) for h in r['have']):
                return True
        elif any(h['key'] == k for h in r['have']) or k in r['guess'] or f'[{k}]' in P[r['maps']]:
            return True
    return False


bad = [f'{q} {v["verdict"]}' for q, v in V.items()
       if (v['verdict'] in 'FWX' and not shown(q)) or (v['verdict'] == 'H' and shown(q))]
for title, of in [('subject', G.get), ('level', lambda q: R[q]['level']), ('all', lambda q: 'all')]:
    table = collections.defaultdict(collections.Counter)
    for q, v in V.items():
        table[of(q)][v['verdict']] += 1
    for key, c in sorted(table.items()):
        print(title, key, sum(c.values()), {k: c[k] for k in 'FWHMX'})
print('verdicts that disagree with what was shown:', bad or 'none')
